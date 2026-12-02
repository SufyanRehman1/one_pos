import frappe
from frappe import _

from one_pos.api.utils import has_pos_access

no_cache = 1


def get_context(context):
	if frappe.session.user == "Guest":
		frappe.local.flags.redirect_location = "/login?redirect-to=/onepos"
		raise frappe.Redirect
	if not has_pos_access():
		frappe.throw(_("You need the One POS Cashier or One POS Manager role"), frappe.PermissionError)

	csrf_token = frappe.sessions.get_csrf_token()
	frappe.db.commit()
	context.csrf_token = csrf_token
	context.no_header = 1
	context.no_footer = 1
	return context
