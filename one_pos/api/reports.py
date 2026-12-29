"""Reports for managers: dashboard KPIs, trends, item-wise sales/purchase, low stock."""

import frappe
from frappe.utils import add_days, date_diff, flt, getdate, nowdate

from one_pos.api.settings import settings
from one_pos.api.utils import company_warehouses, get_profile, require_viewer


def _range(from_date, to_date):
	to_date = getdate(to_date or nowdate())
	from_date = getdate(from_date or add_days(to_date, -29))
	if from_date > to_date:
		from_date, to_date = to_date, from_date
	if date_diff(to_date, from_date) > 366:
		from_date = add_days(to_date, -366)
	return from_date, to_date


@frappe.whitelist()
def dashboard(profile: str, from_date=None, to_date=None, only_this_pos=0):
	require_viewer()
	p = get_profile(profile, view=True)
	from_date, to_date = _range(from_date, to_date)
	v = {"company": p.company, "from": from_date, "to": to_date, "profile": p.name}
	pos_cond = " and si.pos_profile = %(profile)s" if frappe.utils.cint(only_this_pos) else ""

	sales = frappe.db.sql(
		f"""select count(*) as invoices, coalesce(sum(si.base_grand_total), 0) as total,
			coalesce(sum(si.base_net_total), 0) as net,
			coalesce(sum(case when si.is_return = 1 then -si.base_grand_total else 0 end), 0) as returns
		from `tabSales Invoice` si
		where si.docstatus = 1 and si.company = %(company)s
			and si.posting_date between %(from)s and %(to)s {pos_cond}""",
		v,
		as_dict=True,
	)[0]

	cost = frappe.db.sql(
		f"""select coalesce(sum(sii.base_net_amount), 0) as revenue,
			coalesce(sum(sii.incoming_rate * sii.stock_qty), 0) as cost
		from `tabSales Invoice Item` sii join `tabSales Invoice` si on si.name = sii.parent
		where si.docstatus = 1 and si.company = %(company)s and si.update_stock = 1
			and si.posting_date between %(from)s and %(to)s {pos_cond}""",
		v,
		as_dict=True,
	)[0]

	exp_cond = " and pos_profile = %(profile)s" if frappe.utils.cint(only_this_pos) else ""
	expenses = flt(
		frappe.db.sql(
			f"""select coalesce(sum(amount), 0) from `tabOne POS Expense`
			where docstatus = 1 and company = %(company)s
				and posting_date between %(from)s and %(to)s {exp_cond}""",
			v,
		)[0][0]
	)

	purchases = frappe.db.sql(
		"""select count(*) as bills, coalesce(sum(base_grand_total), 0) as total
		from `tabPurchase Invoice`
		where docstatus = 1 and company = %(company)s and posting_date between %(from)s and %(to)s""",
		v,
		as_dict=True,
	)[0]

	receivable = frappe.db.sql(
		"""select coalesce(sum(outstanding_amount), 0) from `tabSales Invoice`
		where docstatus = 1 and company = %(company)s and outstanding_amount > 0""",
		v,
	)[0][0]
	payable = frappe.db.sql(
		"""select coalesce(sum(outstanding_amount), 0) from `tabPurchase Invoice`
		where docstatus = 1 and company = %(company)s and outstanding_amount > 0""",
		v,
	)[0][0]

	warehouses = company_warehouses(p.company)
	stock_value = 0
	if warehouses:
		stock_value = frappe.db.sql(
			"select coalesce(sum(stock_value), 0) from `tabBin` where warehouse in %(w)s",
			{"w": tuple(warehouses)},
		)[0][0]

	daily = frappe.db.sql(
		f"""select si.posting_date as date, coalesce(sum(si.base_grand_total), 0) as sales, count(*) as invoices
		from `tabSales Invoice` si
		where si.docstatus = 1 and si.company = %(company)s and si.posting_date between %(from)s and %(to)s {pos_cond}
		group by si.posting_date order by si.posting_date""",
		v,
		as_dict=True,
	)
	daily_profit = {
		str(r.date): flt(r.profit)
		for r in frappe.db.sql(
			f"""select si.posting_date as date, sum(sii.base_net_amount - sii.incoming_rate * sii.stock_qty) as profit
			from `tabSales Invoice Item` sii join `tabSales Invoice` si on si.name = sii.parent
			where si.docstatus = 1 and si.company = %(company)s and si.update_stock = 1
				and si.posting_date between %(from)s and %(to)s {pos_cond}
			group by si.posting_date""",
			v,
			as_dict=True,
		)
	}
	by_day = {str(r.date): r for r in daily}
	series = []
	d = from_date
	while d <= to_date:
		key = str(d)
		row = by_day.get(key)
		series.append(
			{
				"date": key,
				"sales": flt(row.sales) if row else 0,
				"invoices": row.invoices if row else 0,
				"profit": daily_profit.get(key, 0),
			}
		)
		d = add_days(d, 1)

	top_items = frappe.db.sql(
		f"""select sii.item_code, sii.item_name, sum(sii.stock_qty) as qty, sum(sii.base_net_amount) as amount
		from `tabSales Invoice Item` sii join `tabSales Invoice` si on si.name = sii.parent
		where si.docstatus = 1 and si.company = %(company)s and si.posting_date between %(from)s and %(to)s {pos_cond}
		group by sii.item_code, sii.item_name order by amount desc limit 10""",
		v,
		as_dict=True,
	)

	by_mode = frappe.db.sql(
		f"""select sip.mode_of_payment, sum(sip.base_amount) as amount
		from `tabSales Invoice Payment` sip join `tabSales Invoice` si on si.name = sip.parent
		where si.docstatus = 1 and si.company = %(company)s and si.posting_date between %(from)s and %(to)s {pos_cond}
		group by sip.mode_of_payment order by amount desc""",
		v,
		as_dict=True,
	)

	by_cashier = frappe.db.sql(
		f"""select si.owner as user, count(*) as invoices, sum(si.base_grand_total) as amount
		from `tabSales Invoice` si
		where si.docstatus = 1 and si.company = %(company)s and si.is_pos = 1
			and si.posting_date between %(from)s and %(to)s {pos_cond}
		group by si.owner order by amount desc""",
		v,
		as_dict=True,
	)
	for r in by_cashier:
		r["name"] = frappe.utils.get_fullname(r.user)

	# the same number of days just before, for "vs previous period"
	days = (getdate(to_date) - getdate(from_date)).days + 1
	pv = {**v, "from": add_days(from_date, -days), "to": add_days(from_date, -1)}
	prev = frappe.db.sql(
		f"""select count(*) as invoices, coalesce(sum(si.base_grand_total), 0) as total
		from `tabSales Invoice` si where si.docstatus = 1 and si.company = %(company)s
			and si.posting_date between %(from)s and %(to)s {pos_cond}""",
		pv,
		as_dict=True,
	)[0]
	prev_profit = flt(
		frappe.db.sql(
			f"""select coalesce(sum(sii.base_net_amount - sii.incoming_rate * sii.stock_qty), 0)
			from `tabSales Invoice Item` sii join `tabSales Invoice` si on si.name = sii.parent
			where si.docstatus = 1 and si.company = %(company)s and si.update_stock = 1
				and si.posting_date between %(from)s and %(to)s {pos_cond}""",
			pv,
		)[0][0]
	)

	# counter (POS Profile) comparison: stays meaningful when more branches are added
	by_counter = frappe.db.sql(
		"""select coalesce(nullif(si.pos_profile, ''), 'Desk') as counter, count(*) as invoices,
			sum(si.base_grand_total) as amount
		from `tabSales Invoice` si
		where si.docstatus = 1 and si.company = %(company)s and si.posting_date between %(from)s and %(to)s
		group by counter order by amount desc""",
		v,
		as_dict=True,
	)
	counter_profit = {
		r.counter: flt(r.profit)
		for r in frappe.db.sql(
			"""select coalesce(nullif(si.pos_profile, ''), 'Desk') as counter,
				sum(sii.base_net_amount - sii.incoming_rate * sii.stock_qty) as profit
			from `tabSales Invoice Item` sii join `tabSales Invoice` si on si.name = sii.parent
			where si.docstatus = 1 and si.company = %(company)s and si.update_stock = 1
				and si.posting_date between %(from)s and %(to)s
			group by counter""",
			v,
			as_dict=True,
		)
	}
	for r in by_counter:
		r["amount"] = flt(r.amount)
		r["profit"] = counter_profit.get(r.counter, 0)

	gross_profit = flt(cost.revenue) - flt(cost.cost)
	return {
		"by_counter": by_counter,
		"prev": {"sales_total": flt(prev.total), "invoices": prev.invoices, "gross_profit": prev_profit},
		"from_date": str(from_date),
		"to_date": str(to_date),
		"sales_total": flt(sales.total),
		"sales_net": flt(sales.net),
		"invoices": sales.invoices,
		"avg_bill": flt(sales.total) / sales.invoices if sales.invoices else 0,
		"returns": flt(sales.returns),
		"gross_profit": gross_profit,
		"expenses": expenses,
		"net_profit": gross_profit - expenses,
		"margin_percent": round(gross_profit / flt(cost.revenue) * 100, 1) if flt(cost.revenue) else 0,
		"purchases_total": flt(purchases.total),
		"purchase_bills": purchases.bills,
		"receivable": flt(receivable),
		"payable": flt(payable),
		"stock_value": flt(stock_value),
		"series": series,
		"top_items": top_items,
		"by_mode": by_mode,
		"by_cashier": by_cashier,
		"low_stock": low_stock(profile, limit=15),
	}


@frappe.whitelist()
def low_stock(profile: str, limit=50):
	require_viewer()
	p = get_profile(profile, view=True)
	return frappe.db.sql(
		"""select b.item_code, i.item_name, b.warehouse, b.actual_qty, i.stock_uom,
			coalesce(r.warehouse_reorder_level, 0) as reorder_level,
			coalesce(r.warehouse_reorder_qty, 0) as reorder_qty
		from `tabBin` b
		join `tabItem` i on i.name = b.item_code and i.disabled = 0 and i.is_stock_item = 1
		left join `tabItem Reorder` r on r.parent = b.item_code and r.warehouse = b.warehouse
		where b.warehouse = %(warehouse)s and i.has_variants = 0
			and b.actual_qty <= greatest(coalesce(r.warehouse_reorder_level, 0), %(low)s)
		order by b.actual_qty asc limit %(limit)s""",
		# same rule as the billing screen: the item's re-order level or the One POS "low stock" level
		{"warehouse": p.warehouse, "limit": min(frappe.utils.cint(limit) or 50, 500), "low": flt(settings().low_stock_threshold)},
		as_dict=True,
	)


@frappe.whitelist()
def item_wise_sales(profile: str, from_date=None, to_date=None, item_group: str | None = None):
	require_viewer()
	p = get_profile(profile, view=True)
	from_date, to_date = _range(from_date, to_date)
	v = {"company": p.company, "from": from_date, "to": to_date}
	cond = ""
	if item_group:
		from one_pos.api.utils import item_group_children

		cond = " and sii.item_group in %(groups)s"
		v["groups"] = tuple(item_group_children(item_group))
	rows = frappe.db.sql(
		f"""select sii.item_code, sii.item_name, sii.item_group, sii.stock_uom as uom,
			sum(sii.stock_qty) as qty, sum(sii.base_net_amount) as amount,
			sum(sii.incoming_rate * sii.stock_qty) as cost
		from `tabSales Invoice Item` sii join `tabSales Invoice` si on si.name = sii.parent
		where si.docstatus = 1 and si.company = %(company)s and si.posting_date between %(from)s and %(to)s {cond}
		group by sii.item_code, sii.item_name, sii.item_group, sii.stock_uom
		order by amount desc""",
		v,
		as_dict=True,
	)
	for r in rows:
		r.profit = flt(r.amount) - flt(r.cost)
		r.margin_percent = round(r.profit / flt(r.amount) * 100, 1) if flt(r.amount) else 0
	return rows


@frappe.whitelist()
def item_wise_purchases(profile: str, from_date=None, to_date=None):
	require_viewer()
	p = get_profile(profile, view=True)
	from_date, to_date = _range(from_date, to_date)
	return frappe.db.sql(
		"""select pii.item_code, pii.item_name, pii.stock_uom as uom, sum(pii.stock_qty) as qty,
			sum(pii.base_net_amount) as amount,
			sum(pii.base_net_amount) / nullif(sum(pii.stock_qty), 0) as avg_rate
		from `tabPurchase Invoice Item` pii join `tabPurchase Invoice` pi on pi.name = pii.parent
		where pi.docstatus = 1 and pi.company = %(company)s and pi.posting_date between %(from)s and %(to)s
		group by pii.item_code, pii.item_name, pii.stock_uom order by amount desc""",
		{"company": p.company, "from": from_date, "to": to_date},
		as_dict=True,
	)


@frappe.whitelist()
def customer_dues(profile: str):
	"""Customers with unpaid (udhaar) balances."""
	require_viewer()
	p = get_profile(profile, view=True)
	return frappe.db.sql(
		"""select customer, customer_name, count(*) as invoices, sum(outstanding_amount) as outstanding,
			min(posting_date) as oldest
		from `tabSales Invoice`
		where docstatus = 1 and company = %(company)s and outstanding_amount > 0
		group by customer, customer_name order by outstanding desc""",
		{"company": p.company},
		as_dict=True,
	)
