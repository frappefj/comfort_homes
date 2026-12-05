// 7.1.3: a repayment taken in store defaults to the user's store; the server books it to that store's
// cash account (hp_collections.counter_receipt_account).  Bank and M-PAiSA receipts come from the
// reconciliation, which sets the bank account instead, so the store is left blank for them.
// 7.1.10: on a receipt entered by hand, choosing a Bank Account clears the store that was filled in
// automatically (once; staff can set a store again for unusual cases) and books the receipt to that bank's
// ledger account.  When a Bank Account is set the server never uses the store's cash account.
frappe.ui.form.on("Loan Repayment", {
	onload(frm) {
		if (!frm.is_new() || frm.doc.custom_hp_received_at || frm.doc.bank_account) return;
		const store = frappe.defaults.get_user_default("Cost Center");
		if (store) {
			frm.__hp_store_auto = store;
			frm.set_value("custom_hp_received_at", store);
		}
	},
	custom_hp_received_at(frm) {
		hp_show_booking(frm);
	},
	bank_account(frm) {
		if (!frm.is_new() || frm.doc.docstatus) return;
		if (frm.doc.bank_account && frm.__hp_store_auto
				&& frm.doc.custom_hp_received_at === frm.__hp_store_auto) {
			frm.__hp_store_auto = null;  // only once: a store chosen again afterwards is kept
			frm.set_value("custom_hp_received_at", "");
		}
		if (!frm.doc.bank_account) {
			hp_show_booking(frm);
			return;
		}
		frappe.db.get_value("Bank Account", frm.doc.bank_account, "account").then(({ message }) => {
			const account = message && message.account;
			if (account && frm.doc.payment_account !== account) {
				frm.set_value("payment_account", account);
			}
			hp_show_booking(frm);
		});
	},
	payment_account(frm) {
		hp_show_booking(frm);
	},
});

function hp_show_booking(frm) {
	let text = "";
	if (frm.doc.bank_account) {
		text = __("Booked to {0} (the account of bank {1}) when saved.",
			[frm.doc.payment_account || __("the bank's account"), frm.doc.bank_account]);
	} else if (frm.doc.custom_hp_received_at) {
		text = __("Booked to the cash account of {0} when saved.", [frm.doc.custom_hp_received_at]);
	} else if (frm.doc.payment_account) {
		text = __("Booked to {0} when saved.", [frm.doc.payment_account]);
	}
	frm.set_df_property("payment_account", "description", text);
}
