import json

import frappe
from frappe import _
from frappe.model.document import Document


class IncentivePolicy(Document):
	def validate(self):
		self._validate_dates()
		self._validate_product_gl_map()

	def _validate_dates(self):
		if self.effective_to and self.effective_from and self.effective_to < self.effective_from:
			frappe.throw(_("Effective To cannot be before Effective From."))

	def _validate_product_gl_map(self):
		if not self.product_gl_map_json:
			return
		try:
			parsed = json.loads(self.product_gl_map_json)
		except json.JSONDecodeError as exc:
			frappe.throw(_("Invalid JSON in Product GL Map: {0}").format(exc))
		if not isinstance(parsed, dict):
			frappe.throw(_("Product GL Map (JSON) must be a JSON object."))
