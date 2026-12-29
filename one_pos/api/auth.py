"""Login page helpers: branding, and where each role lands after signing in."""

import frappe
from frappe.utils import cint

from one_pos.api.utils import has_pos_access, is_admin, user_role

DEFAULT_NAME = "OnePOS"
# hex values of the brand colours offered in One POS Settings (Look)
COLOURS = {
	"onepos": ("#0b8e6f", "#0a725b", "#0b4b3e"),
	"blue": ("#2563eb", "#1d4ed8", "#1e3a8a"),
	"teal": ("#0d9488", "#0f766e", "#134e4a"),
	"indigo": ("#4f46e5", "#4338ca", "#312e81"),
	"violet": ("#7c3aed", "#6d28d9", "#4c1d95"),
	"emerald": ("#059669", "#047857", "#064e3b"),
	"rose": ("#e11d48", "#be123c", "#881337"),
	"orange": ("#ea580c", "#c2410c", "#7c2d12"),
	"slate": ("#475569", "#334155", "#0f172a"),
}

# where each One POS role starts (paths inside /onepos)
ROLE_HOME = {"cashier": "/onepos/dashboard", "manager": "/onepos/dashboard", "executive": "/onepos/dashboard"}


def _setting(field):
	try:
		return frappe.db.get_single_value("One POS Settings", field)
	except Exception:  # settings table not there yet (during install)
		return None


BRAND_DIR = "/assets/one_pos/brand/"
# the One POS logo gradient (aqua -> teal -> green), used with the default "onepos" colour
LOGO_GRADIENT = ("#14d1c4", "#0ea987", "#2fc65c")


def brand() -> dict:
	"""Name, logos and colours for the sign-in pages and the app. Safe to show to guests."""
	colour = _setting("theme_color") or "onepos"
	c600, c700, c900 = COLOURS.get(colour, COLOURS["onepos"])
	custom_logo = _setting("brand_logo") or ""
	g1, g2, g3 = LOGO_GRADIENT if colour == "onepos" else (c600, c700, c900)
	return {
		"name": _setting("brand_name") or DEFAULT_NAME,
		"custom_logo": bool(custom_logo),
		# square-ish icon: sidebar, favicon, small places
		"mark": custom_logo or BRAND_DIR + "onepos-mark.png",
		# full logo for light and for dark backgrounds
		"logo": custom_logo or BRAND_DIR + "onepos-logo.png",
		"logo_dark": custom_logo or BRAND_DIR + "onepos-logo-dark.png",
		"favicon": custom_logo or BRAND_DIR + "favicon-32.png",
		"tagline": _setting("brand_tagline") or "Billing, stock and reports in one place",
		"colour": colour,
		"c600": c600,
		"c700": c700,
		"c900": c900,
		"g1": g1,
		"g2": g2,
		"g3": g3,
	}


def role_home(user=None) -> str:
	"""The dashboard a user lands on after login."""
	user = user or frappe.session.user
	if user == "Guest":
		return "/login"
	role = user_role(user)
	# a System Manager without a One POS role works in the ERPNext desk
	if is_admin(user) and role == "manager" and not frappe.db.exists(
		"Has Role", {"parent": user, "role": "One POS Manager", "parenttype": "User"}
	):
		return "/desk"
	return ROLE_HOME.get(role) or "/desk"


def _desk_user(user) -> bool:
	return frappe.db.get_value("User", user, "user_type") == "System User"


def safe_redirect(redirect_to: str | None, user=None) -> str | None:
	"""Keep a ?redirect-to= target only if it is on this site and the user can open it."""

	user = user or frappe.session.user
	if not redirect_to:
		return None
	redirect_to = redirect_to.strip()
	# only same-site paths: no scheme, no //host, no back-slash tricks
	if not redirect_to.startswith("/") or redirect_to.startswith("//") or "\\" in redirect_to:
		return None
	if redirect_to.rstrip("/") in ("/login", "/update-password", "/logout"):
		return None
	is_desk_path = redirect_to.startswith(("/app", "/desk"))
	if is_desk_path and not _desk_user(user):
		return None
	if redirect_to.startswith("/onepos") and not has_pos_access(user):
		return None
	return redirect_to


@frappe.whitelist()
def after_login(redirect_to: str | None = None) -> str:
	"""Called by the login page once signed in: the page to open next."""
	return safe_redirect(redirect_to) or role_home()


def email_ready() -> bool:
	"""Is outgoing email set up? (Password reset links need it.)"""
	return bool(
		frappe.db.exists("Email Account", {"enable_outgoing": 1, "default_outgoing": 1})
		or cint(frappe.conf.get("mail_server") and 1)
	)
