# Comfort Homes — Flexi hire purchase on Frappe Lending

**Release 7.1 (0.0.7.1), "Lean and Clean" baseline.** For Frappe 16, ERPNext 16 and Frappe Lending 16
(tested against Lending 16.8.2). Target site: **devcom.syd.frappe.cloud**. Comfort UAT is read-only.

What changed in each build is in `comfort_homes/CHANGELOG.md`; the independent audit and its decision log are
kept outside the repository.

## How the app is organised

| Area | Where |
|---|---|
| Application workflow, assessment, approvals, re-approval on changed terms | `loan_application_workflow.py`, `hp_lending/hp_workflow.py`, `hp_lending/hp_approval.py`, fixtures |
| Customer documents, CIRA, signed contract pack | `document_controls.py`, `signed_pack.py`, print-format fixtures |
| Former site Server Scripts (customer creation, defaults, workflow task, web-form lookup) | `flexi_events.py` |
| Gross HP booking at disbursement | `hp_lending/hp_lifecycle.py` (pinned) |
| Interest release, late charges, Rule of 78 settlement | `hp_lending/hp_interest.py`, `hp_penalties.py`, `hp_settlement.py` (pinned) |
| Customer credit, receipt allocation, penalty re-test | `hp_lending/hp_credit.py`, `hp_penalty_retest.py` |
| Statements of account | `hp_lending/hp_statement.py`, print format "HP Statement of Account" |
| MYOB conversion and in-place schedule rebuild | `hp_lending/hp_conversion.py`, `hp_lending/hp_rebuild.py` |
| Reports | Portfolio Control, HP Conversion Check, HP Closure Review, HP GL Trace, HP Fee VAT Check, HP Statement Register |

Fixtures in `comfort_homes/fixtures/` are the source of truth for print formats, custom fields, workflows,
client scripts and the web form. There are no site-stored Server Scripts from 7.1 on.

## Deploying

devcom holds live data (from 02-12-2026). Every build is tested on **flexitestsite.frappe.cloud** first and goes
to devcom only when the owner says so.

1. Test site: restore a recent devcom backup onto a bench with the app version devcom runs, so the test site starts
   exactly where devcom is. Then deploy the new build (branch `test`) and migrate, as devcom will.
   A fresh *install* onto restored data marks the app's patches as done without running them; prefer the upgrade.
2. Check the build on the test site.
3. devcom (owner's go-ahead): deploy from Frappe Cloud after a backup; `bench migrate` runs on deploy.
4. Check: Portfolio Control opens; a new Loan Application saves and creates its customer; the public web form
   loads loan products; HP Conversion Check shows only real differences.

## Before every build (read only on devcom)

1. Permissions: take a fresh snapshot of Role Permission Manager rules and module profiles from devcom into
   `hp_lending/site_permissions.json`; report every difference to the owner before building.
2. Custom fields: compare devcom's Custom Field records with `fixtures/custom_field.json` (type, label, options,
   default, hidden/required/read-only and the other properties; position `insert_after` is left out because the
   app re-orders fields after migrate). Report every field changed on devcom, missing on devcom or added there,
   and agree with the owner which changes go into the build. A change made on the site to an app field is
   undone by the next migrate unless the build carries it.

## Checks before release

```
python3 -m pytest -q comfort_homes/tests
python3 tools/verify_release.py
```

`verify_release.py` compares every file with `RELEASE_MANIFEST.json`; regenerate the manifest for each release.
