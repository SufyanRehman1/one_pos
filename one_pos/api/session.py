import frappe
from frappe.utils import cint

from one_pos.api.settings import public_settings
from one_pos.api.utils import (
	allowed_profiles,
	buying_price_list,
	can_sell,
	can_see_cost,
	can_view_reports,
	cashier_features,
	get_profile,
	is_admin,
	is_manager,
	require_app,
	user_access,
	user_role,
)


@frappe.whitelist()
def boot():
	"""Everything the app needs on start-up."""
	require_app()
	from one_pos.api.auth import brand, role_home

	user = frappe.session.user
	return {
		"user": user,
		"full_name": frappe.utils.get_fullname(user),
		"user_image": frappe.db.get_value("User", user, "user_image"),
		"role": user_role(),
		"is_manager": is_manager(),
		"is_admin": is_admin(),
		"can_sell": can_sell(),
		"can_view_reports": can_view_reports(),
		"features": cashier_features(),
		"access": user_access(),
		"see_cost": can_see_cost(),
		"desk_access": frappe.db.get_value("User", user, "user_type") == "System User",
		"home": role_home(),
		"brand": brand(),
		"profiles": allowed_profiles(),
	}


@frappe.whitelist()
def get_profile_details(profile: str):
	p = get_profile(profile, view=True)
	company = frappe.get_cached_doc("Company", p.company)
	currency = p.currency or company.default_currency

	payments = [
		{"mode_of_payment": row.mode_of_payment, "default": cint(row.default)}
		for row in p.get("payments") or []
	]
	for row in payments:
		row["type"] = frappe.get_cached_value("Mode of Payment", row["mode_of_payment"], "type")

	address = frappe.db.get_value(
		"Dynamic Link",
		{"link_doctype": "Company", "link_name": p.company, "parenttype": "Address"},
		"parent",
	)
	address_display = ""
	if address:
		a = frappe.db.get_value("Address", address, ["address_line1", "city", "phone"], as_dict=True) or {}
		address_display = ", ".join(x for x in [a.get("address_line1"), a.get("city")] if x)
		if a.get("phone"):
			address_display += f" | {a.get('phone')}"

	return {
		"name": p.name,
		"company": p.company,
		"company_name": company.company_name,
		"company_address": address_display,
		"tax_id": company.tax_id,
		"warehouse": p.warehouse,
		"selling_price_list": p.selling_price_list,
		"buying_price_list": buying_price_list(),
		"currency": currency,
		"currency_symbol": frappe.get_cached_value("Currency", currency, "symbol") or currency,
		"customer": p.customer,
		"payments": payments,
		"item_groups": [row.item_group for row in p.get("item_groups") or []],
		"allow_rate_change": 1 if cint(p.get("allow_rate_change")) or is_manager() else 0,
		"allow_discount_change": 1 if is_manager() or (cint(p.get("allow_discount_change")) and user_access()["discount"]) else 0,
		"update_stock": cint(p.get("update_stock", 1)),
		"letter_head": p.letter_head,
		"is_manager": is_manager(),
		"settings": public_settings(),
	}
