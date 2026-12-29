"""Purchasing: suppliers, direct purchase (bill + stock in), purchase orders and receiving."""

import frappe
from frappe import _
from frappe.utils import add_days, cint, flt, getdate, nowdate

from one_pos.api.utils import (
	require_feature,
	buying_price_list,
	company_warehouses,
	get_price,
	get_profile,
	like,
	mode_of_payment_account,
	paginate,
	require_manager,
	set_price,
)


@frappe.whitelist()
def search_suppliers(search: str | None = None):
	require_feature("purchase")
	or_filters = None
	if search:
		or_filters = {
			"name": ["like", like(search)],
			"supplier_name": ["like", like(search)],
			"mobile_no": ["like", like(search)],
		}
	return frappe.get_all(
		"Supplier",
		filters={"disabled": 0},
		or_filters=or_filters,
		fields=["name", "supplier_name", "mobile_no"],
		order_by="modified desc",
		limit=20,
	)


@frappe.whitelist(methods=["POST"])
def create_supplier(supplier_name: str, mobile_no: str | None = None):
	require_feature("purchase")
	if not (supplier_name or "").strip():
		frappe.throw(_("Supplier name is required"))
	doc = frappe.get_doc(
		{
			"doctype": "Supplier",
			"supplier_name": supplier_name.strip(),
			"supplier_group": frappe.db.get_single_value("Buying Settings", "supplier_group")
			or frappe.db.get_value("Supplier Group", {"is_group": 0}, "name"),
			"mobile_no": mobile_no,
		}
	)
	doc.flags.ignore_permissions = True
	doc.insert()
	return {"name": doc.name, "supplier_name": doc.supplier_name, "mobile_no": mobile_no}


@frappe.whitelist()
def item_buying_info(profile: str, item_code: str):
	"""Default buying rate (price list / last purchase) + current selling price for one item."""
	require_feature("purchase")
	p = get_profile(profile)
	item = frappe.db.get_value(
		"Item", item_code, ["item_name", "stock_uom", "last_purchase_rate", "valuation_rate"], as_dict=True
	)
	if not item:
		frappe.throw(_("Item {0} not found").format(item_code))
	return {
		"item_code": item_code,
		"item_name": item.item_name,
		"uom": item.stock_uom,
		"rate": get_price(item_code, buying_price_list())
		or flt(item.last_purchase_rate)
		or flt(item.valuation_rate),
		"selling_rate": get_price(item_code, p.selling_price_list),
		"actual_qty": flt(
			frappe.db.get_value("Bin", {"item_code": item_code, "warehouse": p.warehouse}, "actual_qty")
		),
	}


def _apply_price_updates(p, rows, update_buying):
	buying = buying_price_list()
	for row in rows:
		if update_buying and buying and flt(row.get("rate")):
			set_price(row["item_code"], buying, row["rate"])
		if row.get("selling_rate") not in (None, "") and flt(row.get("selling_rate")):
			set_price(row["item_code"], p.selling_price_list, row["selling_rate"])


@frappe.whitelist(methods=["POST"])
def create_purchase(profile: str, data):
	"""Direct purchase: Purchase Invoice with update_stock = 1 (stock comes in immediately).

	data = {
		supplier, warehouse, bill_no, bill_date, remarks,
		items: [{item_code, qty, rate, selling_rate?}],
		paid_amount, mode_of_payment,       # optional: paid now (cash/bank)
		update_buying_price: 1               # store rates in the buying price list
	}
	"""
	require_feature("purchase")
	p = get_profile(profile)
	data = frappe._dict(frappe.parse_json(data))
	if not data.supplier:
		frappe.throw(_("Select a supplier"))
	warehouse = data.warehouse or p.warehouse
	if warehouse not in company_warehouses(p.company):
		frappe.throw(_("Invalid warehouse"))
	rows = [frappe._dict(r) for r in data.get("items") or [] if r.get("item_code") and flt(r.get("qty")) > 0]
	if not rows:
		frappe.throw(_("Add at least one item"))

	pi = frappe.new_doc("Purchase Invoice")
	pi.flags.ignore_permissions = True  # before set_missing_values: skips party permission checks
	pi.company = p.company
	pi.supplier = data.supplier
	pi.posting_date = nowdate()
	pi.set_posting_time = 0
	pi.update_stock = 1
	pi.set_warehouse = warehouse
	pi.bill_no = data.get("bill_no")
	pi.bill_date = getdate(data.bill_date) if data.get("bill_date") else None
	pi.remarks = data.get("remarks")
	if buying_price_list():
		pi.buying_price_list = buying_price_list()
	for r in rows:
		pi.append(
			"items",
			{"item_code": r.item_code, "qty": flt(r.qty), "rate": flt(r.rate), "warehouse": warehouse},
		)

	pi.set_missing_values()
	for d, src in zip(pi.items, rows, strict=False):  # keep the rates the user typed
		d.rate = flt(src.rate)
		d.price_list_rate = flt(src.rate)
		d.discount_percentage = 0
	pi.calculate_taxes_and_totals()

	paid = flt(data.get("paid_amount"))
	if paid > 0:
		if not data.get("mode_of_payment"):
			frappe.throw(_("Select how you paid the supplier"))
		account = mode_of_payment_account(data.mode_of_payment, p.company)
		if not account:
			frappe.throw(
				_("Set the default account for {0} in Mode of Payment for company {1}").format(
					data.mode_of_payment, p.company
				)
			)
		pi.is_paid = 1
		pi.mode_of_payment = data.mode_of_payment
		pi.cash_bank_account = account
		pi.paid_amount = min(paid, flt(pi.rounded_total) or flt(pi.grand_total))

	pi.flags.ignore_permissions = True
	pi.insert()
	pi.submit()

	_apply_price_updates(p, rows, cint(data.get("update_buying_price", 1)))
	return {
		"name": pi.name,
		"grand_total": flt(pi.grand_total),
		"outstanding_amount": flt(pi.outstanding_amount),
	}


@frappe.whitelist(methods=["POST"])
def create_purchase_order(profile: str, data):
	"""data = {supplier, schedule_date, warehouse, items:[{item_code, qty, rate}], remarks}"""
	require_feature("purchase")
	p = get_profile(profile)
	data = frappe._dict(frappe.parse_json(data))
	if not data.supplier:
		frappe.throw(_("Select a supplier"))
	warehouse = data.warehouse or p.warehouse
	schedule = getdate(data.schedule_date) if data.get("schedule_date") else getdate(add_days(nowdate(), 3))

	po = frappe.new_doc("Purchase Order")
	po.flags.ignore_permissions = True  # before set_missing_values: skips party permission checks
	po.company = p.company
	po.supplier = data.supplier
	po.transaction_date = nowdate()
	po.schedule_date = schedule
	po.set_warehouse = warehouse
	if buying_price_list():
		po.buying_price_list = buying_price_list()
	rows = [frappe._dict(r) for r in data.get("items") or [] if r.get("item_code") and flt(r.get("qty")) > 0]
	if not rows:
		frappe.throw(_("Add at least one item"))
	for r in rows:
		po.append(
			"items",
			{
				"item_code": r.item_code,
				"qty": flt(r.qty),
				"rate": flt(r.rate),
				"warehouse": warehouse,
				"schedule_date": schedule,
			},
		)
	po.set_missing_values()
	for d, src in zip(po.items, rows, strict=False):
		if flt(src.rate):
			d.rate = flt(src.rate)
			d.price_list_rate = flt(src.rate)
			d.discount_percentage = 0
	po.calculate_taxes_and_totals()
	po.flags.ignore_permissions = True
	po.insert()
	po.submit()
	return {"name": po.name, "grand_total": flt(po.grand_total)}


@frappe.whitelist()
def list_purchase_orders(profile: str, pending_only=1, start=0, page_length=50):
	require_feature("purchase")
	p = get_profile(profile)
	start, page_length = paginate(start, page_length)
	filters = {"company": p.company, "docstatus": 1}
	if cint(pending_only):
		filters["per_received"] = ["<", 100]
		filters["status"] = ["not in", ["Closed", "On Hold", "Completed"]]
	return frappe.get_all(
		"Purchase Order",
		filters=filters,
		fields=[
			"name",
			"supplier",
			"supplier_name",
			"transaction_date",
			"schedule_date",
			"grand_total",
			"per_received",
			"per_billed",
			"status",
		],
		order_by="transaction_date desc, creation desc",
		start=start,
		page_length=page_length,
	)


@frappe.whitelist()
def get_purchase_order(profile: str, name: str):
	require_feature("purchase")
	p = get_profile(profile)
	po = frappe.get_doc("Purchase Order", name)
	if po.company != p.company:
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	return {
		"name": po.name,
		"supplier": po.supplier,
		"supplier_name": po.supplier_name,
		"status": po.status,
		"grand_total": flt(po.grand_total),
		"items": [
			{
				"item_code": d.item_code,
				"item_name": d.item_name,
				"qty": flt(d.qty),
				"received_qty": flt(d.received_qty),
				"pending_qty": flt(d.qty) - flt(d.received_qty),
				"rate": flt(d.rate),
			}
			for d in po.items
		],
	}


@frappe.whitelist(methods=["POST"])
def receive_purchase_order(
	profile: str, name: str, bill_no: str | None = None, paid_amount=0, mode_of_payment: str | None = None
):
	"""Receive pending qty of a PO and bill it in one step (Purchase Invoice with update_stock)."""
	require_feature("purchase")
	p = get_profile(profile)
	po_company = frappe.db.get_value("Purchase Order", name, "company")
	if po_company != p.company:
		frappe.throw(_("Not permitted"), frappe.PermissionError)

	from erpnext.buying.doctype.purchase_order.purchase_order import get_mapped_purchase_invoice

	pi = get_mapped_purchase_invoice(name, ignore_permissions=True)
	pi.update_stock = 1
	pi.posting_date = nowdate()
	pi.set_posting_time = 0
	pi.bill_no = bill_no
	for d in pi.items:
		if not d.warehouse:
			d.warehouse = p.warehouse
	paid = flt(paid_amount)
	pi.calculate_taxes_and_totals()
	if paid > 0 and mode_of_payment:
		account = mode_of_payment_account(mode_of_payment, p.company)
		if not account:
			frappe.throw(_("Set the default account for {0} in Mode of Payment").format(mode_of_payment))
		pi.is_paid = 1
		pi.mode_of_payment = mode_of_payment
		pi.cash_bank_account = account
		pi.paid_amount = min(paid, flt(pi.rounded_total) or flt(pi.grand_total))
	pi.flags.ignore_permissions = True
	pi.insert()
	pi.submit()
	return {"name": pi.name, "grand_total": flt(pi.grand_total)}


@frappe.whitelist()
def list_purchases(profile: str, search: str | None = None, start=0, page_length=50):
	require_feature("purchase")
	p = get_profile(profile)
	start, page_length = paginate(start, page_length)
	or_filters = None
	if search:
		or_filters = {
			"name": ["like", like(search)],
			"supplier_name": ["like", like(search)],
			"bill_no": ["like", like(search)],
		}
	return frappe.get_all(
		"Purchase Invoice",
		filters={"company": p.company, "docstatus": 1},
		or_filters=or_filters,
		fields=[
			"name",
			"supplier",
			"supplier_name",
			"posting_date",
			"bill_no",
			"grand_total",
			"outstanding_amount",
			"status",
			"update_stock",
		],
		order_by="posting_date desc, creation desc",
		start=start,
		page_length=page_length,
	)


@frappe.whitelist()
def get_payment_modes(profile: str):
	require_feature("purchase")
	p = get_profile(profile)
	return frappe.get_all(
		"Mode of Payment Account",
		filters={"company": p.company, "parenttype": "Mode of Payment", "default_account": ["is", "set"]},
		pluck="parent",
		distinct=True,
	)
