"""Billing: item search and details, customers, invoice preview/submit, history, returns.

Invoices are Sales Invoices with is_pos = 1, update_stock = 1 and
is_created_using_pos = 1. Stock and accounts update when the sale is
submitted, and the invoice belongs to the cashier's open POS Opening Entry,
so ERPNext's POS Closing Entry picks it up at the end of the shift
(see one_pos/api/shift.py).
"""

import frappe
from frappe import _
from frappe.utils import cint, date_diff, flt, getdate, nowdate

from one_pos.api.settings import settings
from one_pos.api.shift import require_open_shift
from one_pos.api.utils import (
	allowed_profiles,
	user_access,
	check_stock,
	get_price,
	get_profile,
	is_manager,
	invoice_stock_lines,
	item_group_children,
	like,
	paginate,
	require_access,
)

ITEM_FIELDS = """
	i.name as item_code, i.item_name, i.item_group, i.stock_uom, i.image, i.brand,
	i.is_stock_item, i.has_batch_no, i.has_serial_no, i.has_variants, i.variant_of,
	coalesce((
		select ip.price_list_rate from `tabItem Price` ip
		where ip.item_code in (i.name, coalesce(i.variant_of, '')) and ip.price_list = %(price_list)s
			and coalesce(ip.customer, '') = '' and coalesce(ip.supplier, '') = ''
			and (ip.valid_from is null or ip.valid_from <= %(today)s)
			and (ip.valid_upto is null or ip.valid_upto >= %(today)s)
		order by ip.item_code = i.name desc, ip.valid_from desc limit 1
	), 0) as rate,
	(select r.warehouse_reorder_level from `tabItem Reorder` r
		where r.parent = i.name and r.warehouse = %(warehouse)s limit 1) as reorder_level,
	coalesce((
		select b.actual_qty from `tabBin` b where b.item_code = i.name and b.warehouse = %(warehouse)s
	), 0) as actual_qty,
	(select ib.barcode from `tabItem Barcode` ib where ib.parent = i.name order by ib.idx limit 1) as barcode
"""


def _item_query(profile, conditions: str, values: dict, start=0, page_length=40, browse=False):
	"""Item rows for the grid. browse=True lists templates instead of their variants."""
	values.update(
		{
			"price_list": profile.selling_price_list,
			"warehouse": profile.warehouse,
			"today": nowdate(),
			"start": start,
			"page_length": page_length,
		}
	)
	allowed_groups = []
	for g in [row.item_group for row in profile.get("item_groups") or []]:
		allowed_groups += item_group_children(g) or []
	if allowed_groups:
		conditions += " and i.item_group in %(allowed_groups)s"
		values["allowed_groups"] = tuple(allowed_groups)
	variant_cond = "and coalesce(i.variant_of, '') = ''" if browse else "and i.has_variants = 0"
	rows = frappe.db.sql(
		f"""
		select {ITEM_FIELDS}
		from `tabItem` i
		where i.disabled = 0 and i.is_sales_item = 1 {variant_cond} {conditions}
		order by i.item_name
		limit %(page_length)s offset %(start)s
		""",
		values,
		as_dict=True,
	)
	_decorate(rows, profile)
	return rows


def _variant_labels(item_codes):
	"""{variant: "Black · L"} from Item Variant Attribute rows."""
	if not item_codes:
		return {}
	out = {}
	for r in frappe.get_all(
		"Item Variant Attribute",
		filters={"parent": ["in", list(item_codes)], "parenttype": "Item"},
		fields=["parent", "attribute", "attribute_value", "idx"],
		order_by="parent, idx",
	):
		if r.attribute_value:
			out.setdefault(r.parent, []).append(r.attribute_value)
	return {k: " · ".join(v) for k, v in out.items()}


def _decorate(rows, profile):
	"""Variant labels, template price range / stock, and stock status."""
	labels = _variant_labels([r.item_code for r in rows if r.variant_of])
	templates = [r.item_code for r in rows if r.has_variants]
	agg = {}
	if templates:
		for v in frappe.db.sql(
			f"""select i.variant_of, {ITEM_FIELDS}
			from `tabItem` i where i.variant_of in %(t)s and i.disabled = 0""",
			{
				"t": tuple(templates),
				"price_list": profile.selling_price_list,
				"warehouse": profile.warehouse,
				"today": nowdate(),
			},
			as_dict=True,
		):
			a = agg.setdefault(v.variant_of, {"qty": 0, "rates": [], "count": 0})
			a["qty"] += flt(v.actual_qty)
			a["count"] += 1
			if flt(v.rate):
				a["rates"].append(flt(v.rate))
	low = flt(settings().low_stock_threshold) or 0
	for r in rows:
		r.variant_label = labels.get(r.item_code, "")
		if r.has_variants:
			a = agg.get(r.item_code, {"qty": 0, "rates": [], "count": 0})
			r.actual_qty = a["qty"]
			r.variant_count = a["count"]
			if a["rates"]:
				r.rate = min(a["rates"])
				r.rate_max = max(a["rates"])
		if not r.is_stock_item:
			r.stock_status = "service"
		elif flt(r.actual_qty) <= 0:
			r.stock_status = "out"
		elif flt(r.actual_qty) <= max(flt(r.reorder_level), low):
			r.stock_status = "low"
		else:
			r.stock_status = "in"


@frappe.whitelist()
def get_items(
	profile: str,
	search: str | None = None,
	item_group: str | None = None,
	start=0,
	page_length=60,
	favorites=0,
):
	"""Grid items. Without a search, item templates stand for their variants (size / colour picker);
	a search also finds variants by name, code or barcode."""
	p = get_profile(profile)
	start, page_length = paginate(start, page_length, default=60)
	conditions, values = "", {}
	if cint(favorites):
		codes = _favorites()
		if not codes:
			return []
		conditions += " and i.name in %(fav)s"
		values["fav"] = tuple(codes)
	if search:
		conditions += """ and (i.name like %(search)s or i.item_name like %(search)s
			or exists(select 1 from `tabItem Barcode` ib where ib.parent = i.name and ib.barcode = %(exact)s))"""
		values.update({"search": like(search), "exact": search.strip()})
	groups = item_group_children(item_group)
	if groups:
		conditions += " and i.item_group in %(groups)s"
		values["groups"] = tuple(groups)
	if not search:
		return _item_query(p, conditions, values, start, page_length, browse=True)
	# search: templates + standalone items + variants (variants hidden when their template matched too)
	rows = _item_query(p, conditions, dict(values), start, page_length, browse=True)
	variants = _item_query(
		p, conditions + " and coalesce(i.variant_of, '') != ''", dict(values), 0, page_length
	)
	shown = {r.item_code for r in rows}
	rows += [v for v in variants if v.variant_of not in shown]
	rows.sort(key=lambda r: (r.item_name or "").lower())
	return rows[:page_length]


@frappe.whitelist()
def scan_barcode(profile: str, barcode: str):
	"""Exact match on barcode or item code. Returns one item or None."""
	p = get_profile(profile)
	code = (barcode or "").strip()
	if not code:
		return None
	item_code = frappe.db.get_value("Item Barcode", {"barcode": code}, "parent") or (
		code if frappe.db.exists("Item", code) else None
	)
	if not item_code:
		return None
	rows = _item_query(p, " and i.name = %(item_code)s", {"item_code": item_code}, 0, 1)
	return rows[0] if rows else None


@frappe.whitelist()
def get_item_groups(profile: str):
	"""[{name, count}] of groups with sellable items (templates count once)."""
	p = get_profile(profile)
	allowed = []
	for g in [row.item_group for row in p.get("item_groups") or []]:
		allowed += item_group_children(g) or []
	cond = " and item_group in %(allowed)s" if allowed else ""
	return frappe.db.sql(
		f"""select item_group as name, count(*) as count from `tabItem`
		where disabled = 0 and is_sales_item = 1 and coalesce(variant_of, '') = '' {cond}
		group by item_group order by item_group""",
		{"allowed": tuple(allowed)} if allowed else {},
		as_dict=True,
	)


# ---------------------------------------------------------------- variants


@frappe.whitelist()
def get_variants(profile: str, template: str):
	"""Variants of an item template for the size / colour picker."""
	p = get_profile(profile)
	tmpl = frappe.get_cached_doc("Item", template)
	if not tmpl.has_variants:
		frappe.throw(_("{0} has no variants").format(template))
	rows = _item_query(p, " and i.variant_of = %(t)s", {"t": template}, 0, 500)
	attrs = frappe.get_all(
		"Item Variant Attribute",
		filters={"parent": ["in", [r.item_code for r in rows] or [""]], "parenttype": "Item"},
		fields=["parent", "attribute", "attribute_value"],
		order_by="idx",
	)
	order = [a.attribute for a in tmpl.attributes]
	values = {a: [] for a in order}
	by_item = {}
	for a in attrs:
		by_item.setdefault(a.parent, {})[a.attribute] = a.attribute_value
		if a.attribute in values and a.attribute_value not in values[a.attribute]:
			values[a.attribute].append(a.attribute_value)
	# keep the attribute's own value order (Item Attribute Value idx) when available
	for a in order:
		ordered = frappe.get_all(
			"Item Attribute Value", filters={"parent": a}, pluck="attribute_value", order_by="idx"
		)
		if ordered:
			values[a].sort(key=lambda v, o=ordered: o.index(v) if v in o else 999)
	return {
		"item_code": tmpl.name,
		"item_name": tmpl.item_name,
		"image": tmpl.image,
		"attributes": [{"attribute": a, "values": values[a]} for a in order if values[a]],
		"variants": [
			{**r, "attrs": by_item.get(r.item_code, {}), "image": r.image or tmpl.image} for r in rows
		],
	}


# ---------------------------------------------------------------- favorites

FAV_KEY = "one_pos_favorites"


def _favorites() -> list:
	try:
		return frappe.parse_json(frappe.defaults.get_user_default(FAV_KEY) or "[]") or []
	except Exception:
		return []


@frappe.whitelist()
def get_favorites():
	require_access()
	return _favorites()


@frappe.whitelist(methods=["POST"])
def toggle_favorite(item_code: str):
	require_access()
	if not frappe.db.exists("Item", item_code):
		frappe.throw(_("Item {0} not found").format(item_code))
	fav = _favorites()
	if item_code in fav:
		fav.remove(item_code)
	else:
		fav.insert(0, item_code)
	frappe.defaults.set_user_default(FAV_KEY, frappe.as_json(fav[:200]))
	return fav


def _uoms(item):
	rows = [{"uom": item.stock_uom, "conversion_factor": 1.0}]
	for d in item.get("uoms") or []:
		if d.uom != item.stock_uom:
			rows.append({"uom": d.uom, "conversion_factor": flt(d.conversion_factor)})
	return rows


def uom_price(item_code: str, uom: str, stock_uom: str, conversion_factor: float, price_list: str) -> float:
	"""Price for a UOM: an Item Price in that UOM if it exists, else stock UOM price x factor."""
	if uom and uom != stock_uom:
		rate = frappe.db.get_value(
			"Item Price",
			{
				"item_code": item_code,
				"price_list": price_list,
				"uom": uom,
				"customer": ["is", "not set"],
				"supplier": ["is", "not set"],
			},
			"price_list_rate",
		)
		if rate:
			return flt(rate)
	return get_price(item_code, price_list) * flt(conversion_factor or 1)


def available_batches(item_code: str, warehouse: str):
	"""Batches with stock in the warehouse, earliest expiry first (FEFO)."""
	from erpnext.stock.doctype.batch.batch import get_batch_qty

	rows = []
	for b in get_batch_qty(item_code=item_code, warehouse=warehouse) or []:
		if flt(b.get("qty")) <= 0:
			continue
		expiry = frappe.db.get_value("Batch", b.get("batch_no"), "expiry_date")
		if expiry and getdate(expiry) < getdate(nowdate()):
			continue
		rows.append(
			{"batch_no": b.get("batch_no"), "qty": flt(b.get("qty")), "expiry_date": str(expiry or "")}
		)
	rows.sort(key=lambda r: (r["expiry_date"] or "9999-12-31", r["batch_no"]))
	return rows


@frappe.whitelist()
def get_item_details(profile: str, item_code: str):
	"""Everything the item details panel shows: prices, UOMs, stock everywhere, batches."""
	p = get_profile(profile)
	item = frappe.get_doc("Item", item_code)
	if item.disabled:
		frappe.throw(_("Item {0} is disabled").format(item_code))
	stock = frappe.db.sql(
		"""select b.warehouse, b.actual_qty, b.reserved_qty, b.ordered_qty, b.projected_qty
		from `tabBin` b join `tabWarehouse` w on w.name = b.warehouse
		where b.item_code = %s and w.company = %s and (b.actual_qty != 0 or b.ordered_qty != 0)
		order by b.warehouse = %s desc, b.actual_qty desc""",
		(item.name, p.company, p.warehouse),
		as_dict=True,
	)
	in_wh = next((flt(r.actual_qty) for r in stock if r.warehouse == p.warehouse), 0)
	out = {
		"item_code": item.name,
		"item_name": item.item_name,
		"item_group": item.item_group,
		"brand": item.brand,
		"description": frappe.utils.strip_html(item.description or "")
		if (item.description or "") != item.item_name
		else "",
		"image": item.image,
		"stock_uom": item.stock_uom,
		"is_stock_item": item.is_stock_item,
		"has_batch_no": item.has_batch_no,
		"has_serial_no": item.has_serial_no,
		"barcodes": [d.barcode for d in item.barcodes],
		"rate": get_price(item.name, p.selling_price_list),
		"uoms": [
			{
				**u,
				"rate": uom_price(
					item.name, u["uom"], item.stock_uom, u["conversion_factor"], p.selling_price_list
				),
			}
			for u in _uoms(item)
		],
		"warehouse": p.warehouse,
		"actual_qty": in_wh,
		"stock": [
			{
				"warehouse": r.warehouse,
				"actual_qty": flt(r.actual_qty),
				"reserved_qty": flt(r.reserved_qty),
				"ordered_qty": flt(r.ordered_qty),
			}
			for r in stock
		],
		"batches": available_batches(item.name, p.warehouse) if item.has_batch_no else [],
	}
	# buying price is never sent to the billing screen (customers can see it); use Pricing / Items for that
	return out


# ---------------------------------------------------------------- customers


@frappe.whitelist()
def search_customers(search: str | None = None):
	require_access()
	filters = {"disabled": 0}
	or_filters = None
	if search:
		or_filters = {
			"name": ["like", like(search)],
			"customer_name": ["like", like(search)],
			"mobile_no": ["like", like(search)],
		}
	return frappe.get_all(
		"Customer",
		filters=filters,
		or_filters=or_filters,
		fields=["name", "customer_name", "mobile_no"],
		order_by="modified desc",
		limit=20,
	)


@frappe.whitelist()
def create_customer(customer_name: str, mobile_no: str | None = None, email_id: str | None = None):
	require_access()
	if not (customer_name or "").strip():
		frappe.throw(_("Customer name is required"))
	selling = frappe.get_cached_doc("Selling Settings")
	doc = frappe.get_doc(
		{
			"doctype": "Customer",
			"customer_name": customer_name.strip(),
			"customer_type": "Individual",
			"customer_group": selling.customer_group
			or frappe.db.get_value("Customer Group", {"is_group": 0}, "name"),
			"territory": selling.territory or frappe.db.get_value("Territory", {"is_group": 0}, "name"),
			"mobile_no": mobile_no,
			"email_id": email_id,
		}
	)
	doc.flags.ignore_permissions = True
	doc.insert()
	return {"name": doc.name, "customer_name": doc.customer_name, "mobile_no": mobile_no}


# ---------------------------------------------------------------- invoice


def _build_invoice(data: dict, for_submit: bool = False):
	data = frappe._dict(frappe.parse_json(data))
	p = get_profile(data.profile)
	if for_submit:
		require_open_shift(p.name)
	items = data.get("items") or []
	if not items:
		frappe.throw(_("Add at least one item"))

	allow_rate = cint(p.get("allow_rate_change")) or is_manager()
	access = user_access()
	allow_discount = is_manager() or (cint(p.get("allow_discount_change")) and access["discount"])

	si = frappe.new_doc("Sales Invoice")
	si.flags.ignore_permissions = True  # before set_missing_values: skips party permission checks
	si.is_pos = 1
	si.is_created_using_pos = 1
	si.pos_profile = p.name
	si.company = p.company
	si.customer = data.get("customer") or p.customer
	if not si.customer:
		frappe.throw(_("Select a customer (or set a default customer in the POS Profile)"))
	cfg = settings()
	if for_submit and cfg.require_customer and (not data.get("customer") or data.customer == p.customer):
		frappe.throw(_("Select the customer for this sale"), title=_("Customer required"))
	max_disc = 0 if is_manager() else flt(access["max_discount"])
	si.posting_date = nowdate()
	si.set_posting_time = 0
	si.update_stock = cint(p.get("update_stock", 1))
	si.set_warehouse = p.warehouse
	si.selling_price_list = p.selling_price_list
	si.ignore_pricing_rule = 1
	si.remarks = data.get("remarks")

	for row in items:
		row = frappe._dict(row)
		qty = flt(row.qty)
		if not row.item_code or qty <= 0:
			continue
		item = frappe.get_cached_doc("Item", row.item_code)
		uom, factor = item.stock_uom, 1.0
		if row.get("uom") and row.uom != item.stock_uom:
			match = next((u for u in _uoms(item) if u["uom"] == row.uom), None)
			if not match:
				frappe.throw(_("UOM {0} is not set for item {1}").format(row.uom, item.name))
			uom, factor = match["uom"], flt(match["conversion_factor"])
		list_rate = uom_price(item.name, uom, item.stock_uom, factor, p.selling_price_list)
		base_rate = flt(row.rate) if (allow_rate and row.get("rate") not in (None, "")) else list_rate
		discount = flt(row.discount_percentage) if allow_discount else 0
		if discount < 0 or discount > 100:
			frappe.throw(_("Discount must be between 0 and 100%"))
		if max_disc and discount > max_disc:
			frappe.throw(_("Maximum discount allowed is {0}%").format(frappe.format(max_disc)))
		if cfg.block_zero_price and flt(base_rate) <= 0:
			frappe.throw(_("{0} has no price. Set its selling price first.").format(item.item_name))
		line = {
			"item_code": item.name,
			"qty": qty,
			"uom": uom,
			"conversion_factor": factor,
			"warehouse": p.warehouse,
			"price_list_rate": base_rate,
			"discount_percentage": discount,
			"rate": flt(base_rate * (1 - discount / 100.0), 6),
		}
		if for_submit and item.has_batch_no:
			line["batch_no"] = row.get("batch_no") or _pick_batch(item.name, p.warehouse, qty * factor)
			line["use_serial_batch_fields"] = 1
		if for_submit and item.has_serial_no:
			serials = [
				x.strip() for x in (row.get("serial_no") or "").replace(",", "\n").split("\n") if x.strip()
			]
			if len(serials) != int(qty * factor) or qty * factor != int(qty * factor):
				frappe.throw(
					_("Enter {0} serial number(s) for {1}").format(
						frappe.format(qty * factor), item.item_name
					)
				)
			line["serial_no"] = "\n".join(serials)
			line["use_serial_batch_fields"] = 1
		si.append("items", line)
	if not si.items:
		frappe.throw(_("Add at least one item"))

	# pulls taxes, accounts and payment rows from the POS Profile. It also copies
	# apply_discount_on / ignore_pricing_rule from the profile, so set ours afterwards.
	si.set_missing_values()
	si.ignore_pricing_rule = 1
	si.apply_discount_on = "Grand Total"
	si.discount_amount = 0
	si.additional_discount_percentage = 0
	if allow_discount:
		if flt(data.get("discount_amount")):
			si.discount_amount = flt(data.discount_amount)
		elif flt(data.get("additional_discount_percentage")):
			si.additional_discount_percentage = flt(data.additional_discount_percentage)
	si.calculate_taxes_and_totals()
	if max_disc and flt(si.discount_amount):
		before = flt(si.grand_total) + flt(si.discount_amount)
		if before and flt(si.discount_amount) / before * 100 > max_disc + 0.001:
			frappe.throw(_("Maximum discount allowed is {0}%").format(frappe.format(max_disc)))
	if data.get("coupon_code"):
		_apply_coupon(si, data.coupon_code)
	if data.get("remarks"):
		si.remarks = data.remarks
	return si, p


# ---------------------------------------------------------------- coupons (ERPNext Coupon Code + Pricing Rule)


def _get_coupon(code: str, customer: str | None, company: str):
	"""Coupon Code + its Pricing Rule, validated. Accepts the code or the document name."""
	code = (code or "").strip()
	name = frappe.db.get_value("Coupon Code", {"coupon_code": code}) or (
		code if frappe.db.exists("Coupon Code", code) else None
	)
	if not name:
		frappe.throw(_("Coupon {0} not found").format(code), title=_("Invalid coupon"))
	# checked here instead of ERPNext's validate_coupon_code(), whose signature differs between v16 builds
	coupon = frappe.get_doc("Coupon Code", name)
	today = getdate(nowdate())
	if coupon.coupon_type == "Gift Card" and coupon.customer and coupon.customer != customer:
		frappe.throw(_("This gift card belongs to customer {0}").format(coupon.customer), title=_("Invalid coupon"))
	if coupon.valid_from and getdate(coupon.valid_from) > today:
		frappe.throw(_("This coupon starts on {0}").format(frappe.format(coupon.valid_from, {"fieldtype": "Date"})), title=_("Invalid coupon"))
	if coupon.valid_upto and getdate(coupon.valid_upto) < today:
		frappe.throw(_("This coupon expired on {0}").format(frappe.format(coupon.valid_upto, {"fieldtype": "Date"})), title=_("Invalid coupon"))
	if coupon.maximum_use and flt(coupon.used) >= flt(coupon.maximum_use):
		frappe.throw(_("This coupon has been used {0} times and cannot be used again").format(coupon.used), title=_("Invalid coupon"))
	if not coupon.pricing_rule:
		frappe.throw(_("Coupon {0} has no Pricing Rule").format(coupon.coupon_code), title=_("Invalid coupon"))
	rule = frappe.get_cached_doc("Pricing Rule", coupon.pricing_rule)
	if rule.disable or not rule.selling:
		frappe.throw(_("This coupon is not active"), title=_("Invalid coupon"))
	if rule.company and rule.company != company:
		frappe.throw(_("This coupon is for another company"), title=_("Invalid coupon"))
	if (rule.valid_from and getdate(rule.valid_from) > today) or (
		rule.valid_upto and getdate(rule.valid_upto) < today
	):
		frappe.throw(_("This coupon is not valid today"), title=_("Invalid coupon"))
	if rule.price_or_product_discount != "Price" or rule.rate_or_discount not in (
		"Discount Percentage",
		"Discount Amount",
	):
		frappe.throw(
			_("Only percentage or amount discount coupons can be used in One POS"),
			title=_("Unsupported coupon"),
		)
	return coupon, rule


def _rule_matches(rule, item) -> bool:
	if rule.apply_on == "Item Code":
		return item.item_code in [d.item_code for d in rule.items] or (
			item.variant_of and item.variant_of in [d.item_code for d in rule.items]
		)
	if rule.apply_on == "Item Group":
		groups = set()
		for d in rule.item_groups:
			groups.update(item_group_children(d.item_group) or [d.item_group])
		return item.item_group in groups
	if rule.apply_on == "Brand":
		return bool(item.brand) and item.brand in [d.brand for d in rule.brands]
	return False


def coupon_text(rule) -> str:
	value = (
		f"{frappe.format(rule.discount_percentage)}% off"
		if rule.rate_or_discount == "Discount Percentage"
		else f"{frappe.format(rule.discount_amount, {'fieldtype': 'Currency'})} off"
	)
	if rule.apply_on == "Transaction":
		return value + " " + _("on the bill")
	targets = {
		"Item Code": [d.item_code for d in rule.items],
		"Item Group": [d.item_group for d in rule.item_groups],
		"Brand": [d.brand for d in rule.brands],
	}.get(rule.apply_on, [])
	return value + " " + _("on {0}").format(", ".join(targets[:3]) + ("…" if len(targets) > 3 else ""))


def _apply_coupon(si, code: str):
	coupon, rule = _get_coupon(code, si.customer, si.company)
	before = flt(si.total)  # after line discounts, before any bill discount
	if (flt(rule.min_amt) and before < flt(rule.min_amt)) or (
		flt(rule.max_amt) and before > flt(rule.max_amt)
	):
		frappe.throw(
			_("This coupon needs a bill between {0} and {1}").format(
				frappe.format(rule.min_amt, {"fieldtype": "Currency"}),
				frappe.format(rule.max_amt or 0, {"fieldtype": "Currency"}) if flt(rule.max_amt) else "∞",
			),
			title=_("Coupon not applicable"),
		)
	if rule.apply_on == "Transaction":
		manual = flt(si.discount_amount)  # cashier's own bill discount, already calculated
		on = rule.apply_discount_on or "Grand Total"
		si.apply_discount_on = on
		if rule.rate_or_discount == "Discount Percentage":
			base = flt(si.grand_total) + manual if on == "Grand Total" else flt(si.total)
			coupon_amt = base * flt(rule.discount_percentage) / 100.0
		else:
			coupon_amt = flt(rule.discount_amount)
		if manual:
			# ERPNext has one bill discount field, so the coupon and the manual discount are added together
			si.additional_discount_percentage = 0
			si.discount_amount = flt(coupon_amt + manual, 2)
		elif rule.rate_or_discount == "Discount Percentage":
			si.discount_amount = 0
			si.additional_discount_percentage = flt(rule.discount_percentage)
		else:
			si.additional_discount_percentage = 0
			si.discount_amount = flt(coupon_amt)
	else:
		hit = False
		for d in si.items:
			item = frappe.get_cached_doc("Item", d.item_code)
			if not _rule_matches(rule, item):
				continue
			hit = True
			if rule.rate_or_discount == "Discount Percentage":
				d.discount_percentage = max(flt(d.discount_percentage), flt(rule.discount_percentage))
				d.rate = flt(flt(d.price_list_rate) * (1 - d.discount_percentage / 100.0), 6)
			else:
				d.rate = max(flt(d.price_list_rate) - flt(rule.discount_amount), 0)
				d.discount_percentage = (
					(1 - d.rate / flt(d.price_list_rate)) * 100 if flt(d.price_list_rate) else 0
				)
		if not hit:
			frappe.throw(_("No item in the cart qualifies for this coupon"), title=_("Coupon not applicable"))
	si.coupon_code = coupon.name
	si.flags.one_pos_coupon = {"code": coupon.coupon_code, "description": coupon_text(rule)}
	si.calculate_taxes_and_totals()


@frappe.whitelist()
def check_coupon(profile: str, code: str, customer: str | None = None):
	"""Validate a coupon and describe what it gives."""
	p = get_profile(profile)
	coupon, rule = _get_coupon(code, customer or p.customer, p.company)
	return {
		"code": coupon.coupon_code,
		"name": coupon.name,
		"title": coupon.coupon_name,
		"description": coupon_text(rule),
		"apply_on": rule.apply_on,
		"min_amt": flt(rule.min_amt),
	}


def _pick_batch(item_code: str, warehouse: str, stock_qty: float) -> str:
	"""FEFO: first non-expired batch that has enough stock."""
	batches = available_batches(item_code, warehouse)
	for b in batches:
		if b["qty"] >= stock_qty:
			return b["batch_no"]
	name = frappe.get_cached_value("Item", item_code, "item_name")
	if not batches:
		frappe.throw(_("No batch of {0} is in stock").format(name))
	frappe.throw(
		_("No single batch of {0} has {1} in stock; select batches in the item details").format(
			name, stock_qty
		)
	)


def _totals(si):
	payable = flt(si.rounded_total) or flt(si.grand_total)
	coupon = si.flags.get("one_pos_coupon")
	if coupon:
		gross = sum(flt(d.price_list_rate) * flt(d.qty) for d in si.items)
		# net_total already has the bill-level discount spread into it
		coupon = {**coupon, "discount": max(gross - flt(si.net_total), 0)}
	return {
		"coupon": coupon,
		"net_total": flt(si.net_total),
		"total_taxes": flt(si.total_taxes_and_charges),
		"discount_amount": flt(si.discount_amount),
		"grand_total": flt(si.grand_total),
		"rounding_adjustment": flt(si.rounding_adjustment),
		"payable": payable,
		"taxes": [
			{"description": t.description, "amount": flt(t.tax_amount_after_discount_amount)}
			for t in si.taxes
		],
	}


@frappe.whitelist()
def preview_invoice(data):
	"""Exact totals (taxes, discount, rounding) as ERPNext will compute them."""
	si, _p = _build_invoice(data)
	return _totals(si)


@frappe.whitelist(methods=["POST"])
def submit_invoice(data):
	data_dict = frappe._dict(frappe.parse_json(data))
	si, p = _build_invoice(data_dict, for_submit=True)

	paid = {}
	for row in data_dict.get("payments") or []:
		row = frappe._dict(row)
		if flt(row.amount):
			paid[row.mode_of_payment] = paid.get(row.mode_of_payment, 0) + flt(row.amount)

	modes = {row.mode_of_payment for row in si.payments}
	unknown = set(paid) - modes
	if unknown:
		frappe.throw(
			_("Mode of payment {0} is not set in POS Profile {1}").format(", ".join(unknown), p.name)
		)
	for row in si.payments:
		row.amount = paid.get(row.mode_of_payment, 0)

	payable = flt(si.rounded_total) or flt(si.grand_total)
	total_paid = sum(paid.values())
	if total_paid < payable - 0.005 and si.customer == p.customer:
		frappe.throw(_("Credit (udhaar) sale needs a named customer, not the default walk-in customer"))

	if si.update_stock:
		check_stock(invoice_stock_lines(si))
	si.flags.ignore_permissions = True
	si.insert()
	si.submit()
	return _invoice_payload(si)


def _invoice_payload(si):
	return {
		"name": si.name,
		"customer": si.customer,
		"customer_name": si.customer_name,
		"posting_date": str(si.posting_date),
		"posting_time": str(si.posting_time),
		"is_return": si.is_return,
		"total": flt(si.total),
		"owner": si.owner,
		"cashier": frappe.utils.get_fullname(si.owner),
		"items": [
			{
				"name": d.name,
				"item_code": d.item_code,
				"item_name": d.item_name,
				"qty": flt(d.qty),
				"uom": d.uom,
				"batch_no": d.batch_no,
				"price_list_rate": flt(d.price_list_rate),
				"discount_percentage": flt(d.discount_percentage),
				"rate": flt(d.rate),
				"amount": flt(d.amount),
			}
			for d in si.items
		],
		"payments": [
			{"mode_of_payment": d.mode_of_payment, "amount": flt(d.amount)}
			for d in si.payments
			if flt(d.amount)
		],
		"paid_amount": flt(si.paid_amount),
		"change_amount": flt(si.change_amount),
		"outstanding_amount": flt(si.outstanding_amount),
		"return_against": si.return_against,
		"coupon_code": frappe.db.get_value("Coupon Code", si.coupon_code, "coupon_code")
		if si.coupon_code
		else None,
		**_totals(si),
	}


@frappe.whitelist()
def get_invoices(
	profile: str, search: str | None = None, from_date=None, to_date=None, start=0, page_length=50
):
	p = get_profile(profile)
	start, page_length = paginate(start, page_length)
	filters = {"docstatus": 1, "is_pos": 1, "pos_profile": p.name}
	if not is_manager():
		filters["owner"] = frappe.session.user
	if from_date and to_date:
		filters["posting_date"] = ["between", [getdate(from_date), getdate(to_date)]]
	or_filters = None
	if search:
		or_filters = {"name": ["like", like(search)], "customer_name": ["like", like(search)]}
	return frappe.get_all(
		"Sales Invoice",
		filters=filters,
		or_filters=or_filters,
		fields=[
			"name",
			"customer",
			"customer_name",
			"posting_date",
			"posting_time",
			"grand_total",
			"rounded_total",
			"paid_amount",
			"outstanding_amount",
			"is_return",
			"return_against",
			"status",
			"owner",
		],
		order_by="creation desc",
		start=start,
		page_length=page_length,
	)


def _get_pos_invoice(name: str, for_return: bool = False):
	"""A POS invoice the user may open. Cashiers see their own bills; for a return or
	exchange (when they are allowed returns) any POS bill of their company, from any
	cashier or counter, because customers bring back what someone else sold."""
	require_access()
	if not frappe.db.exists("Sales Invoice", name):
		frappe.throw(_("Bill {0} was not found. Check the number on the receipt.").format(name))
	si = frappe.get_doc("Sales Invoice", name)
	if not si.is_pos:
		frappe.throw(_("{0} is not a POS invoice").format(name))
	if is_manager():
		return si
	if for_return and not user_access().get("return"):
		frappe.throw(_("Your manager has not allowed you to make returns and exchanges"), frappe.PermissionError)
	if for_return:
		companies = {frappe.get_cached_value("POS Profile", p, "company") for p in allowed_profiles()}
		if si.company not in companies:
			frappe.throw(_("Bill {0} belongs to another company").format(name), frappe.PermissionError)
		return si
	get_profile(si.pos_profile)
	if si.owner != frappe.session.user:
		frappe.throw(_("Bill {0} was made by another cashier. You can open only your own bills.").format(name), frappe.PermissionError)
	return si


@frappe.whitelist()
def get_invoice(name: str):
	si = _get_pos_invoice(name)
	out = _invoice_payload(si)
	if not si.is_return:
		out["returns"] = frappe.get_all(
			"Sales Invoice",
			filters={"return_against": si.name, "docstatus": 1},
			fields=["name", "grand_total", "posting_date"],
			order_by="creation",
		)
	return out


def _returned_qty_by_row(si) -> dict:
	rows = frappe.db.sql(
		"""select sii.sales_invoice_item, sum(abs(sii.qty)) as qty
		from `tabSales Invoice Item` sii join `tabSales Invoice` s on s.name = sii.parent
		where s.return_against = %s and s.docstatus = 1 and s.is_return = 1
		group by sii.sales_invoice_item""",
		si.name,
		as_dict=True,
	)
	return {r.sales_invoice_item: flt(r.qty) for r in rows}


@frappe.whitelist()
def get_returnable(name: str):
	"""Lines of an invoice with how much can still be returned, and the refund suggestion."""
	si = _get_pos_invoice(name, for_return=True)
	if si.is_return:
		frappe.throw(_("{0} is itself a return").format(name))
	_check_return_allowed(si)
	returned = _returned_qty_by_row(si)
	lines = []
	for d in si.items:
		done = returned.get(d.name, 0)
		lines.append(
			{
				"name": d.name,
				"item_code": d.item_code,
				"item_name": d.item_name,
				"uom": d.uom,
				"qty": flt(d.qty),
				"returned_qty": done,
				"returnable_qty": max(flt(d.qty) - done, 0),
				"rate": flt(d.net_rate or d.rate),
			}
		)
	refunded = abs(
		flt(
			frappe.db.sql(
				"""select sum(paid_amount) from `tabSales Invoice`
				where return_against = %s and docstatus = 1 and is_return = 1""",
				si.name,
			)[0][0]
		)
	)
	return {
		"name": si.name,
		"customer": si.customer,
		"customer_name": si.customer_name,
		"posting_date": str(si.posting_date),
		"outstanding_amount": flt(si.outstanding_amount),
		"paid_amount": flt(si.paid_amount) - flt(si.change_amount) - refunded,
		"payments": [
			{"mode_of_payment": d.mode_of_payment, "amount": flt(d.amount)}
			for d in si.payments
			if flt(d.amount)
		],
		"modes": [d.mode_of_payment for d in si.payments],
		"items": lines,
	}


def _check_return_allowed(si):
	if si.is_return:
		frappe.throw(_("{0} is already a return").format(si.name))
	if si.docstatus != 1:
		frappe.throw(_("Only submitted invoices can be returned"))
	if is_manager():
		return
	cfg = settings()
	if not user_access().get("return"):
		frappe.throw(_("Your manager has not allowed you to make returns and exchanges"), frappe.PermissionError)
	days = cint(cfg.return_days)
	if days and date_diff(nowdate(), si.posting_date) > days:
		frappe.throw(
			_("Returns are allowed within {0} days of the sale. Ask a manager.").format(days),
			title=_("Return period over"),
		)


def _default_profile(si):
	"""Counter to book a return on when the screen did not say: the bill's own counter
	if the user works there, else their first counter."""
	allowed = allowed_profiles()
	return si.pos_profile if si.pos_profile in allowed else (allowed[0] if allowed else si.pos_profile)


def _cash_mode(p):
	modes = [r.mode_of_payment for r in p.get("payments") or []]
	return next(
		(m for m in modes if frappe.get_cached_value("Mode of Payment", m, "type") == "Cash"),
		modes[0] if modes else None,
	)


def _build_return(si, p, items=None, refund_mode=None, refund_amount=None, reason=None):
	"""Unsaved return (credit note) for the chosen lines, on counter p. Returns (doc, info)."""
	wanted = None
	if items:
		wanted = {}
		for row in frappe.parse_json(items) or []:
			row = frappe._dict(row)
			if row.get("name") and flt(row.qty) > 0:
				wanted[row.name] = flt(row.qty)
		if not wanted:
			frappe.throw(_("Enter the quantity to return for at least one item"))

	from erpnext.accounts.doctype.sales_invoice.sales_invoice import make_sales_return

	# ERPNext maps the return from the original bill with that bill's read permission, and a
	# cashier may only read their own bills in ERPNext. One POS has already checked that this
	# user may return this bill (_get_pos_invoice(for_return) + _check_return_allowed), so the
	# mapping alone runs as Administrator; the return itself is saved as the cashier.
	from one_pos.api.utils import as_administrator

	with as_administrator():
		ret = make_sales_return(si.name)  # rows carry the qty still returnable (negative)
	ret.flags.ignore_permissions = True
	keep = []
	for d in ret.items:
		left = abs(flt(d.qty))
		qty = left if wanted is None else wanted.pop(d.sales_invoice_item, 0)
		if qty <= 0 or left <= 0:
			continue
		if qty > left + 1e-9:
			frappe.throw(_("{0}: only {1} can be returned").format(d.item_name, frappe.format(left)))
		d.qty = -qty
		d.stock_qty = -qty * flt(d.conversion_factor or 1)
		d.warehouse = p.warehouse  # goods come back to this counter's warehouse
		keep.append(d)
	if wanted:
		frappe.throw(_("Some lines don't belong to {0} or are already fully returned").format(si.name))
	if not keep:
		frappe.throw(_("Everything on {0} has already been returned").format(si.name))
	ret.set("items", keep)
	for i, d in enumerate(ret.items, 1):
		d.idx = i

	ret.is_created_using_pos = 1
	ret.pos_profile = p.name
	ret.set_warehouse = p.warehouse
	ret.remarks = reason or _("Returned from One POS")
	# The mapped payment rows refund the whole original invoice. For a POS return
	# ERPNext replaces all rows with the default mode when they exceed the return
	# total, so zero them first, work out the total, then set the refund.
	for d in ret.payments:
		d.amount = d.base_amount = 0
	ret.calculate_taxes_and_totals()

	total = abs(flt(ret.rounded_total) or flt(ret.grand_total))
	owed = max(flt(si.outstanding_amount), 0)
	min_refund = max(total - owed, 0)  # can't reduce the debt below zero
	refund = min_refund if refund_amount in (None, "") else flt(refund_amount)
	if refund < min_refund - 0.005 or refund > total + 0.005:
		frappe.throw(
			_("Refund must be between {0} and {1}").format(
				frappe.format(min_refund, {"fieldtype": "Currency"}),
				frappe.format(total, {"fieldtype": "Currency"}),
			)
		)
	profile_modes = [d.mode_of_payment for d in p.get("payments") or []]
	invoice_modes = [d.mode_of_payment for d in si.payments if flt(d.amount)]
	mode = refund_mode or (invoice_modes[0] if invoice_modes else _cash_mode(p))
	if refund:
		allowed = invoice_modes if settings().refund_original_mode_only and invoice_modes else profile_modes
		if mode not in allowed:
			frappe.throw(_("Refund on {0} is not allowed here").format(mode))
		if not any(d.mode_of_payment == mode for d in ret.payments):
			ret.append("payments", {"mode_of_payment": mode, "amount": 0})
		for d in ret.payments:
			if d.mode_of_payment == mode:
				d.amount = d.base_amount = -refund
				break
	ret.calculate_taxes_and_totals()
	# Whatever is not refunded reduces the original invoice's balance (udhaar)
	# instead of standing as a separate credit note.
	ret.update_outstanding_for_self = 0 if (total - refund) > 0.005 else 1
	return ret, frappe._dict(total=total, owed=owed, min_refund=min_refund, refund=refund, mode=mode)


@frappe.whitelist()
def preview_return(name: str, items=None, profile: str | None = None):
	"""Exact value of a return (taxes and bill discount applied) without saving it."""
	si = _get_pos_invoice(name, for_return=True)
	_check_return_allowed(si)
	p = get_profile(profile or _default_profile(si))
	ret, info = _build_return(si, p, items)
	return {
		"total": info.total,
		"owed": info.owed,
		"refund": info.refund,
		"items": [
			{
				"item_code": d.item_code,
				"item_name": d.item_name,
				"qty": abs(flt(d.qty)),
				"uom": d.uom,
				"amount": abs(flt(d.amount)),
			}
			for d in ret.items
		],
	}


@frappe.whitelist(methods=["POST"])
def return_invoice(
	name: str,
	items=None,
	refund_mode: str | None = None,
	refund_amount=None,
	reason: str | None = None,
	profile: str | None = None,
):
	"""Return some or all items of a POS invoice at the user's counter.

	items: [{"name": <Sales Invoice Item row>, "qty": <qty to return>}]. Empty = everything left.
	The return first reduces what the customer still owes on the invoice (udhaar);
	the rest is refunded on refund_mode (default: the invoice's first payment mode).
	"""
	si = _get_pos_invoice(name, for_return=True)
	_check_return_allowed(si)
	p = get_profile(profile or _default_profile(si))
	require_open_shift(p.name)
	ret, _info = _build_return(si, p, items, refund_mode, refund_amount, reason)
	ret.insert()
	ret.submit()
	return _invoice_payload(ret)


@frappe.whitelist(methods=["POST"])
def exchange(data):
	"""Return items of an earlier invoice and sell new ones in one step.

	Creates two standard documents: a return (credit note, refunded in cash) and a
	new sale for the same customer whose cash payment includes that refund, so the
	drawer only moves by the difference. data = {profile, invoice, return_items,
	items, discount_amount / additional_discount_percentage, payments (difference)}.
	"""
	data = frappe._dict(frappe.parse_json(data))
	si = _get_pos_invoice(data.invoice, for_return=True)
	_check_return_allowed(si)
	p = get_profile(data.profile)
	require_open_shift(p.name)
	cash = _cash_mode(p)
	if not cash:
		frappe.throw(_("Add a payment mode to POS Profile {0}").format(p.name))

	ret, info = _build_return(
		si, p, data.return_items, refund_mode=cash, reason=_("Exchange against {0}").format(si.name)
	)
	ret.insert()
	ret.submit()

	sale_data = frappe._dict(
		{
			**data,
			"customer": si.customer,
			"remarks": _("Exchange: {0} returned via {1}").format(si.name, ret.name),
		}
	)
	new_si, _p = _build_invoice(sale_data, for_submit=True)
	if new_si.update_stock:
		check_stock(invoice_stock_lines(new_si))  # returned items are already back in stock
	paid = {}
	for row in data.get("payments") or []:
		row = frappe._dict(row)
		if flt(row.amount):
			paid[row.mode_of_payment] = paid.get(row.mode_of_payment, 0) + flt(row.amount)
	if info.refund:
		paid[cash] = paid.get(cash, 0) + info.refund
	modes = {row.mode_of_payment for row in new_si.payments}
	unknown = set(paid) - modes
	if unknown:
		frappe.throw(
			_("Mode of payment {0} is not set in POS Profile {1}").format(", ".join(unknown), p.name)
		)
	for row in new_si.payments:
		row.amount = paid.get(row.mode_of_payment, 0)
	payable = flt(new_si.rounded_total) or flt(new_si.grand_total)
	if sum(paid.values()) < payable - 0.005 and new_si.customer == p.customer:
		frappe.throw(
			_("The customer still has to pay {0}").format(
				frappe.format(payable - sum(paid.values()), {"fieldtype": "Currency"})
			)
		)
	new_si.insert()
	new_si.submit()
	return {
		"return": _invoice_payload(ret),
		"sale": _invoice_payload(new_si),
		"return_value": info.total,
		"credit": info.refund,
		"reduced_balance": info.total - info.refund,
		"net": payable - info.refund,  # > 0 customer paid, < 0 customer got money back
	}
