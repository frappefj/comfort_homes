"""7.1.7: guided correction of a contract that Audit (or anyone) finds wrong after it was created.

One "HP Loan Correction" record per correction. It is the correction log Audit reads: what was wrong, who
found it, who approved it, what the system did and the ledger effect.

Kinds of correction
  * Record only           - nothing is posted. For details fixed by hand on the record (names, address, branch,
                             documents, HP number) or an adjustment Accounts posted; the log keeps the audit trail.
  * Schedule              - a converted MYOB loan with the wrong frequency, number of instalments or first
                             instalment date. The receipts taken since cut-over are reversed, the schedule is
                             rebuilt in place by the proven 7.1 engine (hp_rebuild) and the receipts are posted
                             again in date order (instalments, then fees, then customer credit).
  * Reverse and rebook    - a contract booked in devcom with wrong money terms (deposit, rate, term, frequency,
                             first instalment date). Receipts, demands, interest releases, the gross booking,
                             the disbursement and the loan are cancelled; the application's terms are corrected
                             and its figures recalculated; a new loan is created and disbursed on the original
                             date; the receipts are posted again on their original dates to the new loan.

Safety
  * Preview runs every step for real and rolls back, so what the preview shows is what Apply will do. A step
    the system refuses shows up in the preview, with nothing changed.
  * Apply needs an approval by a different person (Finance Manager or Director) and refuses if the loan has
    changed since the preview (receipts, demands, adjustments).
  * Anything the tool cannot reverse safely stops it with the reason: write-offs, settlements and rebates,
    penalties, refunds, loan transfers, a closed loan. Those need a person first.
"""
import hashlib
import json

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate, today

from comfort_homes.hp_lending import hp_math as m
from comfort_homes.hp_lending import hp_settings as s

DOCTYPE = "HP Loan Correction"
RECORD_ONLY, SCHEDULE, REBOOK = "Record only", "Schedule (converted MYOB loan)", "Reverse and rebook (devcom contract)"
KINDS = (RECORD_ONLY, SCHEDULE, REBOOK)
REQUEST_ROLES = ("Finance Manager", "Director", "Accounts Manager", "Loan Manager", "System Manager")
APPROVE_ROLES = ("Finance Manager", "Director")
APPLY_ROLES = ("Finance Manager", "System Manager")
FREQUENCIES = {"Weekly": "Weekly", "Fortnightly": "Bi-Weekly", "Bi-Weekly": "Bi-Weekly", "Monthly": "Monthly"}
# application inputs a rebook may correct -> field on the HP Loan Correction
APPLICATION_TERMS = {
	"custom_flexi_deposit_amount": "new_deposit",
	"custom_flexi_interest_rate": "new_rate",
	"custom_flexi_term_months": "new_term_months",
	"custom_flexi_payment_period": "new_frequency",
	"custom_flexi_first_instalment_date": "new_first_instalment_date",
}
PAYMENT_PERIOD = {"Weekly": "Weekly", "Fortnightly": "Fortnightly", "Bi-Weekly": "Fortnightly", "Monthly": "Monthly"}


def now_datetime():
	from frappe.utils import now_datetime as _now
	return _now()


# ---------------------------------------------------------------------------
# Pure helpers (unit tested)
# ---------------------------------------------------------------------------

def base_key(key):
	"""allocate_receipt posts one bank receipt as KEY (instalments), KEY-FEE (fees) and KEY-CR (credit)."""
	key = str(key or "")
	for suffix in ("-FEE", "-CR"):
		if key.endswith(suffix):
			return key[: -len(suffix)]
	return key


def group_receipts(parts):
	"""Join the pieces of each bank receipt back into one receipt.

	``parts``: dicts with key, amount, value_date, ledger, bank_account, cost_center, source. A piece without a
	key is its own receipt. Returns receipts in date order (then key), amounts summed to the cent."""
	receipts, order = {}, []
	for p in parts:
		k = base_key(p.get("key")) or f"{p['source']}"
		if k not in receipts:
			receipts[k] = dict(key=k, amount=m.d(0), value_date=getdate(p["value_date"]), ledger=p["ledger"],
				bank_account=p.get("bank_account"), cost_center=p.get("cost_center"), sources=[])
			order.append(k)
		r = receipts[k]
		r["amount"] = m.money(r["amount"] + m.d(p["amount"]))
		r["value_date"] = min(r["value_date"], getdate(p["value_date"]))
		r["bank_account"] = r["bank_account"] or p.get("bank_account")
		r["sources"].append(p["source"])
	out = [receipts[k] for k in order]
	out.sort(key=lambda r: (r["value_date"], r["key"]))
	return out


def changed_terms(current, proposed):
	"""{field: (old, new)} for the application terms a rebook would change; blanks mean 'keep'."""
	out = {}
	for field, value in proposed.items():
		if value in (None, "", 0) and field != "custom_flexi_deposit_amount":
			continue
		if value is None or value == "":
			continue
		old = current.get(field)
		if field.endswith("_date"):
			same = old and getdate(old) == getdate(value)
		elif isinstance(value, (int, float)) or field in ("custom_flexi_deposit_amount", "custom_flexi_interest_rate", "custom_flexi_term_months"):
			same = round(flt(old), 2) == round(flt(value), 2)
		else:
			same = str(old or "") == str(value)
		if not same:
			out[field] = (old, value)
	return out


def fingerprint(rows):
	"""Stable hash of the loan's activity, so Apply refuses a loan that changed after the preview."""
	text = json.dumps(sorted([[str(x) for x in r] for r in rows]), sort_keys=True)
	return hashlib.sha256(text.encode()).hexdigest()[:16]


# ---------------------------------------------------------------------------
# Reading the loan
# ---------------------------------------------------------------------------

def _bank_like(account):
	return frappe.db.get_value("Account", account, "account_type") in ("Bank", "Cash")


def _activity(loan):
	"""Everything posted on the loan that a correction could touch (for the fingerprint and the plan)."""
	rows = []
	for r in frappe.get_all("Loan Repayment", filters={"against_loan": loan, "docstatus": 1},
			fields=["name", "amount_paid", "value_date", "reference_number"], limit_page_length=0):
		rows.append(("Loan Repayment", r.name, r.amount_paid, r.value_date, r.reference_number))
	for j in frappe.get_all("Journal Entry", filters={"custom_hp_loan": loan, "docstatus": 1},
			fields=["name", "total_debit", "posting_date", "custom_hp_entry_type", "cheque_no"], limit_page_length=0):
		rows.append(("Journal Entry", j.name, j.total_debit, j.posting_date, j.custom_hp_entry_type or j.cheque_no))
	for d in frappe.get_all("Loan Demand", filters={"loan": loan, "docstatus": 1},
			fields=["name", "demand_amount", "paid_amount", "demand_date"], limit_page_length=0):
		rows.append(("Loan Demand", d.name, d.demand_amount, d.paid_amount, d.demand_date))
	for a in frappe.get_all("Loan Balance Adjustment", filters={"loan": loan, "docstatus": 1},
			fields=["name", "amount", "reference_number"], limit_page_length=0):
		rows.append(("Loan Balance Adjustment", a.name, a.amount, a.reference_number, ""))
	return rows


def receipt_parts(loan):
	"""The customer's money taken since cut-over on this loan, as pieces of bank receipts.

	Loan Repayments paid from a bank or cash ledger (not the MYOB opening ones, not credit applied from 2017),
	customer-credit journals debiting a bank or cash ledger, and servicing-fee Payment Entries keyed to a
	receipt on this loan."""
	from comfort_homes.hp_lending.hp_credit import ENTRY as CREDIT_ENTRY
	parts = []
	for r in frappe.get_all("Loan Repayment", filters={"against_loan": loan, "docstatus": 1},
			fields=["name", "amount_paid", "value_date", "reference_number", "payment_account", "bank_account", "cost_center"],
			limit_page_length=0):
		if str(r.reference_number or "").startswith("HP-OPEN-") or not _bank_like(r.payment_account):
			continue
		parts.append(dict(key=r.reference_number, amount=r.amount_paid, value_date=r.value_date, ledger=r.payment_account,
			bank_account=r.bank_account, cost_center=r.cost_center, source=("Loan Repayment", r.name)))
	for j in frappe.get_all("Journal Entry", filters={"custom_hp_loan": loan, "docstatus": 1, "custom_hp_entry_type": CREDIT_ENTRY},
			fields=["name", "posting_date", "cheque_no"], limit_page_length=0):
		if str(j.cheque_no or "").startswith("HP-OPEN-"):
			continue
		for a in frappe.get_all("Journal Entry Account", filters={"parent": j.name, "debit_in_account_currency": [">", 0]},
				fields=["account", "debit_in_account_currency"], limit_page_length=0):
			if _bank_like(a.account):
				parts.append(dict(key=j.cheque_no, amount=a.debit_in_account_currency, value_date=j.posting_date,
					ledger=a.account, bank_account=None, cost_center=None, source=("Journal Entry", j.name)))
	keys = {base_key(p["key"]) for p in parts if p.get("key")}
	for k in keys:
		for pe in frappe.get_all("Payment Entry", filters={"reference_no": k + "-FEE", "docstatus": 1},
				fields=["name", "paid_amount", "posting_date", "paid_to", "bank_account"], limit_page_length=0):
			parts.append(dict(key=k + "-FEE", amount=pe.paid_amount, value_date=pe.posting_date, ledger=pe.paid_to,
				bank_account=pe.bank_account, cost_center=None, source=("Payment Entry", pe.name)))
	return parts


def blockers(loan_doc, kind):
	"""Reasons the tool will not run on this loan (a person deals with these first)."""
	name, out = loan_doc.name, []
	if loan_doc.company != s.COMPANY or loan_doc.docstatus != 1:
		out.append("not a submitted Flexi loan")
	if loan_doc.status not in ("Disbursed", "Partially Disbursed"):
		out.append(f"loan status is {loan_doc.status}")
	if kind == SCHEDULE and not (loan_doc.get("custom_hp_converted") and loan_doc.get("is_imported")):
		out.append("a schedule correction is for converted MYOB loans; use Reverse and rebook for a devcom contract")
	if kind == REBOOK and (loan_doc.get("is_imported") or loan_doc.get("custom_hp_converted")):
		out.append("a converted MYOB loan cannot be rebooked; correct its schedule, or record the correction")
	if kind == REBOOK and not loan_doc.get("loan_application"):
		out.append("no loan application linked")
	for doctype, label in (("Loan Write Off", "write-off"), ("Loan Refund", "refund"), ("Loan Transfer", "loan transfer")):
		field = "loan" if doctype != "Loan Transfer" else None
		if field and frappe.db.exists(doctype, {field: name, "docstatus": 1}):
			out.append(f"a {label} is posted on the loan")
	opening_pen = f"HP-PEN-{name}-OPEN"
	for a in frappe.get_all("Loan Balance Adjustment", filters={"loan": name, "docstatus": 1},
			fields=["name", "reference_number"], limit_page_length=0):
		if a.reference_number != opening_pen:
			out.append(f"balance adjustment {a.name} ({a.reference_number or 'no reference'}): penalty or settlement")
	for j in frappe.get_all("Journal Entry", filters={"custom_hp_loan": name, "docstatus": 1},
			fields=["name", "custom_hp_entry_type", "cheque_no"], limit_page_length=0):
		if str(j.cheque_no or "").startswith("HP-REFUND") or (j.custom_hp_entry_type or "").lower().find("refund") >= 0:
			out.append(f"refund journal {j.name}")
	return out


def _figures(loan):
	from comfort_homes.hp_lending.hp_credit import credit_balance, due_outstanding, pending_balance
	try:
		credit = credit_balance(loan)
	except Exception:
		credit = 0
	try:
		balance, overdue = pending_balance(loan), due_outstanding(loan, getdate(today()))
	except Exception:
		balance, overdue = None, None
	doc = frappe.db.get_value("Loan", loan, ["repayment_frequency", "repayment_periods", "repayment_start_date",
		"loan_amount", "status"], as_dict=True) or {}
	schedule = frappe.db.get_value("Loan Repayment Schedule", {"loan": loan, "docstatus": 1, "status": "Active"}, "name")
	instalment = None
	if schedule:
		first = frappe.get_all("Repayment Schedule", filters={"parent": schedule}, fields=["total_payment"],
			order_by="payment_date asc, idx asc", limit_page_length=1)
		instalment = first[0].total_payment if first else None
	return dict(loan=loan, balance=flt(balance, 2) if balance is not None else None, overdue=flt(overdue, 2) if overdue is not None else None,
		credit=flt(credit, 2), frequency=doc.get("repayment_frequency"), periods=doc.get("repayment_periods"),
		first_due=str(doc.get("repayment_start_date") or ""), loan_amount=flt(doc.get("loan_amount"), 2),
		instalment=flt(instalment, 2) if instalment is not None else None, status=doc.get("status"))


# ---------------------------------------------------------------------------
# Steps
# ---------------------------------------------------------------------------

def _cancel(doctype, name, log):
	doc = frappe.get_doc(doctype, name)
	if doc.docstatus != 1:
		return
	doc.flags.ignore_links = True
	doc.flags.ignore_permissions = True  # gated: approved correction, applied by a Finance Manager
	doc.cancel()
	log.append(f"cancelled {doctype} {name}")


def _reverse_receipts(loan, log):
	"""Cancel the customer's receipts and everything paid from credit, newest first. Returns the receipts."""
	receipts = group_receipts(receipt_parts(loan))
	for r in frappe.get_all("Loan Repayment", filters={"against_loan": loan, "docstatus": 1},
			fields=["name", "reference_number"], order_by="value_date desc, creation desc", limit_page_length=0):
		if not str(r.reference_number or "").startswith("HP-OPEN-"):
			_cancel("Loan Repayment", r.name, log)
	for rec in receipts:
		for doctype, name in rec["sources"]:
			if doctype == "Payment Entry":
				_cancel(doctype, name, log)
	from comfort_homes.hp_lending.hp_credit import ENTRY as CREDIT_ENTRY
	for j in frappe.get_all("Journal Entry", filters={"custom_hp_loan": loan, "docstatus": 1, "custom_hp_entry_type": CREDIT_ENTRY},
			fields=["name", "cheque_no"], order_by="posting_date desc, creation desc", limit_page_length=0):
		if not str(j.cheque_no or "").startswith("HP-OPEN-"):
			_cancel("Journal Entry", j.name, log)
	return receipts


def _repost(loan, customer, receipts, log):
	"""Post the receipts again, oldest first, as the reconciliation does. Re-points reconciliation rows."""
	from comfort_homes.hp_lending.hp_credit import allocate_receipt
	posted = []
	for rec in receipts:
		result = allocate_receipt(loan, customer, rec["amount"], rec["value_date"], rec["ledger"], rec["key"],
			rec.get("bank_account"), cost_center=rec.get("cost_center"))
		posted.append(dict(key=rec["key"], amount=float(rec["amount"]), value_date=str(rec["value_date"]), **{k: result[k] for k in
			("loan_repayment", "fee_payment", "credit_entry", "status", "allocation")}))
		log.append(f"posted {rec['key']} {rec['amount']} on {rec['value_date']}: {result['allocation']}")
		_relink_reconciliation(rec, loan, customer, result)
	return posted


def _relink_reconciliation(rec, loan, customer, result):
	if not frappe.db.has_column("Loan Bank Reconciliation Item", "loan_repayment"):
		return
	names = [n for d, n in rec["sources"]]
	if not names:
		return
	rows = frappe.db.sql("""SELECT name FROM `tabLoan Bank Reconciliation Item`
		WHERE loan_repayment IN %(n)s OR credit_entry IN %(n)s OR fee_payment IN %(n)s""", {"n": tuple(names)}, as_dict=True)
	for row in rows:
		frappe.db.set_value("Loan Bank Reconciliation Item", row.name, {"loan": loan, "suggested_loan": loan, "customer": customer,
			"loan_repayment": result["loan_repayment"], "fee_payment": result["fee_payment"], "credit_entry": result["credit_entry"],
			"status": result["status"], "allocation": (result["allocation"] or "") + " (re-posted by loan correction)"},
			update_modified=False)


def _schedule_fix(doc, log):
	from comfort_homes.hp_lending import hp_rebuild
	loan = doc.loan
	customer = frappe.db.get_value("Loan", loan, "applicant")
	receipts = _reverse_receipts(loan, log)
	result = hp_rebuild._rebuild(loan, doc.new_frequency, doc.new_number_of_instalments, doc.new_first_instalment_date,
		f"HP Loan Correction {doc.name}")
	if not result.get("ok"):
		frappe.throw(_("Schedule rebuild refused: {0}").format("; ".join(result.get("problems") or [])))
	log += [f"schedule rebuilt: {', '.join(result.get('cancelled') or [])}"]
	posted = _repost(loan, customer, receipts, log)
	return loan, posted


def _correct_application(application, doc, log):
	"""Set the corrected terms on the submitted application and recalculate its figures, as on entry."""
	app = frappe.get_doc("Loan Application", application)
	proposed = {field: doc.get(source) for field, source in APPLICATION_TERMS.items()}
	if proposed.get("custom_flexi_payment_period"):
		proposed["custom_flexi_payment_period"] = PAYMENT_PERIOD.get(proposed["custom_flexi_payment_period"], proposed["custom_flexi_payment_period"])
	changes = changed_terms(app.as_dict(), proposed)
	if not changes:
		frappe.throw(_("Enter at least one corrected term (deposit, rate, term, frequency or first instalment date)."))
	if "custom_flexi_deposit_amount" in changes and app.get("custom_hp_deposit_payment_entry"):
		paid = frappe.db.get_value("Payment Entry", app.custom_hp_deposit_payment_entry, "paid_amount")
		if round(flt(paid), 2) != round(flt(changes["custom_flexi_deposit_amount"][1]), 2):
			frappe.throw(_("The deposit receipt {0} is for {1}. Correct or replace the deposit receipt to {2} first.").format(
				app.custom_hp_deposit_payment_entry, paid, changes["custom_flexi_deposit_amount"][1]))
	before = {f: app.get(f) for f in ("custom_flexi_total_receivable", "custom_flexi_term_charges", "custom_flexi_value_after_deposit")}
	for field, (_old, new) in changes.items():
		app.set(field, new)
	from comfort_homes.origination import apply_application
	app.docstatus = 0  # recalculate exactly as on entry (submitted applications otherwise keep their summary)
	try:
		apply_application(app)
	finally:
		app.docstatus = 1
	app.db_update()
	after = {f: app.get(f) for f in before}
	log.append("application corrected: " + "; ".join(f"{f}: {o} -> {n}" for f, (o, n) in changes.items()))
	log.append("application figures: " + "; ".join(f"{f}: {before[f]} -> {after[f]}" for f in before))
	return changes, before, after


def _rebook(doc, log):
	from comfort_homes.hp_lending.hp_interest import TYPE as INTEREST_TYPE
	from comfort_homes.hp_lending.hp_lifecycle import TYPE_RECLASS
	old = frappe.get_doc("Loan", doc.loan)
	customer, application = old.applicant, old.loan_application
	disbursement = frappe.db.get_value("Loan Disbursement", {"against_loan": old.name, "docstatus": 1},
		["name", "disbursement_date", "posting_date"], as_dict=True)
	if not disbursement:
		frappe.throw(_("No submitted disbursement on {0}").format(old.name))
	receipts = _reverse_receipts(old.name, log)
	for d in frappe.get_all("Loan Demand", filters={"loan": old.name, "docstatus": 1}, pluck="name", order_by="demand_date desc"):
		_cancel("Loan Demand", d, log)
	for j in frappe.get_all("Journal Entry", filters={"custom_hp_loan": old.name, "docstatus": 1,
			"custom_hp_entry_type": ["in", [INTEREST_TYPE, TYPE_RECLASS]]}, pluck="name", order_by="posting_date desc"):
		_cancel("Journal Entry", j, log)
	_cancel("Loan Disbursement", disbursement.name, log)
	_cancel("Loan", old.name, log)
	changes, before, after = _correct_application(application, doc, log)
	from lending.loan_management.doctype.loan_application.loan_application import create_loan
	from lending.loan_management.doctype.loan.loan import make_loan_disbursement
	app = frappe.get_doc("Loan Application", application)
	new = create_loan(source_name=application, submit=0)
	new.repayment_periods = int(flt(app.get("custom_flexi_term_months") or app.get("repayment_periods") or 12))
	new.repayment_schedule_type = old.repayment_schedule_type or "Monthly as per repayment start date"
	for field in [f for f in old.as_dict() if f.startswith("custom_hp_ppt_")] + ["cost_center"]:
		if old.get(field) is not None and field in new.as_dict():
			new.set(field, old.get(field))
	new.insert(ignore_permissions=True)
	new.submit()
	log.append(f"created and submitted loan {new.name}")
	first_due = doc.get("new_first_instalment_date") or app.get("custom_flexi_first_instalment_date") or new.repayment_start_date
	dis = make_loan_disbursement(new.name, disbursement_amount=flt(app.custom_flexi_total_receivable, 2),
		posting_date=disbursement.disbursement_date, disbursement_date=disbursement.posting_date or disbursement.disbursement_date,
		repayment_start_date=first_due, repayment_frequency=new.repayment_frequency)
	dis.insert(ignore_permissions=True)
	dis.submit()
	log.append(f"disbursed {new.name} on {disbursement.disbursement_date} ({dis.name}); gross booking posted")
	_raise_demands(new.name, log)
	posted = _repost(new.name, customer, receipts, log)
	if frappe.db.has_column("Loan", "custom_hp_corrected_from"):
		frappe.db.set_value("Loan", new.name, "custom_hp_corrected_from", old.name, update_modified=False)
	return new.name, posted


def _raise_demands(loan, log):
	"""Raise the instalments already due on the new schedule, so re-posted receipts pay them in order."""
	try:
		from lending.loan_management.doctype.process_loan_demand.process_loan_demand import process_daily_loan_demands
		process_daily_loan_demands(posting_date=today(), loan=loan, ignore_permissions=True)
		log.append("instalments due to date raised on the new loan")
	except Exception as error:  # Lending's daily job raises them tonight; receipts then sit as credit until applied
		log.append(f"instalments due to date not raised now ({str(error)[:80]}); the daily job will raise them")


# ---------------------------------------------------------------------------
# Run (preview = run and roll back)
# ---------------------------------------------------------------------------

def _run(doc, live):
	log, before = [], _figures(doc.loan)
	savepoint = "hp_loan_correction"
	frappe.db.savepoint(savepoint)
	try:
		if doc.correction_type == SCHEDULE:
			new_loan, posted = _schedule_fix(doc, log)
		elif doc.correction_type == REBOOK:
			new_loan, posted = _rebook(doc, log)
		else:
			new_loan, posted = doc.loan, []
		after = _figures(new_loan)
	except Exception as error:
		frappe.db.rollback(save_point=savepoint)
		return dict(ok=False, error=str(error)[:500], log=log, before=before)
	if not live:
		frappe.db.rollback(save_point=savepoint)
	return dict(ok=True, log=log, before=before, after=after, new_loan=new_loan, posted=posted)


def _require(roles):
	if not set(roles) & set(frappe.get_roles()) and frappe.session.user != "Administrator":
		frappe.throw(_("You are not allowed to do this. Needed: {0}").format(", ".join(roles)), frappe.PermissionError)


def _effect_text(result):
	b, a = result.get("before") or {}, result.get("after") or {}
	keys = ("loan", "loan_amount", "balance", "overdue", "credit", "frequency", "periods", "first_due", "instalment")
	return "\n".join(f"{k}: {b.get(k)} -> {a.get(k)}" for k in keys if b.get(k) != a.get(k)) or "no change to the figures"


@frappe.whitelist(methods=["POST"])
def preview(name):
	_require(REQUEST_ROLES)
	doc = frappe.get_doc(DOCTYPE, name)
	if doc.status not in ("Draft", "Previewed"):
		frappe.throw(_("Only a draft correction can be previewed."))
	loan = frappe.get_doc("Loan", doc.loan)
	problems = blockers(loan, doc.correction_type) if doc.correction_type != RECORD_ONLY else []
	if problems:
		doc.db_set({"preview": "Cannot run: " + "; ".join(problems), "status": "Draft"})
		return dict(ok=False, problems=problems)
	result = _run(doc, live=False) if doc.correction_type != RECORD_ONLY else dict(ok=True, log=["nothing is posted"], before=_figures(doc.loan), after=_figures(doc.loan))
	text = ("Preview " + now_datetime().strftime("%d-%m-%Y %H:%M") + (" - OK" if result["ok"] else " - REFUSED: " + result.get("error", "")) +
		"\n\nFigures:\n" + _effect_text(result) + "\n\nSteps:\n" + "\n".join(result.get("log") or []))
	doc.db_set({"preview": text, "fingerprint": fingerprint(_activity(doc.loan)), "status": "Previewed" if result["ok"] else "Draft",
		"ledger_effect": _effect_text(result) if result["ok"] else ""})
	return dict(ok=result["ok"], preview=text)


@frappe.whitelist(methods=["POST"])
def approve(name):
	_require(APPROVE_ROLES)
	doc = frappe.get_doc(DOCTYPE, name)
	if doc.status != "Previewed":
		frappe.throw(_("Preview the correction before approving it."))
	if doc.owner == frappe.session.user:
		frappe.throw(_("A correction is approved by someone other than the person who raised it."))
	doc.db_set({"status": "Approved", "approved_by": frappe.session.user, "approved_on": now_datetime()})
	return dict(status="Approved")


@frappe.whitelist(methods=["POST"])
def reject(name, reason=None):
	_require(APPROVE_ROLES)
	doc = frappe.get_doc(DOCTYPE, name)
	if doc.status in ("Applied", "Rejected"):
		frappe.throw(_("This correction is already {0}.").format(doc.status))
	doc.db_set({"status": "Rejected", "approved_by": frappe.session.user, "approved_on": now_datetime(),
		"result": f"Rejected: {reason or 'no reason given'}"})
	return dict(status="Rejected")


@frappe.whitelist(methods=["POST"])
def apply(name):
	_require(APPLY_ROLES)
	doc = frappe.get_doc(DOCTYPE, name)
	if doc.status != "Approved":
		frappe.throw(_("Only an approved correction can be applied."))
	frappe.db.sql("SELECT name FROM `tabLoan` WHERE name = %s FOR UPDATE", (doc.loan,))
	if fingerprint(_activity(doc.loan)) != doc.fingerprint:
		doc.db_set({"status": "Draft", "result": "The loan changed after the preview. Preview again and get it approved again."})
		frappe.throw(_("The loan changed after the preview (a receipt, demand or adjustment). Preview it again."))
	if doc.correction_type == RECORD_ONLY:
		result = dict(ok=True, log=["recorded; nothing posted"], new_loan=doc.loan, before=_figures(doc.loan), after=_figures(doc.loan))
	else:
		loan = frappe.get_doc("Loan", doc.loan)
		problems = blockers(loan, doc.correction_type)
		if problems:
			frappe.throw(_("Cannot run: {0}").format("; ".join(problems)))
		result = _run(doc, live=True)
		if not result["ok"]:
			frappe.throw(_("Correction refused, nothing changed: {0}").format(result.get("error")))
	text = "Applied " + now_datetime().strftime("%d-%m-%Y %H:%M") + "\n\nFigures:\n" + _effect_text(result) + "\n\nSteps:\n" + "\n".join(result["log"])
	doc.db_set({"status": "Applied", "applied_by": frappe.session.user, "applied_on": now_datetime(), "result": text,
		"new_loan": result.get("new_loan"), "ledger_effect": _effect_text(result)})
	note = (f"Loan correction {doc.name} applied ({doc.correction_type}). Reason: {doc.what_was_wrong}. "
		f"Approved by {doc.approved_by}. " + ("" if result.get("new_loan") == doc.loan else f"Rebooked as {result.get('new_loan')}."))
	for loan in {doc.loan, result.get("new_loan")} - {None}:
		frappe.get_doc({"doctype": "Comment", "comment_type": "Comment", "reference_doctype": "Loan", "reference_name": loan,
			"content": note}).insert(ignore_permissions=True)
	return dict(status="Applied", new_loan=result.get("new_loan"))


def before_insert(doc, method=None):
	_require(REQUEST_ROLES)
	doc.status = "Draft"


def validate(doc, method=None):
	if doc.correction_type not in KINDS:
		frappe.throw(_("Choose the kind of correction."))
	if doc.is_new() or doc.status in ("Draft", "Previewed"):
		loan = frappe.db.get_value("Loan", doc.loan, ["applicant", "loan_application", "cost_center", "custom_hp_converted", "is_imported"], as_dict=True)
		if not loan:
			frappe.throw(_("Choose the loan."))
		doc.customer, doc.loan_application, doc.branch = loan.applicant, loan.loan_application, loan.cost_center
		doc.loan_origin = "Converted MYOB loan" if (loan.custom_hp_converted or loan.is_imported) else "Devcom contract"
		if doc.correction_type == SCHEDULE:
			if not (doc.new_frequency and cint(doc.new_number_of_instalments) > 0 and doc.new_first_instalment_date):
				frappe.throw(_("A schedule correction needs the frequency, number of instalments and first instalment date."))
		before = None if doc.is_new() else doc.get_doc_before_save()
		if doc.status == "Previewed" and before:
			watched = ["loan", "correction_type"] + list(APPLICATION_TERMS.values()) + ["new_number_of_instalments"]
			if any(before.get(f) != doc.get(f) for f in watched):
				doc.status, doc.preview = "Draft", "Changed after the preview. Preview again."
	elif doc.status in ("Approved", "Applied", "Rejected"):
		before = doc.get_doc_before_save()
		if before and any(before.get(f) != doc.get(f) for f in ("loan", "correction_type", "what_was_wrong") + tuple(APPLICATION_TERMS.values())):
			frappe.throw(_("An approved, applied or rejected correction cannot be changed. Raise a new one."))
