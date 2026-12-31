import csv
import io
import json

import frappe
from frappe import _
from frappe.utils.xlsxutils import make_xlsx

from banking_api.www.finuser import check_access, get_user_allowed_sol_ids


def execute(filters=None):
	"""Return columns, SQL-backed MIS rows, summary KPIs, and branch-wise chart."""
	check_access()
	filters = frappe._dict(filters or {})
	columns = get_columns()
	data = get_data(filters)
	summary = get_report_summary(data)
	return columns, data, None, None, summary


def get_columns():
	"""Define MIS columns covering branch, period, role, Maker/Checker, and reversal details."""
	return [
		{"fieldname": "request_id", "label": _("Request ID"), "fieldtype": "Data", "width": 125},
		{"fieldname": "employee", "label": _("Employee ID"), "fieldtype": "Link", "options": "Employee", "width": 105},
		{"fieldname": "employee_name", "label": _("Employee Name"), "fieldtype": "Data", "width": 165},
		{"fieldname": "action_type", "label": _("Action Type"), "fieldtype": "Data", "width": 160},
		{"fieldname": "status", "label": _("Status"), "fieldtype": "Data", "width": 175},
		{"fieldname": "current_sol_id", "label": _("Base SOL"), "fieldtype": "Data", "width": 85},
		{"fieldname": "current_branch_name", "label": _("Base Branch"), "fieldtype": "Data", "width": 150},
		{"fieldname": "depute_sol_id", "label": _("Depute SOL"), "fieldtype": "Data", "width": 95},
		{"fieldname": "depute_branch_name", "label": _("Depute Branch"), "fieldtype": "Data", "width": 150},
		{"fieldname": "from_date", "label": _("From Date"), "fieldtype": "Date", "width": 100},
		{"fieldname": "to_date", "label": _("To Date"), "fieldtype": "Date", "width": 100},
		{"fieldname": "extended_date", "label": _("Extended Date"), "fieldtype": "Date", "width": 110},
		{"fieldname": "duration_days", "label": _("Days"), "fieldtype": "Int", "width": 70},
		{"fieldname": "remaining_days", "label": _("Days Left"), "fieldtype": "Data", "width": 100},
		{"fieldname": "reversed_in_days", "label": _("Reversed In (Days)"), "fieldtype": "Int", "width": 130},
		{"fieldname": "role_change", "label": _("Role"), "fieldtype": "Data", "width": 175},
		{"fieldname": "work_class_change", "label": _("Work Class"), "fieldtype": "Data", "width": 110},
		{"fieldname": "maker_display", "label": _("Maker"), "fieldtype": "Data", "width": 175},
		{"fieldname": "maker_datetime", "label": _("Submitted On"), "fieldtype": "Datetime", "width": 145},
		{"fieldname": "checker_display", "label": _("Checker"), "fieldtype": "Data", "width": 175},
		{"fieldname": "checker_datetime", "label": _("Actioned On"), "fieldtype": "Datetime", "width": 145},
		{"fieldname": "reversal_mode", "label": _("Reversal Mode"), "fieldtype": "Data", "width": 115},
		{"fieldname": "reversal_date", "label": _("Reversal Date"), "fieldtype": "Datetime", "width": 145},
		{"fieldname": "remarks", "label": _("Maker Remarks"), "fieldtype": "Data", "width": 220},
		{"fieldname": "checker_remarks", "label": _("Checker / Extension Remarks"), "fieldtype": "Data", "width": 220},
	]


def _build_conditions(filters):
	"""Build parameterized SQL WHERE clauses from report filters and user branch scope."""
	conditions = []
	params = {}

	allowed_sols = get_user_allowed_sol_ids()
	if allowed_sols is not None:
		if not allowed_sols:
			conditions.append("1 = 0")
		else:
			conditions.append(
				"(TRIM(IFNULL(item.current_sol_id, '')) IN %(allowed_sols)s "
				"OR TRIM(IFNULL(item.depute_sol_id, '')) IN %(allowed_sols)s)"
			)
			params["allowed_sols"] = tuple(allowed_sols)

	view_mode = (filters.get("view_mode") or "All Records").strip()
	if view_mode in ("Branch-wise Active Deputations", "Active Deputations"):
		conditions.append(
			"item.action_type IN ('Deputation', 'Deputation & Role Update') "
			"AND item.status = 'Active' AND IFNULL(item.is_reversed, 0) = 0"
		)
	elif view_mode == "Role & Combined Updates":
		conditions.append(
			"item.action_type IN ('Role Update', 'Role & Work Class Update', 'Work Class Update', 'Deputation & Role Update')"
		)
	elif view_mode == "Pending Checker Approval":
		conditions.append("item.status = 'Pending Checker Approval'")
	elif view_mode == "Reversed & Expired":
		conditions.append("(item.status IN ('Reversed', 'Expired') OR IFNULL(item.is_reversed, 0) = 1)")
	elif view_mode == "Historical Records":
		conditions.append(
			"(item.status IN ('Approved', 'Expired', 'Reversed', 'Rejected') OR IFNULL(item.is_reversed, 0) = 1)"
		)

	if filters.get("action_type"):
		act = str(filters.get("action_type")).strip()
		if act == "Role Update":
			conditions.append("item.action_type IN ('Role Update', 'Role & Work Class Update', 'Work Class Update')")
		else:
			conditions.append("item.action_type = %(action_type)s")
			params["action_type"] = act

	if filters.get("status"):
		conditions.append("item.status = %(status)s")
		params["status"] = filters.get("status")

	if filters.get("employee"):
		conditions.append("item.parent = %(employee)s")
		params["employee"] = filters.get("employee")

	if filters.get("sol_id"):
		sol_q = f"%{str(filters.get('sol_id')).strip()}%"
		conditions.append(
			"(item.current_sol_id LIKE %(sol_q)s OR item.depute_sol_id LIKE %(sol_q)s "
			"OR IFNULL(cur_br.branch, '') LIKE %(sol_q)s OR IFNULL(dep_br.branch, '') LIKE %(sol_q)s)"
		)
		params["sol_q"] = sol_q

	from_date = filters.get("from_date")
	to_date = filters.get("to_date")
	if from_date and to_date and str(to_date) <= str(from_date):
		frappe.throw(_("To Date must be after From Date."))
	date_basis = (filters.get("date_filter_on") or "").strip()

	if from_date or to_date:
		if date_basis == "Request Date (Maker)":
			_apply_single_date_range(conditions, params, "DATE(IFNULL(item.maker_datetime, item.creation))", from_date, to_date)
		elif date_basis == "Approval / Reject Date (Checker)":
			_apply_single_date_range(conditions, params, "DATE(item.checker_datetime)", from_date, to_date)
		elif date_basis == "Reversed / Expired Date":
			_apply_single_date_range(conditions, params, "DATE(item.reversal_date)", from_date, to_date)
		elif date_basis == "Deputation Period":
			conditions.append("item.from_date IS NOT NULL AND item.to_date IS NOT NULL")
			if from_date and to_date:
				conditions.append("item.from_date <= %(to_date)s AND item.to_date >= %(from_date)s")
				params["from_date"] = from_date
				params["to_date"] = to_date
			elif from_date:
				conditions.append("item.to_date >= %(from_date)s")
				params["from_date"] = from_date
			elif to_date:
				conditions.append("item.from_date <= %(to_date)s")
				params["to_date"] = to_date
		else:
			# Smart default when Date Filter On is blank: Deputation Period overlap OR Maker submission date
			submitted_expr = "DATE(IFNULL(item.maker_datetime, item.creation))"
			if from_date and to_date:
				conditions.append(
					f"((item.from_date IS NOT NULL AND item.to_date IS NOT NULL "
					f"AND item.from_date <= %(to_date)s AND item.to_date >= %(from_date)s) "
					f"OR ((item.from_date IS NULL OR item.to_date IS NULL) AND {submitted_expr} BETWEEN %(from_date)s AND %(to_date)s))"
				)
				params["from_date"] = from_date
				params["to_date"] = to_date
			elif from_date:
				conditions.append(
					f"((item.to_date IS NOT NULL AND item.to_date >= %(from_date)s) "
					f"OR (item.to_date IS NULL AND {submitted_expr} >= %(from_date)s))"
				)
				params["from_date"] = from_date
			elif to_date:
				conditions.append(
					f"((item.from_date IS NOT NULL AND item.from_date <= %(to_date)s) "
					f"OR (item.from_date IS NULL AND {submitted_expr} <= %(to_date)s))"
				)
				params["to_date"] = to_date

	where_sql = f"WHERE {' AND '.join(conditions)}" if conditions else ""
	return where_sql, params


def _apply_single_date_range(conditions, params, expr, from_date, to_date):
	if from_date and to_date:
		conditions.append(f"{expr} BETWEEN %(from_date)s AND %(to_date)s")
		params["from_date"] = from_date
		params["to_date"] = to_date
	elif from_date:
		conditions.append(f"{expr} >= %(from_date)s")
		params["from_date"] = from_date
	elif to_date:
		conditions.append(f"{expr} <= %(to_date)s")
		params["to_date"] = to_date


def get_data(filters):
	"""Execute SQL query against tabFinUser Items joined with Employee and Sahayog Branch."""
	where_sql, params = _build_conditions(filters)

	rows = frappe.db.sql(
		f"""
		SELECT
			item.name AS request_id,
			item.parent AS employee,
			emp.employee_name,
			item.action_type,
			item.status,
			item.is_reversed,
			item.current_sol_id,
			cur_br.branch AS current_branch_name,
			item.depute_sol_id,
			dep_br.branch AS depute_branch_name,
			item.from_date,
			item.to_date,
			item.extended_date,
			CASE
				WHEN item.from_date IS NOT NULL AND item.to_date IS NOT NULL
				THEN DATEDIFF(item.to_date, item.from_date) + 1
				ELSE NULL
			END AS duration_days,
			CASE
				WHEN item.status = 'Active' AND IFNULL(item.is_reversed, 0) = 0 AND item.to_date IS NOT NULL
				THEN GREATEST(DATEDIFF(item.to_date, CURDATE()) + 1, 0)
				ELSE NULL
			END AS remaining_days,
			CASE
				WHEN IFNULL(item.is_reversed, 0) = 1 AND item.reversal_date IS NOT NULL AND item.from_date IS NOT NULL
				THEN GREATEST(DATEDIFF(DATE(item.reversal_date), item.from_date) + 1, 0)
				ELSE NULL
			END AS reversed_in_days,
			item.old_role_id,
			item.new_role_id,
			item.old_work_class,
			item.new_work_class,
			item.maker_id,
			maker_emp.employee_name AS maker_name,
			maker_emp.name AS maker_emp_id,
			item.maker_datetime,
			item.checker_id,
			checker_emp.employee_name AS checker_name,
			checker_emp.name AS checker_emp_id,
			item.checker_datetime,
			item.reversal_date,
			item.remarks,
			item.checker_remarks
		FROM `tabFinUser Items` item
		JOIN `tabEmployee` emp ON emp.name = item.parent
		LEFT JOIN `tabSahayog Branch` cur_br ON cur_br.sol_id = item.current_sol_id
		LEFT JOIN `tabSahayog Branch` dep_br ON dep_br.sol_id = item.depute_sol_id
		LEFT JOIN `tabEmployee` maker_emp ON (maker_emp.user_id = item.maker_id OR maker_emp.name = item.maker_id)
		LEFT JOIN `tabEmployee` checker_emp ON (checker_emp.user_id = item.checker_id OR checker_emp.name = item.checker_id)
		{where_sql}
		ORDER BY
			CASE item.status
				WHEN 'Pending Checker Approval' THEN 0
				WHEN 'Active' THEN 1
				ELSE 2
			END,
			IFNULL(item.maker_datetime, item.creation) DESC
		""",
		params,
		as_dict=True,
	)

	now_dt = frappe.utils.now_datetime()
	for r in rows:
		if r.get("action_type") in ("Role & Work Class Update", "Work Class Update"):
			r["action_type"] = "Role Update"
		r["remaining_days"] = _format_remaining_time(r, now_dt)
		r["role_change"] = _format_transition(r.get("old_role_id"), r.get("new_role_id"))
		r["work_class_change"] = _format_transition(r.get("old_work_class"), r.get("new_work_class"))
		r["maker_display"] = _format_actor(r.get("maker_name"), r.get("maker_emp_id"), r.get("maker_id"))
		r["checker_display"] = _format_actor(r.get("checker_name"), r.get("checker_emp_id"), r.get("checker_id"))
		r["reversal_mode"] = _get_reversal_mode(r)

	return rows


def _format_remaining_time(row, now_dt):
	"""Return days left for future dates, or hrs/mins left until midnight auto-reversal on the final day."""
	if row.get("status") != "Active" or row.get("is_reversed") or not row.get("to_date"):
		return ""
	from datetime import datetime, time, timedelta
	to_dt = frappe.utils.getdate(row.get("to_date"))
	rev_dt = datetime.combine(to_dt + timedelta(days=1), time.min)
	diff_secs = int((rev_dt - now_dt).total_seconds())
	if diff_secs <= 0:
		return "Due now"
	days_left = (to_dt - now_dt.date()).days + 1
	if days_left <= 1:
		hours, rem = divmod(diff_secs, 3600)
		mins = rem // 60
		if hours > 0 and mins > 0:
			return f"{hours}h {mins}m"
		if hours > 0:
			return f"{hours}h"
		return f"{max(mins, 1)}m"
	return f"{days_left}d"


def _format_transition(old_val, new_val):
	old_s = str(old_val or "").strip()
	new_s = str(new_val or "").strip()
	if new_s and new_s != old_s:
		return f"{old_s or 'N/A'} -> {new_s}"
	return old_s or new_s


def _format_actor(name, emp_id, raw_id):
	if name:
		return f"({emp_id}) {name}" if emp_id else name
	return raw_id or ""


def _get_reversal_mode(row):
	if row.get("status") == "Expired":
		return "Auto-Expired"
	if row.get("status") == "Reversed" or row.get("is_reversed"):
		return "Manual"
	return ""


def get_report_summary(data):
	"""Return top-level KPI summary cards for Deputation, Role Update, and Combined requests."""
	total = len(data)
	active = sum(1 for r in data if r.get("status") == "Active" and not r.get("is_reversed"))
	approved = sum(1 for r in data if r.get("status") == "Approved")
	pending = sum(1 for r in data if r.get("status") == "Pending Checker Approval")
	reversed_cnt = sum(1 for r in data if r.get("status") in ("Reversed", "Expired") or r.get("is_reversed"))
	extended = sum(1 for r in data if "Extended (" in (r.get("checker_remarks") or ""))
	rejected = sum(1 for r in data if r.get("status") == "Rejected")

	return [
		{"value": total, "label": _("Total Records"), "datatype": "Int", "indicator": "Blue"},
		{"value": active, "label": _("Active Deputations"), "datatype": "Int", "indicator": "Green"},
		{"value": approved, "label": _("Approved (Role / WC)"), "datatype": "Int", "indicator": "Cyan"},
		{"value": pending, "label": _("Pending Approval"), "datatype": "Int", "indicator": "Orange"},
		{"value": reversed_cnt, "label": _("Reversed"), "datatype": "Int", "indicator": "Blue"},
		{"value": extended, "label": _("Extended"), "datatype": "Int", "indicator": "Purple"},
		{"value": rejected, "label": _("Rejected"), "datatype": "Int", "indicator": "Red"},
	]


def get_chart_data(data):
	"""Return branch-wise bar chart across top 12 branches for all matching MIS records."""
	if not data:
		return None

	branch_counts = {}
	for r in data:
		sol = r.get("depute_sol_id") or r.get("current_sol_id") or "N/A"
		bname = r.get("depute_branch_name") or r.get("current_branch_name") or ""
		key = f"{sol} · {bname}" if bname else sol
		branch_counts[key] = branch_counts.get(key, 0) + 1

	top_branches = sorted(branch_counts.items(), key=lambda x: x[1], reverse=True)[:12]
	return {
		"data": {
			"labels": [b[0] for b in top_branches],
			"datasets": [{"name": _("Requests by Branch"), "values": [b[1] for b in top_branches]}],
		},
		"type": "bar",
		"colors": ["#0f766e"],
	}


@frappe.whitelist()
def download_report(filters=None, file_format="Excel"):
	"""Export branch-scoped MIS report as Excel or CSV without requiring Employee export permission."""
	check_access()
	if isinstance(filters, str):
		filters = json.loads(filters) if filters.strip() else {}
	filters = frappe._dict(filters or {})

	columns, data, _, _, _ = execute(filters)
	headers = [c["label"] for c in columns]
	fieldnames = [c["fieldname"] for c in columns]
	rows = [headers]
	for row in data:
		rows.append(["" if row.get(f) is None else str(row.get(f)) for f in fieldnames])

	fmt = str(file_format or "Excel").strip().lower()
	if fmt == "csv":
		buf = io.StringIO()
		writer = csv.writer(buf)
		writer.writerows(rows)
		frappe.response["filename"] = "finacle-active-user-mis-report.csv"
		frappe.response["filecontent"] = buf.getvalue().encode("utf-8-sig")
		frappe.response["type"] = "binary"
		return

	xlsx_file = make_xlsx(rows, "Finacle Active User MIS")
	frappe.response["filename"] = "finacle-active-user-mis-report.xlsx"
	frappe.response["filecontent"] = xlsx_file.getvalue()
	frappe.response["type"] = "binary"
