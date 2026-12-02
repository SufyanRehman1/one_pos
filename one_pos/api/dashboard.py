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
