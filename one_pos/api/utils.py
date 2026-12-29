"""Shared helpers: role checks, POS Profile access, price helpers.

Security model
--------------
Every whitelisted method checks One POS roles first and the user's access to
the POS Profile:

* Cashier: billing, own shift, own sales. No cost, profit, reports or settings.
* Manager: everything in One POS, plus users (Cashier / Executive only).
* Executive: view-only dashboards and reports.
 After those checks the documents are
created with ignore_permissions, so a cashier only needs the "One POS Cashier"
role and does not need full desk permissions on Sales Invoice, Stock Entry etc.
"""

from contextlib import contextmanager

import frappe
from frappe import _
from frappe.utils import cint, flt, nowdate

MANAGER = "One POS Manager"
CASHIER = "One POS Cashier"
EXECUTIVE = "One POS Executive"
ADMIN_ROLES = {"System Manager"}
MANAGER_ROLES = {MANAGER} | ADMIN_ROLES
CASHIER_ROLES = {CASHIER}
EXECUTIVE_ROLES = {EXECUTIVE}
ALL_ROLES = MANAGER_ROLES | CASHIER_ROLES | EXECUTIVE_ROLES


def _roles(user=None):
	return set(frappe.get_roles(user or frappe.session.user))


def is_admin(user=None) -> bool:
	return bool(_roles(user) & ADMIN_ROLES)


def is_manager(user=None) -> bool:
	return bool(_roles(user) & MANAGER_ROLES)


def can_sell(user=None) -> bool:
	"""Cashiers and managers bill. Executives are view-only."""
	return bool(_roles(user) & (MANAGER_ROLES | CASHIER_ROLES))


def can_view_reports(user=None) -> bool:
	return bool(_roles(user) & (MANAGER_ROLES | EXECUTIVE_ROLES))


def is_executive(user=None) -> bool:
	"""View-only user: has the Executive role and cannot sell."""
	return bool(_roles(user) & EXECUTIVE_ROLES) and not can_sell(user)


def user_role(user=None) -> str | None:
	"""The role the One POS screens are built for: manager, cashier or executive."""
	roles = _roles(user)
	if roles & MANAGER_ROLES:
		return "manager"
	if roles & CASHIER_ROLES:
		return "cashier"
	if roles & EXECUTIVE_ROLES:
		return "executive"
	return None


def has_pos_access(user=None) -> bool:
	if (user or frappe.session.user) == "Guest":
		return False
	return bool(_roles(user) & ALL_ROLES)


def require_app():
	"""Any One POS user (cashier, manager or executive)."""
	if not has_pos_access():
		frappe.throw(_("You don't have access to One POS"), frappe.PermissionError)


def require_access():
	"""A user who may bill and run shifts (cashier or manager)."""
	require_app()
	if not can_sell():
		frappe.throw(_("Your account has view-only access. Billing needs a Cashier or Manager account."), frappe.PermissionError)


def require_viewer():
	"""Dashboards and reports: managers and executives."""
	require_app()
	if not can_view_reports():
		frappe.throw(_("Only a Manager or Executive can see reports"), frappe.PermissionError)


def require_manager():
	require_app()
	if not is_manager():
		frappe.throw(_("Only a One POS Manager can do this"), frappe.PermissionError)


# Screens a manager can open to cashiers (One POS Settings → Cashier access; all on by default)
CASHIER_FEATURES = {
	"items": "Items",
	"stock": "Stock",
	"purchase": "Purchase",
	"pricing": "Pricing",
	"labels": "Barcode labels",
}
COST_FIELDS = ("buying_rate", "valuation_rate", "last_purchase_rate", "margin_percent", "stock_value", "incoming_rate", "value")


def _cashier_setting(feature: str) -> bool:
	field = f"cashier_can_{feature}"
	row = frappe.db.sql("select value from tabSingles where doctype='One POS Settings' and field=%s", field)
	return True if not row or row[0][0] in (None, "") else bool(cint(row[0][0]))


# everything a cashier's access covers: the extra screens plus billing permissions
ACCESS_KEYS = tuple(CASHIER_FEATURES) + ("return", "discount", "expense")


def _single(field):
	row = frappe.db.sql("select value from tabSingles where doctype='One POS Settings' and field=%s", field)
	return None if not row else row[0][0]


def user_access(user=None) -> dict:
	"""What this user may do. Managers: everything. Cashiers: their own access row
	(Settings → Users), or the shop defaults (Settings → Cashier defaults) if none."""
	user = user or frappe.session.user
	if is_manager(user):
		return {**{k: True for k in ACCESS_KEYS}, "max_discount": 0}
	if not _roles(user) & CASHIER_ROLES:
		return {**{k: False for k in ACCESS_KEYS}, "max_discount": 0}
	row = None
	if frappe.db.table_exists("One POS User Access"):
		row = frappe.db.get_value(
			"One POS User Access",
			{"user": user},
			[f"can_{k}" for k in ACCESS_KEYS] + ["max_discount"],
			as_dict=True,
		)
	if row:
		out = {k: bool(cint(row[f"can_{k}"])) for k in ACCESS_KEYS}
		out["max_discount"] = flt(row.max_discount) or flt(_single("cashier_max_discount"))
		return out
	ret = _single("cashier_can_return")
	return {
		**{f: _cashier_setting(f) for f in CASHIER_FEATURES},
		"return": True if ret in (None, "") else bool(cint(ret)),
		"discount": True,
		"expense": True,
		"max_discount": flt(_single("cashier_max_discount")),
	}


def has_own_access(user) -> bool:
	return bool(frappe.db.table_exists("One POS User Access") and frappe.db.exists("One POS User Access", {"user": user}))


def cashier_features(user=None) -> list[str]:
	"""Extra screens this user may open: all for managers, the allowed ones for cashiers."""
	if not is_manager(user) and not _roles(user) & CASHIER_ROLES:
		return []
	access = user_access(user)
	return [f for f in CASHIER_FEATURES if access[f]]


def require_feature(*features):
	"""Manager, or a cashier the manager allowed one of these screens."""
	require_access()
	if is_manager():
		return
	allowed = cashier_features()
	if not any(f in allowed for f in features):
		label = " / ".join(_(CASHIER_FEATURES[f]) for f in features)
		frappe.throw(_("Your manager has not turned on {0} for cashiers").format(label), frappe.PermissionError)


def can_see_cost(user=None) -> bool:
	"""Buying price, valuation, margin and stock value: managers only. Cashiers may type a
	buying price when they add an item or a purchase, but never see the stored figures."""
	return is_manager(user)


def hide_cost(rows):
	"""Drop cost figures from a dict or a list of dicts for users who may not see them."""
	if can_see_cost():
		return rows
	for r in rows if isinstance(rows, list) else [rows]:
		for f in COST_FIELDS:
			if f in r:
				r[f] = None
	return rows


def allowed_profiles(user=None) -> list[str]:
	"""POS Profiles the user may use. Managers and executives see every enabled profile."""
	user = user or frappe.session.user
	if is_manager(user) or is_executive(user):
		return frappe.get_all("POS Profile", filters={"disabled": 0}, pluck="name", order_by="name")
	return frappe.get_all(
		"POS Profile User",
		filters={"user": user, "parenttype": "POS Profile"},
		pluck="parent",
		distinct=True,
	)


def get_profile(name: str, view: bool = False):
	"""Return the POS Profile doc after checking the user may use it.

	By default the user must be able to bill. view=True also lets executives
	read a profile (dashboards and reports never change anything)."""
	if view:
		require_app()
	else:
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


@contextmanager
def as_administrator():
	"""Run a block as Administrator, then give the request back to the real user exactly as it was.

	Only for steps the caller has already checked (a receipt the user may print, a bill
	they may return). frappe.set_user alone also replaces the session id and wipes the
	session data (CSRF token) and form_dict, which would spoil the user's own session."""
	local = frappe.local
	session = local.session
	saved = {k: session.get(k) for k in ("user", "sid", "data")}
	form_dict = local.form_dict
	try:
		frappe.set_user("Administrator")
		yield
	finally:
		session.user = saved["user"]
		session.sid = saved["sid"]
		session.data = saved["data"]
		local.form_dict = form_dict
		local.cache = {}
		local.role_permissions = {}
		local.user_perms = None
		local.new_doc_templates = {}
		local.jenv_restricted = None
		local.jenv_unrestricted = None
