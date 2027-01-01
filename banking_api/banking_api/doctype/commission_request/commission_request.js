// Copyright (c) 2026, Talib Sheikh and contributors
// For license information, please see license.txt

// frappe.ui.form.on("Commission Request", {
// 	refresh(frm) {

// 	},
// });


frappe.ui.form.on("Commission Request", {
    refresh(frm) {
        set_user_descriptions(frm);
        render_sje_controls(frm);
        render_sje_progress(frm);
        lock_completed_request(frm);
    },

    maker_user_id(frm) {
        set_user_descriptions(frm);
    },

    checker_user_id(frm) {
        set_user_descriptions(frm);
    },

    commission_date(frm) {
        if (frm.doc.commission_date) {
            const d = frappe.datetime.str_to_obj(frm.doc.commission_date);
            const nextMonthFirst = new Date(d.getFullYear(), d.getMonth() + 1, 1);
            frm.set_value("due_date", frappe.datetime.obj_to_str(nextMonthFirst));
        } else {
            frm.set_value("due_date", null);
        }
    }
});

function render_sje_controls(frm) {
    if (frm.is_new()) return;

    const status = frm.doc.execution_status;
    if (status) {
        const colorMap = {
            "Completed": "green",
            "Processing": "blue",
            "Pending": "orange",
            "Partially Completed": "orange",
            "Failed": "red",
            "Reconciliation Required": "red",
        };
        if (colorMap[status]) {
            frm.dashboard.set_headline_alert(
                __("SJE Execution Status: {0}", [status]),
                colorMap[status]
            );
        }
    }

    const canExecute =
        frappe.user_roles.includes("System Manager") ||
        frappe.user_roles.includes("Commission Request Checker") ||
        frappe.user_roles.includes("Commission Admin User");

    if (
        canExecute &&
        frm.doc.workflow_state === "Approved" &&
        frm.doc.docstatus === 1 &&
        ["Not Started", "Pending", "Failed", "Partially Completed"].includes(status)
    ) {
        frm.add_custom_button(__("Retry / Execute SJE"), () => {
            frappe.confirm(
                __("Execute or resume Finacle Sahayog Journal Entry processing for {0}?", [frm.doc.name]),
                () => {
                    frappe.msgprint({
                        title: __("Retry SJE Execution Started"),
                        message: __("Sahayog Journal Entry retry execution has started in the background. You can continue your work."),
                        indicator: "blue",
                    });
                    frappe.call({
                        method: "banking_api.banking_api.doctype.commission_request.commission_sje_service.retry_commission_request_sje",
                        args: { commission_request_name: frm.doc.name },
                        callback(r) {
                            const data = r.message || {};
                            frappe.msgprint({
                                title: __("SJE Execution Result"),
                                message: data.message || __("Processing completed."),
                                indicator: data.status === "SUCCESS" ? "green" : "orange",
                            });
                            frm.reload_doc();
                        },
                    });
                }
            );
        }).addClass("btn-primary");
    }

    if (
        canExecute &&
        frm.doc.workflow_state === "Approved" &&
        frm.doc.docstatus === 1 &&
        ["Pending", "Processing", "In Progress"].includes(status)
    ) {
        if (!frm._realtime_bound) {
            frm._realtime_bound = true;
            frappe.realtime.on("commission_request_updated", (data) => {
                if (data && data.name === frm.doc.name) {
                    frm.reload_doc();
                }
            });
        }
        frm.add_custom_button(__("Stop Execution"), () => {
            frappe.confirm(
                __("Stop remaining Ready SJE executions for {0}? Any SJE currently Processing will finish.", [frm.doc.name]),
                () => {
                    frappe.call({
                        method: "banking_api.banking_api.doctype.commission_request.commission_sje_service.stop_commission_request_sje",
                        args: { commission_request_name: frm.doc.name },
                        freeze: true,
                        freeze_message: __("Stopping SJE execution..."),
                        callback(r) {
                            const data = r.message || {};
                            frappe.msgprint({
                                title: __("Stop Execution"),
                                message: data.message || __("Execution stopped."),
                                indicator: "orange",
                            });
                            frm.reload_doc();
                        },
                    });
                }
            );
        }).addClass("btn-danger");
    }
}

function set_user_descriptions(frm) {

    // Maker User Description
    if (frm.doc.maker_user_id) {

        frappe.db.get_value(
            "User",
            {
                username: frm.doc.maker_user_id
            },
            "full_name"
        ).then(r => {

            let full_name = r.message?.full_name;

            if (full_name) {
                frm.set_df_property(
                    "maker_user_id",
                    "description",
                    full_name
                );
            }
        });
    }

    // Checker User Description
    if (frm.doc.checker_user_id) {

        frappe.db.get_value(
            "User",
            {
                username: frm.doc.checker_user_id
            },
            "full_name"
        ).then(r => {

            let full_name = r.message?.full_name;

            if (full_name) {
                frm.set_df_property(
                    "checker_user_id",
                    "description",
                    full_name
                );
            }
        });
    }
}

function lock_completed_request(frm) {
    if (frm.is_new()) return;
    if (frm.doc.workflow_state === "Approved" && frm.doc.execution_status === "Completed") {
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
}

function render_sje_progress(frm) {
    const field = frm.get_field("sje_progress");
    if (!field || !field.$wrapper) return;

    if (frm._sje_progress_timer) {
        clearInterval(frm._sje_progress_timer);
        frm._sje_progress_timer = null;
    }

    if (frm.is_new()) {
        field.$wrapper.html("");
        return;
    }

    const load = () => {
        frappe.call({
            method: "frappe.client.get_list",
            args: {
                doctype: "Sahayog Journal Entry",
                filters: { commission_request: frm.doc.name },
                fields: ["name", "docstatus", "transaction_type", "transaction_status", "creation", "modified"],
                order_by: "creation asc",
                limit_page_length: 500
            },
            callback(r) {
                const entries = (r && r.message) || [];
                if (!entries.length) {
                    field.$wrapper.html('<div class="text-muted small">No Sahayog Journal Entry records linked yet.</div>');
                    return;
                }

                const css = `
                    <style>
                        .sje-pb-wrap { margin: 8px 0; display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
                        .sje-pb-box { border: 1px solid #d1d8dd; border-radius: 8px; padding: 12px 14px; background: #fff; }
                        .sje-pb-head { display: flex; justify-content: space-between; font-size: 16px; font-weight: 600; margin-bottom: 6px; color: #212529; }
                        .sje-pb-track { width: 100%; height: 10px; background: #e9ecef; border-radius: 999px; overflow: hidden; }
                        .sje-pb-fill { height: 100%; background: linear-gradient(45deg, #1a73e8 25%, #4285f4 25%, #4285f4 50%, #1a73e8 50%, #1a73e8 75%, #4285f4 75%, #4285f4); background-size: 24px 24px; animation: sje-pb-move 1s linear infinite; transition: width 0.3s ease; }
                        .sje-pb-fill.done { background: #28a745; animation: none; }
                        .sje-pb-fill.failed { background: #dc3545; animation: none; }
                        @keyframes sje-pb-move { 0% { background-position: 0 0; } 100% { background-position: 24px 0; } }
                    </style>
                `;

                const renderBar = (label, list, expectedTotal) => {
                    const total = Math.max(expectedTotal || 0, list.length);
                    const done = list.filter((e) => ["Success", "Completed"].includes(e.transaction_status)).length;
                    const failed = list.filter((e) => ["Failed", "Failure"].includes(e.transaction_status)).length;
                    const pct = total ? Math.round((done / total) * 100) : 0;
                    const fillCls = failed ? "failed" : total && done === total ? "done" : "";
                    return `
                        <div class="sje-pb-box">
                            <div class="sje-pb-head">
                                <span>${label}</span>
                                <span>${done} / ${total} (${pct}%)</span>
                            </div>
                            <div class="sje-pb-track">
                                <div class="sje-pb-fill ${fillCls}" style="width: ${pct}%"></div>
                            </div>
                        </div>
                    `;
                };

                const sjeDetails = frm.doc.sje_details || [];
                const expectedGl = sjeDetails.filter((d) => d.transaction_stage === "GL Distribution").length;
                const expectedAgent = sjeDetails.filter((d) => d.transaction_stage === "SOL Agent Payment").length;
                const glEntries = entries.filter((e) => e.transaction_type === "GL Distribution");
                const agentEntries = entries.filter((e) => e.transaction_type === "SOL Agent Payment");
                const html = renderBar("GL Distribution", glEntries, expectedGl) + renderBar("SOL Agent Payment", agentEntries, expectedAgent);

                field.$wrapper.html(css + `<div class="sje-pb-wrap">${html}</div>`);
            }
        });
    };

    load();
    if (!["Completed", "Failed"].includes(frm.doc.execution_status)) {
        frm._sje_progress_timer = setInterval(load, 5000);
    }
}
