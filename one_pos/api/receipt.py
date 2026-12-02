"""Receipt designs: the built-in Vue receipt, a custom HTML/CSS (Jinja) template, or an ERPNext
Print Format. The last two are rendered here and printed by the browser from an iframe."""

import os

import frappe
from frappe import _
from frappe.utils import flt

from one_pos.api.utils import require_manager

STARTER = os.path.join(os.path.dirname(os.path.dirname(__file__)), "templates", "one_pos_receipt_starter.html")


def starter():
	with open(STARTER, encoding="utf-8") as f:
		return f.read()


def _address(company):
	address = frappe.db.get_value(
		"Dynamic Link",
		{"link_doctype": "Company", "link_name": company, "parenttype": "Address"},
		"parent",
	)
	if not address:
		return ""
	a = frappe.db.get_value("Address", address, ["address_line1", "city", "phone"], as_dict=True) or {}
	out = ", ".join(x for x in [a.get("address_line1"), a.get("city")] if x)
	return out + (f" | {a.get('phone')}" if a.get("phone") else "")


def _context(si):
	from one_pos.api.pos import _invoice_payload
	from one_pos.api.settings import _as_dict, settings

	s = _as_dict(settings())
	s.pop("receipt_html", None)
	symbol = frappe.get_cached_value("Currency", si.currency, "symbol") or si.currency
	symbol = symbol.replace("\u20a8", "Rs")  # thermal printer fonts rarely have the rupee sign

	def money(v):
		# same look as the app: "Rs 1,109" / "Rs 110.9"
		n = round(flt(v), 2)
		text = f"{abs(n):,.2f}".rstrip("0").rstrip(".")
		return f"{'-' if n < 0 else ''}{symbol} {text}"

	def qty(v):
		return f"{flt(v):g}"

	return {
		"doc": si,
		"inv": frappe._dict(_invoice_payload(si)),
		"company": frappe.get_cached_doc("Company", si.company),
		"settings": frappe._dict(s),
		"address": _address(si.company),
		"money": money,
		"qty": qty,
	}


def _render_custom(si, template):
	return frappe.render_template(template, _context(si))


def _render_print_format(si, print_format):
	return frappe.get_print("Sales Invoice", si.name, print_format=print_format, doc=si)


def render(si, design=None, template=None, print_format=None):
	from one_pos.api.settings import settings

	s = settings()
	design = design or s.receipt_design or "builtin"
	if design == "custom":
		return _render_custom(si, template if template is not None else (s.receipt_html or starter()))
	if design == "print_format":
		return _render_print_format(si, print_format or s.receipt_print_format)
	return None


def check_template(template):
	"""Fail early (when saving) if the template has a Jinja syntax error."""
	try:
		frappe.get_jenv().from_string(template)
	except Exception as e:
		frappe.throw(_("Receipt template has an error: {0}").format(e))


@frappe.whitelist()
def render_receipt(invoice: str):
	"""HTML of the receipt for the chosen design (None for the built-in one)."""
	from one_pos.api.pos import _get_pos_invoice

	si = _get_pos_invoice(invoice)
	return {"html": render(si)}


@frappe.whitelist()
def starter_template():
	require_manager()
	return starter()


def _sample_invoice(invoice=None):
	from one_pos.api.pos import _get_pos_invoice

	if invoice:
		return _get_pos_invoice(invoice)
	name = frappe.db.get_value(
		"Sales Invoice", {"docstatus": 1, "is_pos": 1, "is_return": 0}, "name", order_by="creation desc"
	)
	if not name:
		frappe.throw(_("Make one sale first; the preview uses the latest bill."))
	return _get_pos_invoice(name)


@frappe.whitelist(methods=["POST"])
def preview_receipt(design: str, template: str | None = None, print_format: str | None = None, invoice=None):
	"""Live preview in Settings with the latest bill. Errors are returned, not raised."""
	require_manager()
	if design == "custom":
		from one_pos.api.settings import can_edit_template

		if not can_edit_template():
			# others may preview the saved template, not run their own
			template = None
	si = _sample_invoice(invoice)
	try:
		return {"html": render(si, design=design, template=template, print_format=print_format), "invoice": si.name}
	except Exception as e:
		frappe.local.message_log = []
		return {"html": None, "error": str(e), "invoice": si.name}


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
