"""7.1.9: print preview stage rule, places on a fresh install, name filling, repayment frequency, zero-deposit wording."""
import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

from comfort_homes.tests.test_gross_controls import env  # noqa: F401
from comfort_homes.tests.test_v7_1_8 import CONTRACT, USED, _app, _devcom_copy, locations, rc  # noqa: F401

ROOT = Path(__file__).resolve().parents[1]
COMPANY = "Comfort Home Furnishing PTE Limited"


# ---------------------------------------------------------------- 1. Desk print preview follows the stage rule

def test_print_preview_format_is_recognised(rc):
	"""The Desk preview calls get_html_and_style(print_format=...); 7.1.8 only read ``format``."""
	f, m = rc
	f.form_dict = {"doc": "Loan Application", "name": "ACC-LOAP-2026-00949", "print_format": "Hire Purchase Agreement"}
	f.throw = Mock(side_effect=Exception("blocked"))
	with pytest.raises(Exception, match="blocked"):
		m.before_print(_app("Pending Approval"))
	f.get_roles = Mock(return_value=["Loan Processor"])
	doc = _app("Approved")
	m.before_print(doc)
	assert doc.hp_print_mode == "review"


def test_print_preview_of_other_formats_is_untouched(rc):
	f, m = rc
	f.form_dict = {"print_format": "Application Print WIP"}
	doc = _app("Draft")
	m.before_print(doc)
	assert not hasattr(doc, "hp_print_mode")
	f.form_dict = {}
	m.before_print(doc)                                     # Standard preview: no format named
	assert not hasattr(doc, "hp_print_mode")


# ---------------------------------------------------------------- 2. places on a fresh install over devcom data

def _wire(f, site):
	for name in ("get_all", "exists", "get_value", "set_value"):
		setattr(f.db if name in ("exists", "get_value", "set_value") else f, name, getattr(site, name))
	f.db.table_exists = lambda dt: True
	f.delete_doc = site.delete_doc
	f.rename_doc = site.rename_doc
	f.get_doc = site.get_doc
	f.clear_cache = Mock()


def test_fresh_install_on_devcom_data_does_not_need_the_patch(env, capsys):
	"""flexitestsite, 02-12-2026: install-app marked readable_locations done without running it, then stopped at
	"Could not find Province: Tailevu Province". ensure_locations alone must now give the same end state."""
	f, load = env
	site, lines = _devcom_copy()
	if not lines:
		pytest.skip("devcom export not available in this workspace")
	m = load("hp_lending/hp_locations.py")
	_wire(f, site)
	assert m.has_code_names()

	created = m.ensure_locations()                              # no patch run first

	t = site.t
	assert not m.has_code_names()
	assert "Tailevu Province" in t["Province"] and t["City"]["Korovou"]["province"] == "Tailevu Province"
	assert all(n == f"{r['suburb_name']}, {r['city']}" for n, r in t["Suburb"].items())
	assert all(r["city"] in t["City"] and r["province"] in t["Province"] for r in t["Suburb"].values())
	assert all(r["province"] in t["Province"] for r in t["City"].values())
	for app in t["Loan Application"].values():
		s = t["Suburb"][app["custom_suburb"]]
		assert s["city"] == app["custom_new_city"] and s["province"] == app["custom_province"]
	assert {(a["custom_new_city"], t["Suburb"][a["custom_suburb"]]["suburb_name"]) for a in t["Loan Application"].values()} == set(USED)
	assert len(t["Suburb"]) == len(locations()["suburbs"])
	assert created["suburbs"] > 1200
	assert "comfort_homes locations:" in capsys.readouterr().out
	assert m.ensure_locations() == {"provinces": 0, "towns": 0, "suburbs": 0}


def test_new_places_link_to_the_actual_record_names(env):
	"""If a code-named record is left (a rename skipped), new towns and places still link to it, never to an
	assumed readable name that does not exist."""
	f, load = env
	site, lines = _devcom_copy()
	if not lines:
		pytest.skip("devcom export not available in this workspace")
	m = load("hp_lending/hp_locations.py")
	_wire(f, site)
	m.has_code_names = lambda: False                            # simulate: nothing renamed
	tailevu = next(n for n, r in site.t["Province"].items() if r["province"] == "Tailevu Province")
	m.ensure_locations()
	t = site.t
	assert t["City"]["Korovou"]["province"] == tailevu
	assert all(r["province"] in t["Province"] for r in t["City"].values())
	assert all(r["city"] in t["City"] and r["province"] in t["Province"] for r in t["Suburb"].values())


def test_migrate_after_the_patch_still_matches_7_1_8(env):
	"""devcom's own path (migrate: patch first, then ensure_locations) is unchanged."""
	f, load = env
	site, lines = _devcom_copy()
	if not lines:
		pytest.skip("devcom export not available in this workspace")
	m = load("hp_lending/hp_locations.py")
	_wire(f, site)
	m.set_autoname()
	m.tidy_legacy(m.load()) + m.rename_all()
	assert not m.has_code_names()
	m.ensure_locations()
	assert len(site.t["Suburb"]) == len(locations()["suburbs"])


# ---------------------------------------------------------------- 3. names are filled from the customer only together

class Model(dict):
	def __getattr__(self, name):
		return self.get(name)

	def __setattr__(self, name, value):
		self[name] = value

	def set(self, name, value):
		self[name] = value

	@property
	def meta(self):
		return SimpleNamespace(has_field=lambda name: True)


@pytest.fixture
def origination():
	fake = SimpleNamespace(throw=lambda message, **kw: (_ for _ in ()).throw(ValueError(message)),
		flags=SimpleNamespace(in_web_form=False))
	with patch.dict(sys.modules, {"frappe": fake,
			"comfort_homes.loan_application_workflow": SimpleNamespace(_set_employment_period=lambda doc: None)}):
		spec = importlib.util.spec_from_file_location("origination_v719", ROOT / "origination.py")
		module = importlib.util.module_from_spec(spec)
		spec.loader.exec_module(module)
		yield fake, module


def _joint_customer(fake):
	"""The joint MYOB customer used on ACC-LOAP-2026-00970 (names as on devcom, 02-12-2026)."""
	customer = Model(customer_name="Ashneel Raman - Staff", customer_primary_contact="C1", customer_primary_address=None,
		email_id="", mobile_no="8715846")
	customer.check_permission = lambda permission: None
	contact = Model(first_name="Shugufa", middle_name="Sofia Nisha & Ashneel Raman -", last_name="Staff",
		full_name="Shugufa Sofia Nisha & Ashneel Raman - Staff")
	fake.get_doc = lambda doctype, name: {"Customer": customer, "Contact": contact}[doctype]


def test_typed_names_are_not_mixed_with_the_customers(origination):
	fake, m = origination
	_joint_customer(fake)
	doc = Model(applicant_type="Customer", applicant="Shugufa Sofia Nisha & Ashneel Raman - Staff",
		custom_first_name="Ashneel", custom_middle_name="", custom_surname="Raman")
	m._identity(doc)
	assert doc.custom_middle_name == ""
	assert doc.applicant_name == "Ashneel Raman"


def test_blank_names_are_filled_from_the_customer(origination):
	fake, m = origination
	_joint_customer(fake)
	doc = Model(applicant_type="Customer", applicant="X")
	m._identity(doc)
	assert (doc.custom_first_name, doc.custom_middle_name, doc.custom_surname) == (
		"Shugufa", "Sofia Nisha & Ashneel Raman -", "Staff")
	assert doc.applicant_phone_number == "+679-8715846"             # other details still filled when blank


# ---------------------------------------------------------------- 4. repayment frequency follows the preference

@pytest.fixture
def mapping(env):
	f, load = env
	sys.modules["comfort_homes.hp_lending.hp_settings"] = SimpleNamespace(COMPANY=COMPANY)
	try:
		yield f, load("loan_mapping.py")
	finally:
		sys.modules.pop("comfort_homes.hp_lending.hp_settings", None)


def _application(**values):
	base = dict(docstatus=0, company=COMPANY, custom_hp_converted=0)
	base.update(values)
	return Model(base)


def test_frequency_follows_the_customer_preference(mapping):
	f, m = mapping
	for preference, frequency in (("Weekly", "Weekly"), ("Fortnightly", "Bi-Weekly"), ("Monthly", "Monthly")):
		doc = _application(custom_flexi_payment_period=preference, repayment_frequency="Monthly" if preference != "Monthly" else "Weekly")
		m.sync_repayment_frequency(doc)
		assert doc.repayment_frequency == frequency
	# ACC-LOAP-2026-00965: Lending field set to Weekly, preference Fortnightly -> the preference wins
	doc = _application(custom_flexi_payment_period="Fortnightly", repayment_frequency="Weekly")
	m.sync_repayment_frequency(doc)
	assert doc.repayment_frequency == "Bi-Weekly"


def test_frequency_left_alone_where_it_should_be(mapping):
	f, m = mapping
	# 7.1.10: Bi-monthly is refused on a draft (test_v7_1_10); submitted and converted records are left alone
	for doc in (_application(custom_flexi_payment_period="Bi-monthly", repayment_frequency="Monthly", docstatus=1),
			_application(custom_flexi_payment_period="Weekly", repayment_frequency="Monthly", docstatus=1),
			_application(custom_flexi_payment_period="Weekly", repayment_frequency="Monthly", custom_hp_converted=1),
			_application(custom_flexi_payment_period="Weekly", repayment_frequency="Monthly", company="Other Co"),
			_application(custom_flexi_payment_period=None, repayment_frequency="Monthly")):
		m.sync_repayment_frequency(doc)
		assert doc.repayment_frequency == "Monthly"


def test_frequency_field_is_hidden_and_the_sync_is_wired():
	ps = {p["name"]: p for p in json.loads((ROOT / "fixtures" / "property_setter.json").read_text())}
	row = ps["Loan Application-repayment_frequency-hidden"]
	assert (row["doc_type"], row["field_name"], row["property"], row["value"]) == ("Loan Application", "repayment_frequency", "hidden", "1")
	hooks = (ROOT / "hooks.py").read_text()
	assert '"Loan Application-repayment_frequency-hidden"' in hooks
	before_validate = hooks.split('"Loan Application": {')[1].split('"before_validate": [')[1].split("]")[0]
	assert "comfort_homes.loan_mapping.sync_repayment_frequency" in before_validate
	cf = {c["name"]: c for c in json.loads((ROOT / "fixtures" / "custom_field.json").read_text())}
	assert not cf["Loan Application-custom_flexi_payment_period"].get("hidden")


# ---------------------------------------------------------------- 5. zero-deposit wording

def test_email_next_step_depends_on_the_deposit(rc):
	f, m = rc
	assert "pay the deposit" in m.next_step(SimpleNamespace(get=lambda k, d=None: 200))
	for value in (0, None, "0", "x"):
		text = m.next_step(SimpleNamespace(get=lambda k, d=None, v=value: v))
		assert "no deposit to pay" in text and "pay the deposit at" not in text


def test_review_banner_wording_depends_on_the_deposit():
	jinja2 = pytest.importorskip("jinja2")
	formats = {p["name"]: p["html"] for p in json.loads((ROOT / "fixtures" / "print_format.json").read_text(encoding="utf-8"))}
	for name in CONTRACT:
		html = formats[name]
		start = html.index("{# ===== 7.1.8 review copy")
		block = html[start:html.index("{% endif %}", start) + len("{% endif %}")]
		tmpl = jinja2.Template(block)
		with_deposit = tmpl.render(doc={"hp_print_mode": "review", "hp_review_until": "16-12-2026", "custom_flexi_deposit_amount": 200})
		assert "before paying the deposit" in with_deposit and "once the deposit is paid" in with_deposit
		for zero in (0, None, 0.0):
			text = tmpl.render(doc={"hp_print_mode": "review", "hp_review_until": "16-12-2026", "custom_flexi_deposit_amount": zero})
			assert "before signing" in text and "no deposit to pay" in text and "paying the deposit" not in text
			assert "16-12-2026" in text
		assert "REVIEW COPY" not in tmpl.render(doc={"hp_print_mode": "signing", "custom_flexi_deposit_amount": 0})
