"""Site backups from the One POS settings screen (managers only).

Backups are the standard Frappe ones (`bench backup`): database (.sql.gz), site config and,
optionally, public and private files. They are written to sites/<site>/private/backups.
"""

import os
from datetime import datetime

import frappe
from frappe import _
from frappe.utils import cint
from frappe.utils.backups import get_backup_path, new_backup
from werkzeug.utils import send_file

from one_pos.api.utils import require_manager

RUNNING_KEY = "one_pos_backup_running"
KINDS = (
	("-private-files.tar", "private"),
	("-private-files.tgz", "private"),
	("-files.tar", "files"),
	("-files.tgz", "files"),
	("-database.sql.gz", "database"),
	("-database-enc.sql.gz", "database"),
	("-site_config_backup.json", "config"),
)


def _kind(name):
	for suffix, kind in KINDS:
		if name.endswith(suffix):
			return kind
	return None


def _stamp(name):
	"""20261202_121500-site_name-database.sql.gz -> 20261202_121500"""
	return name.split("-", 1)[0]


def _files():
	path = get_backup_path()
	if not os.path.isdir(path):
		return path, []
	return path, [f for f in os.listdir(path) if os.path.isfile(os.path.join(path, f)) and _kind(f)]


@frappe.whitelist()
def list_backups():
	require_manager()
	path, files = _files()
	groups = {}
	for f in files:
		st = os.stat(os.path.join(path, f))
		g = groups.setdefault(_stamp(f), {"stamp": _stamp(f), "created": None, "files": [], "size": 0})
		g["files"].append({"name": f, "kind": _kind(f), "size": st.st_size})
		g["size"] += st.st_size
		created = datetime.fromtimestamp(st.st_mtime).replace(microsecond=0)
		if not g["created"] or created > g["created"]:
			g["created"] = created
	order = {"database": 0, "files": 1, "private": 2, "config": 3}
	out = sorted(groups.values(), key=lambda g: g["created"], reverse=True)
	for g in out:
		g["files"].sort(key=lambda x: order.get(x["kind"], 9))
		g["created"] = str(g["created"])
	return {"backups": out, "running": bool(frappe.cache.get_value(RUNNING_KEY))}


@frappe.whitelist(methods=["POST"])
def create_backup(with_files=0):
	"""Start a backup in the background. The list shows it when it is done."""
	require_manager()
	if frappe.cache.get_value(RUNNING_KEY):
		frappe.throw(_("A backup is already running. Please wait a minute."))
	frappe.cache.set_value(RUNNING_KEY, frappe.session.user, expires_in_sec=2 * 60 * 60)
	frappe.enqueue(
		"one_pos.api.backup.run_backup",
		queue="long",
		timeout=2 * 60 * 60,
		with_files=cint(with_files),
		enqueue_after_commit=True,
	)
	return {"started": True}


def run_backup(with_files=0):
	from one_pos.api.settings import settings

	keep_days = cint(settings().backup_keep_days) or 7
	# Frappe deletes backups older than `keep_backups_for_hours` (default 23 h) whenever it makes a
	# new one. Keep them for the number of days set in One POS Settings, unless the site config
	# already sets its own value.
	own = "keep_backups_for_hours" not in frappe.conf
	if own:
		frappe.conf["keep_backups_for_hours"] = keep_days * 24
	try:
		new_backup(ignore_files=not cint(with_files), force=True)
	finally:
		if own:
			frappe.conf.pop("keep_backups_for_hours", None)
		frappe.cache.delete_value(RUNNING_KEY)


def scheduled_backup():
	"""Daily scheduler job: only runs when "Daily automatic backup" is ticked."""
	from one_pos.api.settings import settings

	s = settings()
	if cint(s.auto_backup):
		run_backup(with_files=cint(s.backup_with_files))


def _checked_path(name):
	path, files = _files()
	if not name or name not in files:  # exact match against the folder listing: no path tricks
		frappe.throw(_("Backup file not found"), frappe.DoesNotExistError)
	return os.path.join(path, name)


@frappe.whitelist()
def download_backup(name: str):
	require_manager()
	filepath = _checked_path(name)
	return send_file(
		filepath,
		environ=frappe.local.request.environ,
		as_attachment=True,
		download_name=name,
		mimetype="application/octet-stream",
		conditional=True,
	)


@frappe.whitelist(methods=["POST"])
def delete_backup(stamp: str):
	require_manager()
	path, files = _files()
	matched = [f for f in files if _stamp(f) == stamp]
	if not matched:
		frappe.throw(_("Backup not found"), frappe.DoesNotExistError)
	for f in matched:
		os.remove(os.path.join(path, f))
	return {"deleted": len(matched)}
