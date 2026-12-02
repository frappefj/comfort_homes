"""7.1.8: contract documents by stage, with a review copy before the deposit (owner, 01-12-2026).

The five contract documents (Hire Purchase Agreement, Schedule 1, Summary of Financial Obligations, Form 1,
Form 2) follow the application's stage, on every route (print view, PDF download, email attachments and the
combined customer document pack all fire ``before_print``):

* Before approval (Draft to Pending Approval, and Rejected or Withdrawn): they do not print.
* **Approved: review copy.** Watermarked "REVIEW COPY – NOT FOR SIGNING" on every page, no HP number, and the
  date the terms are held until (approval date + 14 days). Loan Processor, Finance Manager or Director only.
  It is the pre-contract disclosure the customer reads before paying the deposit (or, with no deposit, before
  coming in to sign: 7.1.9 wording); it is emailed or handed over,
  as the customer prefers.
* **Contract Signing onwards: signing copy**, as before (HP number printed, no watermark).

The Application Print (assessment), CIRA and consent forms are not affected.
"""

import frappe
from frappe import _
from frappe.utils import add_days, formatdate, getdate, today

from comfort_homes.hp_lending import hp_settings as s

CONTRACT_FORMATS = ("Hire Purchase Agreement", "Schedule 1", "Summary of Financial Obligations", "Form 1", "Form 2")
REVIEW_STATES = ("Approved",)
SIGNING_STATES = ("Contract Signing", "Ready for Disbursement", "Loan Activated", "LPO Pending Approval", "LPO Approved",
	"LPO Sent to Supplier", "Delivered - Awaiting Documents", "Active Loan Account", "Closed")
REVIEW_ROLES = ("Loan Processor", "Finance Manager", "Director")
HOLD_DAYS = 14
REVIEW, SIGNING = "review", "signing"
WATERMARK = "REVIEW COPY – NOT FOR SIGNING"


# ---------------------------------------------------------------- pure rules

def print_mode(state):
	"""review | signing | None (the contract documents do not print at this stage)."""
	if state in REVIEW_STATES:
		return REVIEW
	if state in SIGNING_STATES:
		return SIGNING
	return None


def hold_until(approved_on):
	"""The last day the reviewed terms are held: approval date + 14 days."""
	return add_days(getdate(approved_on or today()), HOLD_DAYS)


def can_review(roles):
	return bool(set(roles) & set(REVIEW_ROLES))


def next_step(doc):
	"""7.1.9: what the customer does next. A zero deposit (the Dec 2026 - Jan 2027 promotion) has nothing to pay."""
	try:
		deposit = float(doc.get("custom_flexi_deposit_amount") or 0)
	except (TypeError, ValueError):
		deposit = 0
	if deposit > 0:
		return _("To go ahead, pay the deposit at the branch; we will then print your contract for signing.")
	return _("There is no deposit to pay. To go ahead, come to the branch to sign your contract.")


# ---------------------------------------------------------------- the print rule

def _requested_format():
	"""The print format being rendered. Print view, PDF download and frappe.get_print pass it as ``format``;
	7.1.9: the Desk print preview (frappe.www.printview.get_html_and_style) passes it as ``print_format``, which
	7.1.8 missed, so the on-screen preview showed contract documents before approval and without the watermark."""
	form = frappe.form_dict or {}
	return form.get("format") or form.get("print_format")


def _check(doc):
	"""Raise unless the contract documents may print for this application now; return the mode."""
	mode = print_mode(doc.get("workflow_state"))
	if mode is None:
		frappe.throw(_("Contract documents print only after approval: a review copy at Approved, the signing copy from "
			"Contract Signing. This application is at {0}.").format(doc.get("workflow_state") or "Draft"),
			title=_("Not available at this stage"))
	if mode == REVIEW and not can_review(frappe.get_roles()):
		frappe.throw(_("A review copy can be produced by a Loan Processor, Finance Manager or Director."),
			frappe.PermissionError, title=_("Review copy"))
	return mode


def _mark(doc, mode):
	doc.hp_print_mode = mode
	doc.hp_review_until = formatdate(hold_until(doc.get("custom_flexi_approved_date"))) if mode == REVIEW else None


def before_print(doc, method=None, *args, **kwargs):
	"""Loan Application before_print: apply the stage rule to the five contract documents only."""
	if doc.get("company") != s.COMPANY or _requested_format() not in CONTRACT_FORMATS:
		return
	_mark(doc, _check(doc))


# ---------------------------------------------------------------- review copy actions

def _application(name):
	doc = frappe.get_doc("Loan Application", name)
	doc.check_permission("read")
	if doc.get("company") != s.COMPANY:
		frappe.throw(_("Review copies are for Flexi applications only."))
	if _check(doc) != REVIEW:
		frappe.throw(_("A review copy is for approved applications. From Contract Signing, print the signing copy."))
	return doc


@frappe.whitelist(methods=["POST"])
def review_copy_pdf(loan_application):
	"""One PDF of the five contract documents, watermarked, attached to the application for the record."""
	from comfort_homes.signed_pack import _result

	doc = _application(loan_application)
	parts = [{"title": fmt, "html": frappe.get_print("Loan Application", doc.name, print_format=fmt, doc=doc, no_letterhead=1)}
		for fmt in CONTRACT_FORMATS]
	result = _result(doc, "Review Copy - {0}.pdf".format(doc.name), parts)
	doc.add_comment("Comment", _("Review copy produced by {0}; terms held until {1}.").format(
		frappe.session.user, formatdate(hold_until(doc.get("custom_flexi_approved_date")))))
	return result


@frappe.whitelist(methods=["POST"])
def email_review_copy(loan_application):
	"""Email the five watermarked documents to the applicant's email address."""
	doc = _application(loan_application)
	recipient = (doc.get("applicant_email_address") or "").strip()
	if not recipient:
		frappe.throw(_("The application has no applicant email address. Print the review copy and hand it over."))
	until = formatdate(hold_until(doc.get("custom_flexi_approved_date")))
	attachments = [frappe.attach_print("Loan Application", doc.name, print_format=fmt, doc=doc,
		file_name="{0} - REVIEW COPY - {1}".format(fmt, doc.name)) for fmt in CONTRACT_FORMATS]
	message = _(
		"<p>Dear {0},</p><p>Your Flexi hire purchase application {1} has been approved. Attached for you to read are the "
		"Hire Purchase Agreement, Schedule 1, the Summary of Financial Obligations and Forms 1 and 2. They are marked "
		"<b>REVIEW COPY – NOT FOR SIGNING</b>.</p><p>These terms are held until {2}. {3}</p><p>Flexi Purchase</p>"
	).format(frappe.utils.escape_html(doc.get("applicant_name") or ""), doc.name, until, next_step(doc))
	try:
		frappe.sendmail(recipients=[recipient], subject=_("Your Flexi hire purchase documents to review ({0})").format(doc.name),
			message=message, attachments=attachments, reference_doctype="Loan Application", reference_name=doc.name)
	except frappe.OutgoingEmailError:
		frappe.throw(_("Outgoing email is not set up yet. Download the review copy and hand it over instead."),
			title=_("Email not available"))
	doc.add_comment("Comment", _("Review copy emailed to {0} by {1}; terms held until {2}.").format(recipient, frappe.session.user, until))
	return {"sent_to": recipient, "held_until": until}
