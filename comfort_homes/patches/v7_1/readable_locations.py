"""7.1.8: readable names for the address places, and the one-time devcom tidy-up (01-12-2026).

1. Province, City and Suburb get naming rules (Province = its name, City = the town, Suburb = "Suburb, Town").
2. The legacy changes in setup_data/fiji_locations.json: Nabua's suburbs move under Suva, the "Tailevu" town
   becomes Korovou, and unused entries outside the agreed scope (Ovalau Island / Levuka, Lomaiviti Province)
   or that were provinces rather than places ("Ra", "Bua" under Labasa) are removed. A record is removed only
   when nothing links to it.
3. Every existing record is renamed to its readable name; links on applications follow automatically.

The missing places are then added by ensure_locations after the migrate. Idempotent.
"""
import frappe

from comfort_homes.hp_lending import hp_locations as loc


def execute():
	if not all(frappe.db.exists("DocType", dt) for dt in loc.ORDER):
		return
	loc.set_autoname()
	for line in loc.tidy_legacy(loc.load()) + loc.rename_all():
		print("comfort_homes locations:", line)
	for dt in loc.ORDER:
		frappe.clear_cache(doctype=dt)
