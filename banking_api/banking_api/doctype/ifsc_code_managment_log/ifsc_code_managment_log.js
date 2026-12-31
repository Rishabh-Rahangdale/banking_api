// Copyright (c) 2026, Talib Sheikh and contributors
// For license information, please see license.txt

frappe.ui.form.on("IFSC Code Managment Log", {
    refresh(frm) {
        if (frm.doc.docstatus === 1) {
            frm.page.wrapper
                .find('button[data-label="Cancel"]')
                .hide();
        }
    },
});
