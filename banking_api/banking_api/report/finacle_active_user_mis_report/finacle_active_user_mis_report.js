frappe.query_reports["Finacle Active User MIS Report"] = {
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
				"Role Update",
				"Deputation & Role Update",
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
				"",
				"Deputation Period",
				"Request Date (Maker)",
				"Approval / Reject Date (Checker)",
				"Reversed / Expired Date",
			].join("\n"),
			default: "",
		},
		{
			fieldname: "from_date",
			label: __("From Date"),
			fieldtype: "Date",
			default: "",
			on_change(report) {
				sync_to_date_min(report);
				report.refresh();
			},
		},
		{
			fieldname: "to_date",
			label: __("To Date"),
			fieldtype: "Date",
			default: "",
			on_change(report) {
				const from_date = report.get_filter_value("from_date");
				const to_date = report.get_filter_value("to_date");
				if (from_date && to_date && to_date <= from_date) {
					frappe.show_alert({
						message: __("To Date must be after From Date."),
						indicator: "orange",
					});
					report.set_filter_value("to_date", "");
					return;
				}
				report.refresh();
			},
		},
	],

	onload(report) {
		report.page.wrapper.addClass("finuser-mis-report");
		if (!document.getElementById("finuser-mis-summary-style")) {
			const style = document.createElement("style");
			style.id = "finuser-mis-summary-style";
			style.textContent = `
				.finuser-mis-report .report-summary {
					padding: 10px 12px;
					gap: 10px;
				}
				.finuser-mis-report .report-summary .summary-item {
					margin: 0 8px;
					min-width: 115px;
				}
				.finuser-mis-report .report-summary .summary-label {
					font-size: 11.5px !important;
				}
				.finuser-mis-report .report-summary .summary-value {
					font-size: 18px !important;
					line-height: 1.2 !important;
				}
			`;
			document.head.appendChild(style);
		}

		// Add Clear Filters button
		let $clear_btn = report.page.add_inner_button(__("Clear Filters"), function () {
			report.filters.forEach(function (filter) {
				filter.set_input(filter.default || "");
			});
			report.refresh();
		});
		$clear_btn
			.css({
				"background-color": "#1d8dd8",
				"color": "#ffffff",
				"border-color": "#03050e",
				"font-weight": "600",
				"transition": "all 0.2s ease"
			})
			.hover(
				function () { $(this).css({ "background-color": "#1d8dd8", "color": "#ffffff" }); },
				function () { $(this).css({ "background-color": "#1d8dd8", "color": "#ffffff" }); }
			);

		// Add Download Report button (black with hover)
		let $download_btn = report.page.add_inner_button(__("Download Report"), function () {
			frappe.prompt(
				[
					{
						fieldname: "file_format",
						label: __("File Format"),
						fieldtype: "Select",
						options: "Excel\nCSV",
						default: "Excel",
						reqd: 1,
					},
				],
				(values) => {
					open_url_post(
						"/api/method/banking_api.banking_api.report.finacle_active_user_mis_report.finacle_active_user_mis_report.download_report",
						{
							filters: JSON.stringify(report.get_filter_values(true) || {}),
							file_format: values.file_format || "Excel",
						}
					);
				},
				__("Download Report"),
				__("Download")
			);
		});
		$download_btn
			.css({
				"background-color": "#111827",
				"color": "#ffffff",
				"border-color": "#111827",
				"font-weight": "600",
				"transition": "all 0.2s ease"
			})
			.hover(
				function () { $(this).css({ "background-color": "#374151", "border-color": "#374151", "color": "#ffffff" }); },
				function () { $(this).css({ "background-color": "#111827", "border-color": "#111827", "color": "#ffffff" }); }
			);

		// Hide Frappe standard Actions dropdown button
		let hide_actions_interval = setInterval(() => {
			let $actions = report.page.wrapper.find('.actions-btn-group, [data-label="Actions"]');
			if ($actions.length) {
				$actions.attr('style', 'display: none !important');
			}
		}, 50);
		setTimeout(() => clearInterval(hide_actions_interval), 2000);


		const routeOpts = frappe.route_options || {};
		if (!routeOpts.date_filter_on && report.get_filter("date_filter_on")) {
			report.get_filter("date_filter_on").set_input("");
		}
		if (!routeOpts.from_date && report.get_filter("from_date")) {
			report.get_filter("from_date").set_input("");
		}
		if (!routeOpts.to_date && report.get_filter("to_date")) {
			report.get_filter("to_date").set_input("");
		}
		sync_to_date_min(report);
	},

	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (!data) return value;

		if (column.fieldname === "request_id" && data.request_id) {
			const href = `/finuser?employee=${encodeURIComponent(data.employee || "")}&row=${encodeURIComponent(data.request_id)}`;
			return `<a href="${href}" style="font-weight:600;color:#0f766e;text-decoration:underline;">${frappe.utils.escape_html(data.request_id)}</a>`;
		}

		if (column.fieldname === "employee" && data.employee) {
			const emp = frappe.utils.escape_html(data.employee);
			return `<a href="/app/employee/${encodeURIComponent(data.employee)}">${emp}</a>`;
		}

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

		if (column.fieldname === "remaining_days" && data.remaining_days !== null && data.remaining_days !== undefined && data.remaining_days !== "") {
			const raw = String(data.remaining_days).trim();
			const numMatch = raw.match(/^(\d+)d?$/);
			const cls = numMatch
				? (Number(numMatch[1]) <= 1 ? "red" : (Number(numMatch[1]) <= 3 ? "orange" : "green"))
				: "red";
			const text = /^\d+$/.test(raw) ? `${raw}d` : raw;
			return `<span class="indicator-pill ${cls}">${frappe.utils.escape_html(text)}</span>`;
		}

		return value;
	},
};

function sync_to_date_min(report) {
	if (!report) return;
	const from_date = report.get_filter_value("from_date");
	const to_ctrl = report.get_filter("to_date");
	if (!to_ctrl) return;

	if (from_date) {
		const min_str = frappe.datetime.add_days(from_date, 1);
		const min_obj = frappe.datetime.str_to_obj(min_str);
		to_ctrl.df.min_date = min_obj;
		if (to_ctrl.datepicker) {
			to_ctrl.datepicker.update({ minDate: min_obj });
		}
		const to_date = report.get_filter_value("to_date");
		if (to_date && to_date <= from_date) {
			frappe.show_alert({
				message: __("To Date cleared because it must be after From Date."),
				indicator: "orange",
			});
			report.set_filter_value("to_date", "");
		}
	} else if (to_ctrl.df.min_date) {
		to_ctrl.df.min_date = null;
		if (to_ctrl.datepicker) {
			to_ctrl.datepicker.update({ minDate: false });
		}
	}
}
