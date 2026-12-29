import os

import frappe

MANAGER = "One POS Manager"
CASHIER = "One POS Cashier"
EXECUTIVE = "One POS Executive"
ROLES = (MANAGER, CASHIER, EXECUTIVE)
# Only managers open the ERPNext desk. Cashiers and executives work in One POS
# alone: without desk access they cannot open item, cost or ledger screens in
# /desk, and Frappe makes them "Website Users".
DESK_ACCESS = {MANAGER: 1, CASHIER: 0, EXECUTIVE: 0}

# One POS saves documents with ignore_permissions after its own role checks
# (see one_pos/api/utils.py). Several ERPNext code paths still check the
# session user's own permissions, so the roles get these permissions:
#
# Cashier (minimal):
# * Account: "select" only. erpnext.accounts.party.check_account_permission
#   runs for every invoice. Select lets the user pick an account in a link
#   field but not open or list the chart of accounts.
# * Item: read. erpnext.stock.get_item_details calls item.check_permission().
# * Sales Invoice: read + create on their own invoices. Returns are built with
#   frappe.model.mapper.get_mapped_doc, which checks read and create.
# * Customer: read + create (customers are added from the billing screen).
# * POS Profile: read. get_item_details checks it for POS invoices.
# * Batch: select + read. erpnext.stock.doctype.batch.batch.get_batch_qty checks it.
# * Serial and Batch Bundle: create + submit (ERPNext makes one for every batch /
#   serial item on an invoice). Serial No: read.
# * POS Opening / Closing Entry: read, write, create, submit on their own shifts
#   (closing updates the opening entry with a normal save).
#
# Executive: no document permissions at all. Dashboards and reports read the
# data through One POS methods that check the role first.
#
# Manager (store manager): full rights on the documents One POS creates, so
# ERPNext checks such as get_stock_balance_for (Stock Reconciliation write)
# pass and the "Open in desk" links work.
FULL = {"select": 1, "read": 1, "write": 1, "create": 1, "submit": 1, "print": 1, "report": 1, "export": 1}
MASTER = {"select": 1, "read": 1, "write": 1, "create": 1, "report": 1, "export": 1}
PERMISSIONS = [
	# doctype, role, if_owner, rights
	("Account", CASHIER, 0, {"select": 1}),
	("Item", CASHIER, 0, {"select": 1, "read": 1}),
	("Customer", CASHIER, 0, {"select": 1, "read": 1, "create": 1}),
	("POS Profile", CASHIER, 0, {"select": 1, "read": 1}),
	("Sales Invoice", CASHIER, 1, {"read": 1, "create": 1, "print": 1}),
	("Batch", CASHIER, 0, {"select": 1, "read": 1}),
	("Serial No", CASHIER, 0, {"select": 1, "read": 1}),
	("Serial and Batch Bundle", CASHIER, 0, {"select": 1, "read": 1, "write": 1, "create": 1, "submit": 1}),
	("POS Opening Entry", CASHIER, 1, {"read": 1, "write": 1, "create": 1, "submit": 1, "print": 1}),
	("POS Closing Entry", CASHIER, 1, {"read": 1, "write": 1, "create": 1, "submit": 1, "print": 1}),
	("Account", MANAGER, 0, {"select": 1}),
	("POS Profile", MANAGER, 0, {"select": 1, "read": 1}),
	("Item", MANAGER, 0, MASTER),
	("Item Price", MANAGER, 0, MASTER),
	("Item Group", MANAGER, 0, MASTER),
	("Customer", MANAGER, 0, MASTER),
	("Supplier", MANAGER, 0, MASTER),
	("Sales Invoice", MANAGER, 0, FULL),
	("Purchase Invoice", MANAGER, 0, FULL),
	("Purchase Order", MANAGER, 0, FULL),
	("Stock Entry", MANAGER, 0, FULL),
	("Stock Reconciliation", MANAGER, 0, FULL),
	("Batch", MANAGER, 0, MASTER),
	("Serial No", MANAGER, 0, MASTER),
	("Serial and Batch Bundle", MANAGER, 0, FULL),
	("POS Opening Entry", MANAGER, 0, FULL),
	("POS Closing Entry", MANAGER, 0, FULL),
]

RIGHTS = (
	"select", "read", "write", "create", "delete", "submit", "cancel", "amend",
	"print", "email", "report", "export", "share",
)  # fmt: skip


PRINT_FORMAT = "One POS Thermal Receipt"


def after_install():
	create_roles()
	apply_permissions()
	sync_user_types()
	setting_defaults()
	create_print_format()
	frappe.db.commit()


def create_print_format():
	"""Ship an 80 mm receipt as an ordinary (editable) Print Format of Sales Invoice.

	Updated with the app as long as nobody has edited it in ERPNext; edits are kept."""
	path = os.path.join(os.path.dirname(__file__), "print_formats", "one_pos_thermal_receipt.html")
	with open(path, encoding="utf-8") as f:
		html = f.read()
	if frappe.db.exists("Print Format", PRINT_FORMAT):
		pf = frappe.db.get_value("Print Format", PRINT_FORMAT, ["html", "creation", "modified"], as_dict=True)
		# never edited in ERPNext (modified == creation): bring it up to date with this version
		if pf.creation == pf.modified and pf.html != html:
			frappe.db.set_value("Print Format", PRINT_FORMAT, "html", html, update_modified=False)
		return
	frappe.get_doc(
		{
			"doctype": "Print Format",
			"name": PRINT_FORMAT,
			"doc_type": "Sales Invoice",
			"module": "One POS",
			"standard": "No",
			"custom_format": 1,
			"print_format_type": "Jinja",
			"html": html,
			"margin_top": 0,
			"margin_bottom": 0,
			"margin_left": 0,
			"margin_right": 0,
		}
	).insert(ignore_permissions=True)


def create_roles():
	for role in ROLES:
		if not frappe.db.exists("Role", role):
			frappe.get_doc({"doctype": "Role", "role_name": role, "desk_access": DESK_ACCESS[role]}).insert(
				ignore_permissions=True
			)
		elif frappe.db.get_value("Role", role, "desk_access") != DESK_ACCESS[role]:
			frappe.db.set_value("Role", role, "desk_access", DESK_ACCESS[role])


def setting_defaults():
	"""New One POS Settings checks that should start switched on (Frappe leaves them empty),
	and the logo colours (1.7.2) for sites still on the old default blue."""
	if not frappe.db.get_default("one_pos_colour_172"):
		if (frappe.db.get_single_value("One POS Settings", "theme_color") or "blue") == "blue":
			frappe.db.set_single_value("One POS Settings", "theme_color", "onepos")
		frappe.db.set_default("one_pos_colour_172", "1")
	for field in ("cashier_can_items", "cashier_can_stock", "cashier_can_purchase", "cashier_can_pricing", "cashier_can_labels"):
		if not frappe.db.sql("select 1 from tabSingles where doctype='One POS Settings' and field=%s", field):
			frappe.db.set_single_value("One POS Settings", field, 1)


def sync_user_types():
	"""Users with only Cashier / Executive roles become Website Users (no desk),
	anyone with another desk role stays a System User. Frappe works this out
	when a user is saved; this applies it to existing users after an update."""
	users = frappe.get_all(
		"Has Role",
		filters={"role": ["in", [CASHIER, EXECUTIVE]], "parenttype": "User"},
		pluck="parent",
		distinct=True,
	)
	for name in users:
		if name in ("Administrator", "Guest"):
			continue
		user = frappe.get_doc("User", name)
		before = user.user_type
		user.set_system_user()
		if user.user_type != before:
			frappe.db.set_value("User", name, "user_type", user.user_type, update_modified=False)
			frappe.clear_cache(user=name)


def apply_permissions():
	from frappe.permissions import setup_custom_perms

	for doctype, role, if_owner, rights in PERMISSIONS:
		setup_custom_perms(doctype)  # copies the standard perms the first time
		filters = {"parent": doctype, "role": role, "permlevel": 0, "if_owner": if_owner}
		name = frappe.db.exists("Custom DocPerm", filters)
		if not name:
			doc = frappe.get_doc({"doctype": "Custom DocPerm", **filters})
			doc.insert(ignore_permissions=True)
			name = doc.name
		frappe.db.set_value("Custom DocPerm", name, {r: rights.get(r, 0) for r in RIGHTS})
		frappe.clear_cache(doctype=doctype)
