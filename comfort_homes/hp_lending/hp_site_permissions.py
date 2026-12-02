"""Role permissions and module profiles, owned by the app (7.1.8).

``site_permissions.json`` is a snapshot of devcom's Role Permission Manager settings
(Custom DocPerm) and module profiles.  Every install and migrate brings the site in
line with it, so a new site starts with the same permissions and a build never
leaves them behind.

Scope
  * Only the doctypes in the snapshot are touched.  For each one whose rows differ,
    the Custom DocPerm rows are replaced by the snapshot's rows; a doctype that
    already matches is left alone.
  * Module profiles in the snapshot are created or their blocked modules set.
  * Roles listed under ``roles`` are created if missing.  Rows for any other role
    that does not exist on the site are skipped and reported.

Not here, by design: users, the roles given to each user, and branch restrictions
(User Permission).  Those are in the confidential site configuration file, kept
outside the repository.

A change made in Role Permission Manager on the site lasts until the next build:
take a new snapshot before the build so the change goes in with it.
"""

import json
import os

import frappe

PATH = os.path.join(os.path.dirname(__file__), "site_permissions.json")
SITE_ROLES = ("System Manager",)


def load(path=PATH):
	with open(path) as f:
		return json.load(f)


def _norm(values):
	return tuple(int(v or 0) if i >= 2 else v for i, v in enumerate(values))


def desired(snap):
	"""{doctype: sorted tuple of row tuples}, rows in the snapshot's field order."""
	out = {}
	for row in snap["permissions"]:
		out.setdefault(row[0], []).append(_norm(row))
	return {dt: tuple(sorted(rows)) for dt, rows in out.items()}


def keep_rows(rows, roles):
	"""Rows whose role exists on the site, and the roles that do not."""
	kept = tuple(r for r in rows if r[1] in roles)
	missing = sorted({r[1] for r in rows if r[1] not in roles})
	return kept, missing


def changed_doctypes(current, wanted):
	"""Doctypes whose current rows differ from the wanted rows (both {dt: rows})."""
	return sorted(dt for dt, rows in wanted.items() if tuple(sorted(current.get(dt, ()))) != tuple(rows))


def _current(fields, doctypes):
	rows = frappe.get_all("Custom DocPerm", filters={"parent": ["in", list(doctypes)]}, fields=fields,
		limit_page_length=0)
	out = {}
	for r in rows:
		out.setdefault(r["parent"], []).append(_norm([r.get(f) for f in fields]))
	return out


def _module_profile_changes(snap):
	modules = set(frappe.get_all("Module Def", pluck="name"))
	changes = {}
	for name, blocked in snap.get("module_profiles", {}).items():
		want = sorted(m for m in blocked if m in modules)
		have = None
		if frappe.db.exists("Module Profile", name):
			have = sorted(frappe.get_all("Block Module", filters={"parent": name, "parenttype": "Module Profile"},
				pluck="module"))
		if have != want:
			changes[name] = want
	return changes


def plan(snap=None):
	snap = snap or load()
	fields = snap["fields"]
	wanted_all = desired(snap)
	existing_dt = set(frappe.get_all("DocType", filters={"name": ["in", list(wanted_all)]}, pluck="name"))
	new_roles = [r["role_name"] for r in snap.get("roles", []) if not frappe.db.exists("Role", r["role_name"])]
	roles = set(frappe.get_all("Role", pluck="name")) | set(new_roles)
	wanted, missing_roles = {}, set()
	for dt, rows in wanted_all.items():
		if dt not in existing_dt:
			continue
		kept, missing = keep_rows(rows, roles)
		wanted[dt] = kept
		missing_roles.update(missing)
	current = _current(fields, wanted)
	return {
		"taken": snap.get("taken"),
		"create_roles": new_roles,
		"doctypes_changed": changed_doctypes(current, wanted),
		"doctypes_missing": sorted(set(wanted_all) - existing_dt),
		"roles_missing": sorted(missing_roles),
		"module_profiles_changed": sorted(_module_profile_changes(snap)),
		"_wanted": wanted,
	}


def _write(snap, result):
	fields = snap["fields"]
	for role in snap.get("roles", []):
		if role["role_name"] in result["create_roles"]:
			frappe.get_doc({"doctype": "Role", **role}).insert(ignore_permissions=True)
	for dt in result["doctypes_changed"]:
		frappe.db.delete("Custom DocPerm", {"parent": dt})
		for row in result["_wanted"][dt]:
			values = dict(zip(fields, row))
			frappe.get_doc({"doctype": "Custom DocPerm", "parenttype": "DocType", "parentfield": "permissions",
				**values}).insert(ignore_permissions=True)
		frappe.clear_cache(doctype=dt)
	for name, blocked in _module_profile_changes(snap).items():
		if frappe.db.exists("Module Profile", name):
			doc = frappe.get_doc("Module Profile", name)
			doc.set("block_modules", [])
		else:
			doc = frappe.new_doc("Module Profile")
			doc.module_profile_name = name
		for m in blocked:
			doc.append("block_modules", {"module": m})
		doc.save(ignore_permissions=True)


def _summary(result):
	return {k: v for k, v in result.items() if not k.startswith("_")}


def ensure():
	"""After install/migrate: bring the site in line with the snapshot."""
	snap = load()
	result = plan(snap)
	if result["create_roles"] or result["doctypes_changed"] or result["module_profiles_changed"]:
		_write(snap, result)
		frappe.clear_cache()
	summary = _summary(result)
	if summary["roles_missing"] or summary["doctypes_missing"]:
		print("comfort_homes site permissions: skipped", {
			"roles_missing": summary["roles_missing"], "doctypes_missing": summary["doctypes_missing"]})
	return summary


@frappe.whitelist(methods=["POST"])
def apply(dry_run=1):
	"""Show (default) or apply the difference between the site and the snapshot. System Manager only."""
	frappe.only_for(SITE_ROLES)
	if int(dry_run):
		return _summary(plan())
	return ensure()
