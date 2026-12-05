"""Receipt design: the built-in One POS receipt, or an ERPNext Print Format of Sales Invoice
chosen in One POS Settings. A Print Format receipt is rendered here and printed from an iframe."""

import frappe
from frappe import _

from one_pos.api.utils import require_manager


def render(si):
	"""HTML of the receipt, or None for the built-in one."""
	from one_pos.api.settings import settings

	s = settings()
	if s.receipt_design == "print_format" and s.receipt_print_format:
		return _print_as_admin(si, s.receipt_print_format)
	return None


def _print_as_admin(si, print_format):
	"""Render the chosen Print Format. The caller has already checked that this user may see the
	bill; the format itself (made by a System Manager) may read other records, such as the
	customer's address or ledger, that a cashier is not allowed to open, so it runs as Administrator."""
	user = frappe.session.user
	try:
		frappe.set_user("Administrator")
		return frappe.get_print("Sales Invoice", si.name, print_format=print_format, doc=si)
	finally:
		frappe.set_user(user)


@frappe.whitelist()
def render_receipt(invoice: str):
	from one_pos.api.pos import _get_pos_invoice

	return {"html": render(_get_pos_invoice(invoice))}


@frappe.whitelist()
def print_formats():
	"""Enabled Print Formats of Sales Invoice, for the settings dropdown."""
	require_manager()
	return frappe.get_all(
		"Print Format",
		filters={"doc_type": "Sales Invoice", "disabled": 0},
		pluck="name",
		order_by="name",
		ignore_permissions=True,
	)


@frappe.whitelist()
def latest_invoice():
	"""The latest POS bill, to preview a Print Format with."""
	require_manager()
	name = frappe.db.get_value("Sales Invoice", {"docstatus": 1, "is_pos": 1, "is_return": 0}, "name", order_by="creation desc")
	if not name:
		frappe.throw(_("Make one sale first; the preview uses the latest bill."))
	return name
