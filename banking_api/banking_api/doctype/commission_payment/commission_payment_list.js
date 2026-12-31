frappe.listview_settings["Commission Payment"] = {
    refresh(listview) {
        if (listview.page.__commission_payment_actions_added) return;
        listview.page.__commission_payment_actions_added = true;

        const action_label = __("Actions");

        listview.page.add_inner_button(
            __("Pay Commission"),
            () => {
                const selected = listview.get_checked_items();

                if (!selected.length) {
                    frappe.msgprint(
                        __("Please select at least one Commission Payment record.")
                    );
                    return;
                }

                const paymentNames = selected
                    .map((row) => row.name)
                    .filter(Boolean);

                if (!paymentNames.length) {
                    frappe.msgprint(
                        __("Unable to identify selected Commission Payment records.")
                    );
                    return;
                }

                frappe.confirm(
                    __(
                        "Initiate Finacle payment for {0} selected Commission Payment record(s)?",
                        [paymentNames.length]
                    ),
                    () => {
                        frappe.call({
                            method: "banking_api.banking_api.doctype.commission_payment.commission_payment.run_bulk_commission_payment",
                            args: {
                                payment_names: paymentNames
                            },
                            freeze: true,
                            freeze_message: __(
                                "Processing selected Commission Payments..."
                            ),
                            callback(r) {
                                const data = r.message || {};

                                frappe.msgprint({
                                    title: __("Bulk Commission Payment Result"),
                                    indicator:
                                        data.status === "success"
                                            ? "green"
                                            : "orange",
                                    message: `
                                        <div>
                                            <p><b>Processed:</b> ${data.processed_count || 0}</p>
                                            <p><b>Success:</b> ${data.success_count || 0}</p>
                                            <p><b>Failed:</b> ${data.failed_count || 0}</p>
                                            <p><b>Skipped:</b> ${data.skipped_count || 0}</p>
                                        </div>
                                    `
                                });

                                listview.refresh();
                            }
                        });
                    }
                );
            },
            action_label
        );

        listview.page.add_inner_button(
            __("Verify Accounts"),
            () => {
                frappe.confirm(
                    __("Verify accounts for all Pending and Due Commission Payment records?"),
                    () => {
                        frappe.call({
                            method: "banking_api.banking_api.doctype.commission_payment.commission_payment.verify_commission_payment_accounts",
                            freeze: true,
                            freeze_message: __("Verifying accounts..."),
                            callback(r) {
                                const data = r.message || {};
                                frappe.msgprint({
                                    title: __("Account Verification Complete"),
                                    indicator: "green",
                                    message: `
                                        <div>
                                            <p><b>Checked:</b> ${data.checked || 0}</p>
                                            <p><b>Held:</b> ${data.held || 0}</p>
                                        </div>
                                    `
                                });
                                listview.refresh();
                            }
                        });
                    }
                );
            },
            action_label
        );

        listview.page.add_inner_button(
            __("Hold Commission Payment"),
            () => {
                const d = new frappe.ui.Dialog({
                    title: __("Hold Commission Payment"),
                    fields: [
                        {
                            fieldtype: "HTML",
                            fieldname: "template_html",
                            options: `
                                <div style="margin-bottom: 10px;">
                                    <button type="button" class="btn btn-default btn-sm" id="btn-download-hold-template">
                                        ${__("Download Excel Format")}
                                    </button>
                                </div>
                            `
                        },
                        {
                            fieldtype: "Attach",
                            fieldname: "excel_file",
                            label: __("Upload Excel File (.xlsx)"),
                            reqd: 1
                        }
                    ],
                    primary_action_label: __("Proceed"),
                    primary_action(values) {
                        if (!values.excel_file) {
                            frappe.msgprint(__("Please upload an Excel file."));
                            return;
                        }
                        frappe.confirm(
                            __("Are you sure you want to update Payment Status to Hold for matching Commission Payment records?"),
                            () => {
                                frappe.call({
                                    method: "banking_api.banking_api.doctype.commission_payment.commission_payment.bulk_hold_commission_payments",
                                    args: { file_url: values.excel_file },
                                    freeze: true,
                                    freeze_message: __("Processing Excel and updating records..."),
                                    callback(r) {
                                        const data = r.message || {};
                                        d.hide();
                                        let notFoundHtml = "";
                                        if (data.not_found_rows && data.not_found_rows.length) {
                                            notFoundHtml = `<p><b>Not Matched Rows:</b> ${data.not_found_rows.join(", ")}</p>`;
                                        }
                                        let skippedPaidHtml = "";
                                        if (data.skipped_paid_rows && data.skipped_paid_rows.length) {
                                            skippedPaidHtml = `<p><b>Skipped (Already Paid) Rows:</b> ${data.skipped_paid_rows.join(", ")}</p>`;
                                        }
                                        frappe.msgprint({
                                            title: __("Hold Commission Payment Result"),
                                            indicator: "green",
                                            message: `
                                                <div>
                                                    <p><b>Total Rows:</b> ${data.total_rows || 0}</p>
                                                    <p><b>Updated to Hold:</b> ${data.updated_count || 0}</p>
                                                    <p><b>Skipped (Already Paid):</b> ${data.skipped_paid_count || 0}</p>
                                                    <p><b>Not Matched:</b> ${data.not_found_count || 0}</p>
                                                    ${skippedPaidHtml}
                                                    ${notFoundHtml}
                                                </div>
                                            `
                                        });
                                        listview.refresh();
                                    }
                                });
                            }
                        );
                    }
                });

                d.show();
                d.$wrapper.find("#btn-download-hold-template").on("click", () => {
                    window.open(
                        "/api/method/banking_api.banking_api.doctype.commission_payment.commission_payment.download_commission_hold_template"
                    );
                });
            },
            action_label
        );
    }
};