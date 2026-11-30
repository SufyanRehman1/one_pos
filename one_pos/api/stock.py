"""Stock: balances, adjustments (Stock Reconciliation), transfers and item history."""

import frappe
from frappe import _
from frappe.utils import cint, flt, nowdate

from one_pos.api.utils import (
	company_warehouses,
	get_profile,
	is_manager,
	item_group_children,
	like,
	paginate,
	require_manager,
)


@frappe.whitelist()
def get_warehouses(profile: str):
	p = get_profile(profile)
	return company_warehouses(p.company)


@frappe.whitelist()
def stock_balance(
	profile: str,
	warehouse: str | None = None,
	search: str | None = None,
	item_group: str | None = None,
	low_only=0,
	start=0,
	page_length=50,
):
	"""Bin-based stock balance. Cashiers can view the POS warehouse only."""
	p = get_profile(profile)
	if not is_manager():
		warehouse = p.warehouse
	start, page_length = paginate(start, page_length)
	warehouses = [warehouse] if warehouse else company_warehouses(p.company)
	if not warehouses:
		return []

	conditions = ""
	values = {"warehouses": tuple(warehouses), "start": start, "page_length": page_length}
	if search:
		conditions += " and (i.name like %(search)s or i.item_name like %(search)s)"
		values["search"] = like(search)
	groups = item_group_children(item_group)
	if groups:
		conditions += " and i.item_group in %(groups)s"
		values["groups"] = tuple(groups)

	reorder = """coalesce((select r.warehouse_reorder_level from `tabItem Reorder` r
		where r.parent = i.name and r.warehouse = b.warehouse limit 1), 0)"""
	if cint(low_only):
		conditions += f" and b.actual_qty <= greatest({reorder}, 0)"

	return frappe.db.sql(
		f"""
		select i.name as item_code, i.item_name, i.item_group, i.stock_uom, b.warehouse,
			b.actual_qty, b.reserved_qty, b.ordered_qty, b.projected_qty,
			b.valuation_rate, b.stock_value, {reorder} as reorder_level
		from `tabBin` b
		join `tabItem` i on i.name = b.item_code
		where b.warehouse in %(warehouses)s and i.disabled = 0 {conditions}
		order by b.actual_qty asc, i.item_name
		limit %(page_length)s offset %(start)s
		""",
		values,
		as_dict=True,
	)


@frappe.whitelist()
def stock_summary(profile: str, warehouse: str | None = None):
	require_manager()
	p = get_profile(profile)
	warehouses = [warehouse] if warehouse else company_warehouses(p.company)
	if not warehouses:
		return {"items": 0, "qty": 0, "value": 0, "out_of_stock": 0}
	row = frappe.db.sql(
		"""select count(distinct b.item_code) as items, sum(b.actual_qty) as qty, sum(b.stock_value) as value,
			sum(case when b.actual_qty <= 0 then 1 else 0 end) as out_of_stock
		from `tabBin` b where b.warehouse in %(w)s""",
		{"w": tuple(warehouses)},
		as_dict=True,
	)[0]
	return {k: flt(v) for k, v in row.items()}


@frappe.whitelist(methods=["POST"])
def adjust_stock(profile: str, data):
	"""Set the counted (physical) qty for items via Stock Reconciliation.

	data = {warehouse, remarks, items: [{item_code, qty, valuation_rate?}]}
	"""
	require_manager()
	p = get_profile(profile)
	data = frappe._dict(frappe.parse_json(data))
	warehouse = data.warehouse or p.warehouse
	if warehouse not in company_warehouses(p.company):
		frappe.throw(_("Warehouse {0} does not belong to {1}").format(warehouse, p.company))

	sr = frappe.new_doc("Stock Reconciliation")
	sr.flags.ignore_permissions = True  # before set_missing_values: skips party permission checks
	sr.company = p.company
	sr.purpose = "Stock Reconciliation"
	sr.posting_date = nowdate()
	sr.set_warehouse = warehouse
	sr.remarks = data.get("remarks") or _("Stock count from One POS")
	for row in data.get("items") or []:
		row = frappe._dict(row)
		if not row.item_code or row.get("qty") in (None, ""):
			continue
		rate = flt(row.get("valuation_rate")) or _current_rate(row.item_code, warehouse)
		sr.append(
			"items",
			{"item_code": row.item_code, "warehouse": warehouse, "qty": flt(row.qty), "valuation_rate": rate},
		)
	if not sr.items:
		frappe.throw(_("Add at least one item"))
	sr.flags.ignore_permissions = True
	sr.insert()
	sr.submit()
	return {"name": sr.name}


def _current_rate(item_code, warehouse):
	return (
		flt(frappe.db.get_value("Bin", {"item_code": item_code, "warehouse": warehouse}, "valuation_rate"))
		or flt(frappe.db.get_value("Item", item_code, "valuation_rate"))
		or flt(frappe.db.get_value("Item", item_code, "last_purchase_rate"))
	)


@frappe.whitelist(methods=["POST"])
def transfer_stock(profile: str, data):
	"""Move stock between warehouses. data = {from_warehouse, to_warehouse, items:[{item_code, qty}]}"""
	require_manager()
	p = get_profile(profile)
	data = frappe._dict(frappe.parse_json(data))
	allowed = company_warehouses(p.company)
	if data.from_warehouse not in allowed or data.to_warehouse not in allowed:
		frappe.throw(_("Select valid warehouses"))
	if data.from_warehouse == data.to_warehouse:
		frappe.throw(_("Source and target warehouse must be different"))

	se = frappe.new_doc("Stock Entry")
	se.flags.ignore_permissions = True  # before set_missing_values: skips party permission checks
	se.stock_entry_type = "Material Transfer"
	se.purpose = "Material Transfer"
	se.company = p.company
	se.from_warehouse = data.from_warehouse
	se.to_warehouse = data.to_warehouse
	se.remarks = data.get("remarks")
	for row in data.get("items") or []:
		row = frappe._dict(row)
		if row.item_code and flt(row.qty) > 0:
			se.append(
				"items",
				{
					"item_code": row.item_code,
					"qty": flt(row.qty),
					"s_warehouse": data.from_warehouse,
					"t_warehouse": data.to_warehouse,
				},
			)
	if not se.items:
		frappe.throw(_("Add at least one item"))
	se.flags.ignore_permissions = True
	se.insert()
	se.submit()
	return {"name": se.name}


@frappe.whitelist()
def item_history(profile: str, item_code: str, warehouse: str | None = None, limit=50):
	"""Recent stock movements of one item."""
	require_manager()
	p = get_profile(profile)
	filters = {"item_code": item_code, "is_cancelled": 0, "company": p.company}
	if warehouse:
		filters["warehouse"] = warehouse
	return frappe.get_all(
		"Stock Ledger Entry",
		filters=filters,
		fields=[
			"posting_date",
			"posting_time",
			"voucher_type",
			"voucher_no",
			"warehouse",
			"actual_qty",
			"qty_after_transaction",
			"valuation_rate",
		],
		order_by="posting_datetime desc, creation desc",
		limit=min(cint(limit) or 50, 200),
	)
