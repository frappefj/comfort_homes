"""Printable customer-document packs for a Loan Application.

The application itself is the source of truth for customer documents.  Every
individual document button and the combined download use the same configured
``Loan Customer Agreement`` rows and their linked Print Formats.  This module
does not sign, alter, or substitute any documents.
"""

import hashlib
import json
import re
from io import BytesIO
from pathlib import Path
from urllib.parse import urlencode

import frappe
from frappe import _

try:
	from pypdf import PdfReader, PdfWriter
except ImportError:  # older benches
	from PyPDF2 import PdfReader, PdfWriter

def _agreement_rows(docname):
	rows = frappe.get_all(
		"Loan Customer Agreement",
		filters={"parent": docname, "parenttype": "Loan Application", "parentfield": "custom_customer_documents"},
		fields=["name", "idx", "status", "document_code", "document_template", "final_signed_file", "generated_html"],
		order_by="idx asc",
	)
	result = []
	# The print_format field is a comfort_homes custom field on Loan Document
	# Template.  It may not exist on a fresh site before fixtures are synced.
	has_pf = frappe.get_meta("Loan Document Template").has_field("print_format")
	template_fields = ["document_code", "document_name", "requires_signature"]
	if has_pf:
		template_fields.append("print_format")
	for row in rows:
		template = frappe.db.get_value(
			"Loan Document Template", row.document_template, template_fields, as_dict=True
		) or {}
		code = row.document_code or template.get("document_code")
		# The assessment is attached to the application before approval; it is not a customer document.
		if code in ("REQ", ASSESSMENT_DOCUMENT_CODE) or (has_pf and not template.get("print_format")):
			continue
		row.requires_signature = bool(template.get("requires_signature"))
		row.title = template.get("document_name") or code
		row.print_format = template.get("print_format", "") if has_pf else ""
		if not row.print_format:
			continue
		result.append(row)
	return result


@frappe.whitelist()
def get_document_print_url(loan_application, document_template):
	"""Return the print-view URL for one configured customer document.

	The template is verified against the Loan Application child table.  This
	prevents the Desk button from being used to print some unrelated format.
	"""
	application = _set_print_aliases(frappe.get_doc("Loan Application", loan_application))
	frappe.has_permission("Loan Application", "read", doc=application, throw=True)
	row = next((item for item in _agreement_rows(application.name) if item.document_template == document_template), None)
	if not row:
		frappe.throw(_("This document is not configured for the Loan Application."))
	# 7.1.8: the contract documents follow the stage (review copy at Approved, signing copy from Contract Signing)
	from comfort_homes.hp_lending.hp_review_copy import CONTRACT_FORMATS, _check
	from comfort_homes.hp_lending.hp_settings import COMPANY
	if row.print_format in CONTRACT_FORMATS and application.get("company") == COMPANY:
		_check(application)
	if not frappe.db.exists("Print Format", row.print_format):
		frappe.throw(_("Print Format {0} configured for {1} was not found.").format(row.print_format, row.title))
	return {
		"title": row.title,
		"url": "/printview?" + urlencode(
			{
				"doctype": "Loan Application",
				"name": application.name,
				"format": row.print_format,
				"no_letterhead": 1,
			}
		),
	}


_TEXT = re.compile(r">([^<]+)<")
_EMPTY_VALUES = re.compile(r"(?<![\w.,])(?:None|0\.00?)(?![\w.])")
_LEGACY_LAYOUT_OVERRIDE = re.compile(
	r"\s*<style>\s*/\* Uniform Typography and Layout \*/.*?</style>\s*", re.IGNORECASE | re.DOTALL
)
CUSTOMER_PRINT_FORMATS = (
	"Hire Purchase Agreement",
	"Schedule 1",
	"Form 1",
	"Form 2",
	"Summary of Financial Obligations",
	"Consent Form",
)

# The customer-approved replacements are deliberately stored as app source,
# rather than depending on records that only exist in one site database.  The
# idempotent application setup syncs them after install/fixture sync, ensuring
# a restored site uses the reviewed layouts rather than stale database HTML.
REVIEWED_PRINT_FORMATS = (
	"Hire Purchase Agreement",
	"Schedule 1",
	"Form 1",
	"Form 2",
	"Summary of Financial Obligations",
	"Consent Form",
	"Application Print WIP",
)

# The former "... Test" names were retired.  Production names are the reviewed names,
# so there is nothing to alias.
LEGACY_PRINT_FORMAT_ALIASES = {}

DOCUMENT_PRINT_FORMATS = {
	"HP-AGREEMENT": "Hire Purchase Agreement",
	"SCHEDULE-1": "Schedule 1",
	"FORM-1": "Form 1",
	"FORM-2": "Form 2",
	"FINANCIAL-OBLIGATIONS": "Summary of Financial Obligations",
	"CONSENT-FORM": "Consent Form",
	"APPLICATION-ASSESSMENT": "Application Print WIP",
}

ASSESSMENT_DOCUMENT_CODE = "APPLICATION-ASSESSMENT"
ASSESSMENT_TEMPLATE_VALUES = {
	"name": "LDT-00008",
	"document_code": ASSESSMENT_DOCUMENT_CODE,
	"document_name": "Application Assessment Summary",
	"description": "Internal assessment summary for the complete loan application.",
	"print_format": "Application Print WIP",
	"template_type": "Print Format",
	"status": "Current",
	"sequence": 7,
	"version": 1,
	"requires_signature": 0,
	"requires_customer_read": 0,
	"requires_acknowledgement": 0,
	"requires_director_signature": 0,
}


def _reviewed_print_format_sources():
	"""Read the exact seven approved Print Formats shipped with the app."""
	path = Path(__file__).with_name("fixtures") / "print_format.json"
	if not path.exists():
		frappe.throw(_("The app-owned Print Format fixture is missing."))
	formats = {item.get("name"): item for item in json.loads(path.read_text(encoding="utf-8"))}
	missing = [name for name in REVIEWED_PRINT_FORMATS if name not in formats]
	if missing:
		frappe.throw(_("The Print Format fixture is missing: {0}").format(", ".join(missing)))
	return formats


def sync_reviewed_print_formats():
	"""Sync reviewed, app-owned print documents into a site.

	Called by the idempotent app setup after installation and fixture sync.  It
	is safe to re-run and creates a missing custom format when needed.

	Frappe v16 tightened Print Format validation: formats that use
	``format_data`` (Print Format Builder) must declare the correct type,
	and Jinja formats must carry ``html``.  This function normalises each
	source record before inserting so the fixture works across versions.
	"""
	sources = _reviewed_print_format_sources()
	updated = []
	for format_name in REVIEWED_PRINT_FORMATS:
		source = sources[format_name]
		# Normalise the format type so Frappe v16 validation passes.
		if source.get("format_data") and not source.get("html"):
			source["print_format_type"] = "Jinja"
			source["print_format_builder_beta"] = 1
		if frappe.db.exists("Print Format", format_name):
			print_format = frappe.get_doc("Print Format", format_name)
			print_format.update(source)
			print_format.save(ignore_permissions=True)
		else:
			frappe.get_doc(source).insert(ignore_permissions=True)
		updated.append(format_name)

	# Existing direct-print links may still use a former format name.  Update
	# that record in place rather than creating a second layout or leaving a
	# stale legal document reachable from the Desk print menu.
	for format_name, source_name in LEGACY_PRINT_FORMAT_ALIASES.items():
		if not frappe.db.exists("Print Format", format_name):
			continue
		legacy_format = frappe.get_doc("Print Format", format_name)
		legacy_format.html = sources[source_name]["html"]
		legacy_format.save(ignore_permissions=True)
		updated.append(format_name)

	_ensure_assessment_document_template()

	# Customer Documents is driven by Loan Document Template.  Map by stable
	# document code rather than site-specific LDT names, so individual and
	# combined buttons consistently use the reviewed replacement layouts.
	for document_code, format_name in DOCUMENT_PRINT_FORMATS.items():
		if not frappe.get_meta("Loan Document Template").has_field("print_format"):
			break
		for template in frappe.get_all(
			"Loan Document Template", filters={"document_code": document_code}, pluck="name"
		):
			frappe.db.set_value("Loan Document Template", template, "print_format", format_name, update_modified=False)
	frappe.clear_cache(doctype="Loan Application")
	return {"updated_print_formats": updated}


def sync_test_agreement_print_format():
	"""Backward-compatible explicit entry point for the first reviewed format."""
	return sync_reviewed_print_formats()


def _assessment_template():
	"""Return the app-owned assessment template, if its schema is installed."""
	if not frappe.db.exists("DocType", "Loan Document Template"):
		return None
	return frappe.db.get_value(
		"Loan Document Template",
		{"document_code": ASSESSMENT_DOCUMENT_CODE, "status": "Current"},
		["name", "document_code", "version"],
		as_dict=True,
	)


def _ensure_assessment_document_template():
	"""Create/update the seventh, non-signing Customer Document template."""
	if not frappe.db.exists("DocType", "Loan Document Template"):
		return None
	template = _assessment_template()
	if template:
		# Filter to only fields that exist on this site's Loan Document Template.
		meta = frappe.get_meta("Loan Document Template")
		valid_fields = {f.fieldname for f in meta.fields}
		safe_values = {
			k: v for k, v in ASSESSMENT_TEMPLATE_VALUES.items()
			if k != "name" and (k in valid_fields or k in ("doctype",))
		}
		if safe_values:
			frappe.db.set_value(
				"Loan Document Template", template.name, safe_values,
				update_modified=False,
			)
		return _assessment_template()
	# Filter insertion fields the same way.
	meta = frappe.get_meta("Loan Document Template")
	valid_fields = {f.fieldname for f in meta.fields} | {"doctype", "name"}
	safe_doc = {
		k: v for k, v in ASSESSMENT_TEMPLATE_VALUES.items()
		if k in valid_fields
	}
	safe_doc["doctype"] = "Loan Document Template"
	return frappe.get_doc(safe_doc).insert(ignore_permissions=True)


def ensure_assessment_customer_document(doc, method=None):
	"""Add the non-signing assessment summary to new or edited applications.

	The row is deliberately idempotent and does not change any existing document
	or signing status.  It makes the assessment available through the same
	individual-print and Download All Documents paths as the six legal forms.
	"""
	template = _assessment_template()
	if not template or not doc.meta.has_field("custom_customer_documents"):
		return
	for row in doc.get("custom_customer_documents") or []:
		if row.document_template == template.name or row.document_code == ASSESSMENT_DOCUMENT_CODE:
			return
	row = doc.append("custom_customer_documents", {})
	row.document_template = template.name
	row.document_code = template.document_code
	row.version = template.version or 1
	row.status = "Pending"


@frappe.whitelist(methods=["POST"])
def add_assessment_document_to_existing_applications(dry_run=1):
	"""Explicit, safe one-time backfill for existing non-cancelled applications.

	It must be deliberately invoked after the reviewed print pack is deployed;
	it does not run during migration and never replaces existing child rows.
	"""
	frappe.only_for("System Manager")
	dry_run = int(dry_run)
	would_add = []
	template = _assessment_template()
	if not template:
		frappe.throw(_("The Application Assessment Summary template is not installed."))

	added = 0
	applications = frappe.get_all("Loan Application", filters={"docstatus": ["!=", 2]}, pluck="name")
	for application_name in applications:
		if not dry_run:
			frappe.db.sql("SELECT name FROM `tabLoan Application` WHERE name = %s FOR UPDATE", (application_name,))
		exists = frappe.db.exists(
			"Loan Customer Agreement",
			{
				"parent": application_name,
				"parenttype": "Loan Application",
				"parentfield": "custom_customer_documents",
				"document_template": template.name,
			},
		)
		if exists:
			continue
		would_add.append(application_name)
		if dry_run:
			continue
		last_row = frappe.get_all(
			"Loan Customer Agreement",
			filters={"parent": application_name, "parentfield": "custom_customer_documents"},
			fields=["idx"],
			order_by="idx desc",
			limit_page_length=1,
		)
		idx = (last_row[0].idx if last_row else 0) + 1
		frappe.get_doc(
			{
				"doctype": "Loan Customer Agreement",
				"parent": application_name,
				"parenttype": "Loan Application",
				"parentfield": "custom_customer_documents",
				"idx": idx,
				"document_template": template.name,
				"document_code": template.document_code,
				"version": template.version or 1,
				"status": "Pending",
			}
		).db_insert()
		added += 1
	if not dry_run:
		frappe.db.commit()
	return {"dry_run": dry_run, "would_add": would_add, "added": added}


def _set_print_aliases(application):
	"""Provide values used by historic placeholders in legal print layouts."""
	application.hp_account_no = application.get("custom_flexi_hp_account_number") or ""
	application.hp_reference_no = application.get("custom_flexi_quotation_number") or ""
	return application


@frappe.whitelist(methods=["POST"])
def normalize_customer_print_formats():
	"""Remove the accidental global CSS override from the physical print pack.

	Each legal document defines its own A4 size, margins, typography, borders,
	and tables.  The old appended style overrode all of those rules with
	``!important`` and even removed table borders.  It must not be applied to
	any customer document.
	"""
	frappe.only_for("System Manager")
	updated = []
	for name in CUSTOMER_PRINT_FORMATS:
		if not frappe.db.exists("Print Format", name):
			continue
		print_format = frappe.get_doc("Print Format", name)
		cleaned_html = _LEGACY_LAYOUT_OVERRIDE.sub("\n", print_format.html or "")
		# Direct print URLs load a fresh document, so use the persisted custom
		# fields rather than the aliases created by old signing server scripts.
		cleaned_html = cleaned_html.replace("doc.hp_account_no", "doc.custom_flexi_hp_account_number")
		cleaned_html = cleaned_html.replace("doc.hp_reference_no", "doc.custom_flexi_quotation_number")
		if cleaned_html != (print_format.html or ""):
			print_format.html = cleaned_html
			print_format.save(ignore_permissions=True)
			updated.append(name)

	# Both old Client Scripts open, sequence, or gate electronic signature
	# dialogs.  The app's Desk script replaces them with print-only actions.
	for script_name in ("Flexi Customer Document Signing", "Flexi Customer Document Signing Order"):
		if not frappe.db.exists("Client Script", script_name):
			continue
		client_script = frappe.get_doc("Client Script", script_name)
		if client_script.enabled:
			client_script.enabled = 0
			client_script.save(ignore_permissions=True)

	frappe.clear_cache(doctype="Loan Application")
	return {"updated_print_formats": updated, "signing_client_scripts_disabled": True}


def _clear_empty_values(html):
	"""On a blank form, print nothing instead of "None", "0.00" or "0.0" in visible text."""
	return _TEXT.sub(lambda m: ">" + _EMPTY_VALUES.sub("", m.group(1)) + "<", html)


def _file_content(file_url):
	name = frappe.db.get_value("File", {"file_url": file_url}, "name")
	if not name:
		return None
	return frappe.get_doc("File", name).get_content()


def _join(parts):
	"""Join [{"title", "pdf" or "html"}] into one PDF.

	Returns (pdf_bytes, page_count), or (None, 0) when an HTML part cannot be
	converted because the site has no working PDF engine.
	"""
	writer = PdfWriter()
	for part in parts:
		content = part.get("pdf")
		if content is None:
			try:
				from frappe.utils.pdf import get_pdf

				content = get_pdf(part["html"])
			except Exception:
				frappe.log_error(title="Contract pack: PDF engine unavailable", message=frappe.get_traceback())
				return None, 0
		for page in PdfReader(BytesIO(content)).pages:
			writer.add_page(page)
	output = BytesIO()
	writer.write(output)
	return output.getvalue(), len(writer.pages)


def _attach(application, file_name, content):
	"""Keep immutable, content-versioned evidence; never delete an earlier pack."""
	application.check_permission("write")
	frappe.db.sql("SELECT name FROM `tabLoan Application` WHERE name = %s FOR UPDATE", (application.name,))
	blob = content.encode() if isinstance(content, str) else content
	stem, dot, extension = file_name.rpartition(".")
	versioned = (stem if dot else file_name) + "-" + hashlib.sha256(blob).hexdigest()[:16] + (dot + extension if dot else "")
	existing = frappe.db.exists("File", {"attached_to_doctype": "Loan Application", "attached_to_name": application.name, "file_name": versioned})
	if existing:
		file_doc = frappe.get_doc("File", existing)
		file_doc.check_permission("read")
		existing_content = file_doc.get_content()
		existing_bytes = existing_content.encode() if isinstance(existing_content, str) else existing_content
		if hashlib.sha256(existing_bytes).digest() != hashlib.sha256(blob).digest():
			frappe.throw("An existing pack has conflicting content; keep it for review")
		return file_doc
	return frappe.get_doc({"doctype": "File", "file_name": versioned, "content": content,
		"is_private": 1, "attached_to_doctype": "Loan Application", "attached_to_name": application.name}).insert(ignore_permissions=True)


def _result(application, file_name, parts):
	content, pages = _join(parts)
	if content is None:
		# No PDF engine on this site: hand back the documents for the browser to print.
		return {"mode": "html", "documents": [{"title": p["title"], "html": p["html"]} for p in parts]}
	file_doc = _attach(application, file_name, content)
	return {"mode": "pdf", "file_url": file_doc.file_url, "documents": [p["title"] for p in parts], "pages": pages}


@frappe.whitelist(methods=["POST"])
def make_signed_pack(loan_application):
	"""Join every completed agreement's signed copy, in document order, and attach it."""
	application = _set_print_aliases(frappe.get_doc("Loan Application", loan_application))
	frappe.has_permission("Loan Application", "write", doc=application, throw=True)
	_check_collection_complete(application)

	rows = [row for row in _agreement_rows(application.name) if row.requires_signature]
	if not rows:
		frappe.throw(_("This Loan Application has no signing documents."))
	not_ready = [row.title for row in rows if row.status != "Completed" or not row.final_signed_file]
	if not_ready:
		frappe.throw(
			_("All documents must be fully signed first. Still waiting for: {0}").format(", ".join(not_ready)),
			title=_("Signed pack not ready"),
		)

	parts = []
	for row in rows:
		content = _file_content(row.final_signed_file)
		if content is None:
			frappe.throw(_("The signed copy of {0} could not be found.").format(row.title))
		is_pdf = row.final_signed_file.lower().endswith(".pdf")
		if is_pdf:
			if isinstance(content, str):
				content = content.encode("latin-1")
			parts.append({"title": row.title, "pdf": content, "html": row.generated_html or ""})
		else:
			html = content.decode("utf-8", errors="replace") if isinstance(content, bytes) else content
			parts.append({"title": row.title, "html": html})
	return _result(application, "Signed Contract Pack - {0}.pdf".format(application.name), parts)


def _contract_rows_allowed(application, rows):
	"""7.1.8: leave out the contract documents this user may not print at this stage; other documents stay."""
	from comfort_homes.hp_lending.hp_review_copy import CONTRACT_FORMATS, REVIEW, can_review, print_mode
	from comfort_homes.hp_lending.hp_settings import COMPANY
	if application.get("company") != COMPANY:
		return rows
	mode = print_mode(application.get("workflow_state"))
	allowed = mode is not None and (mode != REVIEW or can_review(frappe.get_roles()))
	return [row for row in rows if allowed or row.print_format not in CONTRACT_FORMATS]


@frappe.whitelist(methods=["POST"])
def make_document_pack(loan_application):
	"""Join the exact configured Print Formats for this application into one PDF."""
	application = frappe.get_doc("Loan Application", loan_application)
	frappe.has_permission("Loan Application", "write", doc=application, throw=True)

	rows = _contract_rows_allowed(application, _agreement_rows(application.name))
	if not rows:
		frappe.throw(
			_("No printable customer documents are configured for this Loan Application."),
			title=_("No Print Formats configured"),
		)

	parts = []
	for row in rows:
		if not frappe.db.exists("Print Format", row.print_format):
			frappe.throw(
				_("Print Format {0} configured for {1} was not found.").format(row.print_format, row.title),
				title=_("Missing Print Format"),
			)
		html = frappe.get_print("Loan Application", print_format=row.print_format, doc=application, no_letterhead=1)
		parts.append({"title": row.title, "html": html})

	return _result(application, "Customer Documents - {0}.pdf".format(application.name), parts)


@frappe.whitelist(methods=["POST"])
def make_blank_forms(loan_application):
	"""Compatibility alias retained for existing users of the old button."""
	return make_document_pack(loan_application)


def _check_collection_complete(application):
	if application.get("custom_document_collection_complete") != "Yes":
		frappe.throw("Document collection must be complete before building a signed pack")
