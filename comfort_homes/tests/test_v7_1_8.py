"""7.1.8: role permissions and module profiles from the devcom snapshot, applied on every install/migrate."""
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from comfort_homes.tests.test_gross_controls import env  # noqa: F401

ROOT = Path(__file__).resolve().parents[1]
SNAP = ROOT / "hp_lending" / "site_permissions.json"


@pytest.fixture
def sp(env):
	f, load = env
	return f, load("hp_lending/hp_site_permissions.py")


def snapshot():
	return json.loads(SNAP.read_text())


# ---------------------------------------------------------------- the snapshot file

def test_snapshot_is_the_devcom_capture():
	s = snapshot()
	assert s["source"] == "devcom.syd.frappe.cloud"
	assert len(s["permissions"]) == 264
	assert len({r[0] for r in s["permissions"]}) == 40
	assert s["fields"][:3] == ["parent", "role", "permlevel"]
	assert all(len(r) == len(s["fields"]) for r in s["permissions"])
	assert sorted(s["module_profiles"]) == ["Accounts Officer", "Director", "Disbursement Officer", "Finance Manager",
		"Lending", "Loan Manager", "Loan Processor", "Onboarding Officer"]


def test_snapshot_holds_no_users_or_branch_restrictions():
	text = SNAP.read_text()
	assert "@" not in text
	s = snapshot()
	assert set(s) == {"source", "taken", "note", "decisions", "roles", "fields", "permissions", "module_profiles"}


def test_workflow_steps_have_the_rights_they_need():
	"""Each workflow actor can save its step; steps on a submitted application need Submit."""
	s = snapshot()
	f = s["fields"]
	perm = {(r[0], r[1], r[2]): dict(zip(f, r)) for r in s["permissions"]}
	la = lambda role: perm[("Loan Application", role, 0)]
	for role in ("Loan LOS User", "Loan Officer", "Loan Processor", "Finance Manager", "Director"):
		assert la(role)["write"] == 1
	for role in ("Finance Manager", "Director", "Disbursement Officer"):
		assert la(role)["submit"] == 1
	assert perm[("Customer", "Loan Officer", 0)]["create"] == 1
	assert perm[("Loan Repayment", "Accounts Officer", 0)]["submit"] == 1
	assert perm[("Purchase Order", "Disbursement Officer", 0)]["create"] == 1


def test_owner_decisions_are_in_the_snapshot():
	s = snapshot()
	f = s["fields"]
	perm = {(r[0], r[1], r[2]): dict(zip(f, r)) for r in s["permissions"]}
	officer = perm[("Loan Application", "Loan Officer", 0)]
	assert officer["cancel"] == 0 and officer["amend"] == 0
	row = perm[("Contact", "Loan Officer", 0)]
	assert row["read"] == 1 and row["select"] == 1
	assert not any(row[k] for k in ("write", "create", "delete", "submit", "cancel", "amend", "export", "share"))
	# 7.1.9 snapshot (02-12-2026): Loan Processor's Contact access as set on devcom that day
	row = perm[("Contact", "Loan Processor", 0)]
	assert row["read"] == 1 and row["select"] == 1 and row["write"] == 1 and row["create"] == 1
	assert not any(row[k] for k in ("delete", "submit", "cancel", "amend"))
	assert "Buying" not in s["module_profiles"]["Accounts Officer"]
	assert "Buying" not in s["module_profiles"]["Disbursement Officer"]


# ---------------------------------------------------------------- pure helpers

def test_desired_groups_and_normalises(sp):
	_f, m = sp
	s = {"permissions": [["A", "R2", 0, None, 0, 1], ["A", "R1", 0, 0, "", 1], ["B", "R1", 1, 0, 0, 1]]}
	d = m.desired(s)
	assert d["A"] == (("A", "R1", 0, 0, 0, 1), ("A", "R2", 0, 0, 0, 1))
	assert d["B"] == (("B", "R1", 1, 0, 0, 1),)


def test_keep_rows_skips_missing_roles(sp):
	_f, m = sp
	rows = (("A", "R1", 0), ("A", "Gone", 0))
	kept, missing = m.keep_rows(rows, {"R1"})
	assert kept == (("A", "R1", 0),)
	assert missing == ["Gone"]


def test_changed_doctypes_ignores_order_and_spots_differences(sp):
	_f, m = sp
	want = {"A": (("A", "R1", 0, 1), ("A", "R2", 0, 1)), "B": (("B", "R1", 0, 1),), "C": (("C", "R1", 0, 1),)}
	have = {"A": [("A", "R2", 0, 1), ("A", "R1", 0, 1)], "B": [("B", "R1", 0, 0)]}
	assert m.changed_doctypes(have, want) == ["B", "C"]


# ---------------------------------------------------------------- apply

def _site(f, current_rows, roles, doctypes, modules=(), profiles=None):
	profiles = profiles or {}
	def get_all(doctype, filters=None, fields=None, pluck=None, **k):
		if doctype == "Role":
			return list(roles)
		if doctype == "DocType":
			return [d for d in doctypes if d in filters["name"][1]]
		if doctype == "Custom DocPerm":
			return [dict(zip(fields, r)) for r in current_rows if r[0] in filters["parent"][1]]
		if doctype == "Module Def":
			return list(modules)
		if doctype == "Block Module":
			return list(profiles.get(filters["parent"], []))
		return []
	f.get_all = Mock(side_effect=get_all)
	f.db.exists = Mock(side_effect=lambda dt, name=None: (dt == "Role" and name in roles)
		or (dt == "Module Profile" and name in profiles))
	f.db.delete = Mock()
	inserted = []
	f.get_doc = Mock(side_effect=lambda d: SimpleNamespace(insert=lambda **k: inserted.append(d)))
	return inserted


def test_plan_reports_only_differences(sp):
	f, m = sp
	fields = ["parent", "role", "permlevel", "read"]
	snap = {"fields": fields, "roles": [], "module_profiles": {},
		"permissions": [["A", "R1", 0, 1], ["B", "R1", 0, 1], ["B", "Gone", 0, 1], ["Z", "R1", 0, 1]]}
	_site(f, [["A", "R1", 0, 1], ["B", "R1", 0, 0]], roles={"R1"}, doctypes={"A", "B"})
	out = m.plan(snap)
	assert out["doctypes_changed"] == ["B"]
	assert out["doctypes_missing"] == ["Z"]
	assert out["roles_missing"] == ["Gone"]
	assert out["create_roles"] == []


def test_ensure_replaces_changed_doctypes_and_creates_roles(sp, monkeypatch):
	f, m = sp
	fields = ["parent", "role", "permlevel", "read"]
	snap = {"fields": fields, "roles": [{"role_name": "New Role", "desk_access": 1}], "module_profiles": {},
		"permissions": [["A", "R1", 0, 1], ["B", "R1", 0, 1], ["B", "New Role", 0, 1]]}
	inserted = _site(f, [["A", "R1", 0, 1]], roles={"R1"}, doctypes={"A", "B"})
	monkeypatch.setattr(m, "load", lambda path=None: snap)
	out = m.ensure()
	assert out["doctypes_changed"] == ["B"]
	assert out["create_roles"] == ["New Role"]
	f.db.delete.assert_called_once_with("Custom DocPerm", {"parent": "B"})
	assert inserted[0] == {"doctype": "Role", "role_name": "New Role", "desk_access": 1}
	rows = [(d["parent"], d["role"]) for d in inserted if d["doctype"] == "Custom DocPerm"]
	assert sorted(rows) == [("B", "New Role"), ("B", "R1")]


def test_ensure_does_nothing_when_site_matches(sp, monkeypatch):
	f, m = sp
	fields = ["parent", "role", "permlevel", "read"]
	snap = {"fields": fields, "roles": [], "module_profiles": {"P": ["Stock"]}, "permissions": [["A", "R1", 0, 1]]}
	inserted = _site(f, [["A", "R1", 0, 1]], roles={"R1"}, doctypes={"A"}, modules={"Stock"}, profiles={"P": ["Stock"]})
	monkeypatch.setattr(m, "load", lambda path=None: snap)
	out = m.ensure()
	assert out["doctypes_changed"] == [] and out["module_profiles_changed"] == []
	f.db.delete.assert_not_called()
	assert inserted == []


def test_module_profile_ignores_modules_not_on_the_site(sp):
	f, m = sp
	snap = {"module_profiles": {"P": ["Stock", "Not Installed"]}}
	_site(f, [], roles=set(), doctypes=set(), modules={"Stock"}, profiles={"P": ["Stock"]})
	assert m._module_profile_changes(snap) == {}


def test_apply_is_system_manager_only_and_plans_by_default(sp, monkeypatch):
	f, m = sp
	monkeypatch.setattr(m, "plan", lambda snap=None: {"doctypes_changed": ["X"], "_wanted": {}})
	assert m.apply() == {"doctypes_changed": ["X"]}
	f.only_for.assert_called_with(("System Manager",))


def test_after_migrate_applies_the_snapshot():
	src = (ROOT / "webform_setup.py").read_text()
	body = src.split("def setup_after_sync")[1].split("def setup_web_form_and_print_formats")[0]
	assert "ensure_site_permissions()" in body


# ---------------------------------------------------------------- item 2: duplicate fields hidden

def test_duplicate_address_and_payment_fields_are_hidden():
	ps = {p["name"]: p for p in json.loads((ROOT / "fixtures" / "property_setter.json").read_text())}
	for field in ("city", "state"):
		row = ps[f"Loan Application-{field}-hidden"]
		assert (row["doc_type"], row["field_name"], row["property"], row["value"]) == ("Loan Application", field, "hidden", "1")
		assert f'"Loan Application-{field}-hidden"' in (ROOT / "hooks.py").read_text()
	cf = {c["name"]: c for c in json.loads((ROOT / "fixtures" / "custom_field.json").read_text())}
	assert cf["Loan Application-custom_mode_of_payment"]["hidden"] == 1
	assert cf["Loan Application-custom_flexi_payment_method"].get("hidden") in (0, None)
	for form in json.loads((ROOT / "fixtures" / "web_form.json").read_text()):
		fields = {f["fieldname"]: f for f in form["web_form_fields"]}
		for field in ("city", "state"):
			if field in fields:
				assert fields[field]["hidden"] == 1
		for field in ("custom_province", "custom_new_city", "custom_suburb"):
			if field in fields:
				assert not fields[field].get("hidden")


def test_hidden_city_and_state_are_still_filled_from_the_dropdowns():
	src = (ROOT / "hp_lending" / "hp_intake.py").read_text()
	assert "doc.state=row.province" in src and "doc.city=row.city_name" in src


# ---------------------------------------------------------------- item 3: list sort guard

def test_sort_guard_loads_on_every_desk_page_and_retires_the_interim_script():
	hooks = (ROOT / "hooks.py").read_text()
	assert "/assets/comfort_homes/js/hp_list_sort_guard.js" in hooks.split("app_include_js =")[1].split("\n")[0]
	js = (ROOT / "public" / "js" / "hp_list_sort_guard.js").read_text()
	assert 'const BAD = "status_field"' in js
	assert "ListView.prototype.get_args" in js and "ListView.prototype.on_sort_change" in js
	assert 'set_value("modified", "desc")' in js
	assert "comfort_homes.patches.v7_1.retire_list_sort_guard_script" in (ROOT / "patches.txt").read_text()


def test_retire_patch_deletes_only_the_interim_script(env):
	f, load = env
	m = load("patches/v7_1/retire_list_sort_guard_script.py")
	f.db.exists = Mock(return_value=True)
	f.delete_doc = Mock()
	m.execute()
	f.delete_doc.assert_called_once_with("Client Script", "HP List Status Sort Guard", ignore_permissions=True, force=True)
	f.db.exists = Mock(return_value=False)
	f.delete_doc.reset_mock()
	m.execute()
	f.delete_doc.assert_not_called()


# ---------------------------------------------------------------- item 6: CIRA Report

def test_cira_report_is_a_standard_document_type(env):
	f, load = env
	m = load("hp_lending/hp_rollout.py")
	assert "CIRA Report" in m.DOCUMENT_TYPES
	data = json.loads((ROOT / "setup_data" / "required_loan_document_types.json").read_text())
	assert {"doctype": "Loan Document Type", "loan_document_type": "CIRA Report"} in data["required_records"]
	existing = set(m.DOCUMENT_TYPES) - {"CIRA Report"}
	f.db.exists = Mock(side_effect=lambda dt, name=None: name in existing)
	inserted = []
	f.get_doc = Mock(side_effect=lambda d: SimpleNamespace(insert=lambda **k: inserted.append(d)))
	assert m.ensure_document_types() == ["CIRA Report"]
	assert inserted == [{"doctype": "Loan Document Type", "loan_document_type": "CIRA Report"}]


def test_after_migrate_creates_missing_document_types():
	src = (ROOT / "webform_setup.py").read_text()
	body = src.split("def setup_after_sync")[1].split("def setup_web_form_and_print_formats")[0]
	assert "ensure_document_types()" in body


# ---------------------------------------------------------------- item 4: Fiji places

LOC = ROOT / "setup_data" / "fiji_locations.json"
IN_SCOPE = {"Ba Province", "Nadroga-Navosa Province", "Ra Province", "Naitasiri Province", "Namosi Province", "Rewa Province",
	"Serua Province", "Tailevu Province", "Bua Province", "Cakaudrove Province", "Macuata Province"}
# Town/suburb pairs used by applications on devcom on 01-12-2026: they must survive the rebuild
USED = [("Nadi", "Meiguniyah"), ("Suva", "Raiwai"), ("Suva", "Toorak"), ("Nadi", "Nawaicoba"), ("Nasinu", "9 Miles"),
	("Nadi", "Martintar"), ("Nadi", "Korovuto"), ("Nasinu", "Khalsa Road"), ("Nadi", "Votualevu"), ("Nadi", "Legalega"),
	("Lami", "Veisari"), ("Nasinu", "Valelevu"), ("Nasinu", "Kinoya"), ("Nausori", "Waila"), ("Sigatoka", "Rakivakilevu"),
	("Nasinu", "Laucala Beach"), ("Suva", "Samabula"), ("Nasinu", "Nasole"), ("Suva", "Tamavua"), ("Nadi", "Nasau")]


def locations():
	return json.loads(LOC.read_text(encoding="utf-8"))


def test_places_cover_only_viti_levu_and_vanua_levu():
	d = locations()
	assert {p["province"] for p in d["provinces"]} == IN_SCOPE
	assert all(t["province"] in IN_SCOPE for t in d["towns"])
	towns = {t["city_name"] for t in d["towns"]}
	assert {"Suva", "Nadi", "Lautoka", "Ba", "Nausori", "Nasinu", "Labasa", "Savusavu", "Korovou"} <= towns
	assert not towns & {"Nabua", "Tailevu", "Ovalau Island", "Levuka"}
	assert 1500 <= len(d["suburbs"]) <= 1800
	assert all(t in towns for _, t in d["suburbs"])


def test_place_names_are_unique_and_every_town_has_other():
	d = locations()
	names = [f"{s}, {t}" for s, t in d["suburbs"]]
	assert len(names) == len(set(names))
	for t in d["towns"]:
		assert ("Other (not listed)", t["city_name"]) in {(s, tt) for s, tt in d["suburbs"]}


def test_places_used_by_applications_survive():
	pairs = {(t, s) for s, t in locations()["suburbs"]}
	for pair in USED:
		assert pair in pairs, pair
	# the customer's own address on ACC-LOAP-2026-00967/00969 is now in the list
	assert ("Nadi", "Sikituru") in pairs and ("Nadi", "Yavusania") in pairs


def test_modern_fijian_spelling_and_attribution():
	d = locations()
	names = {s for s, _ in d["suburbs"]}
	assert "Laucala Bay" in names and "Samabula North" in names
	assert not {"Lauthala Bay", "Samambula North", "Nambua"} & names
	sources = " ".join(d["sources"])
	assert "OpenStreetMap" in sources and "ODbL" in sources and "GeoNames" in sources and "CC BY" in sources


def test_legacy_tidy_up_is_declared():
	legacy = locations()["legacy"]
	assert legacy["move_city"] == {"Nabua": "Suva"}
	assert legacy["rename_city"] == {"Tailevu": "Korovou"}
	assert "Lomaiviti Province" in legacy["drop_provinces"]


def test_readable_names(env):
	f, load = env
	m = load("hp_lending/hp_locations.py")
	assert m.readable("Province", {"province": "Ba Province"}) == "Ba Province"
	assert m.readable("City", {"city_name": "Nadi"}) == "Nadi"
	assert m.readable("Suburb", {"suburb_name": "Martintar", "city": "x9"}, {"x9": "Nadi"}) == "Martintar, Nadi"
	assert m.AUTONAME["Suburb"] == "format:{suburb_name}, {city}"


def test_missing_creates_only_what_is_absent(env):
	f, load = env
	m = load("hp_lending/hp_locations.py")
	data = {"provinces": [{"province": "Ba Province", "division": "Western"}, {"province": "Bua Province", "division": "Northern"}],
		"towns": [{"city_name": "Nadi", "province": "Ba Province"}, {"city_name": "Nabouwalu", "province": "Bua Province"}],
		"suburbs": [["Martintar", "Nadi"], ["Sikituru", "Nadi"], ["Bua", "Nabouwalu"]]}
	have = {"Province": {"Ba Province"}, "City": {"Nadi"}, "Suburb": {"Martintar, Nadi"}}
	provinces, towns, suburbs = m.missing(data, have)
	assert [p["province"] for p in provinces] == ["Bua Province"]
	assert [t["city_name"] for t in towns] == ["Nabouwalu"]
	assert suburbs == [("Sikituru", "Nadi", "Ba Province"), ("Bua", "Nabouwalu", "Bua Province")]
	assert m.missing(data, {"Province": {"Ba Province", "Bua Province"}, "City": {"Nadi", "Nabouwalu"},
		"Suburb": {"Martintar, Nadi", "Sikituru, Nadi", "Bua, Nabouwalu"}}) == ([], [], [])


def test_locations_are_wired_into_install_and_migrate():
	src = (ROOT / "webform_setup.py").read_text()
	body = src.split("def setup_after_sync")[1].split("def setup_web_form_and_print_formats")[0]
	assert "ensure_locations()" in body
	assert 'autoname="format:{suburb_name}, {city}"' in src and 'autoname="field:city_name"' in src
	assert "comfort_homes.patches.v7_1.readable_locations" in (ROOT / "patches.txt").read_text()
	ps = {p["name"]: p for p in json.loads((ROOT / "fixtures" / "property_setter.json").read_text())}
	assert ps["Suburb-main-search_fields"]["value"] == "suburb_name"


def test_public_form_lists_other_last(env):
	f, load = env
	m = load("hp_lending/hp_intake.py")
	f.get_all = Mock(return_value=[SimpleNamespace(name="Other (not listed), Nadi", get=lambda k: "Other (not listed)"),
		SimpleNamespace(name="Yako, Nadi", get=lambda k: "Yako"), SimpleNamespace(name="Martintar, Nadi", get=lambda k: "Martintar")])
	labels = [r["label"] for r in m.locations("Suburb", "Nadi")]
	assert labels[-1] == "Other (not listed)" and labels[:2] == ["Yako", "Martintar"]


# ---------------------------------------------------------------- item 4: full rehearsal on a copy of devcom

class _Rows(dict):
	def __getattr__(self, k):
		return self.get(k)


class FakeSite:
	"""In-memory Province / City / Suburb / Loan Application tables with Frappe-like calls."""

	LINKS = {"Province": [("City", "province"), ("Suburb", "province"), ("Loan Application", "custom_province")],
		"City": [("Suburb", "city"), ("Loan Application", "custom_new_city")],
		"Suburb": [("Loan Application", "custom_suburb")]}

	def __init__(self):
		self.t = {dt: {} for dt in ("Province", "City", "Suburb", "Loan Application", "DocType")}
		for dt in ("Province", "City", "Suburb", "Loan Application"):
			self.t["DocType"][dt] = _Rows(name=dt, autoname="")
		self.n = 0

	def code(self):
		self.n += 1
		return f"c{self.n:05d}x"

	def add(self, dt, name=None, **values):
		name = name or self.code()
		self.t[dt][name] = _Rows(name=name, **values)
		return name

	def _match(self, row, filters):
		for k, v in (filters or {}).items():
			if isinstance(v, list) and v and v[0] == "in":
				if row.get(k) not in v[1]:
					return False
			elif row.get(k) != v:
				return False
		return True

	def get_all(self, dt, filters=None, fields=None, pluck=None, as_list=False, limit_page_length=None, **kw):
		if dt == "DocField":
			return [_Rows(parent=p, fieldname=fn) for target, refs in self.LINKS.items() if filters["options"] == target
				for p, fn in refs]
		if dt == "Custom Field":
			return []
		rows = [r for r in self.t[dt].values() if self._match(r, filters)]
		if pluck:
			return [r.get(pluck) for r in rows]
		if as_list:
			return [tuple(r.get(f) for f in fields) for r in rows]
		return [_Rows({f: r.get(f) for f in (fields or ["name"])}) for r in rows]

	def exists(self, dt, filters=None):
		if isinstance(filters, dict):
			return any(self._match(r, filters) for r in self.t.get(dt, {}).values())
		return filters in self.t.get(dt, {})

	def get_value(self, dt, filters, fields, as_dict=False, **kw):
		if isinstance(filters, str):
			row = self.t[dt].get(filters)
		else:
			row = next((r for r in self.t[dt].values() if self._match(r, filters)), None)
		if row is None:
			return None
		if isinstance(fields, (list, tuple)):
			return _Rows({f: row.get(f) for f in fields}) if as_dict else tuple(row.get(f) for f in fields)
		return row.get(fields)

	def set_value(self, dt, name, field, value=None, update_modified=True):
		values = field if isinstance(field, dict) else {field: value}
		self.t[dt][name].update(values)

	def delete_doc(self, dt, name, **kw):
		assert not any(self.exists(p, {fn: name}) for p, fn in self.LINKS.get(dt, [])), (dt, name, "still linked")
		del self.t[dt][name]

	def rename_doc(self, dt, old, new, **kw):
		assert new not in self.t[dt]
		row = self.t[dt].pop(old)
		row["name"] = new
		self.t[dt][new] = row
		for parent, fieldname in self.LINKS.get(dt, []):
			for r in self.t[parent].values():
				if r.get(fieldname) == old:
					r[fieldname] = new

	def get_doc(self, values):
		site = self

		class Doc:
			def insert(self, ignore_permissions=False, set_name=None):
				v = dict(values)
				dt = v.pop("doctype")
				assert set_name and set_name not in site.t[dt], (dt, set_name)
				site.add(dt, set_name, **v)
		return Doc()


def _devcom_copy():
	site = FakeSite()
	prov = {}
	for p in ("Rewa Province", "Serua Province", "Naitasiri Province", "Ra Province", "Nadroga-Navosa Province",
			"Tailevu Province", "Macuata Province", "Ba Province", "Lomaiviti Province"):
		prov[p] = site.add("Province", province=p, country="Fiji", is_active=1, division="")
	town_prov = {"Suva": "Rewa Province", "Ba": "Ba Province", "Nabua": "Rewa Province", "Ovalau Island": "Lomaiviti Province",
		"Sigatoka": "Nadroga-Navosa Province", "Nasinu": "Naitasiri Province", "Rakiraki": "Ra Province", "Nadi": "Ba Province",
		"Lautoka": "Ba Province", "Tavua": "Ba Province", "Lami": "Rewa Province", "Nausori": "Naitasiri Province",
		"Labasa": "Macuata Province", "Navua": "Serua Province", "Tailevu": "Tailevu Province"}
	city = {t: site.add("City", city_name=t, province=prov[p], country="Fiji") for t, p in town_prov.items()}
	sub = {}
	existing = ROOT / "tests" / "reference" / "devcom_places_2026-12-01.txt"
	lines = existing.read_text().splitlines() if existing.exists() else []
	for line in lines:
		town, rest = line.split(": ", 1)
		for s in rest.split("; "):
			sub[(town, s)] = site.add("Suburb", suburb_name=s, city=city[town], province=prov[town_prov[town]], country="Fiji")
	for town, s in USED:
		site.add("Loan Application", custom_province=prov[town_prov[town]], custom_new_city=city[town], custom_suburb=sub[(town, s)])
	return site, len(lines)


def test_rehearsal_on_a_copy_of_devcom(env, monkeypatch):
	f, load = env
	site, lines = _devcom_copy()
	if not lines:
		pytest.skip("devcom export not available in this workspace")
	m = load("hp_lending/hp_locations.py")
	for name in ("get_all", "exists", "get_value", "set_value"):
		setattr(f.db if name in ("exists", "get_value", "set_value") else f, name, getattr(site, name))
	f.db.table_exists = lambda dt: True
	f.delete_doc = site.delete_doc
	f.rename_doc = site.rename_doc
	f.get_doc = site.get_doc
	f.clear_cache = Mock()
	before = len(site.t["Suburb"])

	m.set_autoname()
	report = m.tidy_legacy(m.load()) + m.rename_all()
	created = m.ensure_locations()

	t = site.t
	assert set(t["Province"]) == IN_SCOPE                       # Lomaiviti gone, Namosi/Bua/Cakaudrove added
	assert "Nabua" not in t["City"] and "Tailevu" not in t["City"] and "Ovalau Island" not in t["City"]
	assert "Korovou" in t["City"] and t["City"]["Korovou"]["province"] == "Tailevu Province"
	assert all(n == f"{r['suburb_name']}, {r['city']}" for n, r in t["Suburb"].items())   # every suburb readable
	assert all(r["city"] in t["City"] and r["province"] == t["City"][r["city"]]["province"] for r in t["Suburb"].values())
	assert "Nabua, Suva" in t["Suburb"] and "Raiwasa, Suva" in t["Suburb"]   # moved from the old "Nabua" town
	for app in t["Loan Application"].values():                 # every application still links to valid places
		s = t["Suburb"][app["custom_suburb"]]
		assert s["city"] == app["custom_new_city"] and s["province"] == app["custom_province"]
	assert {(app["custom_new_city"], t["Suburb"][app["custom_suburb"]]["suburb_name"]) for app in t["Loan Application"].values()} == set(USED)
	assert len(t["Suburb"]) == len(locations()["suburbs"])      # devcom ends up with exactly the app's list
	assert created["suburbs"] > 1200 and before == 342
	assert m.ensure_locations() == {"provinces": 0, "towns": 0, "suburbs": 0}   # second run adds nothing
	assert t["Province"]["Bua Province"]["division"] == "Northern" and t["Province"]["Ba Province"]["division"] == "Western"


# ---------------------------------------------------------------- item 5: review copy

CONTRACT = ("Hire Purchase Agreement", "Schedule 1", "Summary of Financial Obligations", "Form 1", "Form 2")


def test_contract_templates_carry_the_review_block_and_parse():
	jinja2 = pytest.importorskip("jinja2")
	formats = {p["name"]: p for p in json.loads((ROOT / "fixtures" / "print_format.json").read_text(encoding="utf-8"))}
	for name in CONTRACT:
		html = formats[name]["html"]
		assert html.count('{% set hp_review = (doc.get("hp_print_mode") == "review") %}') == 1
		assert "REVIEW COPY &ndash; NOT FOR SIGNING" in html and "position: fixed" in html
		jinja2.Environment(extensions=["jinja2.ext.do", "jinja2.ext.loopcontrols"]).parse(html)
	hpa = formats["Hire Purchase Agreement"]["html"]
	assert '{{ "Given at signing" if hp_review else (doc.custom_flexi_hp_account_number or "") }}' in hpa
	for name in ("Application Print WIP", "Consent Form", "CIRA Authority Form"):
		if name in formats:
			assert "hp_print_mode" not in formats[name]["html"]


def test_review_block_renders_only_for_review(env):
	jinja2 = pytest.importorskip("jinja2")
	html = json.loads((ROOT / "fixtures" / "print_format.json").read_text(encoding="utf-8"))
	html = next(p["html"] for p in html if p["name"] == "Hire Purchase Agreement")
	block = html[html.index("{# ===== 7.1.8 review copy"):html.index("{% endif %}", html.index("{# ===== 7.1.8 review copy")) + len("{% endif %}")]
	tmpl = jinja2.Template(block + '{{ "Given at signing" if hp_review else (doc.custom_flexi_hp_account_number or "") }}')
	review = tmpl.render(doc={"hp_print_mode": "review", "hp_review_until": "15-12-2026", "custom_flexi_hp_account_number": "ACC-LOAP-2026-00969"})
	assert "REVIEW COPY" in review and "15-12-2026" in review and "Given at signing" in review and "ACC-LOAP" not in review
	signing = tmpl.render(doc={"hp_print_mode": "signing", "custom_flexi_hp_account_number": "NAM2026250"})
	assert "REVIEW COPY" not in signing and signing.strip().endswith("NAM2026250")


@pytest.fixture
def rc(env):
	f, load = env
	f.utils.add_days = lambda d, n: d + __import__("datetime").timedelta(days=n)
	f.utils.getdate = lambda d=None: __import__("datetime").date.fromisoformat(str(d)) if d else __import__("datetime").date(2026, 12, 1)
	f.utils.formatdate = lambda d: d.strftime("%d-%m-%Y")
	f.utils.today = lambda: "2026-12-01"
	f.session = SimpleNamespace(user="tester@example.com")
	f.PermissionError = PermissionError
	return f, load("hp_lending/hp_review_copy.py")


def test_print_mode_and_hold_period(rc):
	f, m = rc
	assert m.print_mode("Approved") == "review"
	for state in ("Contract Signing", "Ready for Disbursement", "Loan Activated", "Active Loan Account", "Closed"):
		assert m.print_mode(state) == "signing"
	for state in ("Draft", "Initiated", "Under Review", "Pending Approval", "Rejected", "Withdrawn", None):
		assert m.print_mode(state) is None
	assert str(m.hold_until("2026-12-01")) == "2026-12-15"
	assert m.can_review(["Loan Processor"]) and m.can_review(["Director"]) and m.can_review(["Finance Manager"])
	assert not m.can_review(["Loan Officer", "Accounts Officer"])


def _app(state, **values):
	return SimpleNamespace(get=lambda k, d=None: {"company": "Comfort Home Furnishing PTE Limited", "workflow_state": state,
		"custom_flexi_approved_date": "2026-12-01", **values}.get(k, d))


def test_before_print_applies_only_to_contract_documents(rc):
	f, m = rc
	f.form_dict = {"format": "Application Print WIP"}
	doc = _app("Draft")
	m.before_print(doc)                                   # assessment prints at any stage
	assert not hasattr(doc, "hp_print_mode")
	f.form_dict = {"format": "Schedule 1"}
	f.throw = Mock(side_effect=Exception("blocked"))
	with pytest.raises(Exception, match="blocked"):
		m.before_print(_app("Pending Approval"))       # contract documents: not before approval


def test_before_print_review_copy_needs_the_right_role(rc):
	f, m = rc
	f.form_dict = {"format": "Hire Purchase Agreement"}
	f.throw = Mock(side_effect=Exception("blocked"))
	f.get_roles = Mock(return_value=["Loan Officer"])
	with pytest.raises(Exception, match="blocked"):
		m.before_print(_app("Approved"))
	f.get_roles = Mock(return_value=["Loan Processor"])
	doc = _app("Approved")
	m.before_print(doc)
	assert doc.hp_print_mode == "review" and doc.hp_review_until == "15-12-2026"
	doc = _app("Contract Signing")
	f.get_roles = Mock(return_value=["Loan Officer"])
	m.before_print(doc)
	assert doc.hp_print_mode == "signing" and doc.hp_review_until is None


def test_review_copy_pdf_joins_the_five_documents(rc, monkeypatch):
	f, m = rc
	f.get_roles = Mock(return_value=["Finance Manager"])
	doc = _app("Approved", name="ACC-LOAP-2026-00969")
	doc.name = "ACC-LOAP-2026-00969"
	doc.check_permission = Mock()
	doc.add_comment = Mock()
	f.get_doc = Mock(return_value=doc)
	f.get_print = Mock(side_effect=lambda dt, name, print_format, doc, no_letterhead: f"<p>{print_format}</p>")
	captured = {}
	import types
	fake = types.ModuleType("comfort_homes.signed_pack")
	fake._result = lambda app, file_name, parts: captured.update(file=file_name, parts=parts) or {"mode": "pdf", "file_url": "/x.pdf"}
	monkeypatch.setitem(__import__("sys").modules, "comfort_homes.signed_pack", fake)
	assert m.review_copy_pdf("ACC-LOAP-2026-00969")["file_url"] == "/x.pdf"
	assert [p["title"] for p in captured["parts"]] == list(CONTRACT)
	assert captured["file"] == "Review Copy - ACC-LOAP-2026-00969.pdf"
	doc.add_comment.assert_called_once()


def test_email_review_copy_needs_an_address_and_handles_no_mailbox(rc):
	f, m = rc
	f.get_roles = Mock(return_value=["Loan Processor"])
	doc = _app("Approved", applicant_email_address="", applicant_name="Debra Sadranu")
	doc.name = "ACC-LOAP-2026-00969"
	doc.check_permission = Mock()
	doc.add_comment = Mock()
	f.get_doc = Mock(return_value=doc)
	f.throw = Mock(side_effect=Exception("stop"))
	with pytest.raises(Exception, match="stop"):
		m.email_review_copy("ACC-LOAP-2026-00969")
	doc = _app("Approved", applicant_email_address="debra@example.com", applicant_name="Debra Sadranu")
	doc.name = "ACC-LOAP-2026-00969"
	doc.check_permission = Mock()
	doc.add_comment = Mock()
	f.get_doc = Mock(return_value=doc)
	f.attach_print = Mock(side_effect=lambda *a, **k: {"fname": k["file_name"]})
	f.utils.escape_html = lambda s: s
	class NoMail(Exception):
		pass
	f.OutgoingEmailError = NoMail
	f.sendmail = Mock(side_effect=NoMail())
	with pytest.raises(Exception, match="stop"):
		m.email_review_copy("ACC-LOAP-2026-00969")
	f.sendmail = Mock()
	out = m.email_review_copy("ACC-LOAP-2026-00969")
	assert out == {"sent_to": "debra@example.com", "held_until": "15-12-2026"}
	kwargs = f.sendmail.call_args.kwargs
	assert kwargs["recipients"] == ["debra@example.com"] and len(kwargs["attachments"]) == 5


def test_review_copy_is_wired():
	hooks = (ROOT / "hooks.py").read_text()
	assert '"before_print": "comfort_homes.hp_lending.hp_review_copy.before_print"' in hooks
	assert '"public/js/hp_review_copy.js"' in hooks
	js = (ROOT / "public" / "js" / "hp_review_copy.js").read_text()
	assert '["Loan Processor", "Finance Manager", "Director"]' in js and 'workflow_state !== "Approved"' in js


def test_document_pack_leaves_out_contracts_it_cannot_print(env, monkeypatch):
	f, load = env
	import sys, types
	rc_mod = types.ModuleType("comfort_homes.hp_lending.hp_review_copy")
	rc_mod.CONTRACT_FORMATS = CONTRACT
	rc_mod.REVIEW = "review"
	rc_mod.can_review = lambda roles: "Loan Processor" in roles
	rc_mod.print_mode = lambda state: {"Approved": "review", "Contract Signing": "signing"}.get(state)
	monkeypatch.setitem(sys.modules, "comfort_homes.hp_lending.hp_review_copy", rc_mod)
	m = load("signed_pack.py")
	rows = [SimpleNamespace(print_format=p) for p in CONTRACT + ("Consent Form",)]
	app = lambda state: SimpleNamespace(get=lambda k: {"company": "Comfort Home Furnishing PTE Limited", "workflow_state": state}[k])
	f.get_roles = Mock(return_value=["Loan Officer"])
	assert [r.print_format for r in m._contract_rows_allowed(app("Draft"), rows)] == ["Consent Form"]
	assert [r.print_format for r in m._contract_rows_allowed(app("Approved"), rows)] == ["Consent Form"]
	assert len(m._contract_rows_allowed(app("Contract Signing"), rows)) == 6
	f.get_roles = Mock(return_value=["Loan Processor"])
	assert len(m._contract_rows_allowed(app("Approved"), rows)) == 6
