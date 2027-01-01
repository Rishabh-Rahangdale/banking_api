import re
import frappe
from frappe import _


def execute(filters=None):
    filters = filters or {}
    columns = [
        {"label": _("Finacle User ID"), "fieldname": "user_id", "fieldtype": "Data", "width": 140},
        {"label": _("Employee ID"), "fieldname": "emp_id", "fieldtype": "Link", "options": "Employee", "width": 120},
        {"label": _("Employee Name"), "fieldname": "employee_name", "fieldtype": "Data", "width": 230},
        {"label": _("Branch"), "fieldname": "branch", "fieldtype": "Data", "width": 180},
        {"label": _("SOL ID"), "fieldname": "sol_id", "fieldtype": "Data", "width": 90},
        {"label": _("Relieving Date"), "fieldname": "relieving_date", "fieldtype": "Date", "width": 120},
        {"label": _("Disabled From"), "fieldname": "disabled_from_date", "fieldtype": "Datetime", "width": 180},
        {"label": _("Disabled Upto"), "fieldname": "disabled_upto_date", "fieldtype": "Datetime", "width": 180},
        {"label": _("Deactivated By"), "fieldname": "deactivated_by", "fieldtype": "Data", "width": 260},
        {"label": _("Deactivated On"), "fieldname": "deactivated_on", "fieldtype": "Datetime", "width": 190},
        {"label": _("Comment"), "fieldname": "comment", "fieldtype": "Data", "width": 220},
    ]

    all_emp_by_digits = {}
    for e in frappe.db.sql("SELECT name, employee_name FROM `tabEmployee`", as_dict=True):
        d = str(e.name or "").strip().lstrip("0")
        if d:
            all_emp_by_digits[d] = e

    has_deact_col = frappe.db.has_column("Employee", "custom_finacle_deactivated_on")
    deact_col_sql = ", custom_finacle_deactivated_on" if has_deact_col else ""
    emp_map = {}
    for emp in frappe.db.sql(
        f"SELECT name, employee_name, relieving_date, sol_id{deact_col_sql} FROM `tabEmployee` WHERE status = 'Left'",
        as_dict=True,
    ):
        code = str(emp.name or "").strip().lstrip("0")
        if code:
            emp_map[code] = emp

    branch_map = {
        str(b.sol_id).strip(): b.branch
        for b in frappe.db.sql("SELECT sol_id, branch FROM `tabSahayog Branch` WHERE IFNULL(sol_id, '') != ''", as_dict=True)
    }

    user_emp_map = {
        e.user_id: e.name
        for e in frappe.db.sql("SELECT name, user_id FROM `tabEmployee` WHERE IFNULL(user_id, '') != ''", as_dict=True)
    }

    deactivated_by_map = {}
    comment_map = {}
    for c in frappe.db.sql(
        "SELECT subject, content, owner FROM `tabComment` WHERE comment_type = 'Info' AND subject LIKE 'Finacle Deactivated:%' ORDER BY creation ASC",
        as_dict=True,
    ):
        uid_key = str(c.subject or "").split("Finacle Deactivated:", 1)[-1].strip()
        if uid_key:
            raw = str(c.content or "")
            if " || " in raw:
                actor, msg = raw.split(" || ", 1)
            else:
                actor, msg = raw, ""
            actor = actor.strip()
            if actor == "Auto Query":
                actor = "System (Auto Scheduler)"
            if actor not in ("Administrator", "System (Auto Scheduler)") and "(" not in actor and c.owner in user_emp_map:
                actor = f"{actor} ({user_emp_map[c.owner]})"
            deactivated_by_map[uid_key] = actor
            comment_map[uid_key] = msg.strip()

    sol_filter = str(filters.get("sol_id") or "").strip()
    emp_filter = str(filters.get("employee") or "").strip()
    from_date = filters.get("from_date")
    to_date = filters.get("to_date")
    deactivated_by_filter = str(filters.get("deactivated_by") or "").strip().lower()

    data = []
    try:
        from banking_api.www.finuser import get_finacle_dr_connection
        conn = get_finacle_dr_connection()
        cur = conn.cursor()
        cur.execute(
            """
            SELECT DISTINCT
                c.user_id,
                g.emp_name,
                g.sol_id,
                c.disabled_from_date::text,
                c.disabled_upto_date::text,
                g.lchg_user_id,
                g.lchg_time::text
            FROM finfadm.user_creds_tbl c
            LEFT JOIN tbaadm."get" g ON c.user_id = g.emp_id
            WHERE c.disabled_from_date IS NOT NULL
              AND c.disabled_upto_date IS NOT NULL
              AND DATE(c.disabled_upto_date) >= CURRENT_DATE
            ORDER BY c.disabled_from_date::text DESC;
            """
        )
        seen_uids = set()
        for r in cur.fetchall():
            uid = str(r[0] or "").strip()
            seen_uids.add(uid)
            digits = re.sub(r"^[^\d]*0*", "", uid)
            emp = emp_map.get(digits)
            if not emp:
                continue
            emp_id = emp.name
            sol_id = (emp.sol_id if emp and emp.sol_id else "") or (r[2] or "")

            if sol_filter and sol_filter.lower() not in str(sol_id).lower():
                continue
            if emp_filter and emp_id != emp_filter:
                continue
            dis_from_str = str(r[3] or "").strip()[:19]
            dis_upto_str = str(r[4] or "").strip()[:19]
            if "BC" in str(r[3] or "") or dis_from_str.startswith("-"):
                dis_from_str = ""
            if "BC" in str(r[4] or "") or dis_upto_str.startswith("-"):
                dis_upto_str = ""
            if from_date and dis_from_str and dis_from_str[:10] < str(from_date):
                continue
            if to_date and dis_from_str and dis_from_str[:10] > str(to_date):
                continue

            lchg_uid = str(r[5]).strip() if len(r) > 5 and r[5] else ""
            fallback_actor = "Finacle"
            if lchg_uid:
                lchg_digits = re.sub(r"^[^\d]*0*", "", lchg_uid)
                actor_emp = all_emp_by_digits.get(lchg_digits) if lchg_digits else None
                fallback_actor = f"{actor_emp.employee_name} ({actor_emp.name})" if actor_emp else f"Finacle ({lchg_uid})"

            deactivated_by_val = deactivated_by_map.get(uid) or fallback_actor
            if deactivated_by_filter and deactivated_by_filter not in str(deactivated_by_val).lower():
                continue

            lchg_time_str = str(r[6] or "").strip()[:19] if len(r) > 6 and r[6] else ""
            if "BC" in str(r[6] or "") or lchg_time_str.startswith("-"):
                lchg_time_str = ""
            deact_on_val = (emp.get("custom_finacle_deactivated_on") if emp else None) or (lchg_time_str or dis_from_str or None)

            data.append({
                "user_id": uid,
                "emp_id": emp_id,
                "employee_name": (emp.employee_name if emp else "") or (r[1] or ""),
                "branch": branch_map.get(str(sol_id).strip(), ""),
                "sol_id": sol_id,
                "relieving_date": emp.relieving_date if emp else None,
                "disabled_from_date": dis_from_str or None,
                "disabled_upto_date": dis_upto_str or None,
                "deactivated_by": deactivated_by_val,
                "deactivated_on": deact_on_val,
                "comment": comment_map.get(uid, ""),
            })
        conn.close()
    except Exception:
        frappe.log_error(frappe.get_traceback(), "Finacle Deactivated Users Report Failed")

    data.sort(key=lambda d: str(d.get("deactivated_on") or ""), reverse=True)

    linked_count = sum(1 for d in data if d.get("emp_id"))
    unique_sols = len({str(d.get("sol_id") or "").strip() for d in data if d.get("sol_id")})
    report_summary = [
        {"value": len(data), "label": _("Total Deactivated Users"), "datatype": "Int", "indicator": "Red"},
        {"value": linked_count, "label": _("Linked Employees"), "datatype": "Int", "indicator": "Blue"},
        {"value": unique_sols, "label": _("Branches (SOLs)"), "datatype": "Int", "indicator": "Green"},
    ]

    return columns, data, None, None, report_summary
