"""7.1.7: guided loan correction and the correction log; reconciliation: loan-first matching, Exclude, full width."""
import ast
import json
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from comfort_homes.tests.test_gross_controls import env  # noqa: F401

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def cor(env):
	f, load = env
	return f, load("hp_lending/hp_correction.py")


# ---------------------------------------------------------------- pure helpers

def test_base_key_joins_the_pieces_of_one_receipt(cor):
	_f, m = cor
	assert m.base_key("BRK-123-CR") == "BRK-123"
	assert m.base_key("BRK-123-FEE") == "BRK-123"
	assert m.base_key("BRK-123") == "BRK-123"
	assert m.base_key(None) == ""


def test_group_receipts_sums_pieces_and_orders_by_date(cor):
	_f, m = cor
	parts = [
		dict(key="K2", amount=50, value_date="2026-11-25", ledger="1201", source=("Loan Repayment", "R2")),
		dict(key="K1", amount=40.12, value_date="2026-11-11", ledger="1201", bank_account="BSP", source=("Loan Repayment", "R1")),
		dict(key="K1-CR", amount=7.88, value_date="2026-11-11", ledger="1201", source=("Journal Entry", "J1")),
		dict(key="K1-FEE", amount=2.00, value_date="2026-11-11", ledger="1201", source=("Payment Entry", "P1")),
	]
	out = m.group_receipts(parts)
	assert [r["key"] for r in out] == ["K1", "K2"]
	assert out[0]["amount"] == Decimal("50.00")
	assert out[0]["bank_account"] == "BSP"
	assert ("Journal Entry", "J1") in out[0]["sources"] and ("Payment Entry", "P1") in out[0]["sources"]
	assert out[1]["amount"] == Decimal("50.00")


def test_changed_terms_keeps_blanks_and_ignores_equal_values(cor):
	_f, m = cor
	current = {"custom_flexi_deposit_amount": 200, "custom_flexi_interest_rate": 30, "custom_flexi_term_months": 12,
		"custom_flexi_payment_period": "Weekly", "custom_flexi_first_instalment_date": "2026-12-01"}
	proposed = {"custom_flexi_deposit_amount": 250, "custom_flexi_interest_rate": None, "custom_flexi_term_months": 12,
		"custom_flexi_payment_period": "Fortnightly", "custom_flexi_first_instalment_date": date(2026, 12, 1)}
	assert m.changed_terms(current, proposed) == {"custom_flexi_deposit_amount": (200, 250),
		"custom_flexi_payment_period": ("Weekly", "Fortnightly")}


def test_fingerprint_is_order_independent_and_sensitive(cor):
	_f, m = cor
	a = [("Loan Repayment", "R1", 50, "2026-11-11", "K1"), ("Loan Demand", "D1", 40, 0, "2026-11-01")]
	assert m.fingerprint(a) == m.fingerprint(list(reversed(a)))
	assert m.fingerprint(a) != m.fingerprint(a + [("Journal Entry", "J9", 10, "2026-11-20", "Customer Credit")])


# ---------------------------------------------------------------- structure

def _fixture(name):
	return json.loads((ROOT / "fixtures" / name).read_text())


def test_correction_doctype_fields_and_permissions():
	dt = {d["name"]: d for d in _fixture("doctype.json")}["HP Loan Correction"]
	fields = {f["fieldname"]: f for f in dt["fields"]}
	for name in ("loan", "correction_type", "what_was_wrong", "status", "preview", "fingerprint", "approved_by",
			"applied_by", "new_loan", "result", "new_frequency", "new_number_of_instalments", "new_first_instalment_date",
			"new_deposit", "new_rate", "new_term_months", "found_by", "audit_reference", "branch", "ledger_effect"):
		assert name in fields, name
	assert fields["status"]["read_only"] == 1 and fields["preview"]["read_only"] == 1
	kinds = fields["correction_type"]["options"].split("\n")
	assert {"Record only", "Schedule (converted MYOB loan)", "Reverse and rebook (devcom contract)"} <= set(kinds)
	perms = {p["role"]: p for p in dt["permissions"]}
	assert perms["Auditor"]["read"] == 1 and perms["Auditor"]["write"] == 0
	assert all(p["delete"] == 0 for p in dt["permissions"])  # the log is never deleted
	assert dt["autoname"] == "format:HPCOR-{YYYY}-{####}"


def test_correction_hooks_and_roles():
	hooks = (ROOT / "hooks.py").read_text()
	assert '"HP Loan Correction": "public/js/hp_loan_correction.js"' in hooks
	assert "comfort_homes.hp_lending.hp_correction.validate" in hooks
	src = (ROOT / "hp_lending/hp_correction.py").read_text()
	assert 'APPROVE_ROLES = ("Finance Manager", "Director")' in src
	assert 'APPLY_ROLES = ("Finance Manager", "System Manager")' in src
	assert "someone other than the person who raised it" in src
	assert "changed after the preview" in src
	tree = ast.parse(src)
	run = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_run")
	body = ast.get_source_segment(src, run)
	assert "if not live:" in body and "rollback(save_point=savepoint)" in body  # preview never commits


def test_blockers_cover_what_a_person_must_handle():
	src = (ROOT / "hp_lending/hp_correction.py").read_text()
	for text in ("Loan Write Off", "Loan Refund", "balance adjustment", "refund journal", "converted MYOB loan cannot be rebooked"):
		assert text in src


def test_corrected_from_field_on_loan():
	cf = {f["name"]: f for f in _fixture("custom_field.json")}
	f = cf["Loan-custom_hp_corrected_from"]
	assert f["options"] == "Loan" and f["read_only"] == 1 and f["allow_on_submit"] == 1


# ---------------------------------------------------------------- reconciliation

def test_reconciliation_row_fields():
	dt = {d["name"]: d for d in _fixture("doctype.json")}["Loan Bank Reconciliation Item"]
	fields = {f["fieldname"]: f for f in dt["fields"]}
	assert fields["customer"]["read_only"] == 0
	assert fields["exclude_reason"]["fieldtype"] == "Select" and fields["exclude_reason"]["read_only"] == 1
	assert "Card / merchant settlement" in fields["exclude_reason"]["options"]
	assert fields["exclude_note"]["read_only"] == 1
	widths = sum(f.get("columns") or 0 for f in dt["fields"] if f.get("in_list_view"))
	assert widths <= 10


def test_reconciliation_script_matches_fixture_and_has_new_actions():
	script = (ROOT / "public/js/loan_bank_reconciliation.js").read_text()
	fixture = {c["name"]: c for c in _fixture("client_script.json")}["Flexi Loan Bank Reconciliation"]["script"]
	assert fixture == script
	assert "hp-recon-wide" in script and "max-width:none" in script
	assert '"Exclude ticked lines"' in script and '"Put excluded lines back"' in script
	assert "if (row.customer) filters.applicant = row.customer;" in script
	assert "__no_customer_matched__" not in script


def test_api_exclude_and_loan_first():
	src = (ROOT / "api.py").read_text()
	assert 'if action == "exclude_rows":' in src and 'if action == "include_rows":' in src
	assert 'row.customer = frappe.db.get_value("Loan", loan, "applicant")' in src
	assert 'return f"Already excluded ({parent}): {r.exclude_reason}"' in src
	assert '("Before cut-over (MYOB)", EXCLUDED)' in src


def test_interim_site_changes_are_retired():
	patches = (ROOT / "patches.txt").read_text()
	assert "comfort_homes.patches.v7_1.retire_interim_site_changes" in patches
	src = (ROOT / "patches/v7_1/retire_interim_site_changes.py").read_text()
	assert "Loan Bank Reconciliation Item-customer-read_only" in src and "HP Recon Full Width Table" in src
