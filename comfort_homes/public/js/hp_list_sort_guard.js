/* 7.1.8: list sort guard, for every list in Desk.
 *
 * Frappe 16 saves a click on a list's Status column header as a sort on "status_field", which is the
 * list's name for its coloured status column, not a real field. The server then refuses the list
 * ("You do not have permission to access field: <DocType>.status_field") every time that user opens it.
 *
 * This guard swaps such a sort for Last Updated (newest first): a list saved with it opens normally,
 * and a click on the Status header sorts newest first instead of breaking the list. Nothing else in the
 * list changes. It replaces the interim devcom Client Script "HP List Status Sort Guard".
 */
(function () {
	const BAD = "status_field";

	function fix(list) {
		const selector = list.sort_selector;
		if (list.sort_by !== BAD && !(selector && selector.sort_by === BAD)) return false;
		list.sort_by = "modified";
		list.sort_order = "desc";
		if (selector) selector.set_value("modified", "desc");
		return true;
	}

	function install() {
		const ListView = window.frappe && frappe.views && frappe.views.ListView;
		if (!ListView) return false;
		if (ListView.prototype.__hp_sort_guard) return true;
		ListView.prototype.__hp_sort_guard = true;

		const get_args = ListView.prototype.get_args;
		ListView.prototype.get_args = function () {
			fix(this);
			return get_args.apply(this, arguments);
		};

		const on_sort_change = ListView.prototype.on_sort_change;
		ListView.prototype.on_sort_change = function (sort_by, sort_order) {
			if (sort_by === BAD) {
				if (this.sort_selector) this.sort_selector.set_value("modified", "desc");
				frappe.show_alert({
					message: __("Status can't be sorted. Showing newest first; filter by status instead."),
					indicator: "orange",
				});
				return on_sort_change.call(this, "modified", "desc");
			}
			return on_sort_change.apply(this, arguments);
		};
		return true;
	}

	if (!install()) $(document).on("app_ready", install);
})();
