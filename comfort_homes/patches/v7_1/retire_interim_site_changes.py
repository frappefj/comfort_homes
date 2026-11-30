"""7.1.7: remove the two interim devcom changes of 30-11-2026; the app now does both.

* Property Setter "Loan Bank Reconciliation Item-customer-read_only": the Customer field on reconciliation rows is
  editable in the app's own DocType definition.
* Client Script "HP Recon Full Width Table": the full-width Statement Credits table is in the app's reconciliation
  script.

Idempotent: a site without them is left alone.
"""
import frappe


def execute():
	if frappe.db.exists("Property Setter", "Loan Bank Reconciliation Item-customer-read_only"):
		frappe.delete_doc("Property Setter", "Loan Bank Reconciliation Item-customer-read_only", ignore_permissions=True, force=True)
	if frappe.db.exists("Client Script", "HP Recon Full Width Table"):
		frappe.delete_doc("Client Script", "HP Recon Full Width Table", ignore_permissions=True, force=True)
	frappe.clear_cache(doctype="Loan Bank Reconciliation Item")
