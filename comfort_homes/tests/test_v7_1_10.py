"""7.1.10: postcode loop, Bi-monthly removed, CIRA print preview, store on bank receipts, Joint Annual Income,
statement contact and address, deposit cross-check in the bank reconciliation."""
import ast
import json
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from comfort_homes.tests.test_gross_controls import env  # noqa: F401
from comfort_homes.tests.test_v7_1_9 import Model, _application, mapping, origination  # noqa: F401

ROOT = Path(__file__).resolve().parents[1]
DEPOSITS = "2010 - Customer HP Deposits - Flexi"
BSP = "1201 - BSP - Flexi - 87349722 - Flexi"


def _function(relative, name, namespace=None):
	"""Run one top-level function from a module whose imports need a site."""
	source = (ROOT / relative).read_text()
	node = next(n for n in ast.parse(source).body if isinstance(n, ast.FunctionDef) and n.name == name)
	scope = dict(namespace or {})
	exec(compile(ast.Module(body=[node], type_ignores=[]), relative, "exec"), scope)
	return scope[name]


# ---------------------------------------------------------------- 1. postcode "0" loop (ACC-LOAP-2026-00970)

def test_new_customer_address_never_gets_postcode_zero(env):
	f, load = env
	m = load("flexi_events.py")
	assert m.postcode_text(0) == "" and m.postcode_text(None) == "" and m.postcode_text("0") == ""
	assert m.postcode_text(679) == "679" and m.postcode_text(" 679 ") == "679"
	assert "address.pincode = postcode_text(doc.zip_code)" in (ROOT / "flexi_events.py").read_text()


def test_application_postcode_is_copied_as_a_number_or_not_at_all(origination):
	fake, m = origination
	assert m.postcode_number("0") is None and m.postcode_number("") is None and m.postcode_number(None) is None
	assert m.postcode_number("679") == 679 and m.postcode_number("Suva") is None
	customer = Model(customer_name="Ashneel Raman", customer_primary_contact=None, customer_primary_address="A1",
		email_id="", mobile_no="")
	customer.check_permission = lambda permission: None
	for pincode, expected in (("0", 0), ("", 0), ("679", 679)):
		address = Model(address_line1="Lot 1", address_line2="", city="Nadi", state="Ba Province", country="Fiji", pincode=pincode)
		fake.get_doc = lambda doctype, name, a=address: {"Customer": customer, "Address": a}[doctype]
		doc = Model(applicant_type="Customer", applicant="Ashneel Raman", custom_first_name="Ashneel",
			custom_surname="Raman", zip_code=0)
		m._identity(doc)
		assert doc.zip_code == expected and type(doc.zip_code) is int   # never the text "0"


def test_assessment_check_compares_zip_code_as_a_number():
	number_text = _function("document_controls.py", "_number_text")
	fields = _function("document_controls.py", "_fields", {"_number_text": number_text})
	saved = SimpleNamespace(get={"zip_code": 0, "city": "Nadi"}.get)
	in_memory = SimpleNamespace(get={"zip_code": "0", "city": "Nadi"}.get)
	assert fields(saved, ("zip_code", "city")) == fields(in_memory, ("zip_code", "city")) == {"zip_code": 0, "city": "Nadi"}
	assert number_text("679") == 679 and number_text("") == "" and number_text(None) is None and number_text("Nadi") == "Nadi"


# ---------------------------------------------------------------- 2. Bi-monthly removed

def test_bi_monthly_is_not_offered_and_refused_on_a_draft(mapping):
	f, m = mapping
	cf = {c["name"]: c for c in json.loads((ROOT / "fixtures" / "custom_field.json").read_text())}
	assert cf["Loan Application-custom_flexi_payment_period"]["options"] == "\nWeekly\nFortnightly\nMonthly"
	with pytest.raises(ValueError, match="Bi-monthly is no longer offered"):
		m.sync_repayment_frequency(_application(custom_flexi_payment_period="Bi-monthly", repayment_frequency="Monthly"))
	web = json.loads((ROOT / "fixtures" / "web_form.json").read_text())
	for form in web:
		for field in form["web_form_fields"]:
			if field["fieldname"] == "custom_flexi_payment_period":
				assert "Bi-monthly" not in (field.get("options") or "")


# ---------------------------------------------------------------- 3. CIRA print format preview

def test_no_print_format_points_to_a_missing_preview_image():
	for pf in json.loads((ROOT / "fixtures" / "print_format.json").read_text(encoding="utf-8")):
		assert not pf.get("preview_image"), pf["name"]


# ---------------------------------------------------------------- 4. store on bank receipts

def test_bank_account_clears_the_auto_filled_store_once():
	js = (ROOT / "public" / "js" / "loan_repayment_store.js").read_text()
	assert "frm.__hp_store_auto = store" in js
	assert 'frm.__hp_store_auto = null;  // only once' in js
	assert 'frm.set_value("custom_hp_received_at", "")' in js
	assert 'frappe.db.get_value("Bank Account", frm.doc.bank_account, "account")' in js
	assert 'frm.set_value("payment_account", account)' in js
	node = shutil.which("node")
	if node:
		assert subprocess.run([node, "--check", str(ROOT / "public" / "js" / "loan_repayment_store.js")]).returncode == 0
	# the server still ignores the store whenever a Bank Account is set
	collections = (ROOT / "hp_lending" / "hp_collections.py").read_text()
	assert 'if doc.docstatus or not doc.get("custom_hp_received_at") or doc.get("bank_account"):' in collections


# ---------------------------------------------------------------- 5. Joint Annual Income

def test_joint_annual_income_is_twelve_times_the_monthly(origination, monkeypatch):
	fake, m = origination
	co = Model(custom_flexi_total_monthly_income=4074.72, custom_flexi_total_finance_obligations=1776.67)
	monkeypatch.setitem(sys.modules, "comfort_homes.print_helpers", SimpleNamespace(get_co_applicants=lambda doc: [co]))
	monkeypatch.setattr(m, "assessment_values", lambda *a, **k: {"custom_flexi_post_dsr": 56.69,
		"custom_flexi_eligibility_status": "Not Achieved"}, raising=False)
	doc = Model(name="ACC-LOAP-2026-00977")
	m.apply_joint_assessment(doc, {"income_exact": 2042.99, "obligations_exact": 1278.33}, {}, {})
	assert float(doc.custom_hp_joint_monthly_income) == 6117.71
	assert float(doc.custom_hp_joint_annual_income) == 73412.52
	# flexitestsite 05-12-2026: own income 2514.3517 + 4074.72 shows 6589.07 a month; the year must read 79068.84
	m.apply_joint_assessment(doc, {"income_exact": 2514.3517, "obligations_exact": 0.0}, {}, {})
	assert float(doc.custom_hp_joint_monthly_income) == 6589.07
	assert float(doc.custom_hp_joint_annual_income) == 79068.84
	monkeypatch.setitem(sys.modules, "comfort_homes.print_helpers", SimpleNamespace(get_co_applicants=lambda doc: []))
	m.apply_joint_assessment(doc, {"income_exact": 2042.99, "obligations_exact": 0.0}, {}, {"custom_flexi_eligibility_status": "Achieved"})
	assert doc.custom_hp_joint_annual_income == 0


def test_joint_annual_income_field_sits_under_the_monthly():
	cf = {c["name"]: c for c in json.loads((ROOT / "fixtures" / "custom_field.json").read_text())}
	row = cf["Loan Application-custom_hp_joint_annual_income"]
	assert (row["fieldtype"], row["read_only"], row["insert_after"], row["label"]) == (
		"Currency", 1, "custom_hp_joint_monthly_income", "Joint Annual Income")
	assert cf["Loan Application-custom_hp_joint_monthly_obligations"]["insert_after"] == "custom_hp_joint_annual_income"
	ps = {p["name"]: p for p in json.loads((ROOT / "fixtures" / "property_setter.json").read_text())}
	order = json.loads(ps["Loan Application-main-field_order"]["value"])
	i = order.index("custom_hp_joint_monthly_income")
	assert order[i + 1] == "custom_hp_joint_annual_income"


# ---------------------------------------------------------------- 6. statement contact and address

def test_statement_address_lines_each_once():
	lines = _function("hp_lending/hp_statement.py", "address_lines")
	address = {"address_line1": "Lot 10 Herbert, Knolly Street", "address_line2": "Suva", "city": "Suva", "state": "Rewa Province"}
	assert lines(address) == ["Lot 10 Herbert, Knolly Street", "Suva", "Rewa Province"]
	assert lines({"address_line1": "Lot 5b", "address_line2": "Colo I Suva", "city": "suva ", "state": None}) == ["Lot 5b", "Colo I Suva", "suva"]
	assert lines(None) == []


def test_statement_shows_company_contact():
	src = (ROOT / "hp_lending" / "hp_statement.py").read_text()
	assert 'CONTACT_PHONE = "9996559"' in src and 'CONTACT_EMAIL = "asitha@comforthomefurnishing.com"' in src
	assert '"contact_phone": CONTACT_PHONE, "contact_email": CONTACT_EMAIL' in src
	assert "CONTACT_PHONE, CONTACT_EMAIL)" in src   # statement email
	jinja2 = pytest.importorskip("jinja2")
	pf = next(p for p in json.loads((ROOT / "fixtures" / "print_format.json").read_text(encoding="utf-8"))
		if p["name"] == "HP Statement of Account")
	start = pf["html"].index('<div class="muted">Hire Purchase</div>')
	snippet = pf["html"][start:pf["html"].index("</td>", start)]
	out = jinja2.Template(snippet).render(st={"contact_phone": "9996559", "contact_email": "asitha@comforthomefurnishing.com"})
	assert "Phone 9996559" in out and "Email asitha@comforthomefurnishing.com" in out


# ---------------------------------------------------------------- 7. deposit cross-check

@pytest.fixture
def dm(env):
	f, load = env
	f.db.has_column = lambda doctype, column: True
	f.msgprint = Mock()
	f.format_value = lambda value, df=None: f"${value:,.2f}"
	f.session = SimpleNamespace(user="accounts@example.com")
	m = load("hp_lending/hp_deposit_match.py")
	m._deposits_account = lambda company=None: DEPOSITS
	return f, m


def test_choose_rules(dm):
	f, m = dm
	a = {"name": "ACC-PAY-1", "party": "Roselina"}
	b = {"name": "ACC-PAY-2", "party": "Roselina"}
	c = {"name": "ACC-PAY-3", "party": "Someone Else"}
	assert m.choose([a], "Roselina") == ("match", "ACC-PAY-1")
	assert m.choose([a, b], "Roselina") == ("check", ["ACC-PAY-1", "ACC-PAY-2"])
	assert m.choose([c], "Roselina") == (None, [])          # another customer's deposit is not this line
	assert m.choose([a], None) == ("check", ["ACC-PAY-1"])  # a line that names nobody is never matched automatically
	assert m.choose([], "Roselina") == (None, [])


def _row(**values):
	base = dict(name="row1", transaction_date="2026-11-20", amount=321, customer="Roselina Trisha Saverio - 1",
		loan="ACC-LOAN-2026-00949", selected=1, status="Ready")
	base.update(values)
	return Model(base)


def test_00949_deposit_line_is_recognised_and_never_posted(dm):
	"""BSP 20-11 "IB FUNDS TRANSFER Deposit R#440529" $321 = deposit ACC-PAY-2026-00008 (21-11, BSP Flexi)."""
	f, m = dm
	calls = []
	def sql(query, values=None, as_dict=False):
		calls.append((query, values))
		if "FROM `tabPayment Entry`" in query:
			return [Model(name="ACC-PAY-2026-00008", party="Roselina Trisha Saverio - 1", posting_date=date(2026, 11, 21))]
		return []   # not matched to any other line yet
	f.db.sql = sql
	row = _row()
	assert m.check_row(row, BSP) == "match"
	assert row.status == "Already receipted as deposit: ACC-PAY-2026-00008"
	assert row.deposit_payment_entry == "ACC-PAY-2026-00008" and row.selected == 0
	query, values = calls[0]
	assert "paid_from = %s AND paid_to = %s" in query and "docstatus = 1" in query
	assert values[0] == DEPOSITS and values[1] == BSP and values[2] == 321
	assert (values[3], values[4]) == (date(2026, 11, 13), date(2026, 11, 27))   # within 7 days either side


def test_deposit_already_matched_elsewhere_is_not_reused(dm):
	f, m = dm
	def sql(query, values=None, as_dict=False):
		if "FROM `tabPayment Entry`" in query:
			return [Model(name="ACC-PAY-2026-00008", party="Roselina Trisha Saverio - 1", posting_date=date(2026, 11, 21))]
		return [("ACC-PAY-2026-00008",)]    # an earlier line already is that deposit
	f.db.sql = sql
	row = _row(transaction_date="2026-11-22")
	assert m.check_row(row, BSP) is None and row.status == "Ready" and row.selected == 1   # a real second payment posts


def test_rows_already_dealt_with_are_left_alone(dm):
	f, m = dm
	f.db.sql = Mock(side_effect=AssertionError("must not look"))
	for values in ({"credit_entry": "ACC-JV-1"}, {"loan_repayment": "LM-REP-1"}, {"exclude_reason": "Other"},
			{"deposit_payment_entry": "ACC-PAY-1"}, {"deposit_cleared": 1}, {"status": "Already reconciled (X): Y"},
			{"status": "Before cut-over (MYOB)"}):
		row = _row(**values)
		assert m.check_row(row, BSP) is None


def test_unnamed_line_is_flagged_for_accounts(dm):
	f, m = dm
	f.db.sql = lambda q, v=None, as_dict=False: ([Model(name="ACC-PAY-9", party="X", posting_date=date(2026, 11, 20))]
		if "FROM `tabPayment Entry`" in q else [])
	row = _row(customer=None, loan=None)
	assert m.check_row(row, BSP) == "check" and row.status == "Check: possible deposit" and row.selected == 0
	assert "ACC-PAY-9" in row.allocation


def test_deposit_into_bank_cannot_be_marked_cash(dm):
	f, m = dm
	values = {("Account", BSP, "account_type"): "Bank", ("Mode of Payment", "Cash", "type"): "Cash",
		("Account", "1101 - Till - Grantham", "account_type"): "Cash", ("Mode of Payment", "Bank Transfer", "type"): "Bank"}
	f.db.get_value = lambda dt, name, field: values.get((dt, name, field))
	f.db.sql = lambda *a, **k: []
	pe = Model(payment_type="Receive", party_type="Customer", party="Roselina", paid_from=DEPOSITS, paid_to=BSP,
		mode_of_payment="Cash", paid_amount=321, posting_date="2026-11-21", company="Comfort")
	with pytest.raises(ValueError, match="paid into a bank account"):
		m.validate_deposit_receipt(pe)
	pe.mode_of_payment = "Bank Transfer"
	m.validate_deposit_receipt(pe)           # fine
	pe.update(paid_to="1101 - Till - Grantham", mode_of_payment="Cash")
	m.validate_deposit_receipt(pe)           # cash into the till is fine
	not_deposit = Model(payment_type="Receive", party_type="Customer", paid_from="1120", paid_to=BSP, mode_of_payment="Cash")
	m.validate_deposit_receipt(not_deposit)  # other receipts untouched


def test_deposit_warns_when_the_money_was_already_posted(dm):
	f, m = dm
	f.db.get_value = lambda dt, name, field: {"Account": "Bank", "Mode of Payment": "Bank"}[dt]
	f.db.sql = lambda q, v=None, as_dict=False: [Model(parent="BREC-BSP-2026-0001", idx=8, loan="ACC-LOAN-2026-00700",
		loan_repayment=None, credit_entry="ACC-JV-1")]
	pe = Model(payment_type="Receive", party_type="Customer", party="Returning Customer", paid_from=DEPOSITS,
		paid_to=BSP, mode_of_payment="Bank Transfer", paid_amount=200, posting_date="2026-12-05", company="Comfort")
	m.validate_deposit_receipt(pe)
	message = f.msgprint.call_args[0][0]
	assert "already posted" in message and "ACC-LOAN-2026-00700" in message


def test_reconciliation_wiring():
	api = (ROOT / "api.py").read_text()
	assert "hp_deposit_match.mark_rows(doc, ledger)" in api                                  # bank import
	assert "hp_deposit_match.mark_rows(doc)" in api                                         # M-PAiSA import
	assert "hp_deposit_match.check_row(row, account, doc.company or DEFAULT_COMPANY, hp_deposit_match.taken_in(doc, row))" in api  # posting re-check
	assert 'return f"Already matched to deposit ({parent}): {r.deposit_payment_entry}"' in api
	assert '"deposit_cleared": 1' in api                                                    # put back = Accounts' decision
	hooks = (ROOT / "hooks.py").read_text()
	assert "comfort_homes.hp_lending.hp_deposit_match.validate_deposit_receipt" in hooks
	dt = next(d for d in json.loads((ROOT / "fixtures" / "doctype.json").read_text()) if d["name"] == "Loan Bank Reconciliation Item")
	fields = {f["fieldname"]: f for f in dt["fields"]}
	assert fields["deposit_payment_entry"]["options"] == "Payment Entry" and fields["deposit_payment_entry"]["read_only"] == 1
	assert fields["deposit_cleared"]["fieldtype"] == "Check"
	assert dt["modified"] >= "2026-12-05"


def test_every_line_is_checked_and_a_deposit_is_matched_once_per_file(dm):
	"""flexitestsite 05-12-2026: the import stopped after the first match, and a second $321 line in the same
	file could point at the deposit already matched above it."""
	f, m = dm
	pe = Model(name="ACC-PAY-2026-00008", party="Roselina Trisha Saverio - 1", posting_date=date(2026, 11, 21))
	f.db.sql = lambda q, v=None, as_dict=False: [pe] if "FROM `tabPayment Entry`" in q else []
	f.db.get_value = Mock(return_value=BSP)
	# lines of a new import have no name yet (flexitestsite 05-12-2026: both $425 lines took one deposit)
	first = _row(name=None, transaction_date="2026-11-22")
	second = _row(name=None, transaction_date="2026-11-23")            # same customer, same amount
	third = _row(name=None, transaction_date="2026-11-23", customer=None, loan=None)
	doc = Model(bank_account="BSP Flexi 87349722 - BSP", company="Comfort", transactions=[first, second, third],
		imported_transactions=3)
	assert m.mark_rows(doc) == 1
	assert first.deposit_payment_entry == "ACC-PAY-2026-00008"
	assert second.status == "Ready" and second.selected == 1 and not second.get("deposit_payment_entry")
	assert third.status == "Ready"     # checked, and the only deposit is already that first line


def test_a_line_matched_to_a_deposit_is_never_posted_even_if_ticked():
	api = (ROOT / "api.py").read_text()
	loop = api.split("def create_repayments(doc, row_names=None):")[1]
	guard = loop.index('if row.get("deposit_payment_entry"):  # 7.1.10')
	assert guard < loop.index("allocate_receipt(loan")
	assert "hp_deposit_match.taken_in(doc, row)" in loop
	assert "if hp_deposit_match.mark_rows(doc, ledger):" in api
