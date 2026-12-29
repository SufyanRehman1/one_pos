"""Petty-cash expenses paid out of an open shift (One POS Expense -> Journal Entry)."""

import frappe
from frappe import _
from frappe.utils import flt, nowdate

from one_pos.api.settings import settings
from one_pos.api.shift import require_open_shift
from one_pos.api.utils import get_profile, is_manager, require_manager

ALLOWED_IMAGE_TYPES = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}


def _row(d):
	return {
		"name": d.name,
		"category": d.category,
		"amount": flt(d.amount),
		"mode_of_payment": d.mode_of_payment,
		"remarks": d.remarks,
		"attachment": d.attachment,
		"posting_date": str(d.posting_date),
		"creation": str(d.creation),
		"user": d.user,
		"user_name": frappe.utils.get_fullname(d.user),
		"pos_opening_entry": d.pos_opening_entry,
		"journal_entry": d.journal_entry,
		"docstatus": d.docstatus,
	}


@frappe.whitelist(methods=["POST"])
def add_expense(
	profile: str, category: str, amount, mode_of_payment: str | None = None, remarks: str | None = None
):
	"""Record an expense paid from the drawer. Optional receipt photo as multipart field "file"."""
	p = get_profile(profile)
	opening = require_open_shift(p.name)
	s = settings()
	amount = flt(amount)
	if amount <= 0:
		frappe.throw(_("Enter the amount"))
	row = next((r for r in s.expense_categories if r.category == category), None)
	if not row:
		frappe.throw(
			_("Expense category {0} is not set up. Ask a manager to add it in One POS settings.").format(
				category
			)
		)
	from one_pos.api.utils import user_access

	if not user_access().get("expense"):
		frappe.throw(_("Your manager has not allowed you to record expenses"), frappe.PermissionError)
	limit = flt(s.expense_max_cashier)
	if limit and amount > limit and not is_manager():
		frappe.throw(
			_("Cashiers can record at most {0} per expense").format(
				frappe.format(limit, {"fieldtype": "Currency"})
			)
		)
	if s.expense_require_remarks and not (remarks or "").strip():
		frappe.throw(_("Write what the money was spent on"))

	modes = [r.mode_of_payment for r in p.get("payments") or []]
	if not mode_of_payment:
		mode_of_payment = next(
			(m for m in modes if frappe.get_cached_value("Mode of Payment", m, "type") == "Cash"),
			modes[0] if modes else None,
		)
	if mode_of_payment not in modes:
		frappe.throw(_("{0} is not a payment mode of this counter").format(mode_of_payment))

	doc = frappe.get_doc(
		{
			"doctype": "One POS Expense",
			"category": category,
			"amount": amount,
			"mode_of_payment": mode_of_payment,
			"remarks": remarks,
			"posting_date": nowdate(),
			"company": p.company,
			"pos_profile": p.name,
			"pos_opening_entry": opening,
			"user": frappe.session.user,
			"expense_account": row.account,
		}
	)
	doc.flags.ignore_permissions = True
	doc.insert()

	f = frappe.request.files.get("file") if frappe.request and frappe.request.files else None
	if f:
		content = f.stream.read()
		ext = ALLOWED_IMAGE_TYPES.get((f.mimetype or "").lower())
		if not ext or len(content) > 5 * 1024 * 1024:
			frappe.throw(_("Receipt photo must be a JPG, PNG or WebP image under 5 MB"))
		file_doc = frappe.get_doc(
			{
				"doctype": "File",
				"file_name": f"{doc.name}.{ext}",
				"attached_to_doctype": "One POS Expense",
				"attached_to_name": doc.name,
				"attached_to_field": "attachment",
				"is_private": 1,
				"content": content,
			}
		)
		file_doc.flags.ignore_permissions = True
		file_doc.save()
		doc.attachment = file_doc.file_url

	doc.submit()
	return _row(doc)


def expenses_for_opening(opening_entry: str):
	return frappe.get_all(
		"One POS Expense",
		filters={"pos_opening_entry": opening_entry, "docstatus": 1},
		fields=["*"],
		order_by="creation",
	)


@frappe.whitelist()
def list_expenses(profile: str, opening_entry: str | None = None, from_date=None, to_date=None):
	p = get_profile(profile)
	filters = {"pos_profile": p.name, "docstatus": ["<", 2]}
	if opening_entry:
		filters["pos_opening_entry"] = opening_entry
	if from_date and to_date:
		filters["posting_date"] = ["between", [from_date, to_date]]
	if not is_manager():
		filters["user"] = frappe.session.user
	rows = frappe.get_all(
		"One POS Expense", filters=filters, fields=["*"], order_by="creation desc", limit=500
	)
	return [_row(r) for r in rows]


@frappe.whitelist(methods=["POST"])
def cancel_expense(name: str):
	"""Cancel an expense (and its Journal Entry) while its shift is still open."""
	require_manager()
	doc = frappe.get_doc("One POS Expense", name)
	get_profile(doc.pos_profile)
	if doc.docstatus != 1:
		frappe.throw(_("Only submitted expenses can be cancelled"))
	if (
		doc.pos_opening_entry
		and frappe.db.get_value("POS Opening Entry", doc.pos_opening_entry, "status") != "Open"
	):
		frappe.throw(_("The shift of this expense is already closed"))
	doc.flags.ignore_permissions = True
	doc.cancel()
	return _row(doc)
