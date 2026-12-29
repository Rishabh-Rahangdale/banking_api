// Copyright (c) 2026, Talib Sheikh and contributors
// For license information, please see license.txt

frappe.ui.form.on("Sahayog Journal Entry", {
	refresh(frm) {
		if (frm.is_new()) return;

		lock_succeeded_sje(frm);

		const canReconcile =
			frappe.user_roles.includes("System Manager") ||
			frappe.user_roles.includes("Commission Request Checker") ||
			frappe.user_roles.includes("Commission Admin User");

		if (canReconcile && frm.doc.transaction_status === "Reconciliation Required") {
			frm.add_custom_button(__("Reconcile Batch"), () => {
				frappe.prompt(
					[
						{
							fieldname: "batch_number",
							fieldtype: "Int",
							label: __("API Batch Number"),
							reqd: 1,
							default: 1,
						},
						{
							fieldname: "resolution_status",
							fieldtype: "Select",
							label: __("Verified Finacle Status"),
							options: "Success\nFailed",
							reqd: 1,
						},
						{
							fieldname: "finacle_transaction_id",
							fieldtype: "Data",
							label: __("Finacle Transaction ID"),
							depends_on: "eval:doc.resolution_status=='Success'",
						},
						{
							fieldname: "remarks",
							fieldtype: "Small Text",
							label: __("Reconciliation Remarks"),
							reqd: 1,
						},
					],
					(values) => {
						frappe.call({
							method: "banking_api.banking_api.doctype.commission_request.commission_sje_service.reconcile_sje_batch",
							args: {
								sje_name: frm.doc.name,
								batch_number: values.batch_number,
								resolution_status: values.resolution_status,
								finacle_transaction_id: values.finacle_transaction_id,
								remarks: values.remarks,
							},
							freeze: true,
							callback() {
								frm.reload_doc();
							},
						});
					},
					__("Reconcile Finacle Batch"),
					__("Confirm")
				);
			}).addClass("btn-warning");
		}
	},
});

function is_sje_succeeded(doc) {
	if (!doc || !doc.commission_request) return false;
	if (doc.transaction_status !== "Success") return false;
	if (doc.finacle_status !== "Success") return false;
	if (!doc.finacle_transaction_id) return false;
	if (!cint(doc.execution_completed)) return false;
	if (!doc.completed_on) return false;

	const logs = doc.execution_logs || [];
	return logs.some(
		(row) =>
			row.execution_status === "Success" &&
			row.finacle_transaction_id &&
			row.response_code === "SUCCESS" &&
			row.response_datetime &&
			row.finacle_transaction_id === doc.finacle_transaction_id
	);
}

function lock_succeeded_sje(frm) {
	if (!is_sje_succeeded(frm.doc)) return;

	frm.disable_save();
	(frm.meta.fields || []).forEach((df) => {
		if (df.fieldname) {
			frm.set_df_property(df.fieldname, "read_only", 1);
		}
	});
	Object.keys(frm.fields_dict || {}).forEach((fieldname) => {
		const field = frm.fields_dict[fieldname];
		if (field && field.grid) {
			field.grid.cannot_add_rows = true;
			field.grid.cannot_delete_rows = true;
			(field.grid.docfields || []).forEach((df) => {
				if (df.fieldname) {
					field.grid.update_docfield_property(df.fieldname, "read_only", 1);
				}
			});
			field.grid.refresh();
		}
	});
}
