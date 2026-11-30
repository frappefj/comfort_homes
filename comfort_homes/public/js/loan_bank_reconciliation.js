function import_statement_dialog(frm, analysis) {
	const columns = [""].concat(analysis.columns || []).join("\n");
	const mapping = analysis.mapping || {};
	const dialog = new frappe.ui.Dialog({
		title: "Review statement mapping",
		fields: [
			{ fieldname: "summary", fieldtype: "HTML", options: `<p>Detected ${frappe.utils.escape_html(analysis.file_name)}. ${analysis.sheets.length > 1 ? `${analysis.sheets.length} sheets will be imported.` : ""}${analysis.format === "M-PAiSA" ? " <b>M-PAiSA statement:</b> payments are matched by reference and mobile number; settlements to 1008 and fees are posted when you create the repayments. The columns below are fixed." : ""}</p>` },
			{ fieldname: "date", label: "Transaction / value date column", fieldtype: "Select", options: columns, default: mapping.date, reqd: 1 },
			{ fieldname: "description", label: "Description column", fieldtype: "Select", options: columns, default: mapping.description, reqd: 1 },
			{ fieldname: "credit", label: "Credit / money received column", fieldtype: "Select", options: columns, default: mapping.credit },
			{ fieldname: "amount", label: "Single amount column (if no credit column)", fieldtype: "Select", options: columns, default: mapping.amount },
		],
		primary_action_label: "Import credits",
		primary_action(values) {
			if (!values.credit && !values.amount) {
				frappe.msgprint("Choose a credit column or a single amount column.");
				return;
			}
			dialog.hide();
			frappe.call({
				method: "comfort_homes.api.loan_reconciliation",
				args: { name: frm.doc.name, action: "import_statement", mapping: values },
				freeze: true,
				freeze_message: "Importing statement credits…",
				callback(r) {
					if (!r.exc) {
						frappe.show_alert({ message: `${r.message.imported} credits imported. ${r.message.ready} ready; ${r.message.review} need review.`, indicator: "green" });
						frm.reload_doc();
					}
				}
			});
		}
	});
	dialog.show();
}

const HP_EXCLUDE_REASONS = [
	"Not a customer payment",
	"Card / merchant settlement",
	"Transfer between own accounts",
	"Supplier refund or rebate",
	"Unidentified - sent to Accounts",
	"Split by Accounts (more than one contract)",
	"Duplicate statement line",
	"Other",
];

function hp_full_width(frm) {
	// 7.1.7: the Statement Credits table uses the whole page width (was a site Client Script on 30-11-2026).
	frm.page.wrapper.addClass("hp-recon-wide");
	if (!document.getElementById("hp-recon-wide-css")) {
		const style = document.createElement("style");
		style.id = "hp-recon-wide-css";
		style.textContent = ".hp-recon-wide .section-body{max-width:none !important;}";
		document.head.appendChild(style);
	}
}

function hp_ticked(frm) {
	return (frm.get_selected().transactions || []).map((row) => typeof row === "string" ? row : row.name);
}

function hp_row_action(frm, action, row_names, values) {
	return frappe.call({
		method: "comfort_homes.api.loan_reconciliation",
		args: { name: frm.doc.name, action, row_names, mapping: values || null },
		freeze: true,
		callback(r) {
			if (!r.exc) {
				const m = r.message || {};
				const refused = (m.refused || []).length ? `<br>${m.refused.map(e => frappe.utils.escape_html(String(e))).join("<br>")}` : "";
				frappe.msgprint({ title: "Loan reconciliation", message: action === "exclude_rows"
					? `${m.excluded} line(s) excluded.${refused}` : `${m.included} line(s) back in review.`,
					indicator: refused ? "orange" : "green" });
				frm.reload_doc();
			}
		}
	});
}

frappe.ui.form.on("Loan Bank Reconciliation", {
	refresh(frm) {
		hp_full_width(frm);
		frm.set_query("loan", "transactions", (_doc, cdt, cdn) => {
			const row = locals[cdt][cdn];
			// 7.1.7: with no customer yet, any disbursed loan can be chosen; the customer then fills from it.
			const filters = { applicant_type: "Customer", status: "Disbursed", docstatus: 1 };
			if (row.customer) filters.applicant = row.customer;
			return { filters };
		});
		frm.set_query("customer", "transactions", () => ({ filters: { disabled: 0 } }));

		if (frm.is_new()) return;
		frm.add_custom_button("Import bank statement", () => {
			if (!frm.doc.statement_file) {
				frappe.msgprint("Attach a CSV or Excel bank statement, then save this reconciliation first.");
				return;
			}
			frappe.call({
				method: "comfort_homes.api.analyse_statement",
				args: { name: frm.doc.name },
				freeze: true,
				freeze_message: "Analysing statement format…",
				callback(r) {
					if (!r.exc) import_statement_dialog(frm, r.message);
				}
			});
		}, "Actions");

		if (frm.doc.transactions && frm.doc.transactions.length) {
			frm.add_custom_button("Exclude ticked lines", () => {
				const row_names = hp_ticked(frm);
				if (!row_names.length) {
					frappe.msgprint("Tick the lines that are not customer payments first.");
					return;
				}
				const dialog = new frappe.ui.Dialog({
					title: `Exclude ${row_names.length} line(s)`,
					fields: [
						{ fieldname: "reason", label: "Reason", fieldtype: "Select", options: [""].concat(HP_EXCLUDE_REASONS).join("\n"), reqd: 1 },
						{ fieldname: "note", label: "Note (required for Other)", fieldtype: "Small Text" },
					],
					primary_action_label: "Exclude",
					primary_action(values) {
						dialog.hide();
						Promise.resolve(frm.is_dirty() ? frm.save() : null).then(() => hp_row_action(frm, "exclude_rows", row_names, values));
					}
				});
				dialog.show();
			}, "Actions");
			frm.add_custom_button("Put excluded lines back", () => {
				const row_names = hp_ticked(frm);
				if (!row_names.length) {
					frappe.msgprint("Tick the excluded lines to put back into review.");
					return;
				}
				hp_row_action(frm, "include_rows", row_names);
			}, "Actions");
			frm.add_custom_button("Create Loan Repayments", () => {
				const row_names = (frm.get_selected().transactions || []).map((row) => typeof row === "string" ? row : row.name);
				const scope = row_names.length
					? `Create repayments for the ${row_names.length} ticked row(s) that are ready?`
					: "No rows are ticked. Create repayments for every ready row?";
				frappe.confirm(
					scope,
					() => Promise.resolve(frm.is_dirty() ? frm.save() : null).then(() => frappe.call({
						method: "comfort_homes.api.loan_reconciliation",
						args: { name: frm.doc.name, action: "create_repayments", row_names },
						freeze: true,
						freeze_message: "Creating loan repayments…",
						callback(r) {
							if (!r.exc) {
								const errors = r.message.errors || [];
								const m = r.message;
								const settled = (m.settlements_posted || []).length ? `<br>${m.settlements_posted.length} M-PAiSA settlement(s) posted to the bank.` : "";
								const unsettled = (m.settlements_skipped || []).length ? `<br><br><b>Settlements to post by hand:</b><br>${m.settlements_skipped.map(e => frappe.utils.escape_html(String(e))).join("<br>")}` : "";
								frappe.msgprint({ title: "Loan reconciliation", message: `${m.created} receipt(s) posted (instalments, fees or customer credit). ${m.skipped} row(s) skipped.` + settled + (errors.length ? `<br><br>${errors.map(e => frappe.utils.escape_html(String(e))).join("<br>")}` : "") + unsettled, indicator: errors.length || unsettled ? "orange" : "green" });
								frm.reload_doc();
							}
						}
					}))
				);
			}, "Actions");
		}
	}
});

frappe.ui.form.on("Loan Bank Reconciliation Item", {
	loan(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		if (row.loan && !row.loan_repayment && !row.credit_entry && !row.fee_payment && !row.exclude_reason) {
			// 7.1.7: the loan brings its customer when none was matched
			frappe.db.get_value("Loan", row.loan, "applicant").then((r) => {
				const applicant = r.message && r.message.applicant;
				if (applicant && applicant !== row.customer) frappe.model.set_value(cdt, cdn, "customer", applicant);
			});
			frappe.model.set_value(cdt, cdn, "selected", 1);
			frappe.model.set_value(cdt, cdn, "status", "Ready");
		}
	},
	customer(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		if (row.loan && !row.loan_repayment && !row.credit_entry && !row.fee_payment) {
			// a different customer: the chosen loan must belong to them, so check it again
			frappe.db.get_value("Loan", row.loan, "applicant").then((r) => {
				if (r.message && r.message.applicant !== row.customer) frappe.model.set_value(cdt, cdn, "loan", null);
			});
		}
	}
});
