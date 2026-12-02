"""Item master and pricing (manager only)."""

import frappe
from frappe import _
from frappe.utils import cint, flt, nowdate

from one_pos.api.utils import (
	buying_price_list,
	get_price,
	get_profile,
	item_group_children,
	like,
	paginate,
	require_manager,
	set_price,
)


@frappe.whitelist()
def list_items(
	profile: str,
	search: str | None = None,
	item_group: str | None = None,
	show_disabled=0,
	start=0,
	page_length=50,
):
	require_manager()
	p = get_profile(profile)
	start, page_length = paginate(start, page_length)
	conditions = "" if cint(show_disabled) else " and i.disabled = 0"
	values = {
		"selling": p.selling_price_list,
		"buying": buying_price_list() or "",
		"company": p.company,
		"today": nowdate(),
		"start": start,
		"page_length": page_length,
	}
	if search:
		conditions += """ and (i.name like %(search)s or i.item_name like %(search)s
			or exists(select 1 from `tabItem Barcode` ib where ib.parent = i.name and ib.barcode = %(exact)s))"""
		values.update({"search": like(search), "exact": search.strip()})
	groups = item_group_children(item_group)
	if groups:
		conditions += " and i.item_group in %(groups)s"
		values["groups"] = tuple(groups)

	price_sql = """coalesce((
		select ip.price_list_rate from `tabItem Price` ip
		where ip.item_code = i.name and ip.price_list = %({pl})s
			and coalesce(ip.customer, '') = '' and coalesce(ip.supplier, '') = ''
			and (ip.valid_from is null or ip.valid_from <= %(today)s)
			and (ip.valid_upto is null or ip.valid_upto >= %(today)s)
		order by ip.valid_from desc limit 1), 0)"""

	rows = frappe.db.sql(
		f"""
		select i.name as item_code, i.item_name, i.item_group, i.stock_uom, i.is_stock_item,
			i.disabled, i.image, i.valuation_rate, i.last_purchase_rate,
			{price_sql.format(pl="selling")} as selling_rate,
			{price_sql.format(pl="buying")} as buying_rate,
			coalesce((select sum(b.actual_qty) from `tabBin` b
				join `tabWarehouse` w on w.name = b.warehouse
				where b.item_code = i.name and w.company = %(company)s), 0) as stock_qty,
			(select ib.barcode from `tabItem Barcode` ib where ib.parent = i.name order by ib.idx limit 1) as barcode
		from `tabItem` i
		where i.has_variants = 0 {conditions}
		order by i.modified desc
		limit %(page_length)s offset %(start)s
		""",
		values,
		as_dict=True,
	)
	for r in rows:
		cost = flt(r.buying_rate) or flt(r.valuation_rate) or flt(r.last_purchase_rate)
		r.margin_percent = (
			round((flt(r.selling_rate) - cost) / flt(r.selling_rate) * 100, 1)
			if flt(r.selling_rate) and cost
			else None
		)
	return rows


@frappe.whitelist()
def get_item(profile: str, item_code: str):
	require_manager()
	p = get_profile(profile)
	item = frappe.get_doc("Item", item_code)
	return {
		"item_code": item.name,
		"item_name": item.item_name,
		"item_group": item.item_group,
		"stock_uom": item.stock_uom,
		"is_stock_item": item.is_stock_item,
		"disabled": item.disabled,
		"description": item.description,
		"barcode": item.barcodes[0].barcode if item.barcodes else "",
		"image": item.image,
		"selling_rate": get_price(item.name, p.selling_price_list),
		"buying_rate": get_price(item.name, buying_price_list()),
		"valuation_rate": flt(item.valuation_rate),
	}


@frappe.whitelist(methods=["POST"])
def save_item(profile: str, data):
	"""Create a new item or update an existing one, including prices and opening stock."""
	require_manager()
	p = get_profile(profile)
	data = frappe._dict(frappe.parse_json(data))
	if not (data.item_name or "").strip():
		frappe.throw(_("Item name is required"))

	is_new = not data.get("is_existing")
	if is_new:
		item = frappe.new_doc("Item")
		item.item_code = (data.item_code or "").strip() or None
		if item.item_code and frappe.db.exists("Item", item.item_code):
			frappe.throw(_("Item code {0} already exists").format(item.item_code))
		if (
			not item.item_code
			and frappe.db.get_single_value("Stock Settings", "item_naming_by") == "Item Code"
		):
			item.item_code = _next_item_code()
		item.append("item_defaults", {"company": p.company, "default_warehouse": p.warehouse})
	else:
		item = frappe.get_doc("Item", data.item_code)

	item.item_name = data.item_name.strip()
	item.item_group = data.item_group or item.item_group or _default_item_group()
	item.stock_uom = data.stock_uom or item.stock_uom or "Nos"
	item.is_stock_item = cint(data.get("is_stock_item", 1))
	item.is_sales_item = 1
	item.is_purchase_item = 1
	item.include_item_in_manufacturing = 0
	item.disabled = cint(data.get("disabled"))
	if data.get("description") is not None:
		item.description = data.description or item.item_name
	if flt(data.get("buying_rate")) and not flt(item.valuation_rate):
		item.valuation_rate = flt(data.buying_rate)

	barcode = (data.get("barcode") or "").strip()
	current = item.barcodes[0].barcode if item.barcodes else ""
	if barcode != current:
		if barcode:
			owner = frappe.db.get_value("Item Barcode", {"barcode": barcode}, "parent")
			if owner and owner != item.name:
				frappe.throw(_("Barcode {0} is already used by item {1}").format(barcode, owner))
		item.set("barcodes", [{"barcode": barcode}] if barcode else [])
	# no barcode yet: make one (new items always, existing items when asked, e.g. to print a label)
	auto = cint(data.get("auto_barcode", 1 if is_new else 0))
	created_barcode = None
	if auto and not item.barcodes:
		created_barcode = _new_internal_barcode()
		item.append("barcodes", {"barcode": created_barcode, "barcode_type": "EAN"})

	item.flags.ignore_permissions = True
	item.save()

	set_price(item.name, p.selling_price_list, data.get("selling_rate"))
	if buying_price_list():
		set_price(item.name, buying_price_list(), data.get("buying_rate"))

	opening_qty = flt(data.get("opening_qty"))
	if is_new and opening_qty > 0 and item.is_stock_item:
		rate = flt(data.get("buying_rate")) or flt(data.get("selling_rate"))
		_material_receipt(p, item.name, opening_qty, rate, _("Opening stock from One POS"))

	return {
		"item_code": item.name,
		"item_name": item.item_name,
		"barcode": item.barcodes[0].barcode if item.barcodes else "",
		"barcode_created": created_barcode,
	}


@frappe.whitelist()
def new_barcode():
	"""A free internal EAN-13 barcode to fill in the item form (checked again when saving)."""
	require_manager()
	return _new_internal_barcode()


def _material_receipt(p, item_code, qty, rate, remarks):
	se = frappe.new_doc("Stock Entry")
	se.flags.ignore_permissions = True  # before set_missing_values: skips party permission checks
	se.stock_entry_type = "Material Receipt"
	se.purpose = "Material Receipt"
	se.company = p.company
	se.remarks = remarks
	se.append(
		"items",
		{
			"item_code": item_code,
			"qty": qty,
			"t_warehouse": p.warehouse,
			"basic_rate": rate,
			"allow_zero_valuation_rate": 0 if rate else 1,
		},
	)
	se.flags.ignore_permissions = True
	se.insert()
	se.submit()
	return se.name


def _default_item_group():
	return frappe.db.get_single_value("Stock Settings", "item_group") or frappe.db.get_value(
		"Item Group", {"is_group": 0}, "name"
	)


def _next_item_code():
	"""ITM-00001 style codes when the user leaves the code empty."""
	last = frappe.db.sql("select name from `tabItem` where name like 'ITM-%%' order by name desc limit 1")
	n = 0
	if last:
		try:
			n = int(last[0][0].split("-")[-1])
		except ValueError:
			n = 0
	while True:
		n += 1
		code = f"ITM-{n:05d}"
		if not frappe.db.exists("Item", code):
			return code


@frappe.whitelist(methods=["POST"])
def update_prices(profile: str, rows):
	"""Bulk price update from the pricing grid: [{item_code, selling_rate, buying_rate}]."""
	require_manager()
	p = get_profile(profile)
	buying = buying_price_list()
	count = 0
	for row in frappe.parse_json(rows) or []:
		row = frappe._dict(row)
		if not row.item_code:
			continue
		if row.get("selling_rate") not in (None, ""):
			set_price(row.item_code, p.selling_price_list, row.selling_rate)
		if buying and row.get("buying_rate") not in (None, ""):
			set_price(row.item_code, buying, row.buying_rate)
		count += 1
	return {"updated": count}


@frappe.whitelist(methods=["POST"])
def bulk_change_price(profile: str, item_group: str | None = None, percent=0, based_on: str = "selling"):
	"""Increase / decrease all selling prices (optionally in one group) by a percentage.

	based_on = "selling": new selling = old selling * (1 + percent/100)
	based_on = "buying":  new selling = buying price * (1 + percent/100)   (markup on cost)
	"""
	require_manager()
	p = get_profile(profile)
	percent = flt(percent)
	filters = {"disabled": 0, "has_variants": 0, "is_sales_item": 1}
	groups = item_group_children(item_group)
	if groups:
		filters["item_group"] = ["in", groups]
	buying = buying_price_list()
	changed = 0
	for code in frappe.get_all("Item", filters=filters, pluck="name"):
		base = get_price(code, buying) if based_on == "buying" else get_price(code, p.selling_price_list)
		if not base:
			continue
		set_price(code, p.selling_price_list, round(base * (1 + percent / 100.0), 2))
		changed += 1
	return {"updated": changed}


@frappe.whitelist()
def get_masters():
	require_manager()
	return {
		"item_groups": frappe.get_all("Item Group", filters={"is_group": 0}, pluck="name", order_by="name"),
		"uoms": frappe.get_all("UOM", filters={"enabled": 1}, pluck="name", order_by="name"),
	}


@frappe.whitelist(methods=["POST"])
def create_item_group(item_group_name: str, parent_item_group: str | None = None):
	require_manager()
	name = (item_group_name or "").strip()
	if not name:
		frappe.throw(_("Name is required"))
	if frappe.db.exists("Item Group", name):
		return name
	doc = frappe.get_doc(
		{
			"doctype": "Item Group",
			"item_group_name": name,
			"parent_item_group": parent_item_group
			or frappe.db.get_value(
				"Item Group", {"is_group": 1, "parent_item_group": ["is", "not set"]}, "name"
			)
			or "All Item Groups",
			"is_group": 0,
		}
	)
	doc.flags.ignore_permissions = True
	doc.insert()
	return doc.name


# ---------------------------------------------------------------- images

ALLOWED_IMAGE_TYPES = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp", "image/gif": "gif"}
MAX_IMAGE_BYTES = 5 * 1024 * 1024


@frappe.whitelist(methods=["POST"])
def upload_item_image(item_code: str):
	"""multipart/form-data upload (field "file"). Saves a public File attached to the Item and sets Item.image."""
	require_manager()
	if not frappe.db.exists("Item", item_code):
		frappe.throw(_("Item {0} not found").format(item_code))
	f = frappe.request.files.get("file") if frappe.request and frappe.request.files else None
	if not f:
		frappe.throw(_("No file received"))
	content = f.stream.read()
	if len(content) > MAX_IMAGE_BYTES:
		frappe.throw(_("Image is larger than 5 MB"))
	ext = ALLOWED_IMAGE_TYPES.get((f.mimetype or "").lower())
	if not ext:
		frappe.throw(_("Only JPG, PNG, WebP or GIF images are allowed"))

	_remove_item_image_files(item_code)
	file_doc = frappe.get_doc(
		{
			"doctype": "File",
			"file_name": f"{frappe.scrub(item_code)}.{ext}",
			"attached_to_doctype": "Item",
			"attached_to_name": item_code,
			"attached_to_field": "image",
			"is_private": 0,
			"content": content,
		}
	)
	file_doc.flags.ignore_permissions = True
	file_doc.save()
	frappe.db.set_value("Item", item_code, "image", file_doc.file_url)
	return {"image": file_doc.file_url}


def _remove_item_image_files(item_code: str):
	for name in frappe.get_all(
		"File",
		filters={"attached_to_doctype": "Item", "attached_to_name": item_code, "attached_to_field": "image"},
		pluck="name",
	):
		frappe.delete_doc("File", name, ignore_permissions=True, force=True)


@frappe.whitelist(methods=["POST"])
def remove_item_image(item_code: str):
	require_manager()
	_remove_item_image_files(item_code)
	frappe.db.set_value("Item", item_code, "image", None)
	return {"image": None}


# ---------------------------------------------------------------- barcodes & labels


def _ean13_check_digit(code12: str) -> str:
	total = sum(int(c) * (3 if i % 2 else 1) for i, c in enumerate(code12))
	return str((10 - total % 10) % 10)


def _new_internal_barcode() -> str:
	"""EAN-13 in the in-store range (prefix 20-29), unique across Item Barcode."""
	import random

	for _attempt in range(50):
		body = "2" + "".join(random.choice("0123456789") for _i in range(11))
		code = body + _ean13_check_digit(body)
		if not frappe.db.exists("Item Barcode", {"barcode": code}):
			return code
	frappe.throw(_("Could not generate a unique barcode, try again"))


@frappe.whitelist(methods=["POST"])
def generate_barcodes(item_codes):
	"""Give every listed item without a barcode a new EAN-13 barcode."""
	require_manager()
	created = {}
	for code in frappe.parse_json(item_codes) or []:
		item = frappe.get_doc("Item", code)
		if item.barcodes:
			continue
		barcode = _new_internal_barcode()
		item.append("barcodes", {"barcode": barcode, "barcode_type": "EAN"})
		item.flags.ignore_permissions = True
		item.save()
		created[code] = barcode
	return created


@frappe.whitelist()
def label_data(profile: str, item_codes):
	"""Name, price and barcode for printing labels."""
	require_manager()
	p = get_profile(profile)
	out = []
	for code in frappe.parse_json(item_codes) or []:
		item = frappe.db.get_value("Item", code, ["name", "item_name", "stock_uom", "variant_of"], as_dict=True)
		if not item:
			continue
		# variants: print the template name and the attributes (SIZE: L, COLOR: BLACK) on their own lines
		attributes = []
		title = item.item_name
		if item.variant_of:
			title = frappe.db.get_value("Item", item.variant_of, "item_name") or item.item_name
			attributes = frappe.get_all(
				"Item Variant Attribute",
				filters={"parent": item.name},
				fields=["attribute", "attribute_value as value"],
				order_by="idx",
			)
		barcodes = frappe.get_all(
			"Item Barcode",
			filters={"parent": code},
			fields=["barcode", "barcode_type"],
			order_by="idx",
			limit=1,
		)
		out.append(
			{
				"item_code": item.name,
				"item_name": item.item_name,
				"title": title,
				"attributes": attributes,
				"uom": item.stock_uom,
				"rate": get_price(item.name, p.selling_price_list),
				"barcode": barcodes[0].barcode if barcodes else "",
				"barcode_type": barcodes[0].barcode_type if barcodes else "",
			}
		)
	return out


# ---------------------------------------------------------------- import

IMPORT_FIELDS = (
	"item_code", "item_name", "item_group", "stock_uom", "barcode",
	"buying_rate", "selling_rate", "opening_qty", "is_stock_item",
)  # fmt: skip


@frappe.whitelist(methods=["POST"])
def import_items(profile: str, rows, update_existing=1, dry_run=0):
	"""Create or update items from spreadsheet rows. Each row is processed on its own
	(a bad row does not stop the others). Returns one result per row.

	Matching: item_code first, then barcode. New item groups are created; UOMs must exist.
	opening_qty only applies to new stock items.
	"""
	require_manager()
	p = get_profile(profile)
	rows = frappe.parse_json(rows) or []
	if len(rows) > 500:
		frappe.throw(_("Import at most 500 rows per request"))
	uoms = set(frappe.get_all("UOM", pluck="name"))
	results = []
	for i, raw in enumerate(rows):
		row = frappe._dict(
			{k: (raw.get(k) if isinstance(raw.get(k), str) else raw.get(k)) for k in IMPORT_FIELDS}
		)
		for k, v in list(row.items()):
			if isinstance(v, str):
				row[k] = v.strip()
		res = {"row": raw.get("row") or i + 1, "item_name": row.item_name}
		if not cint(dry_run):
			frappe.db.savepoint("one_pos_import")
		try:
			if not row.item_name:
				raise frappe.ValidationError(_("Item name is missing"))
			if row.stock_uom and row.stock_uom not in uoms:
				raise frappe.ValidationError(_("UOM {0} does not exist").format(row.stock_uom))
			barcode = str(row.barcode or "").strip()
			if barcode.endswith(".0"):  # numbers read from Excel
				barcode = barcode[:-2]
			existing = None
			if row.item_code and frappe.db.exists("Item", row.item_code):
				existing = row.item_code
			elif barcode:
				existing = frappe.db.get_value("Item Barcode", {"barcode": barcode}, "parent")
			if existing and not cint(update_existing):
				res.update(status="skipped", item_code=existing, message=_("Already exists"))
				results.append(res)
				continue
			group = row.item_group or None
			if group and not frappe.db.exists("Item Group", group) and not cint(dry_run):
				group = create_item_group(group)
			data = {
				"is_existing": 1 if existing else 0,
				"item_code": existing or row.item_code,
				"item_name": row.item_name,
				"item_group": group,
				"stock_uom": row.stock_uom,
				"barcode": barcode or None,
				"buying_rate": row.buying_rate,
				"selling_rate": row.selling_rate,
				"opening_qty": row.opening_qty if not existing else 0,
				"is_stock_item": cint(row.is_stock_item) if row.is_stock_item not in (None, "") else 1,
			}
			if existing:
				current = get_item(p.name, existing)
				if not barcode:
					data["barcode"] = current["barcode"]
				data["disabled"] = current["disabled"]
				data["description"] = None
			if cint(dry_run):
				res.update(status="update" if existing else "new", item_code=existing or row.item_code or "")
			else:
				saved = save_item(p.name, data)
				res.update(status="updated" if existing else "created", item_code=saved["item_code"])
		except Exception as e:
			if not cint(dry_run):
				frappe.db.rollback(save_point="one_pos_import")
			frappe.clear_messages()
			res.update(status="error", message=frappe.utils.strip_html(str(e)) or e.__class__.__name__)
		results.append(res)
	return results
