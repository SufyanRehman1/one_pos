"""Branded "set a new password" page, opened from the reset link in the email
(/update-password?key=...) or by a signed-in user changing their password."""

import frappe
import frappe.utils

import one_pos
from frappe import _

from one_pos.api.auth import brand

no_cache = 1


def get_context(context):
	context.no_header = 1
	context.no_footer = 1
	context.no_cache = 1
	context.brand = brand()
	context.app_version = one_pos.__version__
	context.year = frappe.utils.nowdate()[:4]
	context.key = frappe.local.request.args.get("key") or ""
	context.signed_in = frappe.session.user != "Guest"
	if not context.key and not context.signed_in:
		frappe.local.flags.redirect_location = "/login"
		raise frappe.Redirect
	context.csrf_token = frappe.sessions.get_csrf_token() if context.signed_in else ""
	if context.signed_in:
		frappe.db.commit()  # the CSRF token is kept in the session
	context.title = _("Set a new password")
	return context
