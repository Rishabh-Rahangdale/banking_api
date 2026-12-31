import frappe
from frappe import _
from frappe.model.document import Document


class IncentivePayout(Document):
	def validate(self):
		if self.approval_status == "Rejected" and not self.rejection_reason:
			frappe.throw(_("Rejection Reason is mandatory when status is Rejected."))
