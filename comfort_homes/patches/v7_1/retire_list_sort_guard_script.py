"""7.1.8: remove the interim devcom Client Script "HP List Status Sort Guard" (01-12-2026).

The app's own list sort guard (public/js/hp_list_sort_guard.js, on every Desk page) now does the same for every
list. Idempotent: a site without the script is left alone.
"""
import frappe


def execute():
	if frappe.db.exists("Client Script", "HP List Status Sort Guard"):
		frappe.delete_doc("Client Script", "HP List Status Sort Guard", ignore_permissions=True, force=True)
	frappe.clear_cache(doctype="Loan Application")
