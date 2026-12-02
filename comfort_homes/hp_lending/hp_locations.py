"""7.1.8: the Fiji places behind the address dropdowns (Province -> Town -> Suburb), owned by the app.

Before 7.1.8 the Province, City and Suburb records existed only on devcom, were named with random codes
(so the Suburb dropdown showed codes under each choice) and a new site had none. Now:

* Records have readable names: a Province is its name ("Ba Province"), a City is the town ("Nadi") and a
  Suburb is "Suburb, Town" ("Martintar, Nadi"; suburb names repeat across towns, never within one).
* ``setup_data/fiji_locations.json`` holds the places for Viti Levu and Vanua Levu (owner scope,
  01-12-2026): the places staff set up on devcom, OpenStreetMap and GeoNames, each under its nearest town.
  Every town has "Other (not listed)": choose it and type the place in Address Line 2.
* ``ensure_locations`` (every install and migrate) adds the places that are missing. Places a site adds itself
  stay.
* The one-time devcom tidy-up (patch ``readable_locations``) renames existing records to readable names and
  applies the ``legacy`` changes in the data file. A record is removed only when nothing links to it.
  7.1.9: ``ensure_locations`` runs the same tidy-up itself while code-named records remain, because a fresh
  install marks the patch as done without running it.
"""

import json
import os

import frappe

PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "setup_data", "fiji_locations.json")
COUNTRY = "Fiji"
AUTONAME = {"Province": "field:province", "City": "field:city_name", "Suburb": "format:{suburb_name}, {city}"}
ORDER = ("Province", "City", "Suburb")
OTHER = "Other (not listed)"


def load(path=PATH):
	with open(path, encoding="utf-8") as f:
		return json.load(f)


def suburb_name(suburb, town):
	return f"{suburb}, {town}"


# ---------------------------------------------------------------- pure helpers

def readable(doctype, row, city_names=None):
	"""The readable record name for a Province / City / Suburb row (dict-like)."""
	if doctype == "Province":
		return row.get("province")
	if doctype == "City":
		return row.get("city_name")
	town = (city_names or {}).get(row.get("city"), row.get("city"))
	return suburb_name(row.get("suburb_name"), town)


def missing(data, existing):
	"""What ensure_locations must create, given the readable names that exist ({doctype: set})."""
	have = {dt: set(existing.get(dt, ())) for dt in ORDER}
	provinces = [p for p in data["provinces"] if p["province"] not in have["Province"]]
	known_provinces = have["Province"] | {p["province"] for p in data["provinces"]}
	towns = [t for t in data["towns"] if t["city_name"] not in have["City"] and t["province"] in known_provinces]
	town_province = {t["city_name"]: t["province"] for t in data["towns"]}
	known_towns = have["City"] | {t["city_name"] for t in towns}
	suburbs = [(s, t, town_province[t]) for s, t in data["suburbs"]
		if t in known_towns and t in town_province and suburb_name(s, t) not in have["Suburb"]]
	return provinces, towns, suburbs


# ---------------------------------------------------------------- site work

def set_autoname():
	for doctype, rule in AUTONAME.items():
		if frappe.db.exists("DocType", doctype):
			frappe.db.set_value("DocType", doctype, {"autoname": rule, "allow_rename": 1}, update_modified=False)
			frappe.clear_cache(doctype=doctype)


def _link_fields(doctype):
	"""(parent doctype, fieldname) of every Link field pointing at ``doctype``."""
	fields = []
	for source in ("DocField", "Custom Field"):
		parent_key = "parent" if source == "DocField" else "dt"
		for row in frappe.get_all(source, filters={"fieldtype": "Link", "options": doctype},
				fields=[parent_key, "fieldname"], limit_page_length=0):
			fields.append((row[parent_key], row["fieldname"]))
	return fields


def is_used(doctype, name, ignore=()):
	"""True when any record (other than the doctypes in ``ignore``) links to it."""
	for parent, fieldname in _link_fields(doctype):
		if parent in ignore or not frappe.db.table_exists(parent):
			continue
		if frappe.db.exists(parent, {fieldname: name}):
			return True
	return False


def _city(city_name):
	return frappe.db.get_value("City", {"city_name": city_name, "country": COUNTRY}, ["name", "province"], as_dict=True) \
		or frappe.db.get_value("City", {"city_name": city_name}, ["name", "province"], as_dict=True)


def tidy_legacy(data):
	"""One-time devcom tidy-up from data["legacy"]; every removal checks that nothing links to the record."""
	legacy, report = data.get("legacy") or {}, []
	addresses = ("Province", "City", "Suburb")
	for suburb, town in legacy.get("drop_suburbs", []):
		city = _city(town)
		for name in frappe.get_all("Suburb", filters={"suburb_name": suburb, "city": city.name}, pluck="name") if city else []:
			if not is_used("Suburb", name, ignore=addresses):
				frappe.delete_doc("Suburb", name, ignore_permissions=True, force=True)
				report.append(f"removed suburb {suburb} ({town})")
	for old, new in legacy.get("move_city", {}).items():
		source, target = _city(old), _city(new)
		if not source or not target:
			continue
		taken = set(frappe.get_all("Suburb", filters={"city": target.name}, pluck="suburb_name"))
		for row in frappe.get_all("Suburb", filters={"city": source.name}, fields=["name", "suburb_name"]):
			if row.suburb_name in taken:
				if not is_used("Suburb", row.name, ignore=addresses):
					frappe.delete_doc("Suburb", row.name, ignore_permissions=True, force=True)
				continue
			frappe.db.set_value("Suburb", row.name, {"city": target.name, "province": target.province}, update_modified=False)
			report.append(f"moved suburb {row.suburb_name}: {old} -> {new}")
	for old, new in legacy.get("rename_city", {}).items():
		city = _city(old)
		if city and not _city(new):
			frappe.db.set_value("City", city.name, "city_name", new, update_modified=False)
			report.append(f"town {old} is now {new}")
	for town in legacy.get("drop_cities", []):
		city = _city(town)
		if not city:
			continue
		for name in frappe.get_all("Suburb", filters={"city": city.name}, pluck="name"):
			if not is_used("Suburb", name, ignore=addresses):
				frappe.delete_doc("Suburb", name, ignore_permissions=True, force=True)
		if not frappe.db.exists("Suburb", {"city": city.name}) and not is_used("City", city.name, ignore=addresses):
			frappe.delete_doc("City", city.name, ignore_permissions=True, force=True)
			report.append(f"removed town {town}")
	for province in legacy.get("drop_provinces", []):
		name = frappe.db.get_value("Province", {"province": province}, "name")
		if name and not frappe.db.exists("City", {"province": name}) and not frappe.db.exists("Suburb", {"province": name}) \
				and not is_used("Province", name, ignore=addresses):
			frappe.delete_doc("Province", name, ignore_permissions=True, force=True)
			report.append(f"removed province {province}")
	return report


def rename_all():
	"""Give every Province, City and Suburb its readable name; links follow (frappe.rename_doc)."""
	report = []
	for doctype in ORDER:
		fields = {"Province": ["name", "province"], "City": ["name", "city_name"],
			"Suburb": ["name", "suburb_name", "city"]}[doctype]
		city_names = {} if doctype != "Suburb" else dict(frappe.get_all("City", fields=["name", "city_name"], as_list=True))
		for row in frappe.get_all(doctype, fields=fields, limit_page_length=0):
			new = readable(doctype, row, city_names)
			if not new or new == row.name:
				continue
			if frappe.db.exists(doctype, new):
				report.append(f"kept {doctype} {row.name}: {new} already exists")
				continue
			frappe.rename_doc(doctype, row.name, new, force=True, show_alert=False, rebuild_search=False)
	return report


def has_code_names():
	"""True while any Province, City or Suburb still has a pre-7.1.8 code name (e.g. "a86c1k8rhg")."""
	city_names = dict(frappe.get_all("City", fields=["name", "city_name"], as_list=True))
	for doctype in ORDER:
		fields = {"Province": ["name", "province"], "City": ["name", "city_name"],
			"Suburb": ["name", "suburb_name", "city"]}[doctype]
		for row in frappe.get_all(doctype, fields=fields, limit_page_length=0):
			new = readable(doctype, row, city_names)
			if new and new != row.name:
				return True
	return False


def tidy_and_rename(data=None):
	"""The one-time tidy-up and renaming (patch readable_locations). Safe to repeat: it only acts on records that
	still carry legacy names or legacy entries."""
	set_autoname()
	report = tidy_legacy(data or load()) + rename_all()
	for dt in ORDER:
		frappe.clear_cache(doctype=dt)
	return report


def ensure_locations(data=None):
	"""After install/migrate: add the provinces, towns and places that are missing. Never deletes places a site
	added itself.

	7.1.9: a fresh install marks the app's patches as done without running them, so on a site restored from
	devcom before 7.1.8 (code-named records) the renaming in patch readable_locations never happened and the
	install stopped at "Could not find Province: Tailevu Province". The tidy-up and renaming now run here when
	code names remain, and new records link to the actual record names, never to an assumed readable name."""
	if not all(frappe.db.exists("DocType", dt) for dt in ORDER):
		return {}
	data = data or load()
	set_autoname()
	if has_code_names():
		for line in tidy_and_rename(data):
			print("comfort_homes locations:", line)
	# Recognise records by their readable value as well as by name, so a site whose records still carry
	# old code names is never given a second "Ba Province" or "Martintar, Nadi".
	city_rows = frappe.get_all("City", fields=["name", "city_name"], as_list=True)
	city_names = dict(city_rows)
	province_rows = frappe.get_all("Province", fields=["name", "province"], as_list=True)
	existing = {
		"Province": {name for name, _value in province_rows} | {value for _name, value in province_rows},
		"City": set(city_names) | set(city_names.values()),
		"Suburb": {readable("Suburb", r, city_names) for r in frappe.get_all("Suburb",
			fields=["name", "suburb_name", "city"], limit_page_length=0)},
	}
	provinces, towns, suburbs = missing(data, existing)
	for p in provinces:
		frappe.get_doc({"doctype": "Province", "province": p["province"], "division": p.get("division"),
			"country": COUNTRY, "is_active": 1}).insert(ignore_permissions=True, set_name=p["province"])
	# Link by the actual record name: a readable value maps to itself once renamed, or to the code name if a
	# rename was skipped ("kept ...: already exists").
	province_of = {value: name for name, value in province_rows if value}
	province_of.update({p["province"]: p["province"] for p in provinces})
	for p in data["provinces"]:
		name = province_of.get(p["province"])
		if name and not frappe.db.get_value("Province", name, "division"):
			frappe.db.set_value("Province", name, "division", p.get("division"), update_modified=False)
	city_of = {value: name for name, value in city_rows if value}
	for t in towns:
		frappe.get_doc({"doctype": "City", "city_name": t["city_name"], "province": province_of.get(t["province"], t["province"]),
			"country": COUNTRY}).insert(ignore_permissions=True, set_name=t["city_name"])
		city_of[t["city_name"]] = t["city_name"]
	for s, t, province in suburbs:
		frappe.get_doc({"doctype": "Suburb", "suburb_name": s, "city": city_of.get(t, t),
			"province": province_of.get(province, province),
			"country": COUNTRY}).insert(ignore_permissions=True, set_name=suburb_name(s, t))
	return {"provinces": len(provinces), "towns": len(towns), "suburbs": len(suburbs)}
