"""Cashier shifts using ERPNext's own POS Opening Entry and POS Closing Entry.

Rules (enforced by ERPNext, mirrored here so the UI can explain them):
* A POS Profile (counter) can have only one open POS Opening Entry, and a
  user can have only one open entry at a time.
* Every sale (Sales Invoice with is_created_using_pos = 1) needs an open
  entry for its POS Profile dated today. One POS also requires that the entry
  belongs to the user making the sale, because ERPNext's POS Closing Entry
  only collects the opening user's invoices.
* Closing builds the POS Closing Entry with ERPNext's
  make_closing_entry_from_opening(). Expected amount = opening amount plus
  collections.

Blind count (One POS Settings): cashiers enter the counted cash without
seeing the expected amounts. Those and the difference are shown after the shift
is closed (managers always see them).

Petty-cash expenses (One POS Expense) paid during the shift are subtracted from
the expected amount of the payment mode they were paid with.
"""

import frappe
from frappe import _
from frappe.utils import flt, getdate, now_datetime, nowdate

from one_pos.api.settings import settings
from one_pos.api.utils import get_profile, is_manager, require_access

POS_INVOICE_MODE_MSG = _(
	"POS Settings → 'Invoice Type Created via POS Screen' is set to 'POS Invoice'. "
	"One POS creates Sales Invoices; set it to 'Sales Invoice' (or leave it empty)."
)


def pos_settings_error():
	if frappe.db.get_single_value("POS Settings", "invoice_type") == "POS Invoice":
		return POS_INVOICE_MODE_MSG
	return None


def open_entry_for_profile(profile_name: str):
	rows = frappe.get_all(
		"POS Opening Entry",
		filters={"pos_profile": profile_name, "status": "Open", "docstatus": 1},
		fields=["name", "user", "period_start_date", "company"],
		order_by="period_start_date desc",
		limit=1,
	)
	return rows[0] if rows else None


def require_open_shift(profile_name: str):
	"""Called before every sale / return. Returns the open POS Opening Entry name."""
	err = pos_settings_error()
	if err:
		frappe.throw(err)
	entry = open_entry_for_profile(profile_name)
	if not entry:
		frappe.throw(_("Open the shift (POS Opening Entry) before billing"), title=_("Shift not open"))
	if entry.user != frappe.session.user:
		frappe.throw(
			_("This counter is open by {0}. Ask them to close their shift first.").format(
				frappe.utils.get_fullname(entry.user)
			),
			title=_("Counter in use"),
		)
	if getdate(entry.period_start_date) != getdate(nowdate()):
		frappe.throw(
			_("Your shift from {0} is still open. Close it and open a new shift for today.").format(
				frappe.utils.format_date(entry.period_start_date)
			),
			title=_("Old shift open"),
		)
	return entry.name


@frappe.whitelist()
def get_shift(profile: str):
	"""Shift status of a counter for the current user."""
	p = get_profile(profile)
	entry = open_entry_for_profile(p.name)
	out = {
		"settings_error": pos_settings_error(),
		"open": False,
		"is_mine": False,
		"outdated": False,
		"can_close": False,
	}
	last = frappe.get_all(
		"POS Closing Entry",
		filters={"pos_profile": p.name, "docstatus": 1},
		fields=["name", "user", "period_end_date"],
		order_by="period_end_date desc",
		limit=1,
	)
	if last:
		counted = frappe.get_all(
			"POS Closing Entry Detail",
			filters={"parent": last[0].name},
			fields=["mode_of_payment", "closing_amount"],
		)
		out["last_closing"] = {
			"name": last[0].name,
			"user_name": frappe.utils.get_fullname(last[0].user),
			"period_end_date": str(last[0].period_end_date),
			"counted": {c.mode_of_payment: flt(c.closing_amount) for c in counted},
		}
	if not entry:
		return out
	doc = frappe.get_doc("POS Opening Entry", entry.name)
	mine = entry.user == frappe.session.user
	out.update(
		{
			"open": True,
			"name": entry.name,
			"user": entry.user,
			"user_name": frappe.utils.get_fullname(entry.user),
			"period_start_date": str(entry.period_start_date),
			"is_mine": mine,
			"outdated": getdate(entry.period_start_date) != getdate(nowdate()),
			"can_close": mine or (is_manager() and bool(settings().manager_can_close_others)),
			"balance_details": [
				{"mode_of_payment": d.mode_of_payment, "opening_amount": flt(d.opening_amount)}
				for d in doc.balance_details
			],
		}
	)
	return out


@frappe.whitelist(methods=["POST"])
def open_shift(profile: str, balances=None):
	"""Create and submit a POS Opening Entry for the current user."""
	p = get_profile(profile)
	err = pos_settings_error()
	if err:
		frappe.throw(err)
	amounts = {}
	for row in frappe.parse_json(balances) or []:
		row = frappe._dict(row)
		if row.mode_of_payment:
			amounts[row.mode_of_payment] = flt(row.opening_amount)

	if settings().require_opening_amount and not sum(amounts.values()):
		frappe.throw(_("Enter the opening cash amount"))

	doc = frappe.new_doc("POS Opening Entry")
	doc.flags.ignore_permissions = True
	doc.pos_profile = p.name
	doc.company = p.company
	doc.user = frappe.session.user
	doc.period_start_date = now_datetime()
	doc.posting_date = nowdate()
	for row in p.get("payments") or []:
		doc.append(
			"balance_details",
			{"mode_of_payment": row.mode_of_payment, "opening_amount": amounts.get(row.mode_of_payment, 0)},
		)
	doc.insert()
	doc.submit()
	return get_shift(p.name)


def _closing_doc(p, entry_name: str):
	from erpnext.accounts.doctype.pos_closing_entry.pos_closing_entry import (
		make_closing_entry_from_opening,
	)

	opening = frappe.get_doc("POS Opening Entry", entry_name)
	closing = make_closing_entry_from_opening(opening)
	closing.flags.ignore_permissions = True

	# make_closing_entry_from_opening leaves opening_amount = 0 and expected =
	# collections only; add the opening float like ERPNext's POS screen does.
	by_mode = {row.mode_of_payment: row for row in closing.payment_reconciliation}
	for d in opening.balance_details:
		row = by_mode.get(d.mode_of_payment)
		if not row:
			row = closing.append(
				"payment_reconciliation",
				{"mode_of_payment": d.mode_of_payment, "opening_amount": 0, "expected_amount": 0},
			)
			by_mode[d.mode_of_payment] = row
		row.opening_amount = flt(d.opening_amount)
		row.expected_amount = flt(row.expected_amount) + flt(d.opening_amount)

	from one_pos.api.expenses import expenses_for_opening

	expenses = expenses_for_opening(opening.name)
	for e in expenses:
		row = by_mode.get(e.mode_of_payment)
		if not row:
			row = closing.append(
				"payment_reconciliation",
				{"mode_of_payment": e.mode_of_payment, "opening_amount": 0, "expected_amount": 0},
			)
			by_mode[e.mode_of_payment] = row
		row.expected_amount = flt(row.expected_amount) - flt(e.amount)
	closing.flags.one_pos_expenses = expenses
	return opening, closing


def _expense_rows(expenses):
	return [
		{
			"name": e.name,
			"category": e.category,
			"amount": flt(e.amount),
			"mode_of_payment": e.mode_of_payment,
			"remarks": e.remarks,
		}
		for e in expenses
	]


def _invoice_stats(closing):
	sales = [d for d in closing.sales_invoices if not d.is_return]
	returns = [d for d in closing.sales_invoices if d.is_return]
	return {
		"invoices": len(sales),
		"returns_count": len(returns),
		"returns_amount": abs(sum(flt(d.grand_total) for d in returns)),
		"grand_total": flt(closing.grand_total),
		"net_total": flt(closing.net_total),
		"total_quantity": flt(closing.total_quantity),
		"total_taxes": flt(closing.total_taxes_and_charges),
	}


def _get_closable_entry(p, entry_name: str | None):
	entry = open_entry_for_profile(p.name)
	if not entry or (entry_name and entry.name != entry_name):
		frappe.throw(_("There is no open shift on this counter"))
	if entry.user != frappe.session.user and not (is_manager() and settings().manager_can_close_others):
		frappe.throw(
			_("Only {0} can close this shift").format(frappe.utils.get_fullname(entry.user)),
			frappe.PermissionError,
		)
	return entry


@frappe.whitelist()
def closing_preview(profile: str):
	"""Data for the closing screen. Expected amounts are hidden from cashiers (blind count)."""
	p = get_profile(profile)
	entry = _get_closable_entry(p, None)
	opening, closing = _closing_doc(p, entry.name)
	show_expected = is_manager() or not settings().blind_count
	stats = _invoice_stats(closing)
	if not show_expected:  # blind count: totals would give the expected cash away
		for key in ("grand_total", "net_total", "returns_amount", "total_taxes"):
			stats[key] = None
	return {
		"opening_entry": opening.name,
		"user": opening.user,
		"user_name": frappe.utils.get_fullname(opening.user),
		"period_start_date": str(opening.period_start_date),
		"show_expected": show_expected,
		**stats,
		"expenses": _expense_rows(closing.flags.one_pos_expenses or []),
		"expenses_total": sum(flt(e.amount) for e in closing.flags.one_pos_expenses or []),
		"remarks_limit": flt(settings().difference_remarks_limit),
		"payments": [
			{
				"mode_of_payment": row.mode_of_payment,
				"opening_amount": flt(row.opening_amount),
				"expected_amount": flt(row.expected_amount) if show_expected else None,
			}
			for row in closing.payment_reconciliation
		],
	}


@frappe.whitelist(methods=["POST"])
def close_shift(profile: str, opening_entry: str, counted=None, remarks: str | None = None):
	"""Create and submit the POS Closing Entry with the counted amounts."""
	p = get_profile(profile)
	entry = _get_closable_entry(p, opening_entry)
	_opening, closing = _closing_doc(p, entry.name)

	counted_by_mode = {}
	for row in frappe.parse_json(counted) or []:
		row = frappe._dict(row)
		if row.mode_of_payment:
			counted_by_mode[row.mode_of_payment] = flt(row.closing_amount)
	for row in closing.payment_reconciliation:
		row.closing_amount = counted_by_mode.get(row.mode_of_payment, 0)
		row.difference = flt(row.closing_amount) - flt(row.expected_amount)
	limit = flt(settings().difference_remarks_limit)
	if limit and not (remarks or "").strip():
		if any(abs(flt(r.difference)) > limit for r in closing.payment_reconciliation):
			frappe.throw(
				_("The count does not match. Write a remark explaining the difference."),
				title=_("Remarks required"),
			)
	closing.insert()
	closing.submit()
	if (remarks or "").strip():
		# POS Closing Entry has no remarks field; keep them as a comment on it
		closing.add_comment("Comment", text=frappe.utils.escape_html(remarks.strip()))
	return closing_summary(closing.name)


@frappe.whitelist()
def closing_summary(name: str):
	"""Z-report data for a submitted POS Closing Entry."""
	require_access()
	doc = frappe.get_doc("POS Closing Entry", name)
	get_profile(doc.pos_profile)
	if doc.user != frappe.session.user and doc.owner != frappe.session.user and not is_manager():
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	return {
		"name": doc.name,
		"pos_profile": doc.pos_profile,
		"opening_entry": doc.pos_opening_entry,
		"user": doc.user,
		"user_name": frappe.utils.get_fullname(doc.user),
		"closed_by": frappe.utils.get_fullname(doc.owner),
		"period_start_date": str(doc.period_start_date),
		"period_end_date": str(doc.period_end_date),
		"posting_date": str(doc.posting_date),
		"status": doc.status,
		**_invoice_stats(doc),
		"taxes": [{"account_head": t.account_head, "amount": flt(t.amount)} for t in doc.taxes],
		"remarks": frappe.db.get_value(
			"Comment",
			{"reference_doctype": "POS Closing Entry", "reference_name": doc.name, "comment_type": "Comment"},
			"content",
			order_by="creation asc",
		),
		"expenses": _expense_rows(_shift_expenses(doc.pos_opening_entry)),
		"payments": [
			{
				"mode_of_payment": row.mode_of_payment,
				"opening_amount": flt(row.opening_amount),
				"expected_amount": flt(row.expected_amount),
				"closing_amount": flt(row.closing_amount),
				"difference": flt(row.difference),
			}
			for row in doc.payment_reconciliation
		],
	}


@frappe.whitelist()
def list_closings(profile: str, start=0, page_length=20):
	p = get_profile(profile)
	filters = {"pos_profile": p.name, "docstatus": 1}
	if not is_manager():
		filters["user"] = frappe.session.user
	rows = frappe.get_all(
		"POS Closing Entry",
		filters=filters,
		fields=["name", "user", "period_start_date", "period_end_date", "grand_total", "status"],
		order_by="period_end_date desc",
		start=int(start or 0),
		page_length=min(int(page_length or 20), 100),
	)
	for r in rows:
		r.user_name = frappe.utils.get_fullname(r.user)
		r.difference = flt(
			frappe.db.sql(
				"select sum(difference) from `tabPOS Closing Entry Detail` where parent = %s", r.name
			)[0][0]
		)
	return rows


def _shift_expenses(opening_entry):
	from one_pos.api.expenses import expenses_for_opening

	return expenses_for_opening(opening_entry) if opening_entry else []
