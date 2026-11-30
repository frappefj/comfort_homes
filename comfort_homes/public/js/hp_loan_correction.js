// 7.1.7: HP Loan Correction — preview (runs and rolls back), approve (another person), apply, reject.
function hp_correction_call(frm, method, args, message) {
	return frappe.call({
		method: `comfort_homes.hp_lending.hp_correction.${method}`,
		args: Object.assign({ name: frm.doc.name }, args || {}),
		freeze: true,
		freeze_message: message,
		callback(r) {
			if (!r.exc) {
				const m = r.message || {};
				if (method === "preview") {
					frappe.msgprint({
						title: m.ok ? "Preview: this is what Apply will do" : "Preview: cannot run",
						message: `<pre style="white-space:pre-wrap">${frappe.utils.escape_html(m.preview || (m.problems || []).join("\n"))}</pre>`,
						indicator: m.ok ? "green" : "red",
					});
				} else if (method === "apply") {
					frappe.msgprint({ title: "Correction applied", message: m.new_loan && m.new_loan !== frm.doc.loan
						? `The contract was rebooked as ${frappe.utils.escape_html(m.new_loan)}.` : "Done.", indicator: "green" });
				}
				frm.reload_doc();
			}
		}
	});
}

frappe.ui.form.on("HP Loan Correction", {
	refresh(frm) {
		if (frm.is_new()) return;
		const st = frm.doc.status;
		const roles = frappe.user_roles || [];
		const can = (list) => list.some((r) => roles.includes(r)) || frappe.session.user === "Administrator";
		if (["Draft", "Previewed"].includes(st)) {
			frm.add_custom_button("Preview", () => {
				Promise.resolve(frm.is_dirty() ? frm.save() : null)
					.then(() => hp_correction_call(frm, "preview", {}, "Running the correction and rolling it back…"));
			}).addClass("btn-primary");
		}
		if (st === "Previewed" && can(["Finance Manager", "Director"]) && frm.doc.owner !== frappe.session.user) {
			frm.add_custom_button("Approve", () => frappe.confirm("Approve this correction as previewed?",
				() => hp_correction_call(frm, "approve")));
		}
		if (["Draft", "Previewed", "Approved"].includes(st) && can(["Finance Manager", "Director"])) {
			frm.add_custom_button("Reject", () => frappe.prompt({ fieldname: "reason", label: "Reason", fieldtype: "Small Text", reqd: 1 },
				(v) => hp_correction_call(frm, "reject", { reason: v.reason }), "Reject correction"));
		}
		if (st === "Approved" && can(["Finance Manager", "System Manager"])) {
			frm.add_custom_button("Apply", () => frappe.confirm(
				"Apply the correction now? Receipts, the schedule and, for a rebook, the loan itself are cancelled and posted again exactly as previewed.",
				() => hp_correction_call(frm, "apply", {}, "Applying the correction…"))).addClass("btn-danger");
		}
		const colour = { Draft: "orange", Previewed: "blue", Approved: "purple", Applied: "green", Rejected: "red" }[st] || "gray";
		frm.page.set_indicator(st, colour);
	},
});
