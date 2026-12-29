"""Stock: balances, adjustments (Stock Reconciliation), transfers and item history."""

import frappe
from frappe import _
from frappe.utils import cint, flt, nowdate

from one_pos.api.utils import (
	hide_cost,
	require_feature,
	check_stock,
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
	require_feature("stock", "purchase")
	p = get_profile(profile)
	return company_warehouses(p.company)


def _low_level():
	"""Items at or below their re-order level (or the One POS low-stock level) count as low."""
	from one_pos.api.settings import settings

	return flt(settings().low_stock_threshold) or 5


REORDER_SQL = """coalesce((select r.warehouse_reorder_level from `tabItem Reorder` r
	where r.parent = i.name and r.warehouse = b.warehouse limit 1), 0)"""
SORTS = {
	"qty_asc": "b.actual_qty asc, i.item_name",
	"qty_desc": "b.actual_qty desc, i.item_name",
	"name": "i.item_name asc",
	"value_desc": "b.stock_value desc, i.item_name",
	"recent": "last_movement desc, i.item_name",
}


@frappe.whitelist()
def stock_balance(
	profile: str,
	warehouse: str | None = None,
	search: str | None = None,
	item_group: str | None = None,
	low_only=0,
	status: str | None = None,
	sort: str | None = None,
	start=0,
	page_length=50,
):
	"""Bin-based stock balance. Cashiers can view the POS warehouse only.

	status: in | low | out (low = above zero but at/below the re-order or low-stock level)."""
	require_feature("stock")
	p = get_profile(profile)
	if not is_manager():
		warehouse = p.warehouse
		if sort == "value_desc":
			sort = None
	start, page_length = paginate(start, page_length)
	warehouses = [warehouse] if warehouse else company_warehouses(p.company)
	if not warehouses:
		return []

	conditions = ""
	values = {"warehouses": tuple(warehouses), "start": start, "page_length": page_length, "low": _low_level()}
	if search:
		conditions += """ and (i.name like %(search)s or i.item_name like %(search)s
			or exists(select 1 from `tabItem Barcode` ib where ib.parent = i.name and ib.barcode = %(exact)s))"""
		values["search"] = like(search)
		values["exact"] = search.strip()
	groups = item_group_children(item_group)
	if groups:
		conditions += " and i.item_group in %(groups)s"
		values["groups"] = tuple(groups)

	level = f"greatest({REORDER_SQL}, %(low)s)"
	if cint(low_only) and not status:
		status = "lowout"
	if status == "out":
		conditions += " and b.actual_qty <= 0"
	elif status == "low":
		conditions += f" and b.actual_qty > 0 and b.actual_qty <= {level}"
	elif status == "lowout":
		conditions += f" and b.actual_qty <= {level}"
	elif status == "in":
		conditions += f" and b.actual_qty > {level}"

	rows = frappe.db.sql(
		f"""
		select i.name as item_code, i.item_name, i.item_group, i.stock_uom, i.image, i.variant_of, b.warehouse,
			b.actual_qty, b.reserved_qty, b.ordered_qty, b.projected_qty,
			b.valuation_rate, b.stock_value, {REORDER_SQL} as reorder_level,
			(select ib.barcode from `tabItem Barcode` ib where ib.parent = i.name order by ib.idx limit 1) as barcode,
			(select group_concat(va.attribute_value order by va.idx separator ' · ')
				from `tabItem Variant Attribute` va where va.parent = i.name) as variant_label,
			(select max(sle.posting_date) from `tabStock Ledger Entry` sle
				where sle.item_code = b.item_code and sle.warehouse = b.warehouse and sle.is_cancelled = 0) as last_movement
		from `tabBin` b
		join `tabItem` i on i.name = b.item_code
		where b.warehouse in %(warehouses)s and i.disabled = 0 {conditions}
		order by {SORTS.get(sort or "", SORTS["qty_asc"])}
		limit %(page_length)s offset %(start)s
		""",
		values,
		as_dict=True,
	)
	low = values["low"]
	for r in rows:
		lvl = max(flt(r.reorder_level), low)
		r.status = "out" if flt(r.actual_qty) <= 0 else "low" if flt(r.actual_qty) <= lvl else "in"
		r.level = lvl
		if r.last_movement:
			r.last_movement = str(r.last_movement)
		if not is_manager():
			r.pop("valuation_rate", None)
			r.pop("stock_value", None)
	return rows


@frappe.whitelist()
def stock_summary(profile: str, warehouse: str | None = None):
	"""Counts for the stock screen cards. Stock value is for managers only."""
	require_feature("stock")
	p = get_profile(profile)
	manager = is_manager()
	if not manager:
		warehouse = p.warehouse
	warehouses = [warehouse] if warehouse else company_warehouses(p.company)
	if not warehouses:
		return {"items": 0, "qty": 0, "value": 0, "in_stock": 0, "low": 0, "out_of_stock": 0}
	row = frappe.db.sql(
		f"""select count(*) as items, sum(b.actual_qty) as qty, sum(b.stock_value) as value,
			sum(case when b.actual_qty <= 0 then 1 else 0 end) as out_of_stock,
			sum(case when b.actual_qty > 0 and b.actual_qty <= greatest({REORDER_SQL}, %(low)s) then 1 else 0 end) as low
		from `tabBin` b join `tabItem` i on i.name = b.item_code
		where b.warehouse in %(w)s and i.disabled = 0""",
		{"w": tuple(warehouses), "low": _low_level()},
		as_dict=True,
	)[0]
	out = {k: flt(v) for k, v in row.items()}
	out["in_stock"] = out["items"] - out["low"] - out["out_of_stock"]
	if not manager:
		out.pop("value", None)
	return out


@frappe.whitelist(methods=["POST"])
def adjust_stock(profile: str, data):
	"""Set the counted (physical) qty for items via Stock Reconciliation.

	data = {warehouse, remarks, items: [{item_code, qty, valuation_rate?}]}
	"""
	require_feature("stock")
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
	require_feature("stock")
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
	check_stock(
		[
			{"item_code": d.item_code, "item_name": frappe.get_cached_value("Item", d.item_code, "item_name"), "warehouse": d.s_warehouse, "qty": flt(d.qty) * (flt(d.conversion_factor) or 1)}
			for d in se.items
		]
	)
	se.flags.ignore_permissions = True
	se.insert()
	se.submit()
	return {"name": se.name}


@frappe.whitelist()
def item_history(profile: str, item_code: str, warehouse: str | None = None, limit=50):
	"""Recent stock movements of one item."""
	require_feature("stock")
	p = get_profile(profile)
	filters = {"item_code": item_code, "is_cancelled": 0, "company": p.company}
	if warehouse:
		filters["warehouse"] = warehouse
	return hide_cost(frappe.get_all(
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
	))
