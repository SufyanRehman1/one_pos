"""User management for One POS managers.

A One POS Manager can add Cashier and Executive users, change their details,
counters and password, and switch them off. They can never give the System
Manager role, never edit a user who has any other role (System Managers,
accountants, other managers...) and never edit their own account here.
A System Manager can also give and take away the One POS Manager role.
"""

import re

import frappe
from frappe import _
from frappe.utils import cint, flt

from one_pos.api.auth import email_ready
from one_pos.api.utils import ACCESS_KEYS, CASHIER, EXECUTIVE, MANAGER, has_own_access, is_admin, require_manager, user_access

ROLE_OF = {"cashier": CASHIER, "executive": EXECUTIVE, "manager": MANAGER}
ONE_POS_ROLES = set(ROLE_OF.values())
# roles Frappe gives every user by itself
AUTOMATIC = {"All", "Guest", "Desk User"}
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def assignable_roles() -> list[str]:
	"""Role keys the current user may hand out."""
	return ["cashier", "executive", "manager"] if is_admin() else ["cashier", "executive"]


def _user_roles(name: str) -> set[str]:
	return set(frappe.get_all("Has Role", filters={"parent": name, "parenttype": "User"}, pluck="role"))


def _primary(roles: set[str]) -> str | None:
	for key in ("manager", "cashier", "executive"):
		if ROLE_OF[key] in roles:
			return key
	return None


def can_manage(name: str) -> tuple[bool, str]:
	"""(allowed, reason) for editing this user from One POS."""
	if name in ("Administrator", "Guest"):
		return False, _("This is a system account")
	if name == frappe.session.user:
		return False, _("You can't change your own account here")
	allowed = {ROLE_OF[r] for r in assignable_roles()}
	other = _user_roles(name) - AUTOMATIC - allowed
	if other:
		if MANAGER in other:
			return False, _("Only a System Manager can change a manager")
		return False, _("This user has other ERPNext roles; ask your system administrator")
	return True, ""


def _check_manageable(name: str):
	ok, reason = can_manage(name)
	if not ok:
		frappe.throw(reason, frappe.PermissionError)


def _counters(name: str) -> list[str]:
	return frappe.get_all(
		"POS Profile User", filters={"user": name, "parenttype": "POS Profile"}, pluck="parent", distinct=True
	)


def _default_access() -> dict:
	from one_pos.api.utils import CASHIER_FEATURES, _cashier_setting, _single

	ret = _single("cashier_can_return")
	return {
		**{f: _cashier_setting(f) for f in CASHIER_FEATURES},
		"return": True if ret in (None, "") else bool(cint(ret)),
		"discount": True,
		"expense": True,
		"max_discount": flt(_single("cashier_max_discount")),
	}


@frappe.whitelist()
def options():
	"""What the Users screen may offer."""
	require_manager()
	return {
		"roles": assignable_roles(),
		"counters": frappe.get_all("POS Profile", filters={"disabled": 0}, pluck="name", order_by="name"),
		"email_ready": email_ready(),
		# a new cashier starts with the shop defaults (Settings → Cashier defaults)
		"default_access": _default_access(),
		"password_policy": cint(frappe.db.get_single_value("System Settings", "enable_password_policy")),
		"minimum_password_score": cint(frappe.db.get_single_value("System Settings", "minimum_password_score")),
	}


@frappe.whitelist()
def list_users():
	"""Every user with a One POS role, newest first."""
	require_manager()
	names = frappe.get_all(
		"Has Role",
		filters={"role": ["in", list(ONE_POS_ROLES)], "parenttype": "User", "parent": ["not in", ["Administrator", "Guest"]]},
		pluck="parent",
		distinct=True,
	)
	if not names:
		return []
	rows = frappe.get_all(
		"User",
		filters={"name": ["in", names]},
		fields=["name", "full_name", "first_name", "last_name", "mobile_no", "enabled", "last_login", "last_active", "creation", "user_image"],
		order_by="creation desc",
	)
	out = []
	for r in rows:
		roles = _user_roles(r.name)
		ok, reason = can_manage(r.name)
		out.append(
			{
				"name": r.name,
				"email": r.name,
				"full_name": r.full_name or r.first_name or r.name,
				"mobile_no": r.mobile_no or "",
				"enabled": cint(r.enabled),
				"role": _primary(roles),
				"is_system_manager": "System Manager" in roles,
				"counters": _counters(r.name),
				"last_login": str(r.last_login) if r.last_login else None,
				"last_active": str(r.last_active) if r.last_active else None,
				"creation": str(r.creation),
				"can_edit": ok,
				"locked_reason": reason,
				"is_me": r.name == frappe.session.user,
				"access": user_access(r.name),
				"own_access": has_own_access(r.name),
			}
		)
	return out


def _split_name(full_name: str) -> tuple[str, str]:
	parts = (full_name or "").strip().split(None, 1)
	return (parts[0] if parts else ""), (parts[1] if len(parts) > 1 else "")


def _sync_counters(user: str, counters: list[str], role: str):
	"""Put the user on exactly these POS Profiles (cashiers only use their counters)."""
	wanted = set(counters or []) if role == "cashier" else set()
	enabled = set(frappe.get_all("POS Profile", filters={"disabled": 0}, pluck="name"))
	bad = wanted - enabled
	if bad:
		frappe.throw(_("Unknown counter: {0}").format(", ".join(sorted(bad))))
	current = set(_counters(user))
	for name in sorted(wanted - current):
		profile = frappe.get_doc("POS Profile", name)
		profile.append("applicable_for_users", {"user": user, "default": 1 if len(wanted) == 1 else 0})
		profile.flags.ignore_permissions = True
		profile.save()
	for name in sorted(current - wanted):
		profile = frappe.get_doc("POS Profile", name)
		profile.applicable_for_users = [r for r in profile.applicable_for_users if r.user != user]
		profile.flags.ignore_permissions = True
		profile.save()


def _save_access(user: str, access: dict | None, role: str):
	"""Store a cashier's own access (screens, returns, discounts, expenses)."""
	if role != "cashier" or access is None:
		return
	access = frappe._dict(access)
	name = frappe.db.get_value("One POS User Access", {"user": user})
	doc = frappe.get_doc("One POS User Access", name) if name else frappe.new_doc("One POS User Access")
	doc.user = user
	for k in ACCESS_KEYS:
		doc.set(f"can_{k}", 1 if cint(access.get(k)) else 0)
	doc.max_discount = min(max(flt(access.get("max_discount")), 0), 100)
	doc.flags.ignore_permissions = True
	doc.save()


@frappe.whitelist(methods=["POST"])
def save_user(data):
	"""Create or update a Cashier / Executive (or, for System Managers, Manager) user."""
	require_manager()
	data = frappe._dict(frappe.parse_json(data))
	role = (data.role or "").strip()
	if role not in assignable_roles():
		frappe.throw(_("Choose the role: Cashier or Executive") if not is_admin() else _("Choose a role"), frappe.PermissionError)
	full_name = (data.full_name or "").strip()
	if not full_name:
		frappe.throw(_("Enter the person's name"))
	first, last = _split_name(full_name)
	password = data.password or ""
	mobile = (data.mobile_no or "").strip()
	if mobile and not re.fullmatch(r"[0-9+\-\s()]{7,20}", mobile):
		frappe.throw(_("Mobile number looks wrong. Use digits only, e.g. 03001234567"))

	if data.name:  # ---- existing user
		name = data.name
		if not frappe.db.exists("User", name):
			frappe.throw(_("User {0} not found").format(name))
		_check_manageable(name)
		user = frappe.get_doc("User", name)
	else:  # ---- new user
		email = (data.email or "").strip().lower()
		if not EMAIL_RE.match(email):
			frappe.throw(_("Enter a valid email address. It is the login name."))
		if frappe.db.exists("User", email):
			frappe.throw(_("A user with the email {0} already exists").format(email))
		send_welcome = cint(data.send_welcome) and email_ready()
		if not password and not send_welcome:
			frappe.throw(_("Set a password for the new user"))
		user = frappe.new_doc("User")
		user.email = email
		user.send_welcome_email = 1 if send_welcome and not password else 0

	user.first_name = first
	user.last_name = last
	user.mobile_no = mobile or None
	user.enabled = 1 if cint(data.get("enabled", 1)) else 0
	if password:
		user.new_password = password  # checked against the site password policy on save
		user.logout_all_sessions = 1
	# One POS roles: exactly the chosen one; any other role is left alone
	# (a manageable user has none besides the automatic ones)
	user.roles = [r for r in user.roles if r.role not in ONE_POS_ROLES]
	user.append("roles", {"role": ROLE_OF[role]})
	user.flags.ignore_permissions = True
	user.flags.no_welcome_mail = not user.send_welcome_email
	user.save()

	_sync_counters(user.name, data.counters or [], role)
	_save_access(user.name, data.get("access"), role)
	if role == "cashier" and not _counters(user.name):
		frappe.msgprint(_("{0} has no counter yet, so they can't bill until you add one.").format(full_name), alert=True)
	return next(u for u in list_users() if u["name"] == user.name)


@frappe.whitelist(methods=["POST"])
def send_reset_link(user: str):
	"""Email a "set a new password" link to a cashier / executive."""
	require_manager()
	_check_manageable(user)
	if not email_ready():
		frappe.throw(_("Email is not set up. Set a new password for the user instead."))
	doc = frappe.get_doc("User", user)
	if not doc.enabled:
		frappe.throw(_("Switch the user on first"))
	doc.reset_password(send_email=True)
	return _("Reset link sent to {0}").format(user)


@frappe.whitelist(methods=["POST"])
def set_enabled(user: str, enabled):
	"""Switch a user on or off (off: they can't sign in; their sales stay)."""
	require_manager()
	_check_manageable(user)
	doc = frappe.get_doc("User", user)
	doc.enabled = 1 if cint(enabled) else 0
	doc.flags.ignore_permissions = True
	doc.save()
	return {"name": user, "enabled": doc.enabled}
