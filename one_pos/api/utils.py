"""Shared helpers: role checks, POS Profile access, price helpers.

Security model
--------------
Every whitelisted method checks One POS roles first (cashier / manager) and
the user's access to the POS Profile. After those checks the documents are
created with ignore_permissions, so a cashier only needs the "One POS Cashier"
role and does not need full desk permissions on Sales Invoice, Stock Entry etc.
"""

import frappe
from frappe import _
from frappe.utils import cint, flt, nowdate

MANAGER_ROLES = {"One POS Manager", "System Manager"}
CASHIER_ROLES = {"One POS Cashier"}


def _roles(user=None):
	return set(frappe.get_roles(user or frappe.session.user))


def is_manager(user=None) -> bool:
	return bool(_roles(user) & MANAGER_ROLES)


def has_pos_access(user=None) -> bool:
	if (user or frappe.session.user) == "Guest":
		return False
	return bool(_roles(user) & (MANAGER_ROLES | CASHIER_ROLES))


def require_access():
	if not has_pos_access():
		frappe.throw(_("You don't have access to One POS"), frappe.PermissionError)


def require_manager():
	require_access()
	if not is_manager():
		frappe.throw(_("Only a One POS Manager can do this"), frappe.PermissionError)


def allowed_profiles(user=None) -> list[str]:
	"""POS Profiles the user may use. Managers see every enabled profile."""
	user = user or frappe.session.user
	if is_manager(user):
		return frappe.get_all("POS Profile", filters={"disabled": 0}, pluck="name", order_by="name")
	return frappe.get_all(
		"POS Profile User",
		filters={"user": user, "parenttype": "POS Profile"},
		pluck="parent",
		distinct=True,
	)


def get_profile(name: str):
	"""Return the POS Profile doc after checking the user may use it."""
	require_access()
	if not name or name not in allowed_profiles():
		frappe.throw(_("You are not allowed to use POS Profile {0}").format(name), frappe.PermissionError)
	return frappe.get_cached_doc("POS Profile", name)


def buying_price_list() -> str | None:
	return frappe.db.get_single_value("Buying Settings", "buying_price_list") or (
		"Standard Buying" if frappe.db.exists("Price List", "Standard Buying") else None
	)


def get_price(item_code: str, price_list: str | None) -> float:
	"""Generic (non customer/supplier specific) price that is valid today."""
	if not price_list:
		return 0.0
	today = nowdate()
	ip = frappe.qb.DocType("Item Price")
	rows = (
		frappe.qb.from_(ip)
		.select(ip.price_list_rate)
		.where(
			(ip.item_code == item_code)
			& (ip.price_list == price_list)
			& ((ip.customer.isnull()) | (ip.customer == ""))
			& ((ip.supplier.isnull()) | (ip.supplier == ""))
			& ((ip.valid_from.isnull()) | (ip.valid_from <= today))
			& ((ip.valid_upto.isnull()) | (ip.valid_upto >= today))
		)
		.orderby(ip.valid_from, order=frappe.qb.desc)
		.limit(1)
	).run()
	if rows:
		return flt(rows[0][0])
	# ERPNext falls back to the template's price for an item variant
	template = frappe.get_cached_value("Item", item_code, "variant_of")
	return get_price(template, price_list) if template else 0.0


def set_price(item_code: str, price_list: str, rate) -> str | None:
	"""Create or update the generic Item Price for an item in a price list."""
	if not price_list or rate in (None, ""):
		return None
	rate = flt(rate)
	existing = frappe.get_all(
		"Item Price",
		filters={
			"item_code": item_code,
			"price_list": price_list,
			"customer": ["is", "not set"],
			"supplier": ["is", "not set"],
		},
		pluck="name",
		order_by="valid_from desc",
		limit=1,
	)
	if existing:
		doc = frappe.get_doc("Item Price", existing[0])
		if flt(doc.price_list_rate) == rate:
			return doc.name
		doc.price_list_rate = rate
		doc.flags.ignore_permissions = True
		doc.save()
		return doc.name
	doc = frappe.get_doc(
		{
			"doctype": "Item Price",
			"item_code": item_code,
			"price_list": price_list,
			"price_list_rate": rate,
		}
	)
	doc.flags.ignore_permissions = True
	doc.insert()
	return doc.name


def mode_of_payment_account(mode_of_payment: str, company: str) -> str | None:
	return frappe.db.get_value(
		"Mode of Payment Account",
		{"parent": mode_of_payment, "company": company},
		"default_account",
	)


def paginate(start, page_length, default=50, maximum=500):
	start = max(cint(start), 0)
	page_length = cint(page_length) or default
	return start, min(max(page_length, 1), maximum)


def like(text: str | None) -> str:
	return f"%{(text or '').strip()}%"


def item_group_children(item_group: str | None) -> list[str] | None:
	"""Item group plus all its descendants (None = no filter)."""
	if not item_group:
		return None
	lft, rgt = frappe.db.get_value("Item Group", item_group, ["lft", "rgt"]) or (None, None)
	if lft is None:
		return [item_group]
	return frappe.get_all("Item Group", filters={"lft": [">=", lft], "rgt": ["<=", rgt]}, pluck="name")


def company_warehouses(company: str) -> list[str]:
	return frappe.get_all("Warehouse", filters={"company": company, "is_group": 0}, pluck="name")


def check_stock(lines):
	"""Stop early with a clear message when items are short in stock.

	lines: dicts with item_code, item_name, warehouse and qty (in stock units). Lines of the
	same item and warehouse are added together. Skipped when negative stock is allowed.
	ERPNext would refuse anyway, but its message only says how much is missing."""
	if cint(frappe.db.get_single_value("Stock Settings", "allow_negative_stock")):
		return
	need = {}
	for d in lines:
		d = frappe._dict(d)
		if not d.item_code or not d.warehouse or flt(d.qty) <= 0:
			continue
		if not cint(frappe.get_cached_value("Item", d.item_code, "is_stock_item")):
			continue
		key = (d.item_code, d.warehouse)
		row = need.setdefault(key, {"name": d.item_name or d.item_code, "qty": 0})
		row["qty"] += flt(d.qty)
	short = []
	for (item_code, warehouse), row in need.items():
		have = flt(frappe.db.get_value("Bin", {"item_code": item_code, "warehouse": warehouse}, "actual_qty"))
		if row["qty"] > have + 1e-9:
			uom = frappe.get_cached_value("Item", item_code, "stock_uom") or ""
			short.append((row["name"], have, row["qty"], uom, warehouse))
	if not short:
		return

	def n(v):
		return f"{flt(v):g}"

	if len(short) == 1:
		name, have, qty, uom, wh = short[0]
		msg = (
			_("Not enough stock: {0} has only {1} {2} left in {3}, but {4} are needed.").format(
				name, n(max(have, 0)), uom, wh, n(qty)
			)
			if have > 0
			else _("Out of stock: {0} has no stock left in {1}.").format(name, wh)
		)
	else:
		parts = [
			_("{0} (only {1} left, {2} needed)").format(name, n(max(have, 0)), n(qty))
			for name, have, qty, _uom, _wh in short[:5]
		]
		more = _(" and {0} more").format(len(short) - 5) if len(short) > 5 else ""
		msg = _("Not enough stock for {0} items: {1}{2}.").format(len(short), "; ".join(parts), more)
	frappe.throw(msg, title=_("Not enough stock"))


def invoice_stock_lines(si):
	return [
		{
			"item_code": d.item_code,
			"item_name": d.item_name,
			"warehouse": d.warehouse or si.set_warehouse,
			"qty": flt(d.qty) * (flt(d.conversion_factor) or 1),
		}
		for d in si.items
	]
