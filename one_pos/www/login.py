"""Branded login page (replaces the standard ERPNext /login page).

Frappe serves www pages from the most recently installed app first, so this
file takes the place of frappe/www/login.py. The standard context (social
logins, sign-up switch) is reused; only the look and the redirect change."""

import frappe
import frappe.utils

import one_pos
from frappe import _

from one_pos.api.auth import brand, email_ready, role_home, safe_redirect

no_cache = 1


def get_context(context):
	redirect_to = frappe.local.request.args.get("redirect-to")
	if frappe.session.user != "Guest":
		frappe.local.flags.redirect_location = safe_redirect(redirect_to) or role_home()
		raise frappe.Redirect

	from frappe.www.login import get_context as standard_context

	standard_context(context)
	context.no_header = 1
	context.no_footer = 1
	context.no_cache = 1
	context.brand = brand()
	context.app_version = one_pos.__version__
	context.year = frappe.utils.nowdate()[:4]
	context.email_ready = email_ready()
	context.redirect_to = redirect_to or ""
	context.title = _("Sign in")
	return context
