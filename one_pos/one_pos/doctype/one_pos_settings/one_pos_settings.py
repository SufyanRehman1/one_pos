import frappe
from frappe import _
from frappe.model.document import Document


class OnePOSSettings(Document):
	def validate(self):
		seen = set()
		for row in self.expense_categories:
			key = (row.category or "").strip().lower()
			if key in seen:
				frappe.throw(_("Expense category {0} is listed twice").format(row.category))
			seen.add(key)
			if frappe.db.get_value("Account", row.account, "is_group"):
				frappe.throw(_("{0} is a group account; pick a ledger account").format(row.account))
		if self.return_days and self.return_days < 0:
			frappe.throw(_("Return days cannot be negative"))
		if self.cashier_max_discount and not 0 <= self.cashier_max_discount <= 100:
			frappe.throw(_("Maximum discount must be between 0 and 100"))
