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
        {
            fieldname: "deactivated_by",
            label: __("Deactivated By"),
            fieldtype: "Data",
        },
    ],

    onload(report) {
        if (!document.getElementById("mis-neon-btn-styles")) {
            $("head").append(`
                <style id="mis-neon-btn-styles">
                    @keyframes misNeonBorder { 0% { background-position: 0% 50%; } 50% { background-position: 100% 50%; } 100% { background-position: 0% 50%; } }
                    .mis-neon-btn { position: relative; z-index: 1; border: 2px solid transparent !important; border-radius: 6px !important; background-origin: border-box !important; background-clip: padding-box, border-box !important; background-size: 100% 100%, 200% 200% !important; animation: misNeonBorder 3s linear infinite !important; color: #fff !important; font-weight: 600 !important; transition: transform 0.15s ease, box-shadow 0.2s ease !important; }
                    .mis-neon-clear { background-image: linear-gradient(#1e3a8a, #1e3a8a), linear-gradient(90deg, #22d3ee, #3b82f6, #a855f7, #22d3ee) !important; box-shadow: 0 0 10px rgba(34, 211, 238, 0.45) !important; }
                    .mis-neon-download { background-image: linear-gradient(#065f46, #065f46), linear-gradient(90deg, #34d399, #10b981, #22d3ee, #34d399) !important; box-shadow: 0 0 10px rgba(16, 185, 129, 0.45) !important; }
                </style>
            `);
        }
        const clearBtn = report.page.add_inner_button(__("Clear Filters"), () => {
            (report.filters || []).forEach(f => f.set_input(""));
            report.refresh();
        });
        clearBtn.addClass("mis-neon-btn mis-neon-clear");
        const dlBtn = report.page.add_inner_button(__("Download"), () => {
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
        dlBtn.addClass("mis-neon-btn mis-neon-download");

    // Hide Frappe standard Actions dropdown button
		let hide_actions_interval = setInterval(() => {
			let $actions = report.page.wrapper.find('.actions-btn-group, [data-label="Actions"]');
			if ($actions.length) {
				$actions.attr('style', 'display: none !important');
			}
		}, 50);
		setTimeout(() => clearInterval(hide_actions_interval), 2000);
    },

    formatter(value, row, column, data, default_formatter) {
        value = default_formatter(value, row, column, data);
        if (column.fieldname === "deactivated_by" && data && data.deactivated_by) {
            const val = data.deactivated_by;
            if (val === "System (Auto Scheduler)") {
                return `<span style="display:inline-block;padding:2px 8px;border-radius:12px;font-size:11.5px;font-weight:600;background:#eef2ff;color:#4338ca;border:1px solid #c7d2fe;">${frappe.utils.escape_html(val)}</span>`;
            }
            if (val === "Administrator") {
                return `<span style="display:inline-block;padding:2px 8px;border-radius:12px;font-size:11.5px;font-weight:600;background:#fef2f2;color:#b91c1c;border:1px solid #fecaca;">${frappe.utils.escape_html(val)}</span>`;
            }
            return `<span style="display:inline-block;padding:2px 8px;border-radius:12px;font-size:11.5px;font-weight:600;background:#ecfdf5;color:#047857;border:1px solid #a7f3d0;">${frappe.utils.escape_html(val)}</span>`;
        }
        return value;
    },
};
