"""Petty-cash expense paid from a POS shift. Submitting it posts a Journal Entry
(expense account Dr / mode-of-payment account Cr); cancelling cancels the entry."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt


class OnePOSExpense(Document):
	def validate(self):
		if flt(self.amount) <= 0:
			frappe.throw(_("Amount must be more than zero"))
		company = frappe.db.get_value("Account", self.expense_account, "company")
		if company != self.company:
			frappe.throw(
				_("Expense account {0} does not belong to {1}").format(self.expense_account, self.company)
			)
		if not self.paid_from_account:
			self.paid_from_account = mode_of_payment_account(self.mode_of_payment, self.company)
		if not self.cost_center:
			self.cost_center = frappe.db.get_value(
				"POS Profile", self.pos_profile, "cost_center"
			) or frappe.get_cached_value("Company", self.company, "cost_center")

	def on_submit(self):
		je = frappe.new_doc("Journal Entry")
		je.flags.ignore_permissions = True
		je.voucher_type = "Cash Entry"
		je.company = self.company
		je.posting_date = self.posting_date
		je.cheque_no = self.name
		je.cheque_date = self.posting_date
		je.user_remark = _("Petty cash: {0} ({1}) · {2}").format(
			self.category, self.name, self.remarks or self.pos_opening_entry or ""
		)
		je.append(
			"accounts",
			{
				"account": self.expense_account,
				"debit_in_account_currency": flt(self.amount),
				"cost_center": self.cost_center,
			},
		)
		je.append(
			"accounts",
			{
				"account": self.paid_from_account,
				"credit_in_account_currency": flt(self.amount),
				"cost_center": self.cost_center,
			},
		)
		je.insert()
		je.submit()
		self.db_set("journal_entry", je.name)

	def on_cancel(self):
		self.ignore_linked_doctypes = ("GL Entry", "Payment Ledger Entry")
		if self.journal_entry and frappe.db.get_value("Journal Entry", self.journal_entry, "docstatus") == 1:
			je = frappe.get_doc("Journal Entry", self.journal_entry)
			je.flags.ignore_permissions = True
			je.cancel()


def mode_of_payment_account(mode_of_payment: str, company: str) -> str:
	account = frappe.db.get_value(
		"Mode of Payment Account", {"parent": mode_of_payment, "company": company}, "default_account"
	)
	if not account:
		frappe.throw(
			_("Set a default account for {0} in Mode of Payment for {1}").format(mode_of_payment, company)
		)
	return account
