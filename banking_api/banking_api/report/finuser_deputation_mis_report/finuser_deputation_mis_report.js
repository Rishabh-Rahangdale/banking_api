frappe.query_reports["FinUser Deputation MIS Report"] = {
	filters: [
		{
			fieldname: "view_mode",
			label: __("MIS View"),
			fieldtype: "Select",
			options: [
				"All Records",
				"Branch-wise Active Deputations",
				"Role & Combined Updates",
				"Pending Checker Approval",
				"Reversed & Expired",
				"Historical Records",
			].join("\n"),
			default: "All Records",
		},
		{
			fieldname: "action_type",
			label: __("Action Type"),
			fieldtype: "Select",
			options: [
				"",
				"Deputation",
				"Deputation & Role Update",
				"Role Update",
				"Role & Work Class Update",
				"Work Class Update",
				"Deactivation",
				"Activation",
			].join("\n"),
		},
		{
			fieldname: "status",
			label: __("Status"),
			fieldtype: "Select",
			options: [
				"",
				"Pending Checker Approval",
				"Active",
				"Approved",
				"Reversed",
				"Expired",
				"Rejected",
			].join("\n"),
		},
		{
			fieldname: "sol_id",
			label: __("Branch / SOL ID"),
			fieldtype: "Data",
		},
		{
			fieldname: "employee",
			label: __("Employee"),
			fieldtype: "Link",
			options: "Employee",
		},
		{
			fieldname: "date_filter_on",
			label: __("Date Filter On"),
			fieldtype: "Select",
			options: [
				"Deputation / Request Date",
				"Submitted Date (Maker)",
				"Actioned Date (Checker)",
				"Reversal Date",
			].join("\n"),
			default: "Deputation / Request Date",
		},
		{
			fieldname: "from_date",
			label: __("From Date"),
			fieldtype: "Date",
		},
		{
			fieldname: "to_date",
			label: __("To Date"),
			fieldtype: "Date",
		},
	],

	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (!data) return value;

		if (column.fieldname === "action_type") {
			const act = data.action_type || "";
			const cls = act === "Deputation & Role Update"
				? "green"
				: (act.includes("Role") || act.includes("Work Class") ? "purple" : "blue");
			return `<span class="indicator-pill ${cls}">${frappe.utils.escape_html(act)}</span>`;
		}

		if (column.fieldname === "status") {
			const colorMap = {
				"Active": "green",
				"Approved": "green",
				"Pending Checker Approval": "orange",
				"Reversed": "blue",
				"Expired": "gray",
				"Rejected": "red",
			};
			const color = colorMap[data.status] || "gray";
			return `<span class="indicator-pill ${color}">${frappe.utils.escape_html(data.status || "")}</span>`;
		}

		if (column.fieldname === "reversal_mode" && data.reversal_mode) {
			const color = data.reversal_mode === "Auto-Expired" ? "orange" : "blue";
			return `<span class="indicator-pill ${color}">${frappe.utils.escape_html(data.reversal_mode)}</span>`;
		}

		if (column.fieldname === "remaining_days" && data.remaining_days !== null && data.remaining_days !== undefined) {
			const d = Number(data.remaining_days);
			const cls = d <= 1 ? "red" : (d <= 3 ? "orange" : "green");
			return `<span class="indicator-pill ${cls}">${d}d</span>`;
		}

		return value;
	},
};
