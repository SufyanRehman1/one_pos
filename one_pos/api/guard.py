"""API allow-list for cashiers and executives.

Cashiers and executives have no desk. They work only in One POS, whose
methods check roles and hide cost / profit. Frappe's generic APIs
(/api/resource, frappe.client.*, reportview, /api/v2/document ...) follow plain
doctype permissions instead, and a cashier needs "read" on Item and Sales
Invoice for ERPNext's own billing code, which would show fields such as an
item's valuation rate. So for these users only One POS methods and a few
sign-in methods are open; everything else on /api is refused.
Managers and other desk users are not affected.
"""

import re

import frappe
from frappe import _

from one_pos.api.utils import CASHIER, EXECUTIVE

ALLOWED = {
	"login",
	"logout",
	"ping",
	"version",
	"frappe.auth.get_logged_user",
	"frappe.core.doctype.user.user.update_password",
	"frappe.core.doctype.user.user.test_password_strength",
	"frappe.core.doctype.user.user.reset_password",
	"frappe.realtime.get_user_info",
	"frappe.website.doctype.web_page_view.web_page_view.make_view_log",
}
METHOD_PATH = re.compile(r"^/api/(?:v[12]/)?method/([^/?#]+)/?$")


def restricted(user: str) -> bool:
	"""A One POS cashier / executive without any desk role."""
	if user in ("Guest", "Administrator"):
		return False
	if not set(frappe.get_roles(user)) & {CASHIER, EXECUTIVE}:
		return False
	return frappe.get_cached_value("User", user, "user_type") != "System User"


def requested_method() -> str | None:
	"""The API method this request calls ("" for a non-method API such as
	/api/resource), or None if it is not an API request."""
	cmd = frappe.form_dict.get("cmd")
	if cmd:
		return cmd
	path = frappe.request.path if frappe.request else ""
	if not path.startswith("/api/"):
		return None
	m = METHOD_PATH.match(path)
	return m.group(1) if m else ""


def before_request():
	user = frappe.session.user if getattr(frappe.local, "session", None) else "Guest"
	method = requested_method()
	if method is None or not restricted(user):
		return
	if method.startswith("one_pos.") or method in ALLOWED:
		return
	frappe.throw(_("Not allowed. Your account can only use One POS."), frappe.PermissionError)
