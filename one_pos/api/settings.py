"""One POS Settings: read by every POS user, changed by managers."""

import frappe
from frappe import _
from frappe.utils import cint, flt

from one_pos.api.utils import get_profile, is_manager, require_access, require_manager

DOCTYPE = "One POS Settings"

# fields managers can edit from the One POS settings screen
FIELDS = {
	"theme_color": "str",
	"low_stock_threshold": "float",
	"promo_enabled": "check",
	"promo_title": "str",
	"promo_subtitle": "str",
	"promo_image": "str",
	"promo_coupon": "str",
	"show_images": "check",
	"require_customer": "check",
	"block_zero_price": "check",
	"auto_print": "check",
	"cashier_max_discount": "float",
	"receipt_logo": "str",
	"receipt_header": "str",
	"receipt_phone": "str",
	"receipt_footer": "str",
	"paper_width": "str",
	"receipt_show_address": "check",
	"receipt_show_tax_id": "check",
	"receipt_design": "str",
	"receipt_print_format": "str",
	"blind_count": "check",
	"require_opening_amount": "check",
	"difference_remarks_limit": "float",
	"manager_can_close_others": "check",
	"return_days": "int",
	"cashier_can_return": "check",
	"refund_original_mode_only": "check",
	"expense_max_cashier": "float",
	"expense_require_remarks": "check",
	"default_label_size": "str",
	"import_default_item_group": "str",
	"import_default_uom": "str",
	"auto_backup": "check",
	"backup_with_files": "check",
	"backup_keep_days": "int",
}
DESIGNS = ("builtin", "custom", "print_format")


def can_edit_template():
	"""Receipt templates run on the server with Jinja, so only a System Manager may change them."""
	return frappe.session.user == "Administrator" or "System Manager" in frappe.get_roles()


def settings():
	"""Cached settings document (defaults apply on a fresh site)."""
	return frappe.get_cached_doc(DOCTYPE)


def _as_dict(doc):
	out = {}
	for key, kind in FIELDS.items():
		v = doc.get(key)
		out[key] = cint(v) if kind in ("check", "int") else flt(v) if kind == "float" else (v or "")
	out["receipt_design"] = out["receipt_design"] or "builtin"
	out["backup_keep_days"] = out["backup_keep_days"] or 7
	out["receipt_html"] = doc.get("receipt_html") or ""
	out["can_edit_template"] = 1 if can_edit_template() else 0
	out["expense_categories"] = [
		{"category": r.category, "account": r.account} for r in doc.expense_categories
	]
	return out


@frappe.whitelist()
def get_settings():
	require_access()
	return _as_dict(settings())


@frappe.whitelist(methods=["POST"])
def save_settings(data):
	require_manager()
	data = frappe._dict(frappe.parse_json(data))
	doc = frappe.get_doc(DOCTYPE)
	for key, kind in FIELDS.items():
		if key not in data:
			continue
		v = data[key]
		doc.set(key, cint(v) if kind in ("check", "int") else flt(v) if kind == "float" else (v or None))
	if doc.receipt_design not in DESIGNS:
		frappe.throw(_("Unknown receipt design"))
	if doc.receipt_design == "print_format":
		pf = frappe.db.get_value("Print Format", doc.receipt_print_format or "", ["doc_type", "disabled"], as_dict=True)
		if not pf or pf.doc_type != "Sales Invoice" or pf.disabled:
			frappe.throw(_("Choose an enabled Print Format for Sales Invoice"))
	if "receipt_html" in data and (data.receipt_html or "") != (doc.receipt_html or ""):
		if not can_edit_template():
			frappe.throw(_("Only a System Manager can change the receipt template"), frappe.PermissionError)
		if data.receipt_html:
			from one_pos.api.receipt import check_template

			check_template(data.receipt_html)
		doc.receipt_html = data.receipt_html or None
	if doc.receipt_design == "custom" and not (doc.receipt_html or "").strip():
		frappe.throw(_("Write the receipt template first (or load the starter template)"))
	if not cint(doc.backup_keep_days):
		doc.backup_keep_days = 7
	doc.backup_keep_days = min(max(cint(doc.backup_keep_days), 1), 365)
	if "expense_categories" in data:
		doc.set("expense_categories", [])
		for row in data.expense_categories or []:
			row = frappe._dict(row)
			if (row.category or "").strip() and row.account:
				doc.append("expense_categories", {"category": row.category.strip(), "account": row.account})
	doc.flags.ignore_permissions = True
	doc.save()
	frappe.clear_document_cache(DOCTYPE, DOCTYPE)
	return _as_dict(doc)


@frappe.whitelist()
def expense_accounts(profile: str):
	"""Ledger expense accounts of the counter's company, for the categories table."""
	require_manager()
	p = get_profile(profile)
	return frappe.get_all(
		"Account",
		filters={"company": p.company, "root_type": "Expense", "is_group": 0, "disabled": 0},
		fields=["name", "account_name"],
		order_by="account_name",
	)


@frappe.whitelist(methods=["POST"])
def upload_logo(field: str = "receipt_logo"):
	"""multipart upload (field "file") of the receipt logo or the promo banner image."""
	require_manager()
	if field not in ("receipt_logo", "promo_image"):
		frappe.throw(_("Invalid field"))
	f = frappe.request.files.get("file") if frappe.request and frappe.request.files else None
	if not f:
		frappe.throw(_("No file received"))
	content = f.stream.read()
	if len(content) > 2 * 1024 * 1024:
		frappe.throw(_("Logo must be smaller than 2 MB"))
	if not (f.mimetype or "").startswith("image/"):
		frappe.throw(_("Only images are allowed"))
	file_doc = frappe.get_doc(
		{
			"doctype": "File",
			"file_name": f.filename or f"{field}.png",
			"attached_to_doctype": DOCTYPE,
			"attached_to_name": DOCTYPE,
			"attached_to_field": field,
			"is_private": 0,
			"content": content,
		}
	)
	file_doc.flags.ignore_permissions = True
	file_doc.save()
	frappe.db.set_single_value(DOCTYPE, field, file_doc.file_url)
	frappe.clear_document_cache(DOCTYPE, DOCTYPE)
	return {field: file_doc.file_url}


def public_settings():
	"""Subset sent with the POS Profile details to every user."""
	s = _as_dict(settings())
	s.pop("receipt_html", None)  # can be large; the receipt is rendered on the server
	if not is_manager():
		s["expense_categories"] = [{"category": r["category"]} for r in s["expense_categories"]]
	return s
