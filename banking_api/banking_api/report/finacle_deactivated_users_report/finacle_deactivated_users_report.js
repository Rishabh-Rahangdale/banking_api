frappe.query_reports["Finacle Deactivated Users Report"] = {
    filters: [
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
            fieldname: "from_date",
            label: __("Disabled From"),
            fieldtype: "Date",
        },
        {
            fieldname: "to_date",
            label: __("Disabled To"),
            fieldtype: "Date",
        },
    ],

    onload(report) {
        report.page.add_inner_button(__("Clear"), () => {
            report.clear_filters();
            report.refresh();
        });
        report.page.add_inner_button(__("Download"), () => {
            const rows = report.data || [];
            if (!rows.length) {
                frappe.msgprint(__("No data to download."));
                return;
            }
            const cols = (report.columns || []).map(c => c.fieldname);
            const header = (report.columns || []).map(c => `"${(c.label || c.fieldname).replace(/"/g, '""')}"`).join(",");
            const csv = [header].concat(
                rows.map(r => cols.map(k => `"${String(r[k] ?? "").replace(/"/g, '""')}"`).join(","))
            ).join("\n");
            const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
            const a = document.createElement("a");
            a.href = URL.createObjectURL(blob);
            a.download = "finacle_deactivated_users_report.csv";
            a.click();
        });
    },
};
