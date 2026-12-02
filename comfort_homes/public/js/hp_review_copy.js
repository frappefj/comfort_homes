/* 7.1.8: review copy of the contract documents at Approved (Loan Processor, Finance Manager, Director).
 * Download PDF (watermarked, also kept on the application) or email it to the applicant. */
frappe.ui.form.on("Loan Application", {
	refresh(frm) {
		if (frm.is_new() || frm.doc.workflow_state !== "Approved") return;
		if (!["Loan Processor", "Finance Manager", "Director"].some((r) => frappe.user.has_role(r))) return;
		const group = __("Review Copy");

		frm.add_custom_button(__("Download PDF"), () => {
			if (frm.is_dirty()) return frappe.msgprint(__("Save before producing the review copy."));
			frappe.call({ method: "comfort_homes.hp_lending.hp_review_copy.review_copy_pdf", type: "POST",
				args: { loan_application: frm.doc.name }, freeze: true, freeze_message: __("Preparing the review copy") })
				.then((r) => {
					const out = r.message || {};
					if (out.mode === "pdf" && out.file_url) {
						window.open(out.file_url);
						frm.reload_doc();
					} else if (out.mode === "html") {
						const w = window.open("", "_blank");
						w.document.write((out.documents || []).map((d) => d.html).join('<div style="page-break-after:always"></div>'));
						w.document.close();
					}
				});
		}, group);

		frm.add_custom_button(__("Email to Customer"), () => {
			const email = frm.doc.applicant_email_address;
			if (!email) return frappe.msgprint(__("There is no applicant email address. Download the PDF and hand it over."));
			frappe.confirm(__("Email the review copy to {0}?", [email]), () => {
				frappe.call({ method: "comfort_homes.hp_lending.hp_review_copy.email_review_copy", type: "POST",
					args: { loan_application: frm.doc.name }, freeze: true, freeze_message: __("Sending") })
					.then((r) => {
						const out = r.message || {};
						frappe.show_alert({ message: __("Review copy sent to {0}. Terms held until {1}.", [out.sent_to, out.held_until]), indicator: "green" });
						frm.reload_doc();
					});
			});
		}, group);
	},
});
