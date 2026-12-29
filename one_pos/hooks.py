app_name = "one_pos"
app_title = "One POS"
app_publisher = "One POS"
app_description = (
	"All-in-one Point of Sale for ERPNext v16: billing, items, pricing, stock, purchasing and reports"
)
app_email = "admin@example.com"
app_license = "mit"

required_apps = ["erpnext"]

# Single-page app served at /onepos (all sub-routes go to the same page)
website_route_rules = [
	{"from_route": "/onepos/<path:app_path>", "to_route": "onepos"},
]

# Tile on the Frappe apps screen (/apps)
add_to_apps_screen = [
	{
		"name": "one_pos",
		"logo": "/assets/one_pos/brand/icon-192.png",
		"title": "One POS",
		"route": "/onepos",
		"has_permission": "one_pos.api.utils.has_pos_access",
	}
]

before_install = "one_pos.install.create_roles"
after_install = "one_pos.install.after_install"
before_migrate = "one_pos.install.create_roles"
after_migrate = "one_pos.install.after_install"

# cashiers and executives may only call One POS methods (see api/guard.py)
before_request = ["one_pos.api.guard.before_request"]

# daily site backup (only when switched on in One POS Settings)
scheduler_events = {"daily_long": ["one_pos.api.backup.scheduled_backup"]}
