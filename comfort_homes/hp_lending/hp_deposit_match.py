"""7.1.10: bank statement lines that are deposits already receipted on an application.

A deposit is receipted on the application (Financial Handoff -> Record Deposit Payment): a Payment Entry
from the customer into the bank or a store till, credited to 2010 Customer HP Deposits.  When the deposit
was paid into the bank it then shows on the bank statement as well.  Before 7.1.10 the reconciliation
matched that line to the customer's loan and posted it a second time (ACC-LOAN-2026-00949: deposit
ACC-PAY-2026-00008, then the BSP line "IB FUNDS TRANSFER Deposit R#440529" held as credit).

Now each statement line is compared with the deposit receipts first:

* same bank ledger, same amount, receipt dated within WINDOW_DAYS of the line, and that receipt not
  already matched to another statement line;
* the line names a customer and exactly one of that customer's deposits fits -> "Already receipted as
  deposit: <receipt>", linked on the row, never posted, and treated as dealt with in later statements;
* the line names no customer, or more than one deposit fits -> "Check: possible deposit", left unticked
  for Accounts to decide;
* the check runs on import and again just before posting.

The reverse check runs when a deposit receipt is submitted: if a statement line for that amount, bank and
date was already posted to this customer's loans, the user is warned (a returning customer's deposit
matched to their existing contract).  A deposit paid into a bank account cannot be marked Cash.
"""

import frappe
from frappe import _
from frappe.utils import add_days, cint, flt, getdate

WINDOW_DAYS = 7
MATCHED = "Already receipted as deposit: {0}"
CHECK = "Check: possible deposit"


def _deposits_account(company=None):
	from comfort_homes.hp_lending import hp_settings as hp
	return hp.account("ACC_DEPOSITS", company or hp.COMPANY)


def _has_link_column():
	has_column = getattr(frappe.db, "has_column", None)
	return bool(has_column and has_column("Loan Bank Reconciliation Item", "deposit_payment_entry"))


def choose(candidates, customer):
	"""Pure: ("match", receipt) | ("check", receipts) | (None, []).

	``candidates`` are dicts with name and party.  A line that names a customer matches only that
	customer's deposits; a line that names nobody is never matched automatically."""
	if customer:
		own = [c for c in candidates if c.get("party") == customer]
		if len(own) == 1:
			return "match", own[0]["name"]
		if own:
			return "check", [c["name"] for c in own]
		return None, []
	if candidates:
		return "check", [c["name"] for c in candidates]
	return None, []


def candidates(ledger, transaction_date, amount, company=None, row_name=None):
	"""Submitted deposit receipts into ``ledger`` for ``amount`` dated within WINDOW_DAYS of the line,
	not yet matched to another statement line."""
	if not ledger or not transaction_date or flt(amount) <= 0:
		return []
	day = getdate(transaction_date)
	rows = frappe.db.sql(
		"""SELECT name, party, posting_date FROM `tabPayment Entry`
		   WHERE docstatus = 1 AND payment_type = 'Receive' AND party_type = 'Customer'
		   AND paid_from = %s AND paid_to = %s AND ABS(paid_amount - %s) < 0.005
		   AND posting_date BETWEEN %s AND %s
		   ORDER BY posting_date, name""",
		(_deposits_account(company), ledger, flt(amount), add_days(day, -WINDOW_DAYS), add_days(day, WINDOW_DAYS)),
		as_dict=True)
	if not rows or not _has_link_column():
		return rows
	taken = {r[0] for r in frappe.db.sql(
		"""SELECT deposit_payment_entry FROM `tabLoan Bank Reconciliation Item`
		   WHERE deposit_payment_entry IN %s AND name != %s""",
		(tuple(r.name for r in rows), row_name or ""))}
	return [r for r in rows if r.name not in taken]


def _dealt_with(row):
	status = str(row.get("status") or "")
	return bool(row.get("loan_repayment") or row.get("credit_entry") or row.get("fee_payment")
		or row.get("exclude_reason") or row.get("deposit_payment_entry") or cint(row.get("deposit_cleared"))
		or status.startswith("Already ") or status.startswith("Before cut-over"))


def check_row(row, ledger, company=None, taken=()):
	"""Mark one statement row; returns "match", "check" or None.  Never posts anything.

	``taken``: deposit receipts already matched to other lines of the same reconciliation (not saved yet)."""
	if _dealt_with(row):
		return None
	found_rows = [c for c in candidates(ledger, row.transaction_date, row.amount, company, row.get("name"))
		if c.get("name") not in set(taken or ())]
	outcome, found = choose(found_rows, row.get("customer"))
	if outcome == "match":
		values = {"selected": 0, "status": MATCHED.format(found),
			"allocation": _("Deposit receipted on the application as {0}; not posted again.").format(found)}
		if _has_link_column():
			values["deposit_payment_entry"] = found
		row.update(values)
	elif outcome == "check":
		row.update({"selected": 0, "status": CHECK,
			"allocation": _("Possible deposit already receipted: {0}. Accounts to decide.").format(", ".join(found))})
	return outcome


def taken_in(doc, row=None):
	"""Deposit receipts matched to the other lines of this reconciliation."""
	# Compared by object, not by name: lines of a new import have no name until the reconciliation is saved.
	return {r.get("deposit_payment_entry") for r in doc.transactions
		if r.get("deposit_payment_entry") and r is not row}


def mark_rows(doc, ledger=None):
	"""After an import: compare every open line with the deposit receipts and recount the summary."""
	ledger = ledger or frappe.db.get_value("Bank Account", doc.bank_account, "account")
	found = 0
	for row in doc.transactions:  # every line is checked (no early stop)
		if check_row(row, ledger, doc.get("company"), taken_in(doc, row)):
			found += 1
	if found:
		ready = sum(1 for row in doc.transactions if cint(row.get("selected")))
		doc.update({"ready_transactions": ready,
			"review_transactions": max(cint(doc.get("imported_transactions")) - ready, 0)})
	return found


# ---------------------------------------------------------------------------
# Deposit receipt (Payment Entry before_submit)
# ---------------------------------------------------------------------------

def is_deposit(doc):
	return (doc.get("payment_type") == "Receive" and doc.get("party_type") == "Customer"
		and doc.get("paid_from") == _deposits_account(doc.get("company")))


def validate_deposit_receipt(doc, method=None):
	"""Before submit: a bank deposit is not Cash; warn if the same money was already posted to a loan."""
	if not is_deposit(doc):
		return
	account_type = frappe.db.get_value("Account", doc.paid_to, "account_type")
	mode_type = frappe.db.get_value("Mode of Payment", doc.mode_of_payment, "type") if doc.get("mode_of_payment") else None
	if account_type == "Bank" and mode_type == "Cash":
		frappe.throw(_("This deposit is paid into a bank account ({0}) but marked {1}. Choose the bank transfer "
			"mode of payment and enter the bank reference, or receive it into the store till.").format(
			doc.paid_to, doc.mode_of_payment), title=_("Deposit receipt"))
	if account_type != "Bank":
		return
	posted = already_posted(doc.paid_to, doc.posting_date, doc.paid_amount, doc.party)
	if posted:
		frappe.msgprint(_("A bank statement line for {0} around {1} was already posted to this customer's account: {2}. "
			"If that line is this deposit, ask Accounts to reverse it before you submit, or the money is counted "
			"twice.").format(frappe.format_value(doc.paid_amount, {"fieldtype": "Currency"}), doc.posting_date,
			", ".join(posted)), title=_("Possible deposit already posted"), indicator="orange")


def already_posted(ledger, posting_date, amount, customer):
	"""Statement lines in ``ledger`` for ``amount`` within WINDOW_DAYS, posted to a loan of ``customer``."""
	day = getdate(posting_date)
	rows = frappe.db.sql(
		"""SELECT r.parent, r.idx, r.loan, r.loan_repayment, r.credit_entry
		   FROM `tabLoan Bank Reconciliation Item` r
		   JOIN `tabLoan Bank Reconciliation` p ON p.name = r.parent
		   JOIN `tabBank Account` b ON b.name = p.bank_account
		   JOIN `tabLoan` l ON l.name = r.loan
		   WHERE b.account = %s AND ABS(r.amount - %s) < 0.005 AND r.transaction_date BETWEEN %s AND %s
		   AND l.applicant = %s AND (IFNULL(r.loan_repayment, '') != '' OR IFNULL(r.credit_entry, '') != '')""",
		(ledger, flt(amount), add_days(day, -WINDOW_DAYS), add_days(day, WINDOW_DAYS), customer), as_dict=True)
	return [f"{r.parent} line {r.idx} ({r.loan_repayment or r.credit_entry}, {r.loan})" for r in rows]
