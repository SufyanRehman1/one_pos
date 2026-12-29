"""Header notifications and the manager's "Sales today" widget."""

import frappe
from frappe import _
from frappe.utils import add_days, flt, getdate, now_datetime, nowdate

from one_pos.api.settings import settings
from one_pos.api.utils import get_profile, is_manager


@frappe.whitelist()
def notifications(profile: str):
	"""Things that need attention, newest / most important first."""
	p = get_profile(profile)
	out = []
	user = frappe.session.user

	# shifts left open from an earlier day
	for e in frappe.get_all(
		"POS Opening Entry",
		filters={"status": "Open", "docstatus": 1, "period_start_date": ["<", nowdate()]},
		fields=["name", "user", "pos_profile", "period_start_date"],
	):
		if e.user == user or is_manager():
			out.append(
				{
					"type": "danger",
					"icon": "clock",
					"title": _("Shift not closed"),
					"detail": _("{0} on {1} since {2}").format(
						frappe.utils.get_fullname(e.user),
						e.pos_profile,
						frappe.utils.format_date(e.period_start_date),
					),
					"route": "/shift",
				}
			)

	# stock running out in this counter's warehouse
	low = flt(settings().low_stock_threshold)
	rows = frappe.db.sql(
		"""select i.name, i.item_name, coalesce(b.actual_qty, 0) as qty
		from `tabItem` i
		left join `tabBin` b on b.item_code = i.name and b.warehouse = %(wh)s
		left join `tabItem Reorder` r on r.parent = i.name and r.warehouse = %(wh)s
		where i.disabled = 0 and i.is_stock_item = 1 and i.has_variants = 0 and i.is_sales_item = 1
			and coalesce(b.actual_qty, 0) <= greatest(coalesce(r.warehouse_reorder_level, 0), %(low)s)
		order by coalesce(b.actual_qty, 0) limit 50""",
		{"wh": p.warehouse, "low": low},
		as_dict=True,
	)
	out_of_stock = [r for r in rows if flt(r.qty) <= 0]
	if out_of_stock:
		out.append(
			{
				"type": "danger",
				"icon": "package-x",
				"title": _("{0} item(s) out of stock").format(len(out_of_stock)),
				"detail": ", ".join(r.item_name for r in out_of_stock[:3])
				+ ("…" if len(out_of_stock) > 3 else ""),
				"route": "/stock",
			}
		)
	low_rows = [r for r in rows if flt(r.qty) > 0]
	if low_rows:
		out.append(
			{
				"type": "warning",
				"icon": "alert-triangle",
				"title": _("{0} item(s) low on stock").format(len(low_rows)),
				"detail": ", ".join(f"{r.item_name} ({frappe.format(r.qty)})" for r in low_rows[:3]),
				"route": "/stock",
			}
		)

	# batches expiring in the next 30 days
	if frappe.db.get_single_value("Stock Settings", "enable_serial_and_batch_no_for_item"):
		exp = frappe.db.sql(
			"""select count(*) from `tabBatch`
			where disabled = 0 and expiry_date between %s and %s and batch_qty > 0""",
			(nowdate(), add_days(nowdate(), 30)),
		)[0][0]
		if exp:
			out.append(
				{
					"type": "warning",
					"icon": "calendar-x",
					"title": _("{0} batch(es) expire within 30 days").format(exp),
					"detail": _("Check the stock and sell them first"),
					"route": "/stock",
				}
			)

	if is_manager():
		due = frappe.db.sql(
			"""select count(*) from `tabPurchase Order`
			where docstatus = 1 and company = %s and per_received < 100 and status not in ('Closed', 'On Hold')
				and schedule_date <= %s""",
			(p.company, nowdate()),
		)[0][0]
		if due:
			out.append(
				{
					"type": "info",
					"icon": "truck",
					"title": _("{0} purchase order(s) due").format(due),
					"detail": _("Expected by today and not fully received"),
					"route": "/purchase",
				}
			)
	return out


@frappe.whitelist()
def sales_today(profile: str):
	"""Today's sales for the company with a comparison to yesterday (same time) and an hourly sparkline."""
	p = get_profile(profile)
	if not is_manager():
		return None
	now = now_datetime()
	today, yesterday = getdate(nowdate()), add_days(getdate(nowdate()), -1)
	q = """select coalesce(sum(base_grand_total), 0) from `tabSales Invoice`
		where docstatus = 1 and company = %s and posting_date = %s and posting_time <= %s"""
	t = flt(frappe.db.sql(q, (p.company, today, now.strftime("%H:%M:%S")))[0][0])
	y = flt(frappe.db.sql(q, (p.company, yesterday, now.strftime("%H:%M:%S")))[0][0])
	hourly = {
		int(r[0]): flt(r[1])
		for r in frappe.db.sql(
			"""select hour(posting_time), sum(base_grand_total) from `tabSales Invoice`
			where docstatus = 1 and company = %s and posting_date = %s group by hour(posting_time)""",
			(p.company, today),
		)
	}
	count = frappe.db.count(
		"Sales Invoice", {"docstatus": 1, "company": p.company, "posting_date": today, "is_return": 0}
	)
	return {
		"total": t,
		"yesterday": y,
		"change": round((t - y) / y * 100, 1) if y else None,
		"invoices": count,
		"hourly": [hourly.get(h, 0) for h in range(0, now.hour + 1)],
	}


# ---------------------------------------------------------------- role dashboards


def _payments_by_mode(where: str, values: dict) -> list[dict]:
	"""Money taken per payment mode; the change given back is taken off the cash mode."""
	rows = frappe.db.sql(
		f"""select sip.mode_of_payment as mode, sum(sip.base_amount) as amount
		from `tabSales Invoice Payment` sip join `tabSales Invoice` si on si.name = sip.parent
		where {where} group by sip.mode_of_payment order by amount desc""",
		values,
		as_dict=True,
	)
	change = flt(frappe.db.sql(f"select coalesce(sum(si.base_change_amount), 0) from `tabSales Invoice` si where {where}", values)[0][0])
	for r in rows:
		r.type = frappe.get_cached_value("Mode of Payment", r.mode, "type")
		r.amount = flt(r.amount)
	if change:
		cash = next((r for r in rows if r.type == "Cash"), None)
		if cash:
			cash.amount -= change
	return rows


@frappe.whitelist()
def cashier_home(profile: str):
	"""Cashier dashboard: their shift, their sales today and money per payment mode."""
	from one_pos.api.shift import get_shift

	p = get_profile(profile)
	user = frappe.session.user
	today = nowdate()
	v = {"user": user, "today": today, "profile": p.name}
	where = "si.docstatus = 1 and si.owner = %(user)s and si.posting_date = %(today)s"
	t = frappe.db.sql(
		f"""select
			coalesce(sum(case when si.is_return = 0 then 1 else 0 end), 0) as bills,
			coalesce(sum(case when si.is_return = 0 then si.base_grand_total else 0 end), 0) as sales,
			coalesce(sum(case when si.is_return = 1 then 1 else 0 end), 0) as returns,
			coalesce(sum(case when si.is_return = 1 then -si.base_grand_total else 0 end), 0) as returns_amount,
			coalesce(sum(si.outstanding_amount), 0) as credit
		from `tabSales Invoice` si where {where}""",
		v,
		as_dict=True,
	)[0]
	items = flt(
		frappe.db.sql(
			f"""select coalesce(sum(sii.stock_qty), 0) from `tabSales Invoice Item` sii
			join `tabSales Invoice` si on si.name = sii.parent where {where} and si.is_return = 0""",
			v,
		)[0][0]
	)
	hourly = {
		int(r[0]): flt(r[1])
		for r in frappe.db.sql(
			f"select hour(si.posting_time), sum(si.base_grand_total) from `tabSales Invoice` si where {where} group by hour(si.posting_time)",
			v,
		)
	}
	now = now_datetime()
	# at least the last 8 hours, more if the first bill was earlier
	first = min([max(now.hour - 7, 0), *hourly])
	recent = frappe.db.sql(
		f"""select si.name, si.posting_time, si.customer_name, si.base_grand_total as total, si.is_return, si.outstanding_amount
		from `tabSales Invoice` si where {where} order by si.creation desc limit 8""",
		v,
		as_dict=True,
	)
	for r in recent:
		r.posting_time = str(r.posting_time)[:5]
	return {
		"shift": get_shift(p.name),
		"bills": int(t.bills),
		"sales": flt(t.sales),
		"net": flt(t.sales) - flt(t.returns_amount),
		"avg_bill": flt(t.sales) / t.bills if t.bills else 0,
		"returns": int(t.returns),
		"returns_amount": flt(t.returns_amount),
		"credit": flt(t.credit),
		"items": items,
		"payments": _payments_by_mode(where, v),
		"hourly": [{"hour": h, "amount": hourly.get(h, 0)} for h in range(first, max(now.hour, first) + 1)],
		"recent": recent,
	}


@frappe.whitelist()
def manager_overview(profile: str):
	"""Manager dashboard, the "needs attention" part: open shifts, cash differences,
	low stock, purchases today and approvals waiting."""
	from one_pos.api.reports import low_stock
	from one_pos.api.utils import require_manager

	require_manager()
	p = get_profile(profile)
	today = nowdate()
	shifts = frappe.get_all(
		"POS Opening Entry",
		filters={"status": "Open", "docstatus": 1, "company": p.company},
		fields=["name", "user", "pos_profile", "period_start_date"],
		order_by="period_start_date",
	)
	for s in shifts:
		s.user_name = frappe.utils.get_fullname(s.user)
		s.period_start_date = str(s.period_start_date)
		s.old = str(getdate(s.period_start_date)) != today
		s.sales = flt(
			frappe.db.sql(
				"""select coalesce(sum(base_grand_total), 0) from `tabSales Invoice`
				where docstatus = 1 and owner = %s and pos_profile = %s and posting_date >= %s""",
				(s.user, s.pos_profile, getdate(s.period_start_date)),
			)[0][0]
		)
	diffs = frappe.db.sql(
		"""select pce.name, pce.user, pce.pos_profile, pce.period_end_date,
			sum(d.difference) as difference, sum(d.expected_amount) as expected, sum(d.closing_amount) as counted
		from `tabPOS Closing Entry` pce join `tabPOS Closing Entry Detail` d on d.parent = pce.name
		where pce.docstatus = 1 and pce.company = %s and pce.period_end_date >= %s
		group by pce.name having abs(sum(d.difference)) >= 1
		order by pce.period_end_date desc limit 10""",
		(p.company, add_days(today, -30)),
		as_dict=True,
	)
	for d in diffs:
		d.user_name = frappe.utils.get_fullname(d.user)
		d.period_end_date = str(d.period_end_date)
	purchases = frappe.db.sql(
		"""select count(*) as bills, coalesce(sum(base_grand_total), 0) as total, coalesce(sum(outstanding_amount), 0) as unpaid
		from `tabPurchase Invoice` where docstatus = 1 and company = %s and posting_date = %s""",
		(p.company, today),
		as_dict=True,
	)[0]
	low = low_stock(profile, limit=8)
	return {
		"open_shifts": shifts,
		"cash_differences": diffs,
		"purchases_today": {"bills": purchases.bills, "total": flt(purchases.total), "unpaid": flt(purchases.unpaid)},
		"low_stock": low,
		"low_stock_count": len(low_stock(profile, limit=500)),
		# discount / return approvals arrive with the POS approval step
		"pending_approvals": [],
	}
