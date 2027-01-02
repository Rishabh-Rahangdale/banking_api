import re
import datetime
import frappe
from frappe import _


EXACT_SQL_QUERY = """SELECT DISTINCT
    u.user_id,
    g.emp_name,
    COALESCE(upr.sol_id, g.sol_id) AS sol_id,
    u.role_id,
    upr.user_work_class,
    c.disabled_from_date,
    c.disabled_upto_date,
    p.del_flg
FROM finfadm.urm_user_role_tbl u
LEFT JOIN tbaadm."get" g
    ON u.user_id = g.emp_id
LEFT JOIN finfadm.user_creds_tbl c
    ON u.user_id = c.user_id
LEFT JOIN finfadm.user_profile_tbl p
    ON u.user_id = p.user_id
LEFT JOIN finfadm.upr_coreserver upr
    ON u.user_id = upr.user_id
WHERE p.del_flg = 'N'
  AND (
      c.disabled_from_date IS NULL
      OR c.disabled_upto_date IS NULL
      OR CURRENT_DATE NOT BETWEEN
          c.disabled_from_date::date
          AND c.disabled_upto_date::date
  )
ORDER BY
    u.user_id,
    u.role_id;"""


ALLOWED_ROLES = {
    "Operations Support Executive",
    "CBS Support Executive",
    "System Manager",
    "Administrator",
    "Branch Manager",
    "FinUser Maker",
    "FinUser Checker"
}

ALL_BRANCH_ROLES = {
    "Operations Support Executive",
    "CBS Support Executive",
    "FinUser Maker",
    "FinUser Checker",
    "System Manager",
    "Administrator"
}

HO_ADMIN_ROLES = {
    "Operations Support Executive",
    "CBS Support Executive",
    "System Manager",
    "Administrator"
}

MAKER_ROLES = {
    "Branch Manager",
    "FinUser Maker",
    "System Manager",
    "Administrator"
}

CHECKER_ROLES = {
    "FinUser Checker",
    "System Manager",
    "Administrator"
}

BM_DESIGNATIONS = {
    "BM",
    "BRANCH MANAGER",
    "BRANCH MANAGER - JLL",
    "BRANCH MANAGER JLL",
    "SENIOR BRANCH MANAGER",
    "SR. BRANCH MANAGER",
    "SR.BRANCH MANAGER",
}

CHECKER_DESIGNATIONS = {
    "CLUSTER OPERATION MANAGER",
    "CLUSTER OPERATIONS MANAGER",
    "SENIOR CLUSTER OPERATION MANAGER",
    "SR.CLUSTER OPERATION MANAGER",
    "SR. CLUSTER OPERATION MANAGER",
    "SR.CLUSTER OPERATIONS MANAGER",
    "SR. CLUSTER OPERATIONS MANAGER",
    "COM",
    "REGIONAL OPERATION MANAGER",
    "REGIONAL OPERATIONS MANAGER",
    "SENIOR REGIONAL OPERATION MANAGER",
    "SR.REGIONAL OPERATION MANAGER",
    "SR. REGIONAL OPERATION MANAGER",
    "SR.REGIONAL OPERATIONS MANAGER",
    "SR. REGIONAL OPERATIONS MANAGER",
    "ROM",
    "ZONAL OPERATION MANAGER",
    "ZONAL OPERATIONS MANAGER",
    "SENIOR ZONAL OPERATION MANAGER",
    "SR.ZONAL OPERATION MANAGER",
    "SR. ZONAL OPERATION MANAGER",
    "SR.ZONAL OPERATIONS MANAGER",
    "SR. ZONAL OPERATIONS MANAGER",
    "ZOM",
}

RESIGNED_ACCESS_ROLES = {"CBS Support Executive", "System Manager", "Administrator"}
ROLE_UPDATE_ACCESS_ROLES = {"CBS Support Executive", "System Manager", "Administrator"}


def _get_employee_designation_flags(user=None):
    """Returns default Maker (BM) / Checker (BOM, COM) flags from active Employee designation."""
    target_user = user or frappe.session.user
    if not target_user or target_user in ("Guest", "Administrator"):
        return {"is_bm": False, "is_checker": False}
    desig = frappe.db.get_value("Employee", {"user_id": target_user, "status": "Active"}, "designation")
    norm = (desig or "").strip().upper()
    return {
        "is_bm": norm in BM_DESIGNATIONS,
        "is_checker": norm in CHECKER_DESIGNATIONS,
    }


def check_access():
    if not frappe.session.user or frappe.session.user == "Guest":
        frappe.throw(_("Access Denied: Please login to access this page."), frappe.PermissionError)

    user_roles = set(frappe.get_roles(frappe.session.user))
    flags = _get_employee_designation_flags()
    if frappe.session.user != "Administrator" and not (user_roles & ALLOWED_ROLES) and not flags["is_bm"] and not flags["is_checker"]:
        frappe.throw(_("Access Denied: You do not have permission to access Finacle User Management."), frappe.PermissionError)


def can_approve_requests():
    """Checks if current logged in user has Checker permissions (role or BOM/COM designation)."""
    if frappe.session.user == "Administrator":
        return True
    user_roles = set(frappe.get_roles(frappe.session.user))
    return bool(user_roles & CHECKER_ROLES) or _get_employee_designation_flags()["is_checker"]


def can_create_deputation():
    """Checks if current logged in user has Maker/Branch-lead permissions (role or BM/BOM/COM designation)."""
    if frappe.session.user == "Administrator":
        return True
    user_roles = set(frappe.get_roles(frappe.session.user))
    flags = _get_employee_designation_flags()
    return bool(user_roles & MAKER_ROLES) or flags["is_bm"] or flags["is_checker"]


def get_user_allowed_sol_ids():
    """
    Returns list of SOL IDs allowed for the logged in user.
    Admin and Head Office roles get None (meaning ALL branches allowed).
    Branch Managers and local users get only their mapped SOL ID(s).
    """
    if frappe.session.user == "Administrator":
        return None

    user_roles = set(frappe.get_roles(frappe.session.user))
    if user_roles & ALL_BRANCH_ROLES:
        return None

    # Fetch SOL ID and designation mapped to user from Employee master
    emp = frappe.db.get_value(
        "Employee",
        {"user_id": frappe.session.user, "status": "Active"},
        ["name", "sol_id", "branch", "sahayog_branch", "designation"],
        as_dict=True
    )

    # COM, ROM, ZOM can view all branches
    if emp and emp.designation:
        desig = str(emp.designation).strip().upper()
        if any(k in desig for k in (
            "COM", "ROM", "ZOM",
            "CLUSTER OPERATION MANAGER",
            "REGIONAL OPERATION MANAGER",
            "ZONAL OPERATION MANAGER",
        )):
            return None

    allowed_sols = set()
    if emp:
        if emp.sol_id:
            allowed_sols.add(str(emp.sol_id).strip())
        if emp.branch:
            # Check if branch name matches sol_id or code
            sol = frappe.db.get_value("Sahayog Branch", {"name": emp.branch}, "sol_id") or frappe.db.get_value("Sahayog Branch", {"branch": emp.branch}, "sol_id")
            if sol:
                allowed_sols.add(str(sol).strip())
        if emp.sahayog_branch:
            sol = frappe.db.get_value("Sahayog Branch", {"name": emp.sahayog_branch}, "sol_id")
            if sol:
                allowed_sols.add(str(sol).strip())

    return list(allowed_sols) if allowed_sols else []


def check_role_update_access():
    check_access()
    user_roles = set(frappe.get_roles(frappe.session.user))
    if frappe.session.user != "Administrator" and not (user_roles & ROLE_UPDATE_ACCESS_ROLES):
        frappe.throw(_("Access Denied: Only CBS Support Executive can update roles."), frappe.PermissionError)


def can_update_role():
    return False


def check_resigned_access():
    check_access()
    user_roles = set(frappe.get_roles(frappe.session.user))
    if frappe.session.user != "Administrator" and not (user_roles & RESIGNED_ACCESS_ROLES):
        frappe.throw(_("Access Denied: Only CBS Support Executive or Admin can access resigned employee management."), frappe.PermissionError)


def can_manage_resigned():
    if frappe.session.user == "Administrator":
        return True
    user_roles = set(frappe.get_roles(frappe.session.user))
    return bool(user_roles & RESIGNED_ACCESS_ROLES)


def can_manage_permissions():
    if frappe.session.user == "Administrator":
        return True
    return "CBS Support Executive" in set(frappe.get_roles(frappe.session.user))


def can_disable_user():
    return can_manage_resigned()


def get_finacle_dr_connection():
    from banking_api.banking_api.doctype.database_configuration.database_configuration import (
        get_db_connection,
    )
    return get_db_connection(database="Finacle Production", timeout=15)


def get_context(context):
    context.no_cache = 1

    check_access()
    try:
        context.csrf_token = frappe.sessions.get_csrf_token()
    except Exception:
        context.csrf_token = getattr(getattr(frappe.session, 'data', None), 'csrf_token', '') or ''
    context.can_manage_resigned = can_manage_resigned()
    context.is_admin = can_manage_permissions()
    if frappe.session.user == "Administrator":
        context.can_view_deactivated_report = True
    else:
        report_roles = set(frappe.get_all(
            "Has Role",
            filters={"parent": "Finacle Deactivated Users Report", "parenttype": "Report"},
            pluck="role",
        ))
        context.can_view_deactivated_report = bool(set(frappe.get_roles(frappe.session.user)) & report_roles)
    context.can_update_role = can_update_role()
    context.can_disable_user = can_disable_user()
    context.can_create_deputation = can_create_deputation()
    context.can_approve_requests = can_approve_requests()

    context.is_guest = False

    # Get allowed SOL IDs for logged in user (BM gets only their branch, Admin gets None = all)
    allowed_sol_ids = get_user_allowed_sol_ids()

    # Set False to show office branches (non-numeric SOL IDs like ZO/RO/HO) again
    HIDE_OFFICE_BRANCHES = True
    office_branch_filter = " AND TRIM(sol_id) REGEXP '^[0-9]+$' " if HIDE_OFFICE_BRANCHES else ""

    # 1. Fetch Sahayog Branches from MariaDB (filtered by user's authorized branch if restricted)
    branch_query = f"""
        SELECT 
            sol_id AS code,
            branch AS name,
            IFNULL(zone, 'Other') AS zone,
            IFNULL(region, '') AS region,
            IFNULL(district, '') AS district
        FROM `tabSahayog Branch`
        WHERE IFNULL(sol_id, '') != ''
        {office_branch_filter}
    """
    if allowed_sol_ids is not None:
        if not allowed_sol_ids:
            # BM has no mapped branch
            branch_query += " AND 1=0 "
            branches = frappe.db.sql(branch_query, as_dict=True)
        else:
            branch_query += " AND sol_id IN %(sols)s ORDER BY CAST(sol_id AS UNSIGNED) ASC, sol_id ASC "
            branches = frappe.db.sql(branch_query, {"sols": tuple(allowed_sol_ids)}, as_dict=True)
    else:
        branch_query += " ORDER BY CAST(sol_id AS UNSIGNED) ASC, sol_id ASC "
        branches = frappe.db.sql(branch_query, as_dict=True)

    # 2. Execute query on Finacle DR including NULL date users as active
    from collections import Counter, defaultdict

    fin_counts = {}
    total_query_records = 0
    all_rows = []
    roles_master = set()
    work_classes_master = set()
    role_wc_counts = defaultdict(Counter)
    try:
        conn = get_finacle_dr_connection()
        cur = conn.cursor()
        cur.execute(EXACT_SQL_QUERY)
        all_rows = cur.fetchall()
        total_query_records = len(all_rows)

        for r in all_rows:
            uid = str(r[0] or "").strip()
            if uid.upper().startswith("P"):
                continue
            sol = str(r[2] or "").strip()
            if sol:
                fin_counts[sol] = fin_counts.get(sol, 0) + 1
            role_val = str(r[3] or "").strip()
            if role_val:
                roles_master.add(role_val)
            wc_val = str(r[4] or "").strip()
            if wc_val:
                work_classes_master.add(wc_val)
            if role_val and wc_val:
                role_wc_counts[role_val][wc_val] += 1
        conn.close()
    except Exception:
        frappe.log_error(frappe.get_traceback(), "Finacle DR Exact Query Execution Failed")

    context.all_roles = sorted(roles_master)
    context.all_work_classes = sorted(work_classes_master)
    context.role_workclass_map = {
        role: counts.most_common(1)[0][0]
        for role, counts in role_wc_counts.items()
        if counts
    }

    for b in branches:
        sol = str(b["code"]).strip()
        b["active_total"] = fin_counts.get(sol, 0)

    context.branches = branches
    context.total_query_records = total_query_records

    # Pass all active Sahayog branches for Deputation branch search dropdown
    context.all_sahayog_branches = frappe.db.sql(f"""
        SELECT DISTINCT sol_id as code, branch as name
        FROM `tabSahayog Branch`
        WHERE IFNULL(sol_id, '') != ''
        {office_branch_filter}
        ORDER BY CAST(sol_id AS UNSIGNED) ASC, sol_id ASC
    """, as_dict=True)

    # Pass all active users for instant User View search & listing
    all_users_list = []
    branch_map = {str(b["code"]): b["name"] for b in branches}
    zone_map = {str(b["code"]): b.get("zone", "Other") for b in branches}

    for r in all_rows:
        u_id = str(r[0] or "").strip()
        if u_id.upper().startswith("P"):
            continue
        u_name = str(r[1] or "").strip() or u_id
        u_sol = str(r[2] or "").strip()

        # Restrict users for BM/BOM: Only include users mapped to their authorized branch
        if allowed_sol_ids is not None and u_sol not in allowed_sol_ids:
            continue

        u_role = str(r[3] or "").strip()
        u_work_class = str(r[4] or "").strip()
        all_users_list.append({
            "user_id": u_id,
            "name": u_name,
            "sol_id": u_sol,
            "branch_name": branch_map.get(u_sol, "N/A"),
            "zone": zone_map.get(u_sol, "Other"),
            "role_id": u_role,
            "work_class": u_work_class,
        })

    # For BM/BOM, total records should reflect only their branch users count
    if allowed_sol_ids is not None:
        context.total_query_records = len(all_users_list)
    # Enrich with ERPNext employee ID and designation (strictly numeric emp id only, strictly exclude prefix)
    erp_emps = frappe.db.sql(
        "SELECT name, IFNULL(designation, '') AS designation FROM `tabEmployee` WHERE name REGEXP '^[0-9]+$'",
        as_dict=True,
    )
    emp_meta = {}
    for emp in erp_emps:
        raw_name = str(emp.name or "").strip()
        if raw_name.isdigit():
            emp_code = raw_name.lstrip("0")
            if emp_code:
                emp_meta[emp_code] = {"emp_id": raw_name, "designation": str(emp.designation or "")}

    for u in all_users_list:
        digits = re.sub(r"^[^\d]*0*", "", u["user_id"])
        info = emp_meta.get(digits, {})
        u["emp_id"] = info.get("emp_id", "")
        u["designation"] = info.get("designation", "")

    context.all_users = all_users_list
    context.is_restricted_user = True if allowed_sol_ids is not None else False
    context.allowed_sol_ids = allowed_sol_ids or []
    context.current_user = frappe.session.user

    return context

# branch users: Fetches all users for a specific branch (SOL ID) from Finacle DR "get" table.
@frappe.whitelist()
def get_branch_users(sol_id):
    check_access()
    """
    Returns users matching sol_id directly from the exact query execution.
    """
    if not frappe.session.user or frappe.session.user == "Guest":
        frappe.throw(_("Authentication required"), frappe.PermissionError)

    if not sol_id:
        return {"users": [], "roles": [], "counts": {"ALL": 0}, "total": 0}

    sol_id = str(sol_id).strip()

    rows = []
    try:
        conn = get_finacle_dr_connection()
        cur = conn.cursor()
        cur.execute(EXACT_SQL_QUERY)
        all_rows = cur.fetchall()
        rows = [r for r in all_rows if str(r[2] or "").strip() == sol_id]
        conn.close()
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), f"Finacle DR Query Failed for SOL {sol_id}")
        return {"users": [], "roles": [], "counts": {"ALL": 0}, "total": 0, "error": str(e)}

    users_list = []
    roles_set = set()
    role_counts = {}

    active_emp_digits = set()
    active_emp_uids = set()
    for emp in frappe.db.sql("SELECT name, user_id FROM `tabEmployee` WHERE status = 'Active'", as_dict=True):
        d = str(emp.name or "").strip().lstrip("0")
        if d:
            active_emp_digits.add(d)
        if emp.user_id:
            active_emp_uids.add(str(emp.user_id).strip().upper())

    for r in rows:
        user_id = str(r[0] or "").strip()
        if user_id.upper().startswith("P"):
            continue
        emp_name = str(r[1] or "").strip() or user_id
        solid = str(r[2] or "").strip()
        role_id = str(r[3] or "").strip()
        work_class = str(r[4] or "").strip()
        dis_from = str(r[5]) if r[5] else ""
        dis_upto = str(r[6]) if r[6] else ""
        del_flg = str(r[7]) if r[7] else ""
        uid_digits = re.sub(r"^[^\d]*0*", "", user_id)
        if user_id.upper() not in active_emp_uids and (not uid_digits or uid_digits not in active_emp_digits):
            continue

        if role_id:
            roles_set.add(role_id)
            role_counts[role_id] = role_counts.get(role_id, 0) + 1

        users_list.append({
            "user_id": user_id,
            "name": emp_name,
            "sol_id": solid,
            "role_id": role_id,
            "work_class": work_class,
            "disabled_from_date": dis_from,
            "disabled_upto_date": dis_upto,
            "del_flg": del_flg,
        })

    counts = {"ALL": len(users_list)}
    counts.update(role_counts)
    sorted_roles = sorted(roles_set, key=lambda x: role_counts.get(x, 0), reverse=True)

    # Enrich with ERPNext employee designation (strictly numeric emp id only, strictly exclude prefix)
    if users_list:
        erp_emps = frappe.db.sql(
            "SELECT name, IFNULL(designation, '') AS designation FROM `tabEmployee` WHERE name REGEXP '^[0-9]+$'",
            as_dict=True,
        )
        emp_meta = {}
        for emp in erp_emps:
            raw_name = str(emp.name or "").strip()
            if raw_name.isdigit():
                emp_code = raw_name.lstrip("0")
                if emp_code:
                    emp_meta[emp_code] = str(emp.designation or "")

        for u in users_list:
            digits = re.sub(r"^[^\d]*0*", "", u["user_id"])
            u["designation"] = emp_meta.get(digits, "")

    return {
        "users": users_list,
        "roles": sorted_roles,
        "counts": counts,
        "total": len(users_list),
    }

# resign employee: Fetches all resigned employees from ERPNext and matches with Finacle Production DR users to identify those still active in Finacle.
@frappe.whitelist()
def get_resigned_employees():
    check_resigned_access()
    """
    Fetch ALL Left employees from ERPNext and match with Finacle Production DR users.
    u.user_id format e.g. SAH001754 -> non-zero digits matched with Employee name e.g. 1754.
    """
    if not frappe.session.user or frappe.session.user == "Guest":
        frappe.throw(_("Authentication required"), frappe.PermissionError)

    # 1. Fetch all Left employees from ERPNext
    left_emps = frappe.db.sql(
        """
        SELECT 
            name, 
            employee_name, 
            IFNULL(designation, '') AS designation, 
            IFNULL(sol_id, '') AS sol_id, 
            relieving_date, 
            IFNULL(cell_number, '') AS cell_number
        FROM `tabEmployee`
        WHERE status = 'Left'
        ORDER BY relieving_date DESC, name DESC;
        """,
        as_dict=True,
    )

    # 2. Query all Finacle Production DR users
    fin_map = {}
    today = datetime.date.today()

    try:
        conn = get_finacle_dr_connection()
        cur = conn.cursor()
        cur.execute(
            """
            SELECT DISTINCT 
                u.user_id, 
                g.emp_name, 
                g.sol_id, 
                u.role_id, 
                c.disabled_from_date, 
                c.disabled_upto_date
            FROM finfadm.urm_user_role_tbl u
            LEFT JOIN tbaadm."get" g ON u.user_id = g.emp_id
            LEFT JOIN finfadm.user_creds_tbl c ON u.user_id = c.user_id
            LEFT JOIN finfadm.user_profile_tbl p ON u.user_id = p.user_id
            WHERE p.del_flg = 'N';
            """
        )
        all_fin = cur.fetchall()
        conn.close()

        for r in all_fin:
            uid = str(r[0] or "").strip()
            # Non-zero numeric matching: e.g. SAH001754 -> 1754
            digits = re.sub(r"^[^\d]*0*", "", uid)
            if digits:
                dis_from = r[4].date() if r[4] else None
                dis_upto = r[5].date() if r[5] else None
                is_disabled = bool(dis_from and dis_upto and (dis_from <= today <= dis_upto))
                is_active = not is_disabled

                if digits not in fin_map:
                    fin_map[digits] = []
                fin_map[digits].append({
                    "user_id": uid,
                    "emp_name": r[1] or "",
                    "sol_id": r[2] or "",
                    "role_id": r[3] or "",
                    "is_active": is_active,
                })
    except Exception:
        frappe.log_error(frappe.get_traceback(), "Failed fetching Finacle users for Resigned Employees")

    # 3. Fetch branch names map from Sahayog Branch
    branch_rows = frappe.db.sql("SELECT sol_id, branch FROM `tabSahayog Branch` WHERE IFNULL(sol_id, '') != ''", as_dict=True)
    branch_map = {str(b.sol_id).strip(): b.branch for b in branch_rows}

    # 4. Match ONLY Left employees who are STILL ACTIVE in Finacle (Action Required)
    resigned_list = []

    for emp in left_emps:
        emp_code = str(emp.name or "").strip().lstrip("0")
        fin_users = fin_map.get(emp_code)

        if not fin_users:
            continue

        active_fin_users = [f for f in fin_users if f["is_active"]]
        if not active_fin_users:
            continue

        fin_roles = ", ".join(sorted(set(f["role_id"] for f in active_fin_users if f.get("role_id"))))
        fin_uids = ", ".join(sorted(set(f["user_id"] for f in active_fin_users)))

        sol_code = str(emp.sol_id or (active_fin_users[0].get("sol_id") if active_fin_users else "")).strip()
        branch_title = branch_map.get(sol_code, "N/A")

        resigned_list.append({
            "emp_id": emp.name,
            "name": emp.employee_name,
            "designation": emp.designation,
            "sol_id": sol_code,
            "branch_name": branch_title,
            "relieving_date": str(emp.relieving_date or ""),
            "is_finacle_active": True,
            "finacle_user_id": fin_uids,
            "finacle_roles": fin_roles,
        })

    # Sort by relieving date descending (most recent first)
    resigned_list.sort(key=lambda x: x["relieving_date"] or "0000-00-00", reverse=True)

    return {
        "employees": resigned_list,
        "total": len(resigned_list),
        "active_in_finacle_count": len(resigned_list),
    }

# get_missing_in_finacle_employees: Fetches all Active employees from ERPNext and identifies those missing in Finacle DR "get" table.
@frappe.whitelist()
def get_missing_in_finacle_employees():
    check_resigned_access()
    if not frappe.session.user or frappe.session.user == "Guest":
        frappe.throw(_("Authentication required"), frappe.PermissionError)

    # 1. Fetch Active employees from ERPNext (ZingHR / MySahayog)
    active_emps = frappe.db.sql(
        """
        SELECT 
            name, 
            employee_name, 
            IFNULL(designation, '') AS designation, 
            IFNULL(sol_id, '') AS sol_id, 
            date_of_joining,
            IFNULL(cell_number, '') AS cell_number
        FROM `tabEmployee`
        WHERE status = 'Active'
          AND IFNULL(department, '') NOT IN ('Teaching', 'Non - Teaching', 'Housekeeping', 'Establishment')
          AND IFNULL(branch, '') != 'Janhit'
          AND IFNULL(sol_id, '') != 'Janhit'
          AND IFNULL(sol_id, '') != ''
          AND name != 'Admin'
          AND name REGEXP '^[0-9]+$'
          AND IFNULL(custom_exclude_from_hefm, 0) = 0
        ORDER BY date_of_joining DESC, name DESC;
        """,
        as_dict=True,
    )

    # 2. Query Finacle DR tbaadm."get" table
    finacle_emp_ids = set()
    try:
        conn = get_finacle_dr_connection()
        cur = conn.cursor()
        cur.execute(
            """
            SELECT emp_id, entity_cre_flg, del_flg, sol_id, emp_name, emp_short_name
            FROM tbaadm."get"
            WHERE emp_id LIKE '%SAH%'
              AND del_flg = 'N';
            """
        )
        rows = cur.fetchall()
        conn.close()

        for r in rows:
            uid = str(r[0] or "").strip()
            # extract numeric part for matching: SAH00483 -> 483
            digits = re.sub(r"^[^\d]*0*", "", uid)
            if digits:
                finacle_emp_ids.add(digits)
            finacle_emp_ids.add(uid)
    except Exception:
        frappe.log_error(frappe.get_traceback(), "Failed fetching Finacle get table for Missing Employees")

    # 3. Fetch branch names map
    branch_rows = frappe.db.sql("SELECT sol_id, branch FROM `tabSahayog Branch` WHERE IFNULL(sol_id, '') != ''", as_dict=True)
    branch_map = {str(b.sol_id).strip(): b.branch for b in branch_rows}

    # 4. Filter employees missing in Finacle
    missing_list = []
    for emp in active_emps:
        raw_id = str(emp.name or "").strip()
        digits = re.sub(r"^[^\d]*0*", "", raw_id)
        # Expected finacle id with SAH0
        expected_fin_id = f"SAH0{digits.zfill(4)}" if digits else f"SAH0{raw_id}"

        # Match check by normalized digits or raw_id
        if digits not in finacle_emp_ids and raw_id not in finacle_emp_ids and expected_fin_id not in finacle_emp_ids:
            sol_code = str(emp.sol_id or "").strip()
            branch_title = branch_map.get(sol_code, "")
            missing_list.append({
                "emp_id": raw_id,
                "expected_fin_id": expected_fin_id,
                "emp_name": emp.employee_name,
                "designation": emp.designation,
                "sol_id": sol_code,
                "branch_name": branch_title,
                "date_of_joining": str(emp.date_of_joining or ""),
                "cell_number": emp.cell_number,
            })

    return {
        "employees": missing_list,
        "total": len(missing_list),
    }

# update_user_role: Updates user role in Finacle database table finfadm.urm_user_role_tbl.
@frappe.whitelist()
def update_user_role(user_id, old_role, new_role):
    check_role_update_access()

    if not user_id or not new_role:
        frappe.throw(_("User ID and new role are required."))

    user_id = str(user_id).strip()
    new_role = str(new_role).strip()
    old_role = str(old_role or "").strip()

    conn = None
    try:
        conn = _get_finacle_write_connection()

        cur = conn.cursor()
        if old_role:
            # role id updation query with old_role in WHERE clause to ensure correct update
            cur.execute(
                "UPDATE finfadm.urm_user_role_tbl SET role_id = %s WHERE user_id = %s AND role_id = %s",
                (new_role, user_id, old_role),
            )
        else:
            # role id updation query without old_role in WHERE clause (for cases where old_role is unknown)
            cur.execute(
                "UPDATE finfadm.urm_user_role_tbl SET role_id = %s WHERE user_id = %s",
                (new_role, user_id),
            )
        conn.commit()
        conn.close()

        if frappe.session.user == "Administrator":
            deactivated_by = "Administrator"
        else:
            actor_emp = frappe.db.get_value(
                "Employee",
                {"user_id": frappe.session.user, "status": "Active"},
                ["name", "employee_name"],
                as_dict=True,
            )
            if actor_emp:
                deactivated_by = f"{actor_emp.employee_name} ({actor_emp.name})"
            else:
                deactivated_by = frappe.utils.get_fullname(frappe.session.user)
        clean_comment = str(comment or "").strip()
        log_content = f"{deactivated_by} || {clean_comment}" if clean_comment else deactivated_by
        _log_finacle_deactivation(emp_id, user_id, log_content)
        if emp_id and frappe.db.has_column("Employee", "custom_finacle_deactivated_on"):
            frappe.db.set_value("Employee", emp_id, "custom_finacle_deactivated_on", frappe.utils.now_datetime(), update_modified=False)

        return {
            "status": "success",
            "message": _("Role updated to {0} for user {1}.").format(new_role, user_id),
        }
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), f"Update Finacle Role Failed for {user_id}")
        return {
            "status": "error",
            "message": _("Failed to update role: {0}").format(str(e)),
        }


# disable_finacle_user: Disables user login in Finacle database tables finfadm.user_creds_tbl and finfadm.urm_upr_coreserver.
@frappe.whitelist()
def disable_finacle_user(user_id, emp_id=None, relieving_date=None, comment=None):
    """
    Disable user in Finacle Production database by setting:
    from_date = relieving_date (YYYY-MM-DD 00:00:00.0, fallback today),
    upto_date = 2099-12-31 00:00:00.0
    Updates both finfadm.user_creds_tbl and finfadm.urm_upr_coreserver.
    """
    check_resigned_access()

    if not user_id:
        frappe.throw(_("Finacle User ID is required."))

    clean_comment = str(comment or "").strip()
    if not clean_comment:
        frappe.throw(_("Deactivation comment is mandatory."))

    user_id = str(user_id).strip()

    if not relieving_date and emp_id:
        relieving_date = frappe.db.get_value("Employee", emp_id, "relieving_date")

    from frappe.utils import getdate, today
    try:
        from_date_str = f"{getdate(relieving_date).strftime('%Y-%m-%d')} 00:00:00.0" if relieving_date else f"{today()} 00:00:00.0"
    except Exception:
        from_date_str = f"{today()} 00:00:00.0"
    upto_date_str = "2099-12-31 00:00:00.0"

    conn = None
    try:
        conn = _get_finacle_write_connection()

        cur = conn.cursor()
        cur.execute(
            """
            UPDATE finfadm.user_creds_tbl
            SET disabled_from_date = %s, disabled_upto_date = %s
            WHERE user_id = %s
            """,
            (from_date_str, upto_date_str, user_id),
        )
        cur.execute(
            """
            UPDATE finfadm.urm_upr_coreserver
            SET user_disabled_from_date = %s, user_disabled_upto_date = %s
            WHERE user_id = %s
            """,
            (from_date_str, upto_date_str, user_id),
        )
        conn.commit()
        conn.close()

        if frappe.session.user == "Administrator":
            deactivated_by = "Administrator"
        else:
            actor_emp = frappe.db.get_value(
                "Employee",
                {"user_id": frappe.session.user, "status": "Active"},
                ["name", "employee_name"],
                as_dict=True,
            )
            if actor_emp:
                deactivated_by = f"{actor_emp.employee_name} ({actor_emp.name})"
            else:
                deactivated_by = frappe.utils.get_fullname(frappe.session.user)
        clean_comment = str(comment or "").strip()
        log_content = f"{deactivated_by} || {clean_comment}" if clean_comment else deactivated_by
        _log_finacle_deactivation(emp_id, user_id, log_content)
        if emp_id and frappe.db.has_column("Employee", "custom_finacle_deactivated_on"):
            frappe.db.set_value("Employee", emp_id, "custom_finacle_deactivated_on", frappe.utils.now_datetime(), update_modified=False)

        return {
            "status": "success",
            "message": _("User {0} successfully disabled in Finacle.").format(user_id),
        }
    except Exception as e:
        if conn:
            try:
                conn.rollback()
                conn.close()
            except Exception:
                pass
        frappe.log_error(frappe.get_traceback(), f"Disable Finacle User Failed for {user_id}")
        return {
            "status": "error",
            "message": _("Failed to update Finacle database: {0}").format(str(e)),
        }


def _log_finacle_deactivation(emp_id, user_id, deactivated_by):
    """Logs who deactivated a Finacle user (Auto Query / User Name / Administrator)."""
    try:
        frappe.get_doc({
            "doctype": "Comment",
            "comment_type": "Info",
            "reference_doctype": "Employee" if emp_id else "User",
            "reference_name": emp_id or "Administrator",
            "subject": f"Finacle Deactivated:{user_id}",
            "content": deactivated_by,
        }).insert(ignore_permissions=True)
    except Exception:
        pass


def auto_deactivate_resigned_finacle_users():
    """
    Daily scheduler: automatically deactivates Left employees in Finacle
    who are still active in Finacle (matching get_resigned_employees logic).
    """
    left_emps = frappe.db.sql(
        """
        SELECT name, relieving_date
        FROM `tabEmployee`
        WHERE status = 'Left'
        """,
        as_dict=True,
    )
    if not left_emps:
        return

    emp_by_code = {}
    for emp in left_emps:
        code = str(emp.name or "").strip().lstrip("0")
        if code:
            emp_by_code[code] = emp

    today_dt = datetime.date.today()
    to_disable = []
    try:
        dr_conn = get_finacle_dr_connection()
        dr_cur = dr_conn.cursor()
        dr_cur.execute(
            """
            SELECT DISTINCT
                u.user_id,
                c.disabled_from_date,
                c.disabled_upto_date
            FROM finfadm.urm_user_role_tbl u
            LEFT JOIN finfadm.user_creds_tbl c ON u.user_id = c.user_id
            LEFT JOIN finfadm.user_profile_tbl p ON u.user_id = p.user_id
            WHERE p.del_flg = 'N';
            """
        )
        for r in dr_cur.fetchall():
            uid = str(r[0] or "").strip()
            digits = re.sub(r"^[^\d]*0*", "", uid)
            if not digits or digits not in emp_by_code:
                continue
            dis_from = r[1].date() if r[1] else None
            dis_upto = r[2].date() if r[2] else None
            if not (dis_from and dis_upto and (dis_from <= today_dt <= dis_upto)):
                to_disable.append((uid, emp_by_code[digits].relieving_date))
        dr_conn.close()
    except Exception:
        frappe.log_error(frappe.get_traceback(), "Auto Deactivate: Failed fetching Finacle users")
        return

    if not to_disable:
        return

    from frappe.utils import getdate, today as frappe_today
    upto_date_str = "2099-12-31 00:00:00.0"
    conn = None
    try:
        conn = _get_finacle_write_connection()
        cur = conn.cursor()
        for uid, rel_date in to_disable:
            try:
                from_date_str = f"{getdate(rel_date).strftime('%Y-%m-%d')} 00:00:00.0" if rel_date else f"{frappe_today()} 00:00:00.0"
            except Exception:
                from_date_str = f"{frappe_today()} 00:00:00.0"
            cur.execute(
                "UPDATE finfadm.user_creds_tbl SET disabled_from_date = %s, disabled_upto_date = %s WHERE user_id = %s",
                (from_date_str, upto_date_str, uid),
            )
            cur.execute(
                "UPDATE finfadm.urm_upr_coreserver SET user_disabled_from_date = %s, user_disabled_upto_date = %s WHERE user_id = %s",
                (from_date_str, upto_date_str, uid),
            )
        conn.commit()
        conn.close()
        for uid, _rel in to_disable:
            digits = re.sub(r"^[^\d]*0*", "", uid)
            emp_doc_name = emp_by_code[digits].name if digits in emp_by_code else None
            _log_finacle_deactivation(emp_doc_name, uid, "System (Auto Scheduler)")
            if emp_doc_name and frappe.db.has_column("Employee", "custom_finacle_deactivated_on"):
                frappe.db.set_value("Employee", emp_doc_name, "custom_finacle_deactivated_on", frappe.utils.now_datetime(), update_modified=False)
    except Exception:
        if conn:
            try:
                conn.rollback()
                conn.close()
            except Exception:
                pass
        frappe.log_error(frappe.get_traceback(), "Auto Deactivate Resigned Finacle Users Failed")


FINUSER_MANAGED_ROLES = [
    "FinUser Maker",
    "FinUser Checker",
]


@frappe.whitelist()
def get_finuser_permission_users():
    """Returns active users and their FinUser roles (Administrator or CBS Support Executive)."""
    if not can_manage_permissions():
        frappe.throw(_("Access Denied: Only Administrator or CBS Support Executive can manage permissions."), frappe.PermissionError)

    users = frappe.db.sql(
        """
        SELECT
            u.name AS user_id,
            COALESCE(NULLIF(emp.employee_name, ''), NULLIF(u.full_name, ''), u.name) AS full_name,
            IFNULL(emp.name, '') AS emp_id,
            IFNULL(emp.designation, '') AS designation,
            IFNULL(emp.sol_id, '') AS sol_id,
            IFNULL(emp.branch, '') AS branch
        FROM `tabUser` u
        INNER JOIN `tabEmployee` emp ON emp.user_id = u.name AND emp.status = 'Active'
        WHERE u.enabled = 1
          AND u.name NOT IN ('Guest', 'Administrator')
          AND u.user_type = 'System User'
        ORDER BY full_name ASC
        """,
        as_dict=True,
    )

    role_rows = frappe.db.sql(
        """
        SELECT parent AS user_id, role
        FROM `tabHas Role`
        WHERE parenttype = 'User'
          AND role IN %(roles)s
        """,
        {"roles": tuple(FINUSER_MANAGED_ROLES)},
        as_dict=True,
    )
    user_roles_map = {}
    for r in role_rows:
        user_roles_map.setdefault(r.user_id, []).append(r.role)

    for u in users:
        u["roles"] = user_roles_map.get(u.user_id, [])

    return {"users": users, "available_roles": FINUSER_MANAGED_ROLES}


@frappe.whitelist()
def update_finuser_user_roles(user_id, roles):
    """Updates FinUser managed roles for a user (Administrator or CBS Support Executive)."""
    if not can_manage_permissions():
        frappe.throw(_("Access Denied: Only Administrator or CBS Support Executive can manage permissions."), frappe.PermissionError)

    if isinstance(roles, str):
        roles = frappe.parse_json(roles)
    target_roles = set(roles or []) & set(FINUSER_MANAGED_ROLES)
    if len(target_roles) > 1:
        frappe.throw(_("A user can only be assigned either FinUser Maker or FinUser Checker, not both."))

    user_doc = frappe.get_doc("User", user_id)
    existing_non_managed = [
        r.role for r in (user_doc.roles or []) if r.role not in FINUSER_MANAGED_ROLES
    ]
    user_doc.set("roles", [])
    for r in existing_non_managed + sorted(target_roles):
        user_doc.append("roles", {"role": r})
    user_doc.save(ignore_permissions=True)
    frappe.db.commit()

    return {"status": "success", "message": _("Permissions updated for {0}").format(user_id)}


# get_branch_checkers: Lists active branch COM / ROM / ZOM employees for sol_id and all active FinUser Checker role users.
@frappe.whitelist()
def get_branch_checkers(sol_id=None):
    """Returns active COM / ROM / ZOM Checkers of the requested branch SOL ID plus all active FinUser Checker role users."""
    check_access()
    clean_sol = str(sol_id or "").strip()

    allowed_sols = get_user_allowed_sol_ids()
    if clean_sol and allowed_sols is not None and clean_sol not in allowed_sols:
        frappe.throw(_("Permission Denied: You can only view Checkers of your own branch."), frappe.PermissionError)

    mapped_ids = []
    if clean_sol:
        target_br = frappe.db.get_value(
            "Sahayog Branch",
            {"sol_id": clean_sol},
            ["cluster_operations_manager", "regional_operations_manager", "regional__zonal_head"],
            as_dict=True,
        )
        if target_br:
            mapped_ids = [
                str(x).strip()
                for x in (
                    target_br.get("cluster_operations_manager"),
                    target_br.get("regional_operations_manager"),
                    target_br.get("regional__zonal_head"),
                )
                if str(x or "").strip()
            ]

    maker_emp = frappe.db.get_value(
        "Employee",
        {"user_id": frappe.session.user, "status": "Active"},
        ["name", "employee_name", "designation"],
        as_dict=True,
    )
    maker_desig = str((maker_emp.designation if maker_emp else "") or "").strip().upper()
    is_com_maker = "COM" in maker_desig or "CLUSTER OPERATION MANAGER" in maker_desig

    checker_role_sols = []
    if is_com_maker and maker_emp:
        com_keys = [x for x in (maker_emp.name, maker_emp.employee_name, frappe.session.user) if x]
        if com_keys:
            checker_role_sols = [
                str(s).strip()
                for s in frappe.get_all(
                    "Sahayog Branch",
                    filters={"cluster_operations_manager": ["in", com_keys]},
                    pluck="sol_id",
                )
                if str(s or "").strip()
            ]
    elif clean_sol:
        checker_role_sols = [clean_sol]

    rows = frappe.db.sql("""
        SELECT
            MAX(emp_id) AS emp_id,
            MAX(employee_name) AS employee_name,
            user_id,
            MAX(designation) AS designation
        FROM (
            SELECT
                emp.name AS emp_id,
                emp.employee_name AS employee_name,
                u.name AS user_id,
                emp.designation AS designation
            FROM `tabEmployee` emp
            INNER JOIN `tabUser` u ON u.name = emp.user_id AND u.enabled = 1
            LEFT JOIN `tabSahayog Branch` emp_br
                ON (emp_br.name = emp.branch OR emp_br.branch = emp.branch OR emp_br.name = emp.sahayog_branch)
            WHERE %(sol_id)s != ''
              AND emp.status = 'Active'
              AND u.name NOT IN ('Guest', %(current_user)s)
              AND UPPER(TRIM(IFNULL(emp.designation, ''))) IN %(desigs)s
              AND (
                  TRIM(IFNULL(emp.sol_id, '')) = %(sol_id)s
                  OR TRIM(IFNULL(emp.sahayog_branch, '')) = %(sol_id)s
                  OR TRIM(IFNULL(emp_br.sol_id, '')) = %(sol_id)s
                  OR (%(has_mapped)s = 1 AND (emp.name IN %(mapped_ids)s OR emp.user_id IN %(mapped_ids)s OR TRIM(IFNULL(emp.employee_name, '')) IN %(mapped_ids)s))
              )
            UNION ALL
            SELECT
                COALESCE(emp.name, u.name) AS emp_id,
                COALESCE(NULLIF(emp.employee_name, ''), NULLIF(u.full_name, ''), u.name) AS employee_name,
                u.name AS user_id,
                COALESCE(NULLIF(emp.designation, ''), 'FinUser Checker') AS designation
            FROM `tabHas Role` hr
            INNER JOIN `tabUser` u ON u.name = hr.parent AND u.enabled = 1
            LEFT JOIN `tabEmployee` emp ON emp.user_id = u.name
            LEFT JOIN `tabSahayog Branch` emp_br
                ON (emp_br.name = emp.branch OR emp_br.branch = emp.branch OR emp_br.name = emp.sahayog_branch)
            WHERE hr.parenttype = 'User'
              AND hr.role = 'FinUser Checker'
              AND u.name NOT IN ('Guest', %(current_user)s)
              AND (emp.name IS NULL OR emp.status = 'Active')
              AND (
                  %(has_role_sols)s = 0
                  OR TRIM(IFNULL(emp.sol_id, '')) IN %(role_sols)s
                  OR TRIM(IFNULL(emp.sahayog_branch, '')) IN %(role_sols)s
                  OR TRIM(IFNULL(emp_br.sol_id, '')) IN %(role_sols)s
              )
        ) AS checkers_union
        GROUP BY user_id
        ORDER BY employee_name ASC
    """, {
        "sol_id": clean_sol,
        "current_user": frappe.session.user,
        "desigs": tuple(CHECKER_DESIGNATIONS),
        "has_mapped": 1 if mapped_ids else 0,
        "mapped_ids": tuple(mapped_ids) if mapped_ids else ("",),
        "has_role_sols": 1 if checker_role_sols else 0,
        "role_sols": tuple(checker_role_sols) if checker_role_sols else ("",),
    }, as_dict=True)

    # If logged-in Maker is COM, exclude other COMs (allow ROM, ZOM, and FinUser Checker)
    if is_com_maker:
        rows = [
            r for r in rows
            if not any(k in str(r.get("designation") or "").upper() for k in (
                "COM",
                "CLUSTER OPERATION MANAGER",
            ))
        ]

    return {"checkers": rows}


EXCLUDED_ACTION_SOLS = {"1000"}
BO_BOM_ACTION_ROLES = {"BO_MAKER", "BOM_CHECKER"}
BO_BOM_ROLE_TRANSITIONS = {
    "BO_MAKER": {"BOM_CHECKER"},
    "BOM_CHECKER": {"BO_MAKER"},
}


def _validate_bo_bom_role_transition(old_role, new_role):
    """Enforces BO_MAKER <-> BOM_CHECKER pairing and BO/BOM role eligibility."""
    old_up = str(old_role or "").strip().upper()
    new_up = str(new_role or "").strip().upper()
    if old_up and old_up not in BO_BOM_ACTION_ROLES:
        frappe.throw(_("Role Update is allowed only for BO Maker, BO Checker, and BOM Checker users."))
    if old_up in BO_BOM_ROLE_TRANSITIONS and new_up not in BO_BOM_ROLE_TRANSITIONS[old_up]:
        allowed = ", ".join(sorted(BO_BOM_ROLE_TRANSITIONS[old_up]))
        frappe.throw(_("For current role {0}, New Role must be {1}.").format(old_up, allowed))
    if new_up not in BO_BOM_ACTION_ROLES:
        frappe.throw(_("Only BO Maker / BOM Checker roles can be selected for Role Update."))


def _get_finacle_user_role(user_id):
    """Fetches current role_id for a Finacle user from urm_user_role_tbl."""
    if not user_id:
        return ""
    conn = None
    try:
        conn = get_finacle_dr_connection()
        cur = conn.cursor()
        fin_uid = _resolve_finacle_user_id(cur, user_id)
        cur.execute("SELECT TRIM(role_id) FROM finfadm.urm_user_role_tbl WHERE user_id = %s LIMIT 1;", (fin_uid,))
        row = cur.fetchone()
        conn.close()
        return str(row[0]).strip() if (row and row[0]) else ""
    except Exception:
        if conn:
            try:
                conn.close()
            except Exception:
                pass
        return ""


def _validate_maker_submission(current_sol_id, checker_id, remarks, user_id=None):
    """Validates Maker access, target user BO/BOM role eligibility, branch scope, Checker, and remarks."""
    check_access()

    if not can_create_deputation():
        frappe.throw(_("Permission Denied: Only Branch Manager or authorized FinUser Maker can initiate requests."), frappe.PermissionError)

    if user_id:
        target_role = _get_finacle_user_role(user_id).upper()
        if target_role and target_role not in BO_BOM_ACTION_ROLES:
            frappe.throw(_("Actions are allowed only for BO Maker, BO Checker, and BOM Checker users (user role: {0}).").format(target_role))

    clean_sol = str(current_sol_id or "").strip()
    if clean_sol in EXCLUDED_ACTION_SOLS:
        frappe.throw(_("Head Office (SOL {0}) is excluded from Deputation and Role Update actions.").format(clean_sol))

    allowed_sols = get_user_allowed_sol_ids()
    if allowed_sols is not None and clean_sol not in allowed_sols:
        frappe.throw(_("Permission Denied: You can only submit requests for users in your authorized branch ({0}).").format(", ".join(allowed_sols)), frappe.PermissionError)

    clean_checker = str(checker_id or "").strip()
    if not clean_checker:
        frappe.throw(_("Please select a Checker (COM / ROM / ZOM / FinUser Checker) to send this request."))

    if clean_checker == frappe.session.user:
        frappe.throw(_("Maker and Checker cannot be the same user."))

    valid_checkers = {c.user_id for c in get_branch_checkers(clean_sol).get("checkers", [])}
    if not valid_checkers or clean_checker not in valid_checkers:
        frappe.throw(_("Selected Checker is not an active COM / ROM / ZOM or FinUser Checker for branch {0}.").format(clean_sol))

    clean_remarks = str(remarks or "").strip()
    if not clean_remarks:
        frappe.throw(_("Remarks / Purpose is mandatory."))

    return clean_sol, clean_checker, clean_remarks


DEPUTATION_ACTIONS = ("Deputation", "Deputation & Role Update")


# create_deputation_request: BM creates temporary deputation (or combined Deputation & Role Update) in Employee finuser_items.
@frappe.whitelist()
def create_deputation_request(
    user_id,
    current_sol_id,
    depute_sol_id,
    from_date,
    to_date,
    remarks=None,
    checker_id=None,
    old_role_id=None,
    new_role_id=None,
    old_work_class=None,
    new_work_class=None,
):
    """
    Creates a new Deputation (or combined Deputation & Role Update) item under Employee.finuser_items child table.
    """
    if not user_id or not current_sol_id or not depute_sol_id or not from_date or not to_date:
        frappe.throw(_("Please provide all required fields: User ID, Current SOL, Depute SOL, From Date, and To Date."))

    current_sol_id, clean_checker, clean_remarks = _validate_maker_submission(current_sol_id, checker_id, remarks, user_id=user_id)

    if str(depute_sol_id).strip() in EXCLUDED_ACTION_SOLS:
        frappe.throw(_("Head Office (SOL {0}) cannot be selected as Depute Branch.").format(str(depute_sol_id).strip()))

    if current_sol_id == str(depute_sol_id).strip():
        frappe.throw(_("Depute SOL ID cannot be identical to Current SOL ID."))

    if str(to_date) < str(from_date):
        frappe.throw(_("To Date cannot be before From Date."))

    old_role = str(old_role_id or "").strip() or _get_finacle_user_role(user_id)
    new_role = str(new_role_id or "").strip()
    old_wc = str(old_work_class or "").strip()
    new_wc = str(new_work_class or "").strip()
    include_role = bool(new_role and new_role.upper() != old_role.upper())

    if include_role:
        _validate_bo_bom_role_transition(old_role, new_role)
        if not new_wc:
            if not old_wc:
                old_wc = _get_finacle_current_work_class(user_id)
            new_wc = _resolve_work_class_for_role(new_role) or old_wc

    emp_name = _get_employee_by_user_id(user_id)
    if not emp_name:
        frappe.throw(_("No active Employee record found linked to Finacle User {0}.").format(user_id))

    emp_doc = frappe.get_doc("Employee", emp_name)
    action_type = "Deputation & Role Update" if include_role else "Deputation"
    item_row = {
        "action_type": action_type,
        "status": "Pending Checker Approval",
        "current_sol_id": current_sol_id,
        "depute_sol_id": str(depute_sol_id).strip(),
        "from_date": from_date,
        "to_date": to_date,
        "old_role_id": old_role,
        "remarks": clean_remarks,
        "maker_id": frappe.session.user,
        "maker_datetime": frappe.utils.now_datetime(),
        "checker_id": clean_checker,
    }
    if include_role:
        item_row.update({
            "new_role_id": new_role,
            "old_work_class": old_wc,
            "new_work_class": new_wc,
        })

    emp_doc.append("finuser_items", item_row)
    emp_doc.save(ignore_permissions=True)
    emp_title = _format_emp_label(emp_doc.employee_name, emp_doc.name)
    maker_label = _format_actor_label(frappe.session.user)
    checker_label = _format_actor_label(clean_checker)
    details = _build_finuser_change_details(item_row)
    _notify_deputation_users(
        recipients=[clean_checker],
        subject=_("{0} Pending Approval: {1}").format(action_type, emp_title),
        message=_build_finuser_email_html(
            heading=_("New {0} Request (Pending Approval)").format(action_type),
            emp_title=emp_title,
            row=item_row,
            extra_fields=[
                ("Period", f"{from_date} → {to_date}"),
                ("Submitted By", maker_label),
                ("Remarks", clean_remarks),
            ],
        ),
        reference_name=emp_doc.name,
    )

    return {
        "status": "success",
        "employee": emp_doc.name,
        "message": _("{0} request for {1} submitted to Checker ({2}) for approval.").format(action_type, emp_title, checker_label)
    }


ROLE_WORKCLASS_ACTIONS = ("Role & Work Class Update", "Role Update", "Work Class Update")


def _resolve_work_class_for_role(role_id):
    """Dynamically resolves standard Finacle user_work_class for a Role ID from Finacle DB."""
    up = str(role_id or "").strip().upper()
    if not up:
        return ""
    conn = None
    try:
        conn = get_finacle_dr_connection()
        cur = conn.cursor()
        cur.execute("""
            SELECT TRIM(upr.user_work_class)
            FROM finfadm.urm_user_role_tbl u
            JOIN finfadm.upr_coreserver upr ON u.user_id = upr.user_id
            WHERE UPPER(TRIM(u.role_id)) = %s
              AND COALESCE(TRIM(upr.user_work_class), '') != ''
            GROUP BY TRIM(upr.user_work_class)
            ORDER BY COUNT(*) DESC
            LIMIT 1;
        """, (up,))
        row = cur.fetchone()
        conn.close()
        return str(row[0]).strip() if (row and row[0]) else ""
    except Exception:
        if conn:
            try:
                conn.close()
            except Exception:
                pass
        return ""


def _get_finacle_current_work_class(user_id):
    """Fetches current user_work_class for a Finacle user from urm_upr_coreserver."""
    if not user_id:
        return ""
    conn = None
    try:
        conn = get_finacle_dr_connection()
        cur = conn.cursor()
        fin_uid = _resolve_finacle_user_id(cur, user_id)
        cur.execute("SELECT TRIM(user_work_class) FROM finfadm.urm_upr_coreserver WHERE user_id = %s LIMIT 1;", (fin_uid,))
        row = cur.fetchone()
        conn.close()
        return str(row[0]).strip() if (row and row[0]) else ""
    except Exception:
        if conn:
            try:
                conn.close()
            except Exception:
                pass
        return ""


@frappe.whitelist()
def create_role_workclass_request(
    user_id,
    current_sol_id,
    old_role_id=None,
    new_role_id=None,
    old_work_class=None,
    new_work_class=None,
    from_date=None,
    to_date=None,
    remarks=None,
    checker_id=None,
):
    """Creates a Maker-Checker Role ID and/or Work Class update request in Employee.finuser_items."""
    if not user_id or not current_sol_id:
        frappe.throw(_("User ID and Current SOL ID are required."))

    current_sol_id, clean_checker, clean_remarks = _validate_maker_submission(current_sol_id, checker_id, remarks, user_id=user_id)

    old_role = str(old_role_id or "").strip() or _get_finacle_user_role(user_id)
    new_role = str(new_role_id or "").strip()
    old_wc = str(old_work_class or "").strip()
    new_wc = str(new_work_class or "").strip()

    role_changed = bool(new_role and new_role.upper() != old_role.upper())
    if role_changed:
        _validate_bo_bom_role_transition(old_role, new_role)

    if role_changed and not new_wc:
        if not old_wc:
            old_wc = _get_finacle_current_work_class(user_id)
        new_wc = _resolve_work_class_for_role(new_role) or old_wc

    wc_changed = bool(new_wc and new_wc.upper() != old_wc.upper())
    if not role_changed and not wc_changed:
        frappe.throw(_("Please change at least Role ID or Work Class before submitting."))

    if role_changed and wc_changed:
        action_type = "Role & Work Class Update"
    elif role_changed:
        action_type = "Role Update"
    else:
        action_type = "Work Class Update"

    emp_name = _get_employee_by_user_id(user_id)
    if not emp_name:
        frappe.throw(_("No active Employee record found linked to Finacle User {0}.").format(user_id))

    emp_doc = frappe.get_doc("Employee", emp_name)
    duplicate = next(
        (
            r for r in emp_doc.finuser_items
            if r.action_type in ROLE_WORKCLASS_ACTIONS and r.status == "Pending Checker Approval"
        ),
        None,
    )
    if duplicate:
        frappe.throw(_("A Role / Work Class update request is already pending Checker approval for this user."))

    if from_date and to_date and str(to_date) < str(from_date):
        frappe.throw(_("To Date cannot be before From Date."))

    emp_doc.append("finuser_items", {
        "action_type": action_type,
        "status": "Pending Checker Approval",
        "current_sol_id": current_sol_id,
        "from_date": from_date or None,
        "to_date": to_date or None,
        "old_role_id": old_role,
        "new_role_id": new_role if role_changed else old_role,
        "old_work_class": old_wc,
        "new_work_class": new_wc if wc_changed else old_wc,
        "remarks": clean_remarks,
        "maker_id": frappe.session.user,
        "maker_datetime": frappe.utils.now_datetime(),
        "checker_id": clean_checker,
    })
    emp_doc.save(ignore_permissions=True)
    emp_title = _format_emp_label(emp_doc.employee_name, emp_doc.name)
    maker_label = _format_actor_label(frappe.session.user)
    checker_label = _format_actor_label(clean_checker)

    saved_row = emp_doc.finuser_items[-1]
    details = _build_finuser_change_details(saved_row)
    period_fields = [("Period", f"{from_date} → {to_date}")] if (from_date and to_date) else []
    _notify_deputation_users(
        recipients=[clean_checker],
        subject=_("{0} Pending Approval: {1}").format(action_type, emp_title),
        message=_build_finuser_email_html(
            heading=_("New {0} Request (Pending Approval)").format(action_type),
            emp_title=emp_title,
            row=saved_row,
            extra_fields=[
                *period_fields,
                ("Submitted By", maker_label),
                ("Remarks", clean_remarks),
            ],
        ),
        reference_name=emp_doc.name,
    )

    return {
        "status": "success",
        "employee": emp_doc.name,
        "message": _("{0} request for {1} submitted to Checker ({2}) for approval.").format(action_type, emp_title, checker_label),
    }


def _validate_maker_pending_row(employee, row_name, action_label="modify"):
    """Validates Maker ownership and Pending Checker Approval state for a FinUser Items row."""
    check_access()
    if not can_create_deputation():
        frappe.throw(_("Permission Denied: Only Branch Manager or authorized FinUser Maker can {0} pending requests.").format(action_label), frappe.PermissionError)

    if not employee or not row_name:
        frappe.throw(_("Missing employee or item row identifier."))

    emp_doc = frappe.get_doc("Employee", employee)
    target_row = next((r for r in emp_doc.finuser_items if r.name == row_name), None)
    if not target_row:
        frappe.throw(_("Pending request row not found."))

    if target_row.status != "Pending Checker Approval":
        frappe.throw(_("Cannot {0} this request because Checker has already updated its status to '{1}'.").format(action_label, target_row.status))

    if target_row.maker_id != frappe.session.user:
        frappe.throw(_("Permission Denied: Only the Maker who raised this request can {0} it.").format(action_label), frappe.PermissionError)

    allowed_sols = get_user_allowed_sol_ids()
    if allowed_sols is not None and str(target_row.current_sol_id or "").strip() not in allowed_sols:
        frappe.throw(_("Permission Denied: You can only {0} requests within your authorized branch.").format(action_label), frappe.PermissionError)

    return emp_doc, target_row


@frappe.whitelist()
def update_pending_maker_item(
    employee,
    row_name,
    mode="deputation",
    depute_sol_id=None,
    from_date=None,
    to_date=None,
    old_role_id=None,
    new_role_id=None,
    checker_id=None,
    remarks=None,
):
    """Updates an un-actioned Pending Checker Approval request raised by the logged-in Maker."""
    emp_doc, target_row = _validate_maker_pending_row(employee, row_name, "edit")
    user_id = str(emp_doc.user_id or "").strip() or None
    current_sol_id, clean_checker, clean_remarks = _validate_maker_submission(
        target_row.current_sol_id, checker_id, remarks, user_id=user_id
    )

    clean_mode = str(mode or "deputation").strip().lower()
    if clean_mode not in ("deputation", "role", "both"):
        clean_mode = "deputation"

    do_dep = clean_mode in ("deputation", "both")
    do_role = clean_mode in ("role", "both")

    if do_dep:
        clean_dep_sol = str(depute_sol_id or "").strip()
        if not clean_dep_sol or not from_date or not to_date:
            frappe.throw(_("Please provide Depute SOL ID, From Date, and To Date."))
        if clean_dep_sol in EXCLUDED_ACTION_SOLS:
            frappe.throw(_("Head Office (SOL {0}) cannot be selected as Depute Branch.").format(clean_dep_sol))
        if clean_dep_sol == current_sol_id:
            frappe.throw(_("Depute SOL ID cannot be identical to Current SOL ID."))
        if str(to_date) < str(from_date):
            frappe.throw(_("To Date cannot be before From Date."))
        target_row.depute_sol_id = clean_dep_sol
        target_row.from_date = from_date
        target_row.to_date = to_date
    else:
        target_row.depute_sol_id = ""
        target_row.from_date = None
        target_row.to_date = None

    if do_role:
        old_role = str(old_role_id or target_row.old_role_id or "").strip() or (_get_finacle_user_role(user_id) if user_id else "")
        new_role = str(new_role_id or "").strip()
        if not new_role or new_role.upper() == old_role.upper():
            frappe.throw(_("Please select a valid New Role different from Current Role."))
        _validate_bo_bom_role_transition(old_role, new_role)
        old_wc = str(target_row.old_work_class or "").strip() or (_get_finacle_current_work_class(user_id) if user_id else "")
        new_wc = _resolve_work_class_for_role(new_role) or old_wc
        if clean_mode == "role":
            duplicate = next(
                (r for r in emp_doc.finuser_items if r.name != target_row.name and r.action_type in ROLE_WORKCLASS_ACTIONS and r.status == "Pending Checker Approval"),
                None,
            )
            if duplicate:
                frappe.throw(_("Another Role / Work Class update request is already pending Checker approval for this user."))
        target_row.old_role_id = old_role
        target_row.new_role_id = new_role
        target_row.old_work_class = old_wc
        target_row.new_work_class = new_wc
        target_row.action_type = "Deputation & Role Update" if do_dep else "Role Update"
    else:
        old_role = str(old_role_id or target_row.old_role_id or "").strip() or (_get_finacle_user_role(user_id) if user_id else "")
        target_row.old_role_id = old_role
        target_row.new_role_id = ""
        target_row.old_work_class = ""
        target_row.new_work_class = ""
        target_row.action_type = "Deputation"

    target_row.checker_id = clean_checker
    target_row.remarks = clean_remarks
    target_row.maker_datetime = frappe.utils.now_datetime()
    emp_doc.save(ignore_permissions=True)

    emp_title = _format_emp_label(emp_doc.employee_name, emp_doc.name)
    maker_label = _format_actor_label(frappe.session.user)
    details = _build_finuser_change_details(target_row)
    period_fields = [("Period", f"{target_row.from_date} → {target_row.to_date}")] if (target_row.from_date and target_row.to_date) else []
    _notify_deputation_users(
        recipients=[clean_checker],
        subject=_("{0} Updated (Pending): {1}").format(target_row.action_type, emp_title),
        message=_build_finuser_email_html(
            heading=_("Pending {0} Request Updated").format(target_row.action_type),
            emp_title=emp_title,
            row=target_row,
            extra_fields=[
                *period_fields,
                ("Updated By", maker_label),
                ("Remarks", clean_remarks),
            ],
        ),
        reference_name=emp_doc.name,
    )

    return {
        "status": "success",
        "message": _("{0} request for {1} updated successfully.").format(target_row.action_type, emp_title),
    }


@frappe.whitelist()
def delete_pending_maker_item(employee, row_name):
    """Deletes an un-actioned Pending Checker Approval request raised by the logged-in Maker."""
    emp_doc, target_row = _validate_maker_pending_row(employee, row_name, "delete")
    action_type = target_row.action_type or "Deputation"
    emp_title = emp_doc.employee_name or emp_doc.user_id or employee
    emp_doc.remove(target_row)
    emp_doc.save(ignore_permissions=True)

    return {
        "status": "success",
        "message": _("Pending {0} request for {1} has been deleted.").format(action_type, emp_title),
    }


def _validate_checker_pending_row(employee, row_name, remarks, action_word):
    """Validates Checker permissions, mandatory remarks, pending state, and assigned checker."""
    check_access()

    if not can_approve_requests():
        frappe.throw(_("Permission Denied: Only COM / ROM / ZOM or authorized FinUser Checker can {0} requests.").format(action_word), frappe.PermissionError)

    if not remarks or not str(remarks).strip():
        frappe.throw(_("Remarks are required to {0}.").format(action_word))

    emp_doc = frappe.get_doc("Employee", employee)
    row = next((r for r in emp_doc.finuser_items if r.name == row_name), None)
    if not row:
        frappe.throw(_("FinUser item row not found."))

    if row.status != "Pending Checker Approval":
        past_word = "approved" if action_word == "approve" else f"{action_word}ed"
        frappe.throw(_("Only pending items can be {0}.").format(past_word))

    if frappe.session.user == row.maker_id:
        frappe.throw(_("Maker and Checker cannot be the same user."))

    if row.checker_id and frappe.session.user != "Administrator" and frappe.session.user != row.checker_id:
        frappe.throw(_("Permission Denied: This request is assigned to another Checker ({0}).").format(row.checker_id), frappe.PermissionError)

    return emp_doc, row


# approve_finuser_item: BOM approves pending deputation, validates maker!=checker, and updates SOL in Finacle.
@frappe.whitelist()
def _sync_employee_fields_for_finuser(emp_doc, row, is_reversal=False):
    """Syncs Employee branch/sol_id, role, and exclude_zinghr on FinUser approval or reversal."""
    if row.action_type in DEPUTATION_ACTIONS:
        target_sol = row.current_sol_id if is_reversal else row.depute_sol_id
        if target_sol:
            if hasattr(emp_doc, "sol_id"):
                emp_doc.sol_id = target_sol
            sb = frappe.db.get_value("Sahayog Branch", {"sol_id": target_sol}, ["name", "branch"], as_dict=True)
            if sb:
                if hasattr(emp_doc, "sahayog_branch"):
                    emp_doc.sahayog_branch = sb.name
                if hasattr(emp_doc, "branch") and sb.branch:
                    emp_doc.branch = sb.branch

    if row.action_type in ROLE_WORKCLASS_ACTIONS or row.action_type == "Deputation & Role Update":
        target_role = row.old_role_id if is_reversal else row.new_role_id
        if target_role and hasattr(emp_doc, "role"):
            emp_doc.role = target_role

    if hasattr(emp_doc, "exclude_zinghr"):
        emp_doc.exclude_zinghr = 0 if is_reversal else 1


@frappe.whitelist()
def approve_finuser_item(employee, row_name, remarks):
    """
    Approves a pending FinUser item row in Employee child table.
    """
    emp_doc, row = _validate_checker_pending_row(employee, row_name, remarks, "approve")

    row.checker_id = frappe.session.user
    row.checker_datetime = frappe.utils.now_datetime()
    row.checker_remarks = remarks
    row.status = "Active"

    finacle_user_id = emp_doc.user_id or emp_doc.name
    if row.action_type in DEPUTATION_ACTIONS:
        _update_finacle_sol(
            user_id=finacle_user_id,
            target_sol=row.depute_sol_id,
            current_sol=row.current_sol_id,
            action="Deputation"
        )
    if row.action_type in ROLE_WORKCLASS_ACTIONS or row.action_type == "Deputation & Role Update":
        new_role = row.new_role_id if (row.new_role_id and row.new_role_id != row.old_role_id) else None
        new_wc = row.new_work_class if (row.new_work_class and row.new_work_class != row.old_work_class) else None
        if new_role and not new_wc:
            if not row.old_work_class:
                row.old_work_class = _get_finacle_current_work_class(finacle_user_id)
            resolved_wc = _resolve_work_class_for_role(new_role)
            if resolved_wc and resolved_wc != (row.old_work_class or ""):
                new_wc = resolved_wc
                row.new_work_class = resolved_wc
        if new_role or new_wc:
            _update_finacle_role_workclass(
                user_id=finacle_user_id,
                old_role=row.old_role_id,
                new_role=new_role,
                new_work_class=new_wc,
            )

    _sync_employee_fields_for_finuser(emp_doc, row, is_reversal=False)
    emp_doc.save(ignore_permissions=True)
    emp_title = _format_emp_label(emp_doc.employee_name, emp_doc.name)
    checker_label = _format_actor_label(frappe.session.user)
    action_label = row.action_type or "Request"
    details = _build_finuser_change_details(row)
    period_note = f", Period: {row.from_date} to {row.to_date}" if (row.from_date and row.to_date) else ""
    if details:
        msg = _("{0} for {1} approved successfully! Updated in Finacle: {2}.").format(action_label, emp_title, details)
    else:
        msg = _("{0} for {1} approved successfully!").format(action_label, emp_title)
    period_fields = [("Period", f"{row.from_date} → {row.to_date}")] if (row.from_date and row.to_date) else []
    _notify_deputation_users(
        recipients=[row.maker_id],
        subject=_("{0} Approved: {1}").format(action_label, emp_title),
        message=_build_finuser_email_html(
            heading=_("{0} Approved").format(action_label),
            emp_title=emp_title,
            row=row,
            extra_fields=[
                *period_fields,
                ("Approved By", checker_label),
                ("Remarks", remarks),
            ],
        ),
        reference_name=emp_doc.name,
    )
    return {"status": "success", "message": msg}


# reject_finuser_item: Checker rejects pending request with mandatory remarks, ensuring maker!=checker.
@frappe.whitelist()
def reject_finuser_item(employee, row_name, remarks):
    """
    Rejects a pending FinUser item row in Employee child table.
    """
    emp_doc, row = _validate_checker_pending_row(employee, row_name, remarks, "reject")

    row.checker_id = frappe.session.user
    row.checker_datetime = frappe.utils.now_datetime()
    row.checker_remarks = remarks
    row.status = "Rejected"

    _sync_employee_fields_for_finuser(emp_doc, row, is_reversal=False)
    emp_doc.save(ignore_permissions=True)
    emp_title = _format_emp_label(emp_doc.employee_name, emp_doc.name)
    checker_label = _format_actor_label(frappe.session.user)
    action_label = row.action_type or "Request"
    details = _build_finuser_change_details(row) or f"SOL: {row.current_sol_id or 'N/A'}"
    _notify_deputation_users(
        recipients=[row.maker_id],
        subject=_("{0} Rejected: {1}").format(action_label, emp_title),
        message=_build_finuser_email_html(
            heading=_("{0} Rejected").format(action_label),
            emp_title=emp_title,
            row=row,
            extra_fields=[
                ("Rejected By", checker_label),
                ("Remarks", remarks),
            ],
        ),
        reference_name=emp_doc.name,
    )
    return {"status": "success", "message": _("{0} request for {1} rejected successfully.").format(action_label, emp_title)}


# reverse_deputation_item: Manually reverts active deputation early and restores base SOL ID in Finacle.
@frappe.whitelist()
def reverse_deputation_item(employee, row_name, remarks=None):
    """
    Manually reverses an active deputation and restores base SOL ID.
    """
    check_access()

    if not can_approve_requests():
        frappe.throw(_("Permission Denied: Only COM / ROM / ZOM or authorized FinUser Checker can reverse deputations."), frappe.PermissionError)

    if not remarks or not str(remarks).strip():
        frappe.throw(_("Reversal remarks are required."))

    emp_doc = frappe.get_doc("Employee", employee)
    row = next((r for r in emp_doc.finuser_items if r.name == row_name), None)
    if not row or row.action_type not in (DEPUTATION_ACTIONS + ROLE_WORKCLASS_ACTIONS) or row.status != "Active" or row.is_reversed:
        frappe.throw(_("Only active deputations or role updates can be reversed."))

    allowed_sols = get_user_allowed_sol_ids()
    if allowed_sols is not None and row.checker_id != frappe.session.user and row.depute_sol_id not in allowed_sols and row.current_sol_id not in allowed_sols:
        frappe.throw(_("Permission Denied: Only the assigned or home/deputed branch COM/ROM/ZOM Checker or Admin can reverse this deputation."), frappe.PermissionError)

    row.is_reversed = 1
    row.reversal_date = frappe.utils.now_datetime()
    row.status = "Reversed"
    clean_remarks = str(remarks).strip()
    row.remarks = (row.remarks or "") + f"\nReversal Remark ({frappe.session.user}): {clean_remarks}"

    finacle_user_id = emp_doc.user_id or emp_doc.name
    _apply_finuser_reversal(row, finacle_user_id, action="Reversal")
    _sync_employee_fields_for_finuser(emp_doc, row, is_reversal=True)

    emp_doc.save(ignore_permissions=True)
    emp_title = _format_emp_label(emp_doc.employee_name, emp_doc.name)
    actor_label = _format_actor_label(frappe.session.user)
    action_label = row.action_type or "Request"
    restored_details = _build_finuser_change_details(row, reverse=True) or f"SOL: {row.current_sol_id or 'N/A'}"
    _notify_deputation_users(
        recipients=[row.maker_id, row.checker_id],
        subject=_("{0} Reversed: {1}").format(action_label, emp_title),
        message=_build_finuser_email_html(
            heading=_("{0} Manually Reversed").format(action_label),
            emp_title=emp_title,
            row=row,
            reverse=True,
            extra_fields=[
                ("Reversed By", actor_label),
                ("Remarks", clean_remarks),
            ],
        ),
        reference_name=emp_doc.name,
    )
    return {"status": "success", "message": _("{0} for {1} reversed successfully. Restored: {2}.").format(action_label, emp_title, restored_details)}


# extend_deputation_item: Checker extends an active deputation's to_date with mandatory remarks.
@frappe.whitelist()
def extend_deputation_item(employee, row_name, new_to_date, remarks):
    """
    Extends an active deputation's to_date after Checker authorization and date validation.
    """
    check_access()

    if not can_approve_requests():
        frappe.throw(_("Permission Denied: Only COM / ROM / ZOM or authorized FinUser Checker can extend deputations."), frappe.PermissionError)

    if not new_to_date:
        frappe.throw(_("New To Date is required."))

    if not remarks or not str(remarks).strip():
        frappe.throw(_("Extension remarks are required."))

    emp_doc = frappe.get_doc("Employee", employee)
    row = next((r for r in emp_doc.finuser_items if r.name == row_name), None)
    if not row or row.action_type not in (DEPUTATION_ACTIONS + ROLE_WORKCLASS_ACTIONS) or row.status != "Active" or row.is_reversed:
        frappe.throw(_("Only active deputations or role updates can be extended."))

    allowed_sols = get_user_allowed_sol_ids()
    if allowed_sols is not None and row.checker_id != frappe.session.user and row.depute_sol_id not in allowed_sols and row.current_sol_id not in allowed_sols:
        frappe.throw(_("Permission Denied: Only the assigned or home/deputed branch COM/ROM/ZOM Checker or Admin can extend this deputation."), frappe.PermissionError)

    from frappe.utils import getdate, today
    old_to = getdate(row.to_date)
    new_to = getdate(new_to_date)
    if new_to <= old_to:
        frappe.throw(_("New To Date ({0}) must be after current To Date ({1}).").format(new_to, old_to))
    if new_to < getdate(today()):
        frappe.throw(_("New To Date cannot be in the past."))

    clean_remarks = str(remarks).strip()
    row.to_date = new_to
    row.extended_date = new_to
    if not row.checker_id:
        row.checker_id = frappe.session.user
        row.checker_datetime = frappe.utils.now_datetime()
    ext_ts = frappe.utils.now_datetime().strftime("%d-%b-%Y %I:%M %p")
    ext_note = f"Extended ({old_to} -> {new_to}) by {frappe.session.user} on {ext_ts}: {clean_remarks}"
    row.checker_remarks = f"{row.checker_remarks}\n{ext_note}" if row.checker_remarks else ext_note

    emp_doc.save(ignore_permissions=True)
    emp_title = _format_emp_label(emp_doc.employee_name, emp_doc.name)
    actor_label = _format_actor_label(frappe.session.user)
    action_label = row.action_type or "Request"
    details = _build_finuser_change_details(row) or f"SOL: {row.current_sol_id or 'N/A'}"
    _notify_deputation_users(
        recipients=[row.maker_id, row.checker_id],
        subject=_("{0} Extended: {1}").format(action_label, emp_title),
        message=_build_finuser_email_html(
            heading=_("{0} Extended").format(action_label),
            emp_title=emp_title,
            row=row,
            extra_fields=[
                ("Extended", f"{old_to} → {new_to}"),
                ("Extended By", actor_label),
                ("Remarks", clean_remarks),
            ],
        ),
        reference_name=emp_doc.name,
    )
    return {"status": "success", "message": _("{0} for {1} extended from {2} to {3}.").format(action_label, emp_title, old_to, new_to)}


# _get_employee_by_user_id: Helper to find Employee document name from Finacle user ID.
def _get_employee_by_user_id(user_id):
    """Finds Frappe Employee doc name mapped to user_id."""
    if not user_id:
        return None
    uid = str(user_id).strip()

    # 1. Direct exact match by user_id or name (e.g. 1293 or 1293@sahayog.com)
    emp = frappe.db.get_value("Employee", {"user_id": uid}, "name")
    if emp:
        return emp
    emp = frappe.db.get_value("Employee", {"name": uid}, "name")
    if emp:
        return emp

    # 2. Extract numeric digits for Finacle user format (e.g. SAH01293 -> 1293)
    digits = re.sub(r"^[^\d]*0*", "", uid)
    if digits:
        emp = frappe.db.get_value("Employee", {"name": digits}, "name")
        if emp:
            return emp
        emp = frappe.db.get_value("Employee", {"user_id": ["like", f"{digits}@%"]}, "name")
        if emp:
            return emp

    return None


def _get_finacle_write_connection():
    """Returns writable Finacle PostgreSQL DB connection using Database Configuration."""
    from banking_api.banking_api.doctype.database_configuration.database_configuration import get_db_connection
    db_config = (
        frappe.db.get_value("Database Configuration", {"database": "Finacle Production"}, "name")
        or frappe.db.get_value("Database Configuration", {"name": "Finacle Production"}, "name")
        or frappe.db.get_value("Database Configuration", {"database_name": ["in", ["Finacle", "postgres", "finfadm", "finmig"]]}, "name")
        or frappe.db.get_value("Database Configuration", {}, "name")
    )
    if not db_config:
        return None
    return get_db_connection(name=db_config, timeout=15)


def _resolve_finacle_user_id(cur, user_id):
    """Resolves exact Finacle user_id (e.g. SAH00150) from finfadm.urm_upr_coreserver."""
    fin_uid = str(user_id or "").strip()
    if "@" in fin_uid:
        fin_uid = fin_uid.split("@")[0]
    digits = re.sub(r"^[^\d]*0*", "", fin_uid)
    candidates = [fin_uid]
    if digits:
        candidates.extend([f"SAH{digits.zfill(5)}", f"SAH{digits.zfill(4)}", f"SAH{digits}"])
    cur.execute(
        """
        SELECT user_id
        FROM finfadm.urm_upr_coreserver
        WHERE user_id = ANY(%s)
        ORDER BY CASE WHEN user_id = %s THEN 0 ELSE 1 END
        LIMIT 1;
        """,
        (candidates, fin_uid),
    )
    row = cur.fetchone()
    return row[0] if (row and row[0]) else fin_uid


# _update_finacle_sol: Executes DBA query UPDATE finfadm.urm_upr_coreserver SET sol_id = %s WHERE user_id = %s AND sol_id = %s in Finacle.
def _update_finacle_sol(user_id, target_sol, current_sol=None, action="Update"):
    """
    Executes SOL update query in Finacle DB.
    """
    if not user_id or not target_sol:
        return

    conn = _get_finacle_write_connection()
    if not conn:
        frappe.log_error(f"No Database Configuration found. Skipped {action} for {user_id}", f"Finacle {action} DB Config Missing")
        return

    try:
        cur = conn.cursor()
        fin_uid = _resolve_finacle_user_id(cur, user_id)

        # deputation / SOL update query on physical base table finfadm.urm_upr_coreserver
        if current_sol:
            query = "UPDATE finfadm.urm_upr_coreserver SET sol_id = %s WHERE user_id = %s AND sol_id = %s;"
            cur.execute(query, (str(target_sol).strip(), fin_uid, str(current_sol).strip()))
            if cur.rowcount == 0:
                cur.execute("SELECT sol_id FROM finfadm.urm_upr_coreserver WHERE user_id = %s LIMIT 1;", (fin_uid,))
                existing = cur.fetchone()
                if not existing:
                    raise Exception(f"User {fin_uid} not found in finfadm.urm_upr_coreserver.")
                actual_sol = str(existing[0] or "").strip()
                if actual_sol == str(target_sol).strip():
                    pass
                else:
                    raise Exception(f"Current Finacle SOL for {fin_uid} is '{actual_sol}' (expected '{str(current_sol).strip()}').")
        else:
            query = "UPDATE finfadm.urm_upr_coreserver SET sol_id = %s WHERE user_id = %s;"
            cur.execute(query, (str(target_sol).strip(), fin_uid))
            if cur.rowcount == 0:
                raise Exception(f"User {fin_uid} not found in finfadm.urm_upr_coreserver.")

        cur.execute(
            'UPDATE tbaadm."get" SET sol_id = %s WHERE emp_id = %s;',
            (str(target_sol).strip(), fin_uid),
        )

        conn.commit()
        conn.close()
    except Exception as e:
        if conn:
            try:
                conn.rollback()
                conn.close()
            except Exception:
                pass
        frappe.log_error(frappe.get_traceback(), f"Finacle {action} failed for {user_id}")
        frappe.throw(_("Failed to update SOL in Finacle: {0}").format(str(e)))


def _apply_finuser_reversal(row, finacle_user_id, action="Reversal"):
    """Reverts SOL and/or Role/Work Class in Finacle for an active FinUser Items row."""
    if row.action_type in DEPUTATION_ACTIONS:
        _update_finacle_sol(
            user_id=finacle_user_id,
            target_sol=row.current_sol_id,
            current_sol=row.depute_sol_id,
            action=action,
        )
    if row.action_type in ROLE_WORKCLASS_ACTIONS or row.action_type == "Deputation & Role Update":
        old_r = (row.old_role_id or "").strip()
        new_r = (row.new_role_id or "").strip()
        old_wc = (row.old_work_class or "").strip()
        new_wc = (row.new_work_class or "").strip()
        revert_role = old_r if (old_r and old_r.upper() != new_r.upper()) else None
        revert_wc = old_wc if (old_wc and old_wc.upper() != new_wc.upper()) else None
        if revert_role or revert_wc:
            _update_finacle_role_workclass(
                user_id=finacle_user_id,
                old_role=new_r or None,
                new_role=revert_role,
                new_work_class=revert_wc,
            )


def _update_finacle_role_workclass(user_id, old_role=None, new_role=None, new_work_class=None):
    """Updates role_id and/or user_work_class in Finacle tables inside a single transaction."""
    old_role = str(old_role or "").strip()
    new_role = str(new_role or "").strip()
    new_work_class = str(new_work_class or "").strip()
    if not user_id or (not new_role and not new_work_class):
        return

    conn = _get_finacle_write_connection()
    if not conn:
        frappe.throw(_("Finacle Database Configuration not found."))

    try:
        cur = conn.cursor()
        fin_uid = _resolve_finacle_user_id(cur, user_id)

        if new_role:
            if old_role:
                cur.execute(
                    "UPDATE finfadm.urm_user_role_tbl SET role_id = %s WHERE user_id = %s AND UPPER(TRIM(role_id)) = UPPER(TRIM(%s));",
                    (new_role, fin_uid, old_role),
                )
                if cur.rowcount == 0:
                    cur.execute(
                        "SELECT TRIM(role_id) FROM finfadm.urm_user_role_tbl WHERE user_id = %s;",
                        (fin_uid,),
                    )
                    existing_roles = [str(r[0] or "").strip() for r in cur.fetchall()]
                    if not existing_roles:
                        raise Exception(f"User {fin_uid} not found in finfadm.urm_user_role_tbl.")
                    if not any(r.upper() == new_role.upper() for r in existing_roles):
                        raise Exception(
                            f"Current Finacle role(s) for {fin_uid} are {existing_roles} (expected '{old_role}')."
                        )
            else:
                cur.execute(
                    "UPDATE finfadm.urm_user_role_tbl SET role_id = %s WHERE user_id = %s;",
                    (new_role, fin_uid),
                )
                if cur.rowcount == 0:
                    raise Exception(f"User {fin_uid} not found in finfadm.urm_user_role_tbl.")
            cur.execute(
                "UPDATE finfadm.user_creds_tbl SET role_id = %s WHERE user_id = %s;",
                (new_role, fin_uid),
            )

        set_clauses = []
        params = []
        if new_role:
            set_clauses.append("role_id = %s")
            params.append(new_role)
        if new_work_class:
            set_clauses.append("user_work_class = %s")
            params.append(new_work_class)

        if set_clauses:
            params.append(fin_uid)
            cur.execute(
                f"UPDATE finfadm.urm_upr_coreserver SET {', '.join(set_clauses)} WHERE user_id = %s;",
                tuple(params),
            )
            if cur.rowcount == 0:
                raise Exception(f"User {fin_uid} not found in finfadm.urm_upr_coreserver.")

        conn.commit()
        conn.close()
    except Exception as e:
        if conn:
            try:
                conn.rollback()
                conn.close()
            except Exception:
                pass
        frappe.log_error(frappe.get_traceback(), f"Finacle Role/WorkClass update failed for {user_id}")
        frappe.throw(_("Failed to update Role / Work Class in Finacle: {0}").format(str(e)))


def _format_emp_label(emp_name, emp_id):
    """Formats employee display as 'EMP NAME (EMP_ID)' for email readability."""
    name = str(emp_name or "").strip()
    eid = str(emp_id or "").strip()
    if name and eid:
        return f"{name} ({eid})"
    return name or eid or "N/A"


def _format_actor_label(user_id):
    """Resolves a Frappe User ID (Maker/Checker) to 'EMP NAME (EMP_ID)' with safe fallback."""
    uid = str(user_id or "").strip()
    if not uid:
        return "N/A"
    emp = frappe.db.get_value("Employee", {"user_id": uid}, ["name", "employee_name"], as_dict=True)
    if not emp:
        emp = frappe.db.get_value("Employee", {"name": uid}, ["name", "employee_name"], as_dict=True)
    if emp:
        return _format_emp_label(emp.get("employee_name"), emp.get("name"))
    full_name = frappe.db.get_value("User", uid, "full_name")
    return f"{full_name} ({uid})" if (full_name and full_name != uid) else uid


def _build_finuser_change_details(row, reverse=False):
    """Formats exact SOL and Role transitions for emails and toast messages."""
    return ", ".join(f"{k}: {v}" for k, v in _get_finuser_detail_pairs(row, reverse=reverse))


def _get_finuser_detail_pairs(row, reverse=False):
    """Returns ordered (label, value) pairs for SOL and Role transitions."""
    get = (lambda k: row.get(k)) if isinstance(row, dict) else (lambda k: getattr(row, k, None))
    action_type = str(get("action_type") or "").strip() or "Request"
    pairs = []
    if action_type in DEPUTATION_ACTIONS:
        cur_sol = str(get("current_sol_id") or "").strip() or "N/A"
        dep_sol = str(get("depute_sol_id") or "").strip() or "N/A"
        label = "Restored SOL" if reverse else "SOL"
        pairs.append((label, f"{dep_sol} → {cur_sol}" if reverse else f"{cur_sol} → {dep_sol}"))
    else:
        cur_sol = str(get("current_sol_id") or "").strip()
        if cur_sol:
            pairs.append(("SOL", cur_sol))
    old_r = str(get("old_role_id") or "").strip()
    new_r = str(get("new_role_id") or "").strip()
    if new_r and old_r and old_r.upper() != new_r.upper():
        label = "Restored Role" if reverse else "Role"
        pairs.append((label, f"{new_r} → {old_r}" if reverse else f"{old_r} → {new_r}"))
    elif new_r and not old_r and not reverse:
        pairs.append(("Role", f"N/A → {new_r}"))
    return pairs


def _build_finuser_email_html(heading, emp_title, row, extra_fields=None, reverse=False, note=None):
    """Builds a clean, multi-line HTML email body with one label-value pair per row."""
    from html import escape

    get = (lambda k: row.get(k)) if isinstance(row, dict) else (lambda k: getattr(row, k, None))
    action_type = str(get("action_type") or "").strip() or "Request"
    rows = [("Employee", emp_title), ("Action Type", action_type)]
    rows.extend(_get_finuser_detail_pairs(row, reverse=reverse))
    for k, v in (extra_fields or []):
        if v is not None and str(v).strip() != "":
            rows.append((k, str(v).strip()))

    trs = "".join(
        f'<tr>'
        f'<td style="padding:4px 12px 4px 0;color:#64748b;font-weight:600;white-space:nowrap;vertical-align:top;">{escape(str(k))}:</td>'
        f'<td style="padding:4px 0;color:#0f172a;font-weight:500;">{escape(str(v))}</td>'
        f'</tr>'
        for k, v in rows
    )
    note_html = f'<p style="margin:10px 0 0;color:#475569;font-size:12.5px;">{escape(note)}</p>' if note else ""
    return (
        f'<div style="font-family:Arial,sans-serif;font-size:13.5px;color:#0f172a;">'
        f'<p style="margin:0 0 10px;font-weight:700;font-size:14.5px;color:#0f172a;">{escape(heading)}</p>'
        f'<table style="border-collapse:collapse;font-size:13px;">{trs}</table>'
        f'{note_html}'
        f'</div>'
    )


def _notify_deputation_users(recipients, subject, message, reference_name=None):
    """Sends persistent Email notifications using Employee.company_email or Employee.personal_email."""
    seen = set()
    email_targets = []
    for raw_user in recipients or []:
        user_id = str(raw_user or "").strip()
        if not user_id or user_id in seen or user_id in ("Guest", "Administrator"):
            continue
        seen.add(user_id)

        emp_emails = (
            frappe.db.get_value("Employee", {"user_id": user_id}, ["company_email", "personal_email"], as_dict=True)
            or frappe.db.get_value("Employee", {"name": user_id}, ["company_email", "personal_email"], as_dict=True)
        )
        if not emp_emails:
            continue
        email = (emp_emails.company_email or "").strip() or (emp_emails.personal_email or "").strip()
        if email and "@" in email:
            email_targets.append(email)

    if email_targets:
        try:
            frappe.sendmail(
                recipients=list(dict.fromkeys(email_targets)),
                subject=subject,
                message=message,
                reference_doctype="Employee" if reference_name else None,
                reference_name=reference_name,
                now=True,
            )
        except Exception:
            frappe.log_error(frappe.get_traceback(), f"Deputation email failed: {subject}")


# process_deputation_daily_scheduler: Daily cron to send 3-day advance alerts, pending inactivity alerts, and auto-revert expired deputations.
def process_deputation_daily_scheduler():
    """
    Daily Cron Scheduler:
    1. 3-day advance alert for expiring deputations in FinUser Items
    2. 3-day inactivity alert for requests pending Checker approval
    3. Auto-expire and auto-revert deputations whose to_date has passed
    """
    from frappe.utils import add_days, getdate, today

    current_date = getdate(today())
    reminder_date = add_days(current_date, 3)
    inactivity_cutoff = add_days(current_date, -3)

    # 1. 3-day advance reminder for active deputations and time-bound role/work class updates expiring in 3 days
    expiring_items = frappe.db.sql("""
        SELECT item.name as row_name, item.parent as employee, emp.employee_name, emp.user_id,
               item.action_type, item.depute_sol_id, item.current_sol_id,
               item.old_role_id, item.new_role_id, item.old_work_class, item.new_work_class,
               item.to_date, item.maker_id, item.checker_id
        FROM `tabFinUser Items` item
        JOIN `tabEmployee` emp ON item.parent = emp.name
        WHERE item.action_type IN ('Deputation', 'Deputation & Role Update', 'Role & Work Class Update', 'Role Update', 'Work Class Update')
          AND item.status = 'Active'
          AND item.to_date = %s
          AND IFNULL(item.is_reversed, 0) = 0
    """, (reminder_date,), as_dict=True)

    for req in expiring_items:
        emp_title = _format_emp_label(req.employee_name, req.employee)
        action_label = req.action_type or "Request"
        details = _build_finuser_change_details(req) or f"SOL: {req.current_sol_id or 'N/A'}"
        subject = f"{action_label} Expiring in 3 Days: {emp_title}"
        msg = _build_finuser_email_html(
            heading=subject,
            emp_title=emp_title,
            row=req,
            extra_fields=[("Expiry Date", req.to_date)],
            note="This record will auto-revert at 12:00 AM on the next day.",
        )
        _notify_deputation_users(
            recipients=[req.maker_id, req.checker_id],
            subject=subject,
            message=msg,
            reference_name=req.employee,
        )

    # 2. 3-day inactivity alert for requests still pending Checker approval
    stale_pending_items = frappe.db.sql("""
        SELECT item.name as row_name, item.parent as employee, emp.employee_name, emp.user_id,
               item.action_type, item.current_sol_id, item.depute_sol_id,
               item.old_role_id, item.new_role_id, item.old_work_class, item.new_work_class,
               item.from_date, item.to_date,
               item.maker_id, item.checker_id, DATE(IFNULL(item.maker_datetime, item.creation)) as submitted_on
        FROM `tabFinUser Items` item
        JOIN `tabEmployee` emp ON item.parent = emp.name
        WHERE item.action_type IN ('Deputation', 'Deputation & Role Update', 'Role & Work Class Update', 'Role Update', 'Work Class Update')
          AND item.status = 'Pending Checker Approval'
          AND DATE(IFNULL(item.maker_datetime, item.creation)) <= %s
    """, (inactivity_cutoff,), as_dict=True)

    for req in stale_pending_items:
        emp_title = _format_emp_label(req.employee_name, req.employee)
        action_label = req.action_type or "Request"
        subject = f"Pending {action_label} Alert (3+ Days): {emp_title}"
        # Skip duplicate alert if already queued today for this employee & subject
        if frappe.db.exists("Email Queue", {
            "reference_doctype": "Employee",
            "reference_name": req.employee,
            "creation": (">=", str(current_date)),
            "message": ("like", f"%{subject[:80]}%"),
        }):
            continue
        details = _build_finuser_change_details(req) or f"SOL: {req.current_sol_id or 'N/A'}"
        msg = _build_finuser_email_html(
            heading=subject,
            emp_title=emp_title,
            row=req,
            extra_fields=[("Submitted On", req.submitted_on)],
            note="This request has been pending Checker approval for 3+ days.",
        )
        _notify_deputation_users(
            recipients=[req.checker_id, req.maker_id],
            subject=subject,
            message=msg,
            reference_name=req.employee,
        )

    # 3. Auto-expiry & auto-revert of expired deputations and time-bound role/work class updates
    expired_items = frappe.db.sql("""
        SELECT item.name as row_name, item.parent as employee, emp.employee_name, emp.user_id,
               item.action_type, item.current_sol_id, item.depute_sol_id,
               item.old_role_id, item.new_role_id, item.old_work_class, item.new_work_class,
               item.maker_id, item.checker_id
        FROM `tabFinUser Items` item
        JOIN `tabEmployee` emp ON item.parent = emp.name
        WHERE item.action_type IN ('Deputation', 'Deputation & Role Update', 'Role & Work Class Update', 'Role Update', 'Work Class Update')
          AND item.status = 'Active'
          AND item.to_date IS NOT NULL
          AND item.to_date < %s
          AND IFNULL(item.is_reversed, 0) = 0
    """, (current_date,), as_dict=True)

    for exp in expired_items:
        try:
            emp_doc = frappe.get_doc("Employee", exp.employee)
            row = next((r for r in emp_doc.finuser_items if r.name == exp.row_name), None)
            if row:
                row.status = "Expired"
                row.is_reversed = 1
                row.reversal_date = frappe.utils.now_datetime()
                row.remarks = (row.remarks or "") + "\nAuto-expired and reverted by scheduler."
                _apply_finuser_reversal(row, exp.user_id or exp.employee, action="Auto-Reversal")
                _sync_employee_fields_for_finuser(emp_doc, row, is_reversal=True)
                emp_doc.save(ignore_permissions=True)
                emp_title = _format_emp_label(exp.employee_name, exp.employee)
                action_label = row.action_type or "Request"
                restored_details = _build_finuser_change_details(row, reverse=True) or f"SOL: {exp.current_sol_id or 'N/A'}"
                subject = f"{action_label} Expired & Reverted: {emp_title}"
                message = _build_finuser_email_html(
                    heading=f"{action_label} Expired & Auto-Reverted",
                    emp_title=emp_title,
                    row=row,
                    reverse=True,
                    extra_fields=[("Reversal Mode", "Auto-Expired (Scheduler)")],
                )
                _notify_deputation_users(
                    recipients=[row.maker_id, row.checker_id],
                    subject=subject,
                    message=message,
                    reference_name=emp_doc.name,
                )
        except Exception:
            frappe.log_error(frappe.get_traceback(), f"Auto-revert failed for employee {exp.employee}")


def _fetch_checker_deputation_items(status, allowed_sols):
    """Fetches FinUser Item rows for Checker drawer filtered by status and allowed SOL IDs."""
    extra_cond = " AND IFNULL(item.is_reversed, 0) = 0 " if status == "Active" else ""
    action_cond = " item.action_type IN ('Deputation', 'Deputation & Role Update', 'Role & Work Class Update', 'Role Update', 'Work Class Update') "
    query = f"""
        SELECT 
            item.name as row_name,
            item.parent as employee,
            emp.employee_name,
            emp.user_id,
            item.action_type,
            item.status,
            item.current_sol_id,
            item.depute_sol_id,
            item.old_role_id,
            item.new_role_id,
            item.old_work_class,
            item.new_work_class,
            cur_br.branch as current_branch_name,
            dep_br.branch as depute_branch_name,
            item.from_date,
            item.to_date,
            item.remarks,
            item.maker_id,
            item.maker_datetime,
            item.checker_id,
            item.checker_datetime,
            item.creation,
            item.modified,
            maker_emp.employee_name as maker_name,
            maker_emp.name as maker_emp_id,
            maker_emp.designation as maker_designation,
            checker_emp.employee_name as checker_name,
            checker_emp.name as checker_emp_id,
            checker_emp.designation as checker_designation
        FROM `tabFinUser Items` item
        JOIN `tabEmployee` emp ON item.parent = emp.name
        LEFT JOIN `tabSahayog Branch` cur_br ON cur_br.sol_id = item.current_sol_id
        LEFT JOIN `tabSahayog Branch` dep_br ON dep_br.sol_id = item.depute_sol_id
        LEFT JOIN `tabEmployee` maker_emp ON (maker_emp.user_id = item.maker_id OR maker_emp.name = item.maker_id)
        LEFT JOIN `tabEmployee` checker_emp ON (checker_emp.user_id = item.checker_id OR checker_emp.name = item.checker_id)
        WHERE {action_cond}
          AND item.status = %(status)s
          {extra_cond}
    """
    params = {"status": status, "current_user": frappe.session.user}
    user_roles = set(frappe.get_roles(frappe.session.user))
    is_admin_or_ho = frappe.session.user == "Administrator" or bool(user_roles & HO_ADMIN_ROLES)
    is_checker = can_approve_requests()

    if status == "Pending Checker Approval" and not is_admin_or_ho:
        if is_checker:
            # Selected checker sees requests assigned to them (legacy rows with blank checker_id still respect branch) or raised by them
            query += " AND (IFNULL(item.checker_id, '') = '' OR item.checker_id = %(current_user)s OR item.maker_id = %(current_user)s) "
        else:
            # Makers see pending requests they raised (view-only; approve/reject remain checker-only)
            query += " AND item.maker_id = %(current_user)s "

    if allowed_sols is not None:
        if status == "Active":
            if not allowed_sols:
                return []
            query += " AND (item.depute_sol_id IN %(sols)s OR item.current_sol_id IN %(sols)s) "
        else:
            if allowed_sols:
                query += " AND (item.current_sol_id IN %(sols)s OR item.depute_sol_id IN %(sols)s OR item.checker_id = %(current_user)s OR item.maker_id = %(current_user)s) "
            else:
                query += " AND (item.checker_id = %(current_user)s OR item.maker_id = %(current_user)s) "
        if allowed_sols:
            params["sols"] = tuple(allowed_sols)

    query += " ORDER BY item.creation DESC "
    rows = frappe.db.sql(query, params, as_dict=True)
    role_by_digits = {}
    need_role = [r for r in rows if not r.get("old_role_id") and not r.get("new_role_id")]
    if need_role:
        conn = None
        try:
            conn = get_finacle_dr_connection()
            if conn:
                cur = conn.cursor()
                cur.execute("SELECT TRIM(user_id), TRIM(role_id) FROM finfadm.urm_user_role_tbl WHERE role_id IS NOT NULL")
                for uid, rid in cur.fetchall():
                    if uid and rid:
                        d = re.sub(r"^[^\d]*0*", "", str(uid).strip())
                        if d:
                            role_by_digits[d] = str(rid).strip()
                conn.close()
        except Exception:
            if conn:
                try:
                    conn.close()
                except Exception:
                    pass
    active_emp_digits = set()
    active_emp_uids = set()
    for emp in frappe.db.sql("SELECT name, user_id FROM `tabEmployee` WHERE status = 'Active'", as_dict=True):
        d = str(emp.name or "").strip().lstrip("0")
        if d:
            active_emp_digits.add(d)
        if emp.user_id:
            active_emp_uids.add(str(emp.user_id).strip().upper())

    for r in rows:
        digits = re.sub(r"^[^\d]*0*", "", str(r.get("employee") or "").strip())
        r["user_role"] = str(r.get("new_role_id") or r.get("old_role_id") or role_by_digits.get(digits, "") or "").strip()
    return rows


# get_pending_approvals: Fetches pending & active deputation requests (Checker & Maker)
@frappe.whitelist()
def get_pending_approvals():
    check_access()
    is_checker = can_approve_requests()
    is_maker = can_create_deputation()
    if not (is_checker or is_maker):
        return {"requests": [], "total": 0, "active_deputations": [], "active_total": 0}

    allowed_sols = get_user_allowed_sol_ids()
    pending_rows = _fetch_checker_deputation_items("Pending Checker Approval", allowed_sols)
    active_rows = _fetch_checker_deputation_items("Active", allowed_sols)

    return {
        "requests": pending_rows,
        "total": len(pending_rows),
        "active_deputations": active_rows,
        "active_total": len(active_rows)
    }


# get_user_history: Fetches deputation and transaction history for a specific Finacle user
@frappe.whitelist()
def get_user_history(user_id=None, employee=None):
    check_access()
    if not user_id and not employee:
        frappe.throw(_("User ID or Employee ID is required."))

    # Resolve Employee using _get_employee_by_user_id (handles Finacle user prefixes like SAH02257 -> 2257)
    emp_name = employee or _get_employee_by_user_id(user_id)
    emp_row = frappe.db.get_value("Employee", emp_name, ["name", "employee_name", "user_id"], as_dict=True) if emp_name else None

    if not emp_row:
        return {"history": [], "total": 0, "user": {"user_id": user_id, "name": user_id}}

    query = """
        SELECT 
            item.name as row_name,
            item.action_type,
            item.current_sol_id,
            item.depute_sol_id,
            item.old_role_id,
            item.new_role_id,
            item.old_work_class,
            item.new_work_class,
            cur_br.branch as current_branch_name,
            dep_br.branch as depute_branch_name,
            item.from_date,
            item.to_date,
            item.status,
            item.remarks,
            item.maker_id,
            item.maker_datetime,
            item.checker_id,
            item.checker_datetime,
            item.checker_remarks,
            item.is_reversed,
            item.reversal_date,
            item.creation,
            maker_emp.employee_name as maker_name,
            maker_emp.name as maker_emp_id,
            maker_emp.designation as maker_designation,
            checker_emp.employee_name as checker_name,
            checker_emp.name as checker_emp_id,
            checker_emp.designation as checker_designation
        FROM `tabFinUser Items` item
        LEFT JOIN `tabSahayog Branch` cur_br ON cur_br.sol_id = item.current_sol_id
        LEFT JOIN `tabSahayog Branch` dep_br ON dep_br.sol_id = item.depute_sol_id
        LEFT JOIN `tabEmployee` maker_emp ON (maker_emp.user_id = item.maker_id OR maker_emp.name = item.maker_id)
        LEFT JOIN `tabEmployee` checker_emp ON (checker_emp.user_id = item.checker_id OR checker_emp.name = item.checker_id)
        WHERE item.parent = %(emp)s
        ORDER BY item.creation DESC
    """
    rows = frappe.db.sql(query, {"emp": emp_row.name}, as_dict=True)

    # Collect actor IDs referenced inside reversal/extension notes to resolve Employee Name + ID in one query
    actor_ids = set()
    rev_pattern = re.compile(r"^Reversal Remark \(([^)]+)\):\s*(.*)$")
    ext_pattern = re.compile(r"^Extended \(([^)]+) -> ([^)]+)\)(?: by ([^:]+?))?(?: on ([^:]+?))?:\s*(.*)$")

    active_emp_digits = set()
    active_emp_uids = set()
    for emp in frappe.db.sql("SELECT name, user_id FROM `tabEmployee` WHERE status = 'Active'", as_dict=True):
        d = str(emp.name or "").strip().lstrip("0")
        if d:
            active_emp_digits.add(d)
        if emp.user_id:
            active_emp_uids.add(str(emp.user_id).strip().upper())

    for r in rows:
        for line in (r.get("remarks") or "").splitlines():
            m = rev_pattern.match(line.strip())
            if m:
                actor_ids.add(m.group(1).strip())
        for line in (r.get("checker_remarks") or "").splitlines():
            m = ext_pattern.match(line.strip())
            if m and m.group(3):
                actor_ids.add(m.group(3).strip())

    actor_map = {}
    if actor_ids:
        actor_emps = frappe.db.sql("""
            SELECT name, employee_name, user_id
            FROM `tabEmployee`
            WHERE user_id IN %(ids)s OR name IN %(ids)s
        """, {"ids": tuple(actor_ids)}, as_dict=True)
        for ae in actor_emps:
            label = f"{ae.employee_name} ({ae.name})" if ae.employee_name else ae.name
            if ae.user_id:
                actor_map[ae.user_id] = label
            actor_map[ae.name] = label

    active_emp_digits = set()
    active_emp_uids = set()
    for emp in frappe.db.sql("SELECT name, user_id FROM `tabEmployee` WHERE status = 'Active'", as_dict=True):
        d = str(emp.name or "").strip().lstrip("0")
        if d:
            active_emp_digits.add(d)
        if emp.user_id:
            active_emp_uids.add(str(emp.user_id).strip().upper())

    for r in rows:
        # Parse Maker remarks vs Reversal / Auto-expiry info
        maker_lines = []
        reversal_info = None
        for line in (r.get("remarks") or "").splitlines():
            s = line.strip()
            if not s:
                continue
            m = rev_pattern.match(s)
            if m:
                rev_user = m.group(1).strip()
                reversal_info = {
                    "mode": "Manual",
                    "by": actor_map.get(rev_user, rev_user),
                    "remarks": m.group(2).strip(),
                }
            elif s.startswith("Auto-expired and reverted by scheduler"):
                reversal_info = {
                    "mode": "Auto",
                    "by": "System Auto-Scheduler (Expiry)",
                    "remarks": s,
                }
            else:
                maker_lines.append(s)

        if (r.get("is_reversed") or r.get("status") in ("Expired", "Reversed")) and not reversal_info:
            if r.get("status") == "Expired":
                reversal_info = {
                    "mode": "Auto",
                    "by": "System Auto-Scheduler (Expiry)",
                    "remarks": "Auto-expired and reverted by scheduler.",
                }
            else:
                reversal_info = {
                    "mode": "Manual",
                    "by": "N/A",
                    "remarks": "",
                }

        # Parse Checker remarks vs Extension audit entries
        checker_lines = []
        extensions = []
        fallback_checker = (
            f"{r.checker_name} ({r.checker_emp_id or r.checker_id})"
            if r.get("checker_name")
            else (r.get("checker_id") or "N/A")
        )
        for line in (r.get("checker_remarks") or "").splitlines():
            s = line.strip()
            if not s:
                continue
            m = ext_pattern.match(s)
            if m:
                ext_user = m.group(3).strip() if m.group(3) else ""
                extensions.append({
                    "old_to": m.group(1).strip(),
                    "new_to": m.group(2).strip(),
                    "by": actor_map.get(ext_user, ext_user) if ext_user else fallback_checker,
                    "on": m.group(4).strip() if m.group(4) else "",
                    "remarks": m.group(5).strip(),
                })
            else:
                checker_lines.append(s)

        r["maker_remarks_clean"] = "\n".join(maker_lines)
        r["checker_remarks_clean"] = "\n".join(checker_lines)
        r["reversal_info"] = reversal_info
        r["extensions"] = extensions

    return {
        "history": rows,
        "total": len(rows),
        "user": {
            "employee": emp_row.name,
            "employee_name": emp_row.employee_name,
            "user_id": emp_row.user_id
        }
    }





