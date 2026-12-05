# Comfort Homes — Changelog

## 0.0.7.1.10 — Comfort Homes 7.1.10 (staff reports and the statement review, 03–05-12-2026)

**Needs install + migrate.** Tested on flexitestsite 05-12-2026 (three findings fixed before release: Joint Annual Income cents; the deposit check stopped after the first line; two lines of one file could take the same deposit). Fixtures changed: Custom Field (Customer Repayment Preference options; new Joint Annual Income), Property Setter (Loan Application field order), DocType "Loan Bank Reconciliation Item" (two new fields), Print Formats (HP Statement of Account; CIRA Authority Form preview image cleared). No patch, no accounts, no settings, no postings. Test on flexitestsite (its own bench) before devcom.

- **Postcode "0" loop fixed.** New customers created from an application got the postcode "0"; every save then copied the text "0" into the application's ZIP Code (a number field), so the assessment check always saw a change and "Generate and attach the current Application Print WIP…" never cleared, however often the PDF was regenerated (ACC-LOAP-2026-00970, 03-12-2026). New customers get a blank postcode; a blank or zero postcode is never copied to the application, and a real one is copied as a number; the assessment check compares ZIP Code as a number. devcom's three affected addresses were blanked on 03-12-2026.
- **Bi-monthly removed** from Customer Repayment Preference (Lending has no twice-monthly schedule, so the contract and the loan schedule disagreed). A draft still holding Bi-monthly is refused with a clear message until Weekly, Fortnightly or Monthly is chosen. Bi-monthly stays in the income frequencies (people can be paid twice a month). Carries the owner's change of 03-12-2026, which migrate would otherwise undo.
- **CIRA Authority Form print format** no longer points to a missing preview image ("Error Attaching File" on every migrate).
- **Received at store on bank receipts.** On a new Loan Repayment, choosing a Bank Account clears the store that was filled in automatically (once; staff can set a store again), sets the Repayment Account to that bank's ledger account, and the form says which account the receipt will be booked to. The server already ignores the store whenever a Bank Account is set.
- **Joint Annual Income** on the Debt Service Assessment tab, under Joint Monthly Income: the displayed Joint Monthly Income × 12 (so it always agrees with a hand calculation), read only, 0 without co-applicants. Display only; the DSR and eligibility are unchanged.
- **Statement of Account:** company contact "Phone 9996559 · Email asitha@comforthomefurnishing.com" under the heading and in the closing note; the statement email gives the same contact. The customer's address shows each line once (no repeated town).
- **Deposit cross-check in the bank reconciliation.** Each statement line is first compared with deposit receipts recorded on applications (same bank ledger, same amount, within 7 days, not already matched to another line). A line naming a customer with exactly one such deposit becomes "Already receipted as deposit: <receipt>", linked on the row and never posted; later statements treat it as dealt with. A line naming nobody, or with more than one possible deposit, becomes "Check: possible deposit" for Accounts. Every line is checked on import (bank and M-PAiSA), each deposit is matched to one line only (also within the same file), and it is checked again just before posting; a line matched to a deposit is never posted, even if ticked by hand. "Put excluded lines back" on such a line records Accounts' decision that it is not a deposit. Submitting a deposit receipt warns if a matching bank line was already posted to that customer's loans (returning customers), and a deposit paid into a bank account cannot be marked Cash. Found on ACC-LOAN-2026-00949 (deposit ACC-PAY-2026-00008 also held as credit from the BSP line "IB FUNDS TRANSFER Deposit R#440529"; corrected on devcom 05-12-2026).
- **Permissions snapshot refreshed from devcom (05-12-2026 12:40):** 264 rules, 8 module profiles. One change since 7.1.9: Loan Processor on Co-Applicant has the access set on devcom on 04-12-2026 (adds select, create, export, share and email).
- README: pre-build routine (permissions snapshot and custom-field comparison on devcom, differences reported to the owner).
- Tests: 699 pass (20 new in `tests/test_v7_1_10.py`; the 7.1.9 frequency test updated for the Bi-monthly refusal).

## 0.0.7.1.9 — Comfort Homes 7.1.9 (fixes from the 7.1.8 test-site run and the 02-12-2026 staff reports)

**Needs install + migrate.** Fixtures changed: Property Setter (Loan Application *Repayment Frequency* hidden), the five contract Print Formats (review-copy wording). No patch, no accounts, no settings, no postings. Tested on flexitestsite before devcom (from 02-12-2026 devcom holds live data).

- **Desk print preview follows the contract stage rule.** 7.1.8 applied the rule to Print, PDF, email and the document pack, but the on-screen preview (Print → choose *Hire Purchase Agreement*) passes the format under another name, so it showed the full agreement on a *Pending Approval* application and the Approved preview had no watermark (found on flexitestsite with ACC-LOAP-2026-00949). The preview now refuses before approval, shows the review copy at Approved and the signing copy from Contract Signing.
- **Places setup on a site whose places still have code names.** A fresh install marks the app's patches as done without running them, so on flexitestsite (devcom backup, app installed fresh) the renaming in `readable_locations` never ran and the install stopped with "Could not find Province: Tailevu Province". `ensure_locations` now runs the one-time tidy-up and renaming itself while code-named records remain, and new towns and places link to the actual record names. devcom's path (upgrade from 7.1.7, patch first) is unchanged; on flexitestsite the 7.1.7 → 7.1.8 upgrade ran cleanly.
- **Names are filled from the customer only when all three name boxes are blank.** Before, each blank box was filled on its own, so a name typed by staff was mixed with the customer's: ACC-LOAP-2026-00970 (Ashneel applying alone under the joint customer "Shugufa Sofia Nisha & Ashneel Raman - Staff") became "Ashneel Sofia Nisha & Ashneel Raman - Raman", and clearing the middle name refilled it on save. Typed names are now kept as typed. Someone applying alone still needs their own customer record.
- **Repayment Frequency follows Customer Repayment Preference.** The preference sets the instalments, schedule and loan; Lending's *Repayment Frequency* lower on the form did nothing, and staff changed it instead (ACC-LOAP-2026-00965: set to Weekly, approved as Fortnightly; replaced by 00973). It is now hidden on the application and set from the preference on save (Weekly, Fortnightly → Bi-Weekly, Monthly; Bi-monthly has no Lending equivalent and is left alone). Submitted and converted MYOB applications are not touched.
- **Zero-deposit wording** (promotion to 15-01-2027). The review-copy banner and the review-copy email no longer tell a zero-deposit customer to pay a deposit: they say there is no deposit to pay and to come in to sign. Zero deposits already worked (no deposit receipt is needed when the deposit is 0).
- **Permissions snapshot refreshed from devcom (02-12-2026 19:35)**: 264 rules on 40 document types, 8 module profiles. One change since 7.1.8: *Loan Processor* on Contact has the access set on devcom on 02-12-2026 (read, write, create, report, export, share, print, email) instead of read only. Owner decisions kept: Loan Officer reads Contact; Loan Officer has no cancel or amend on Loan Application.
- README: the test-site-first deploy routine.
- Tests: 679 pass (12 new in `tests/test_v7_1_9.py`; `test_origination_preservation` updated to the new name rule; the 7.1.8 snapshot test updated for Loan Processor's Contact access).

## 0.0.7.1.8 — Comfort Homes 7.1.8 (roles in the app, address places, review copy, cleaner forms)

**Needs install + migrate.** Fixtures changed: Property Setters (Loan Application *City* and *State* hidden; Suburb search fields), Custom Field (*Mode Of Payment* hidden), Web Form (*City* and *State* hidden), the five contract Print Formats (review block). Patches: `retire_list_sort_guard_script` (deletes the interim devcom Client Script *HP List Status Sort Guard*), `readable_locations` (address places renamed and tidied, see below). No accounts, no settings, no postings.

- **Role permissions and module profiles are part of the app** (`hp_lending/hp_site_permissions.py`, snapshot `hp_lending/site_permissions.json`, taken from devcom on 01-12-2026 18:25: 264 Role Permission Manager rules on 40 document types, 8 module profiles). Every install and migrate brings the site in line: a document type whose rules differ gets the snapshot's rules; matching ones are left alone; module profiles are created or their blocked modules set; *HP Rebuild (Temporary)* is created if missing; rules for a role the site lacks are skipped and listed in the migrate log. Owner decisions (01-12-2026) applied in the snapshot: **Loan Officer has no cancel or amend on Loan Application**; **Loan Officer and Loan Processor can read contacts** (so any officer can open an existing customer). A change made in Role Permission Manager lasts until the next build: take a new snapshot before each build. Users, their roles and branch restrictions are not in the app (confidential file in the company vault, refreshed 01-12-2026).
- **Cleaner application form.** Lending's *City* and *State* are hidden on the form and the public form; they are still filled on save from the Province / City / Suburb dropdowns, so the customer Address, agreements and prints keep working. *Mode Of Payment* on the application is hidden: *Agreed Payment Method* is the only one the system uses.
- **List sort guard on every list** (`public/js/hp_list_sort_guard.js`). Frappe 16 saves a click on a list's Status column as a sort on "status_field" and the list then fails ("You do not have permission to access field … status_field"). A saved sort like that now opens as Last Updated, newest first, and a click on the Status header sorts newest first instead of breaking the list.
- **Address places owned by the app** (`hp_lending/hp_locations.py`, `setup_data/fiji_locations.json`). Viti Levu and Vanua Levu only (owner scope): 11 provinces, 19 towns, 1,637 places from the places staff set up on devcom, OpenStreetMap (ODbL) and GeoNames (CC BY 4.0, old spellings rewritten to modern Fijian spelling), each under its nearest town within 30 km. Every town has *Other (not listed)*: choose it and type the place in Address Line 2. Records have readable names (Province "Ba Province", City "Nadi", Suburb "Martintar, Nadi"), so the dropdowns show no codes. Installs and migrates add missing places only; nothing is renamed or deleted after the one-time patch.
  - Patch `readable_locations` (devcom): naming rules set; Nabua's suburbs move under Suva; the town "Tailevu" becomes Korovou; unused entries outside the scope or that were provinces rather than places (Ovalau Island / Levuka, Lomaiviti Province, "Ra" under Rakiraki, "Bua" under Labasa) are removed, each only if nothing links to it; every record is renamed to its readable name with links on applications following. Rehearsed on a copy of devcom's 342 places and the 21 applications that use them: every application keeps valid, matching places.
- **Contract review copy before the deposit** (`hp_lending/hp_review_copy.py`). The Hire Purchase Agreement, Schedule 1, Summary of Financial Obligations, Form 1 and Form 2 now follow the stage on every route (print view, PDF, email, customer document pack):
  - before approval they do not print (the pack still prints the Consent Form);
  - **Approved: review copy**, watermarked "REVIEW COPY – NOT FOR SIGNING" on every page, no HP number ("Given at signing"), terms held until the approval date + 14 days. Loan Processor, Finance Manager or Director. *Review Copy → Download PDF* (kept on the application) or *Email to Customer* (to the applicant's email; needs outgoing email, otherwise it says so);
  - **Contract Signing onwards: signing copy**, as before.
- **CIRA Report** is a standard upload document type; installs create the standard types that are missing.
- Tests: 667 pass (new `tests/test_v7_1_8.py`; the address rehearsal uses `tests/reference/devcom_places_2026-12-01.txt`).

## 0.0.7.1.7 — Comfort Homes 7.1.7 (loan corrections, reconciliation: choose the loan, Exclude, full width)

**Needs install + migrate** (fixtures: new DocType *HP Loan Correction*; Loan Bank Reconciliation Item: Customer editable, *Excluded because* and *Exclusion note*; custom field *Corrected from loan* on Loan; reconciliation client script). Patch `retire_interim_site_changes` deletes the two interim devcom changes of 30-11-2026 (Property Setter *Loan Bank Reconciliation Item-customer-read_only*, Client Script *HP Recon Full Width Table*); the app now does both. After migrate a *Loan Corrections* shortcut is added to the Lending workspace. No accounts, no settings. Pinned files unchanged.

- **HP Loan Correction** (`hp_lending/hp_correction.py`, Lending workspace → Loan Corrections). One record per correction: the loan, what was wrong, who found it and the audit reference, and the corrected terms. It is also the correction log for Audit (read-only for Auditor and Loan Reporter; never deleted). Kinds:
  - *Record only*: nothing is posted; for details fixed by hand on the record or an adjustment Accounts posted.
  - *Schedule (converted MYOB loan)*: wrong frequency, number of instalments or first instalment date. The receipts taken since cut-over are reversed, the schedule is rebuilt in place by the 7.1 engine (MYOB figures verified, receivable kept equal to Lending's principal), and the receipts are posted again in date order (instalments, fees, credit).
  - *Reverse and rebook (devcom contract)*: wrong deposit, rate, term, frequency or first instalment date. Receipts, demands, interest releases, the gross booking, the disbursement and the loan are cancelled; the application's terms are corrected and its figures recalculated as on entry; a new loan is created and disbursed on the original date (gross booking posted again); the receipts are posted again on their original dates. The new loan shows *Corrected from loan*; both loans get a comment. A changed deposit needs the deposit receipt corrected first.
  - **Preview** runs every step and rolls back, and shows the figures before and after (balance, overdue, credit, frequency, instalments, first due, instalment) and each step. **Approve** is by a Finance Manager or Director other than the person who raised it. **Apply** (Finance Manager) refuses if the loan changed after the preview. Reconciliation rows that pointed at the reversed receipts are re-pointed to the new postings.
  - It will not run on a loan with a write-off, refund, settlement or penalty adjustment, or a closed loan; those need a person first. A changed price or goods (purchase items) is not corrected by the tool: record it and correct by hand.
- **Repayment reconciliation**
  - *Choose the loan directly*: with no customer matched, the Loan list shows all disbursed loans; choosing one fills the customer. The Customer field is editable too; posting still checks that the loan belongs to the customer.
  - *Exclude ticked lines* (Actions): sets aside lines that are not customer payments with a reason (not a customer payment, card / merchant settlement, transfer between own accounts, supplier refund, unidentified – sent to Accounts, split by Accounts, duplicate statement line, other with a note). Excluded lines are never posted, don't count as open, and the reconciliation closes as *Reconciled* once every other line is posted. *Put excluded lines back* undoes it. The same line in a later statement import shows *Already excluded*.
  - The Statement Credits table uses the full page width.
- Tests: 629 (13 new in `test_v7_1_7.py`; one workspace test updated).

## 0.0.7.1.6 — Comfort Homes 7.1.6 (branch HP numbers, Bank PPT Authority, income and charges, reconciliation IDs)

**Needs install + migrate** (fixtures: custom fields on Loan, Loan Application, Customer and Bank Account; print format *HP Bank PPT Authority*; report *HP Income and Charges*; five number cards on Portfolio Control; Loan Bank Reconciliation Item layout). The after-migrate step fills the reconciliation code on the company bank accounts. No patch, no accounts, no settings. `hp_settings.check_setup` must stay ok. Pinned files unchanged.

- **Branch HP account numbers for new contracts** (`hp_lending/hp_branch_number.py`). When an approved application moves to Contract Signing it gets the next branch number: prefix + year + three digits, e.g. GRA2026527. Prefixes (owner, 28-11-2026): Grantham GRA, Namaka NAM, Lautoka LTK, Nausori NAU, Denarau DEN, Nakasi NAK, HQ and Web HQ (stores three letters, HQ two). Nadi is not a branch and Suva is Grantham, so neither has its own prefix. The next number is the highest already used for that prefix and year (applications and customers, so MYOB numbers count) + 1; it restarts at 001 each year. It is stored on the application (the Loan reads it), on the customer as their HP account when they have none, and prints on the contract pack. Once given, only a System Manager can change it. A branch without a prefix stops the move with a clear message. Contracts already past Contract Signing keep their numbers.
- **Renumbering where branch numbering stopped** (`hp_branch_number.apply_plan`, System Manager or Finance Manager). From 13-10-2026 contracts were recorded with UAT application numbers (2026-00146 …) and then devcom application IDs. A reviewed list (*Proposed HP renumbering.xlsx*, 28-11-2026) gives each of them the next branch number in contract-date order, continuing each store's sequence (GRA2026527–586, NAM2026221–247, LTK2026122–133, NAU2026163–165, DEN2026028–029); six Grantham-recorded contracts carrying another store's MYOB number get their Branch/Location corrected instead. It runs as a dry run first and stops if any record changed since the list was made or a number would repeat. The old number is kept in the new read-only field *Previous HP Account Number* (application and customer), and bank and M-PAiSA matching still finds the contract by it. Each changed application gets a comment.
- **Matching:** an HP account number held on an application now finds that exact contract (also a returning customer with several loans), and the payer's own bank account in the narration ("DIRECT TRANSFER FROM 83060892") finds the customer when it belongs to one customer only (the account on their application or a verified PPT authority).
- **Bank PPT Authority on the Loan** (`hp_lending/hp_ppt.py`, HP menu, print format *HP Bank PPT Authority*). Prepare fills it from the loan: customer's bank and account (application), the Comfort account at the same bank (faster and cheaper for the customer; staff may change it), frequency (twice-monthly prints Bi-Monthly), instalment, next due date, maturity, and the narration the bank must use: the contract's HP account number only. A second person (Disbursement / Accounts Officer, Accounts or Finance Manager; not the preparer) verifies it; until then the print says DRAFT – NOT VERIFIED. Changing any printed detail after verification sends it back for verifying. Attaching the bank-stamped copy marks it Bank Confirmed; the verified account number is saved on the customer for matching. One authority per contract. Card *PPT stamped copies outstanding* on Portfolio Control.
- **HP Income & Charges** (`hp_lending/hp_income.py`, report *HP Income and Charges*, cards on Portfolio Control). Cards: interest earned this month (4001), interest not yet earned (2013), default charges held until closure (2015), servicing fees billed this month. The report shows, per loan for a period: interest earned, earned to date, not yet earned, admin and doc fees, default charges raised / cleared / held / to income, fees billed and paid; filters for dates and location. Ledger lines with no loan (e.g. MYOB journals) show on one "Not linked to a loan" row, so totals equal the account totals. Interest is earned (released from 2013), not split out of receipts: flat HP is booked gross.
- **Reconciliation IDs** BREC-<bank code>-<year>-0001 (e.g. BREC-BSP-2026-0001), restarting each year per bank. New field *Reconciliation Code* on Bank Account, filled after migrate for the company accounts: 1201 BSP, 1005 BSPCHF, 2016 WBC, 1008 WBCC, 1009 BRED, 1010 HFC, 1204 ANZ, 1012 WBCCHD, 1206 MPAISA. Existing reconciliations keep their names.
- **Reconciliation table** shows Date, Narration (widest), Amount, Customer, Loan, Status and Allocation by default; each user can still change columns with the gear.
- Tests: 617 (60 new in `test_v7_1_6.py`; three existing install tests updated).

## 0.0.7.1.5 — Comfort Homes 7.1.5 (right customer for quoted application numbers; receipts before cut-over; Westpac references)

**Needs install + migrate** (fixture: Loan Bank Reconciliation gets the field *Include receipts before cut-over (not in MYOB)*). No patch, no accounts, no settings. `hp_settings.check_setup` must stay ok. Pinned files unchanged.

- **Quoted application numbers go to the right customer.** Customers quote their original (UAT) application number, e.g. "ACC-LOAP-2026-00314". Devcom holds that number as the customer's HP account 2026-00314, but devcom's own application ACC-LOAP-2026-00314 is a different, converted MYOB contract. The matcher tried the application number first, so 12 receipts in reconciliation 8uqepvhf1o (27-11-2026, $582.98) went to the wrong customers; they were cancelled and re-posted on devcom the same day. Matching now tries exact customer identifiers first (HP account, Card ID, TIN), then a devcom application number. A converted (MYOB) application found only by its number is shown as **Check customer (application number)** and is not ticked; a new contract's own application number still matches as before.
- **HP account numbers typed loosely** ("2026 00322", "202600221") are read as 2026-00322 / 2026-00221.
- **Receipts before cut-over (Finance Manager).** Tick *Include receipts before cut-over (not in MYOB)* on a reconciliation to import and post statement lines dated before 21-11-2026 that MYOB never recorded (1–20 Nov 2026). They are matched and checked for duplicates as usual and posted Dr the reconciliation's bank / wallet account, Cr the loan, **value-dated on the cut-over date**; the row keeps its real date and the allocation says "received <date>, value-dated at cut-over". Only Finance Manager or System Manager can import or post on such a reconciliation. M-PAiSA exports honour the box too; M-PAiSA settlements before cut-over are still left for Accounts to post by hand. Unticked (the default), nothing changes.
- **Westpac statements.** Westpac puts the transaction type in *Transaction Description* and the customer's reference in *Transaction Code Description*; both are now read ("WIRE TRANSFER CREDIT | NAM2026194"). Before, every Westpac line was unmatched.
- Tests: 557 (17 new in `test_v7_1_5.py`; one stub updated).

## 0.0.7.1.4 — Comfort Homes 7.1.4 (detailed statement, HP account number guard, reconciliation shortcut, duplicate lines)

**Needs install + migrate** (fixtures: print format "HP Statement of Account"; the Lending workspace shortcut is added by the after-migrate step). No patch, no new accounts, no settings. Then `hp_settings.check_setup` must stay ok. Pinned files hp_interest, hp_penalties, hp_lifecycle, hp_settlement unchanged.

**Before or straight after deploy (data, owner approval):** correct the HP Account Number on ACC-LOAP-2026-00952 (holds ACC-LOAP-2026-00371, Priyashna Priya Kumar's application) and ACC-LOAP-2026-00947 (holds ACC-LOAP-2026-00369, Mohammed Ashaf Ali's). From 7.1.4 any save of those two applications is refused until the number is corrected or cleared (cleared = the application's own ID).

- **Statement of Account, more detail** (compared with the FinanceHub statement, decision 27-11-2026). New sections: *Your contract* (cash price, deposit, amount after deposit, document fee, establishment (admin) fee, term charges, total payable, flat rate, instalment amount x number, maturity date), *Account status* (Current / Past due (N days) / Repaid / Settled early, balance, arrears with "to be paid immediately", paid ahead held as credit, next instalment, total paid to date including deposit) and *Payment history since the start of your contract* (deposit first, every receipt with how it was paid: Bank transfer, Cash (store), M-PAiSA, Before migration (MYOB); one bank receipt split between instalments and credit shows once; total payments including deposit). Payments in the transaction table show how they were paid. TIN shown under the address. For MYOB-converted contracts whose application figures do not add up to the transferred contract, only cash price, deposit and "Contract total (as transferred from MYOB)" are shown. Payment history before cut-over is the MYOB paid-to-date in one line (MYOB receipt dates were not converted).
- **No more $0.00 opening balance on a first statement.** A statement whose period starts on or before the contract date begins with the contract instead of an "Opening balance 0.00" line. Later periods keep the opening balance.
- **HP Account Number guard** (`hp_lending/hp_account_number.py`, Loan Application validate and after submit). An application ID (ACC-LOAP-YYYY-NNNNN) is accepted only if it is the application's own ID, checked on every save. When the number is entered or changed it must not already belong to a different customer's application (the same customer may share one, as GRA2026087 does for Malo Cafe).
- **Loan Bank Reconciliation shortcut** on the Lending workspace (`hp_lending/hp_workspace.py`), added after every migrate so a Lending update cannot drop it. Shown only to roles that can open reconciliations (Accounts Manager / Officer, Disbursement Officer, Finance Manager, Auditor, System Manager).
- **Duplicate statement lines across reconciliations.** The same bank line comes back in every overlapping export with a new row key, and the old check only looked for a repayment on the same loan. Each imported line (bank and M-PAiSA) is now compared by bank account, date, amount and narration with every other reconciliation; a line that earlier created a loan repayment, a customer-credit entry or a fee payment, or that Accounts journalled by hand (a submitted Journal Entry that day for that amount quoting the narration, as for unidentified receipts), is shown as "Already reconciled / held as credit / paid fees / journalled: <voucher>" and is not ticked. Creating repayments re-checks every row, so a re-ticked line is skipped. Two genuine identical payments on one day stay distinct (first matches first, second matches second). Found on devcom 27-11-2026: rows 149, 153, 157 and 160 of reconciliation 8uqepvhf1o ($258.39, one of them pointing at another customer's loan) and the four unidentified receipts journalled on 26-11.
- Eligibility override reason (F13a) was already delivered in dev27 and is live on devcom (Debt Service Assessment tab); no change.
- Tests: 540 (37 new in `test_v7_1_4.py`; two existing tests updated for the new hook and after-migrate step).

## 0.0.7.1.3 — Comfort Homes 7.1.3 (collections by location, M-PAiSA, form fixes)

**Needs install + migrate** (fixtures: custom fields, client script, web form; new report, number card, workspace). Then, as System Manager:
1. `hp_lending.hp_collections.setup_collections` with `dry_run=1`, then `dry_run=0`: creates the store cash accounts 1113 HQ, 1114 Grantham, 1116 Lautoka, 1117 Nadi, 1118 Nakasi, 1119 Nausori, 1121 Denarau (1111 Suva and 1112 Namaka are kept), 1206 M-PAiSA Wallet, 5031 M-PAiSA Charges, Bank "M-PAiSA" and the company Bank Account "M-PAiSA Flexi Wallet - M-PAiSA". Numbers and stores are in `setup_data/collection_locations.json`.
2. `hp_settings.check_setup` must stay ok.

No GL renumbering. Pinned file changed on purpose: `hp_lifecycle.py` (gross booking lines carry the loan's branch); pins updated.

- **Daily Collections.** New report *HP Daily Collections* and a *Collected today* card on the Portfolio Control workspace. Money in per day and receiving location (store till, bank, M-PAiSA), split into Deposits, Repayments, Fees, Held as credit, Unidentified and Other receipts, with a per-receipt view. Read from the ledger (debits to Cash/Bank accounts), so it ties to the cash and bank books; transfers between our own cash/bank accounts (M-PAiSA settlements, bankings), opening balances and customer credit applied to instalments are not counted. Directors, Finance and Accounts.
- **Store tills.** Every store has its own cash account (HQ new; Suva kept). A Loan Repayment has a new *Received at store* field (defaults to the user's default Cost Center); a counter receipt is booked to that store's cash account. A deposit Payment Entry now defaults to the application branch's cash account and carries the branch as cost centre (staff can still change the receiving account).
- **M-PAiSA reconciliation.** The Loan Bank Reconciliation screen reads the M-PAiSA merchant export as it is (all sheets: app and store QR codes). Each payment is matched by the customer's reference (card number, application number, name), then by the paying mobile number, including numbers remembered on the customer (*M-PAiSA payer numbers*) from earlier confirmed receipts. Choose the M-PAiSA wallet bank account on the reconciliation. Creating the repayments also posts each settlement whose payments are in the file, after cut-over, matched oldest first (M-PAiSA settles at a daily cut-off): Dr 1008 (settled) + Dr 5031 (fees $0.40 a payment) / Cr 1206 wallet. Anything else is listed for Accounts to post by hand. The wallet balance is M-PAiSA money not yet booked to a customer. Tested on the 1-24 Nov export: 34 of 38 settlements matched (the other 4 settle October payments).
- **Cut-over guard.** Statement rows (bank or M-PAiSA) dated before cut-over (21 Nov 2026) are shown as "Before cut-over (MYOB)" and never posted.
- **Gross booking by branch.** The 2010 deposit and 1180 clearing lines of the disbursement reclass now carry the loan's cost centre (were HQ), so they net to nil per branch.
- **Payment modes are labels.** `setup_masters` creates the label-only modes the mapping needs (Bank PPT, Payroll Deduction, Other; Cash) with no default account.
- Reconciliation screen: the live client script now matches `public/js/loan_bank_reconciliation.js` (it was an older copy).

- Online application form: the employer contact number was rejected on submit ("Phone Number +679 3310290-+679 3310290 ... is not valid"). The form tidied Fiji numbers to `+679 NNNNNNN`, which the Phone control read as a country code. The tidy-up now writes Frappe's own `+679-NNNNNNN` format (as `origination._phone` does), and Employer Contact Number is a plain Data field like the other numbers. Fixtures change (web_form.json). Devcom was hot-fixed on 26-11-2026 by changing that form field to Data.
- Online application form: amounts typed into the income, living-expense, obligation and purchase tables deleted themselves (a pause after "2" of "25.00" turned it into 2.00 and dropped the rest). The live calculations redraw those grids ~450 ms after each keystroke, which rebuilt the cell being typed in. A typing guard at the top of the form script now holds a grid's redraw until the applicant leaves the cell; totals still calculate as before. Reproduced and the guard verified on devcom (in-page test only).
- Payment method on new loans: the agreed payment method is copied to the Loan and its disbursement as a Mode of Payment (a label; it posts nothing). Five application options (Bank Deduction - Westpac/HFC, M-Paisa, My Cash, Office Payment) had no mapping and were passed through as names that do not exist, and the mapped targets Bank PPT, Payroll Deduction and Other were missing on devcom, so creating the Loan failed. One map now covers every option (`loan_mapping.agreed_mode_of_payment`, also used by the disbursement/repayment defaults), unknown values fall back to "Other", and `check_setup` reports any missing target mode. Devcom: the three modes were created on 26-11-2026 with no default account.
- Tests: 503 (12 new).

## 0.0.7.1.2 — Comfort Homes 7.1.2 (rebuild keeps the receivable in step)

**Needs install only** (no patch, no fixtures). Then run `hp_rebuild.repair_receivable` once for the loans rebuilt on 7.1.1 (00891, 00692).

- **Receivable corrected on rebuild.** When a rebuild changes the MYOB paid-ahead amount, Lending's principal changes (the paid-ahead instalments stay on the receivable; the money sits in customer credit 2017), but the loan's opening GL on 1101 does not. 7.1/7.1.1 posted only the credit (Dr 1910 / Cr 2017), so 1101 fell short by the new paid-ahead amount (devcom: 00891 by 16.00, 00692 by 145.85; caught by HP Conversion Check). The rebuild now posts Dr 1101 / Cr 1910 for the difference (tagged `HP-REBUILD-REC-<loan>-<n>`) and refuses to commit unless 1101 for the loan equals Lending's principal. Net effect of a paid-ahead change is Dr 1101 / Cr 2017, as on first load.
- **`repair_receivable(loans, dry_run=1)`** (System Manager) posts the same correction for loans already rebuilt by the helper; preview by default.
- **HP Conversion Check** counts the rebuild corrections in "1101 at Cut-over".
- Tests: 491 (one new). Pinned files unchanged.

## 0.0.7.1.1 — Comfort Homes 7.1.1 (fix to the 7.1 rebuild helper)

**Needs install only** (no patch, no fixtures). One change, in `hp_lending/hp_rebuild.py`:

- **Rebuild no longer wakes the new-contract hooks.** A converted loan is linked to its application only after its first import (hp_conversion). In a rebuild the link was already there, so the hooks for new HP contracts acted on the re-imported disbursement: the application was re-validated (devcom preview refused with "Record the individual client CIRA acknowledgement…") and the gross-booking reclass would have been attempted. The rebuild now unlinks the application for its duration and restores it before verifying, exactly as on first load. The previews that failed rolled back; nothing was posted. Pinned files unchanged.
- Tests: 490 (one new).

## 0.0.7.1 — Release 7.1 "Lean and Clean" (baseline)

**Needs install + migrate** (one patch; fixtures: client scripts, web form, workflow transition tasks; reports removed). The patch runs before fixtures sync and is idempotent. Bank-statement import unchanged (decision 26-11-2026: re-basing on native Bank Transactions skipped for now). Batch 5 (F11, F13a–c, F18, F21, F24, F25, F26) was already delivered in dev27/dev28; nothing changed there.

- **Server Scripts are app code.** The 11 live site-stored scripts now run from `comfort_homes/flexi_events.py`, registered in hooks.py last in each event list, where Frappe ran the scripts (after the app's own hooks): Copy HP Items to Loan, Default Disbursement / Repayment Payment Method, Create Customer From Loan Application (Individual, disabled until approval, as dev27), Prepare Loan Amount, Default Customer Agreements and Loan Status Updation (were "Before Save" = validate), link documents (was "After Save" = on_update), Sync Prepared By (ToDo), and the Loan Application workflow task (now the app workflow method "Flexi Loan Application Task"). The public web form's loan-product lookup is the guest method `comfort_homes.flexi_events.get_loan_products` (was API script "Dynamic Laon P"); it still returns only product name and rate.
- **Dormant scripts deleted.** Patch `v7_1.retire_scripts_and_reports` deletes all 30 Server Scripts from the site (8 already disabled; 11 unused APIs: the digital-signing and print endpoints, whose only caller was a disabled client script; signing stays disabled and the guarded HP Agreement handlers remain in `agreement_signing.py`), plus the two disabled signing Client Scripts. `fixtures/server_script.json` is removed.
- **One portfolio view.** Flexi Manager Overview is merged into **Portfolio Control**: new columns Fees due (open servicing-fee invoices), CHD owed (CHD invoice outstanding) and Exceptions (Missing LPO, LPO submitted while pending LPO approval, Active application with no disbursed loan, No loan, legacy loan-linked fee invoice), with the same set-based queries and rules; summary adds Fees due and Exceptions. The Overview report and `hp_portfolio.py` are removed. Portfolio Control stays Director / Finance Manager / Loan Manager only, as decided earlier: Accounts Officer, Loan Reporter and Auditor lose the Overview.
- **HP Customer Statement retired** in favour of the HP Statement of Account print format (dev27); the setup check now looks for Portfolio Control.
- **HP Conversion Check counts customer credit.** "1101 at Cut-over" deducts the MYOB paid-ahead held as customer credit at cut-over (`HP-OPEN-CREDIT-<loan>`), shown in the new column Paid Ahead (Credit). On devcom 186 of the 194 reported differences were exactly that; the 8 left are real (00743, 00715, 00856, cents on 00695, 00700, 00704, 00711, 00853).
- **Rebuild a converted loan's schedule in place (new).** `hp_rebuild.rebuild_schedules(rows, dry_run=1)` (System Manager, with cancel rights on Loan Repayment Schedule, e.g. role HP Rebuild (Temporary)) sets a submitted converted loan's frequency, number of instalments and first instalment date without renaming it. It cancels the unpaid principal demands, the paid-to-date import record, the opening credit journal and the imported disbursement; imports a new disbursement so Lending builds the schedule; recalculates overdue, paid ahead, oldest unpaid and DPD from MYOB paid-to-date on the new schedule; posts them as on first load; and verifies against MYOB, rolling the loan back on any difference. The ledger changes only where the paid-ahead credit changes (Dr 1910 / Cr 2017). Loans with activity since cut-over (receipts, credit used, charges, other adjustments or journals) are refused with the reasons. Each loan is its own transaction; a preview runs every step and rolls back. A comment on the loan records before, after, source and what was cancelled. Instalments falling due after the migration date get their demands from the nightly Lending run.
- **Clean-up.** Removed stale `print_formats/*.html` (out of date with the print-format fixtures, which are the source) and `sync_print_formats.py` (never hooked), `docs/` (dev7/dev8 build notes), `patches/comfort_homes_fix.patch`. README rewritten for 7.1.
- Tests: 489 (12 new in `test_v7_1.py`; tests that read removed files now check the 7.1 layout). Pinned files hp_interest, hp_penalties, hp_lifecycle, hp_settlement unchanged.

## 0.0.7.dev28 — CHD invoice ageing in Portfolio Control; Withdrawn stage

**Needs install + migrate** (report script). Found on devcom after dev27.

- **Portfolio Control PI column (F18).** dev27 put the 14-day check in the Flexi Manager Overview logic only. Portfolio Control now shows, per new contract without a CHD invoice, "Waiting Nd" for up to 14 days after its first submitted LPO and "Overdue Nd" after that, and an overdue invoice turns the line Red. Converted MYOB contracts show "MYOB" instead of "None". Paid / Part / Open unchanged. Column widened.
- **Withdrawn stage.** Withdrawn applications are a Grey closed stage, hidden by default with rejected ones ("Show rejected / withdrawn"), instead of an idle live case turning Red. Stage filter lists Withdrawn.

## 0.0.7.dev27 — Re-approval, override reason, joint assessment, statements, customers, deposit refunds, CHD invoice ageing

**Needs install + migrate** (fixtures: custom fields, Loan Application field order, workflow + new state/action, server scripts, new print format; new reports, scheduled job and form scripts). Decisions approved 25-11-2026.

- **Re-approval after terms change (F11).** On the move into Approved, the price, deposit, fees, financed amount, term charges, total, term, rate, frequency, first instalment date, default rate, goods and co-applicants are fingerprinted (`custom_hp_approved_terms_hash`). A save that changes any of them while Approved or at Contract Signing returns the application to Pending Approval (status Open), with a comment naming what changed, for the Finance Manager or Director to approve or reject. A change made together with a transition out of those states is refused. `hp_lending/hp_approval.py`, last in Loan Application before_save and before_submit.
- **Override reason (F13a).** Approving when "Eligibility for Approval" is not Achieved requires the new Eligibility Override Reason.
- **Joint assessment and existing Flexi loans (F13b, F13c).** The customer's other open Flexi loans add the monthly equivalent of their next instalment to obligations (new: Existing Flexi Instalments) and so to the DSR and eligibility, on screen and in the Application Print WIP. With co-applicants, the joint (household) income, obligations, post-application DSR and eligibility are now stored (Joint Monthly Income / Obligations / Post-Application DSR) and "Eligibility for Approval" is the joint result; without, it is the applicant's. Cash-price approval limits unchanged.
- **Statement of Account (F21).** New print format "HP Statement of Account" (Loan), simple layout: opening balance, dated charges and payments with running balance, closing balance, overdue, next instalment, fees outstanding. Receipts held as customer credit count as payments when received; instalments paid from that credit are not repeated. Works for converted MYOB loans (balance brought forward, payments before migration, paid ahead). Loan form, HP > Statement: PDF for any period on request. Quarterly run (06:30 on 1 Jan, Apr, Jul, Oct, for the quarter just ended; open loans and loans closed in the quarter): PDF attached to the Loan as `Statement-<loan>-<YYYY>-Q<n>.pdf` and emailed where the customer has an email address. New report **HP Statement Register**: each statement with its PDF and email status; "Only statements not emailed" lists those to print and send. `hp_statement.run_quarterly_now` (System Manager) issues a quarter on demand. Outgoing email must be configured for the emails to send.
- **Customers (F24).** "Flexi Create Customer From Loan Application" now creates customers as Individual (was "Company"), disabled and marked with the application (`custom_hp_pending_application`); the customer is enabled when that application is approved. Existing customers matched by TIN are untouched. The public existing-customer check is unchanged.
- **Duplicate server script removed (F25).** "Loan Application" (After Insert) is disabled; the identical "link documents to loan application" (After Save) runs on insert too.
- **Withdrawal and deposit refund (F26).** New workflow state **Withdrawn** with a Withdraw action (Loan Officer or Finance Manager) from Initiated, Under Review, Pending Approval, Approved and Contract Signing. On a withdrawn or rejected application with a deposit, HP > Refund Deposit (Finance Manager, Accounts Manager) creates a draft Payment Entry paying the deposit back (Dr 2010 / Cr the receiving bank) for Accounts to submit once paid.
- **CHD invoice ageing (F18).** Portfolio Control no longer reports converted MYOB contracts as missing an LPO or CHD invoice. For new contracts, "Missing LPO" appears once the LPO should exist (LPO Approved onwards) and "CHD invoice overdue - N days" once a submitted LPO has had no CHD invoice for more than 14 days.

## 0.0.7.dev26 — Customer credit, receipt allocation, default-charge re-test, contract-month rebate, settlement

**Needs install + migrate** (fixtures: Loan Bank Reconciliation Item fields, Journal Entry entry-type option; new scheduled jobs; Loan form script). **After migrate:** create account 2017 HP Customer Credit (`hp_credit.setup_credit_account`, preview first). Until it exists, receipts beyond what is due cannot be held and the reconciliation row errors instead of guessing. Decisions approved 25-11-2026.

- **Customer credit (F7).** Money received beyond what is due is held per loan in 2017 HP Customer Credit (Dr Bank / Cr 2017, Journal Entry tagged to the loan, entry type "Customer Credit"). New daily job `hp_credit.apply_credit` (01:30, after Lending's demand run) pays each due instalment from the credit with a native Normal Repayment from 2017, value-dated on the instalment's due date, so a customer who is ahead is never overdue or charged. The term is never shortened from a receipt; Reduce Tenure stays a manual Advance Payment on the customer's written request.
- **Bank reconciliation allocation.** Each receipt: instalments due on the value date (Loan Repayment from the bank), then the customer's open servicing-fee invoices for that loan, oldest first (one Payment Entry; fee invoices never change the loan balance), then customer credit. A receipt that would settle the contract (balance less Rule of 78 rebate less credit held) is held in full as credit with status "Payoff - confirm settlement". New read-only row fields: Customer Credit Entry, Fee Payment, Allocation. An existing repayment with the row's reference is reused only if it is not larger than the row.
- **Default-charge re-test (F9).** New daily job `hp_penalty_retest.retest_penalties` (01:30, after credit): every late charge of the last 120 days is recomputed from payments now posted with a value date before the charge date; any excess is reversed by a native Credit Adjustment to 2015 (`HP-PEN-REV-<loan>-<date>-<n>`, with the reason). Charges are never increased; MYOB opening penalties are not re-tested.
- **Rule of 78 on contract months (F10).** `settlement_figures` now uses the contract term in months and whole months completed since the contract date (`hp_math.complete_months`), not the rows of the current schedule, so weekly/fortnightly contracts and Reduce Tenure reschedules no longer change the rebate. `hp_settlement.py` intentionally changed and re-pinned.
- **Settlement by the Finance Manager (F2).** Rebate booking (`post_settlement_rebate`) is now Finance Manager (was Accounts Manager). New on the Loan form, HP menu: *Settlement Quote* (balance, rebate, credit held, amount to pay), *Confirm Settlement* (Finance Manager: books the rebate, pays the balance from credit so Lending closes the loan, moves any surplus to 2008 HP Refund Payable against the customer), *Refund Rebate* for a loan already closed early without one (Finance Manager: Dr 2013 / Cr 2008; the closure job then releases the rest). Customer credit held is shown on the Loan.
- **Converted loans.** New MYOB loads hold the paid-ahead balance as customer credit (Dr 1910 / Cr 2017) once 2017 exists, instead of an Advance Payment that shortened the schedule. `hp_credit.move_opening_advances_to_credit` (System Manager, preview first) converts the 175 existing paid-ahead loans: cancels the opening Advance Payment (Lending restores the original schedule) and its re-opened ad-hoc demand, then holds the same amount as credit. `verify_loan` counts the credit.

## 0.0.7.dev25 — Travelling cost removed from the fee schedule

**Needs install + migrate** (fixture: Summary of Financial Obligations). Includes dev24.

- Summary of Financial Obligations item 20: the "Travelling Cost" line (actual boat, car, plane costs) is removed; Field Visit now reads "$25.00 per visit, including all travel costs" (decision 25-11-2026). No other change.
- Devcom (25-11-2026, approved): `hp_rollout.setup_rollout(include_fees=1)` created the Reminder Letter, Demand Notice, Dishonoured Cheque and Statement Print items and Standard Selling prices; nothing else changed and fee billing remains disabled.

## 0.0.7.dev24 — Default-charge wording on drafts not yet re-saved

**Needs install + migrate** (fixture: two print formats).

- Found on devcom after dev23: a draft saved before dev23 has empty default-charge fields, so Schedule 1 and the HP Agreement printed "overdue by more than 0 days". Until the snapshot is saved, both now print the HP product defaults (2.5% a month, 7 days, 90 days); once saved, the saved contract values. No other change.

## 0.0.7.dev23 — Contract documents match the system: default charge, fees, instalments

**Needs install + migrate** (fixtures: print formats, custom fields, Loan Application field order, web form). Decisions approved 25-11-2026.

- **Default charge, one source.** The Loan Product's default charge (HP-STD: 2.5% a month, 7 days' grace, stops at 90 days past due) is copied onto each draft application (`custom_hp_default_rate_monthly`, `_grace_days`, `_stop_dpd`, read-only, under Interest Rate) and is part of the signed-contract fingerprint. The HP Agreement clause 4 (was "2.2%") and Schedule 1 (L)(III) (printed blank: `custom_default_rate` never existed) now state the method the scheduler uses: the monthly rate, charged on each scheduled repayment date on the instalments overdue beyond grace, at the per-period equivalent (0.58% a week, 1.15% a fortnight, 2.50% a month), stopping at 90 days, never on a default charge. Creating a Loan is refused if the Loan Product's terms differ from what the customer signed. The charge calculation itself is unchanged. Converted MYOB contracts are untouched.
- **Fees as billed.** Summary of Financial Obligations, item 20: SMS $2.50 and Call $2.50 (were 50 cents and $2.00/$1.00), Field Visit $25.00 added, Bailiff removed, Default Charge row added, note that fees include VAT at 12.5% (not the default charge). Reminder letter $2, demand notice $25, dishonoured cheque $25, travelling cost and statement print $2/page unchanged. The fee catalogue gains Reminder Letter ($2.00, 4012), Demand Notice ($25.00, 4012), Dishonoured Cheque ($25.00, 4008) and Statement Print ($2.00 per page, 4008; quantity 1–50 pages, the only fee with a quantity). Items and prices are created by the existing guarded rollout (`hp_rollout.setup_rollout`, include_fees); independent fee billing stays disabled until switched on.
- **Schedule 1 (F) Repayments** prints the actual count, frequency and term with the final instalment, e.g. "52 fortnightly instalments over 24 months: 51 instalments of $43.24 and a final instalment of $43.29" (was "Fortnightly installments … for a period of 24 months").
- **Surcharge, stamp duty and other fee** are hidden on the Loan Application (Desk and web form) and a non-zero value is refused on Flexi drafts; they have no ledger account in the Gross HP booking.
- 22% flat-rate wording unchanged pending legal review. No VAT on the admin fee or goods (tax confirmation 25-11-2026): no change.
- Draft applications already carrying a signed pack need the documents regenerated and re-signed, because the templates changed.

## 0.0.7.dev22 — Interest pause at 30 days, closure release of deferred interest, no self-approval

**Needs install + migrate** (fixtures: Journal Entry entry-type option, Loan Application workflow; new report; new scheduled job).

- **Interest pause rule (approved 24-11-2026).** Month-end release of deferred HP interest now continues while a loan is up to 30 days past due and pauses only when it is overdue for more than a month (`hp_settings.INTEREST_PAUSE_DPD = 30`). Months skipped while paused are released as a catch-up once the loan is back within 30 days. Applies to new loans (`hp_interest`) and converted MYOB loans (`hp_conversion`). Previously any loan 1+ day past due was paused. `hp_interest.py` is intentionally changed and re-pinned.
- **Closure release.** New daily job `hp_closure.release_on_closure` (runs after penalty realisation). A closed Flexi loan that still holds Deferred HP Interest (2013) gets one journal, Dr 2013 / Cr 4001, dated on the loan's closure date, entry type "Closure Release", tag `HP-CLOSE-<loan>`. It releases only when the loan closed on or after contract maturity (last instalment date of any submitted schedule, so a Reduce Tenure reschedule does not count as maturity) or a settlement rebate is already booked. An early payoff with no rebate is not released; it is listed as "Rebate owed" for Accounts. Note: the existing `post_settlement_rebate` needs an Active schedule, so it cannot book a rebate after closure; refunding a rebate on an already-closed loan is part of the repayments batch (F2).
- **HP Closure Review report** (Director, Finance Manager, Accounts Manager, Accounts Officer): closed loans with deferred interest or penalties left, closure date, contract maturity and next step (Release / Rebate owed). Read-only.
- **No self-approval on approval steps.** Loan Application Workflow-1: Approve, Director Approve, Compliance Sign-off, Director Compliance Sign-off and both Approve LPO transitions no longer allow the user who created the application to approve it. All other transitions unchanged. Public web-form applications are created by Guest and are not affected.
- Unchanged: penalties, gross booking, settlement, bank reconciliation, conversion loading, fees.

## 0.0.7.dev21 — Loan Application: Living Expenses table full width

**Needs install + migrate** (fixtures: one custom field, Loan Application field order).

- **Income & Living Expenses tab (Desk).** The Living Expenses table now has its own full-width section, so Category, Description, Frequency and Amount are readable while entering rows. Total Monthly Living Expenses, Net Monthly Income After Living Expenses and CIRA Updates sit directly below it in two columns. New field: one unlabelled Section Break (`custom_flexi_expense_summary_section`); no data, calculations or fieldnames changed.
- Web form and Co-Applicant form unchanged.
- Unchanged: posting, Loan Bank Reconciliation, GL, conversion, scheduled jobs, protected HP files.

## 0.0.7.dev20 — Loan Application layout, repayment method lock, bank matching

**Needs install + migrate** (fixtures: custom fields, property setters, web form).

- **Loan Application Desk layout.** About 60 fields (Deposit Amount, fees, terms, instalments, First Instalment Date, approvals, Sales Person, HP Account / Quotation No, Workflow Status) had fallen into the Connections tab: three custom fields were anchored to fields that do not exist (`custom_flexi_store_location`, `custom_flexi_workflow_state`) and a Customize Form save on 24-11 froze that order. The app now ships the full field order as a Property Setter (`Loan Application-main-field_order`), following the web form's pages: Applicant · Applicant Profile · Income & Living Expenses · Debt Service Assessment · Purchase & Finance · Approval & Forms (new tab) · Documents · Declaration & CIRA · Connections last. Broken anchors corrected; new collapsible "MYOB Conversion" section (converted applications only); hidden `custom_customer_documents_section` placed where it hides nothing. Section labels aligned with the web form; "Installment" spelt "Instalment"; `applicant_name` labelled Full Name. No fieldnames, data or workflow changed. A migrate replaces any Loan Application layout changes made in Customize Form.
- **Repayment method locked.** Flexi draft applications are always "Repay Over Number of Periods" (set on save; read-only with that default in Desk and on the web form). Converted MYOB applications and submitted applications are not touched. "Repay Fixed Amount per Period" stays available on the Loan, where Lending uses it for advance-payment restructures.
- **Web form:** calculated figures are read-only (Total Purchase Value, Value less Deposit, Admin Fee, Total Value to be Financed, Term Charges, Total Repayment Value, instalment counts and amounts). Applicant inputs (deposit, fees, terms, preference) unchanged; the server still recalculates every figure on save.
- **Loan Bank Reconciliation.** Matches narrations typed with a space or dash after the prefix ("LTK 2026078", "DEP TRF GRA 2026125") and loosely typed application references ("ACC- LOAP 2026-00310", "ACCLOAP202600264", "Acc - Loap - 2026 - 00166"); the row keeps the bank's original description. A receipt that matches a repayment already submitted on the same loan, date and amount from a different statement row is marked "Possible Duplicate of LM-REP-…" and left unticked; it is posted only if someone ticks it.
- Unchanged: posting, GL, conversion, scheduled jobs, protected HP files.

## 0.0.7.dev19 — Loan Bank Reconciliation: match on HP account number

- Found in the devcom import test (24-11): narrations carrying the customer's HP account number (e.g. NAM202501) were Unmatched, because matching only looked at Card ID and TIN, and converted MYOB customers hold the HP account number in `custom_ch_account_reference_no` (422 of them have only a placeholder TIN).
- Statement import now also matches the HP account number on `custom_ch_account_reference_no`, including the year-sequence form (e.g. 2026-00366). As before, a match is used only when it identifies exactly one customer, and a loan is filled only when that customer has exactly one Disbursed loan. Since there is one customer per HP account, this also settles narrations whose name is shared by several customers.
- Repayment creation, posting and GL unchanged. Install only (no fixture changes).

## 0.0.7.dev18 — Converted loans: customer name in list views

- Converted loans and applications now carry Customer Full Name and Applicant Name (from the Customer) when loaded, so they show in the Loan and Loan Application lists.
- `hp_conversion.fill_converted_names(dry_run)` (System Manager, POST) fills both fields on converted records loaded before dev18. Display fields only; no amounts, dates or GL touched.
- Install only (no fixture changes).

## 0.0.7.dev17 — Conversion: paid-ahead timing

- Found in the full devcom dry run: on a paid-ahead loan with an instalment due on the migration date, Lending's Advance Payment reschedule kept that instalment in the remaining schedule although the advance had paid it (risk of billing it twice).
- The paid-ahead Advance Payment is now valued at the end of the day before the migration date (the MYOB cut-over), and the paid-to-date import record at the start of that day. The extraction now sets the migration date to the opening date (cut-over + 1 day), so every instalment up to and including the cut-over date is history, as in MYOB.
- MYOB default interest (opening Loan Balance Adjustment) is posted after the paid-ahead step, so it is never folded into the rescheduled instalments.
- Install only (no fixture changes). Not site-tested beyond the dry run that found it.

## 0.0.7.dev16 — Conversion file loader; CHD invoice gate removed; Sales Person

- **File loader for the full MYOB load.** `hp_conversion.load_from_file(file_url, dry_run, batch_size=50)` (System Manager, POST) reads the extraction's `14_devcom_load_payload.json` attached in devcom as a private File, and loads it in the background in batches of 50 (a live run commits each batch; a dry run rolls each back). Progress and finished reports: `conversion_status()`.
- **Transfer report.** Each run writes `hp_conversion_<dry|live>_<time>.csv` (private File): one line per contract with outcome (Submitted, Draft, Already loaded, Held, Failed), loan, application, customer, MYOB balance, devcom pending principal, future schedule, overdue, DPD, NPA, check result, review reason and the error for anything that did not go through.
- Contracts with no MYOB customer card (account "*None") are never loaded: outcome Held, so ten different customers cannot end up on one customer record. Rows the extraction marks Hold are reported the same way.
- **CHD invoice gate removed.** Active Loan Account / Closed no longer wait for submitted CHD Purchase Invoices. CHD still invoices per loan with its monthly statement; Accounts enters the Purchase Invoice from the LPO when reconciling (Dr 1180 / Cr 2111) and pays by Payment Entry. LPO, delivery docket and disbursement checks are unchanged.
- **Sales Person** (free text, optional) on the Loan Application under Quotation Reference, and on the public web form after the purchase items.
- Needs install + migrate (custom field and web form are fixtures). Not site-tested.

## 0.0.7.dev15 — Conversion fix: paid-to-date on converted loans

- Found in the devcom test load: Lending's native import records no payments made before the migration date, so a loan's paid-to-date started at zero. Payoff quotes, closure and any reschedule then worked from the full original amount; on the paid-ahead test loan the Advance Payment reschedule left a ~1,500 final instalment.
- A converted loan now also posts, on submit and before any paid-ahead amount, an imported Loan Repayment (no GL, no schedule change) for the principal paid before cut-over against instalments already due. Lending's pending principal then equals the MYOB balance.
- `repair_converted(loans, dry_run)` (System Manager, POST) adds that record to loans submitted under dev14; where the dev14 paid-ahead repayment rescheduled from the wrong principal, it cancels it (with its reschedule and the demand it raised on the cut-over date) and posts it again.
- `verify_loan` (used by the loader and repair results): pending principal vs MYOB balance (+ opening penalty) and future schedule + overdue vs MYOB balance, with rows left, last date, DPD and NPA.
- Loader converts the extraction's text numbers to numbers (identifiers such as TIN, phone and account numbers stay text).
- Needs install (no migrate needed: no fixture changes). Not site-tested beyond the dev14 test load.

## 0.0.7.dev14 — MYOB conversion on Lending's import route

- Converted MYOB contracts load as native **imported** Loans (`is_imported`, migration date = MYOB cut-over 20-11-2026) on the original contract schedule. Opening principal = the part overdue at cut-over (Lending's meaning). Lending posts the opening receivable itself: Dr 1101 / Cr 1910 Temporary Opening.
- New Loan Product **HP-CONV** (`hp_conversion.setup_conversion`): copy of HP-STD at 0% with 1910 as payment and disbursement account, so the opening entry lands in 1910 and Lending never defaults the 22% product rate.
- On Loan submit, a converted loan posts the rest of its opening position once (all idempotent): unearned interest Dr 1910 / Cr 2013 (new Journal Entry type **Opening Balance**); unpaid MYOB default interest as a Loan Balance Adjustment to 2015 (`HP-PEN-<loan>-OPEN`, realised on closure like any late charge); other unpaid fees Dr 1120 (customer) / Cr 1910; paid-ahead amount as a native Advance Payment received into 1910; and the imported arrears demand is dated at the oldest unpaid instalment so days past due and NPA continue from MYOB.
- The Loan is linked to its converted application only after Lending has finished the import, so the gross-booking reclass, deposit and signed-pack checks (hp_lifecycle) never run on converted loans. Converted applications are written as records of the MYOB contract (no origination hooks); the workflow gate skips them.
- Interest release and late charges for converted loans run from `hp_conversion` on the same schedule and rules as hp_interest / hp_penalties. MYOB's earned interest counts as already released. Late charges start only when **Late Charges Active** is ticked on the loan (after its repayments are caught up), from that date forward.
- A repayment on a converted loan must name a bank or cash account (blocks the 1910 product default).
- New read-only report **HP Conversion Check**: per converted loan, MYOB balance vs Lending's opening 1101, MYOB unearned vs 2013 opening, DPD at cut-over vs now, NPA, Draft/Submitted, review reason; summary of drafts and the 1910 balance.
- Loader `hp_conversion.load_batch` (System Manager, POST, dry run by default): creates customer, application and loan per contract, each in its own savepoint; Submit or Draft per the extraction's `load_as`.
- Chart setup data: 2016 Westpac Bank - OD - Flexi - 9808559661 (Bank, Current Liabilities).
- Pinned files hp_interest.py, hp_penalties.py, hp_lifecycle.py, hp_settlement.py unchanged (hash-checked in tests).
- Needs install + migrate (custom fields are fixtures), then `setup_conversion(dry_run=0)`. Not site-tested.

## 0.0.7.dev13 — Purchase-value limit, delivery docket, deposit before contract, co-applicant tie-in

- Finance Manager may Approve or Reject only when Total Purchase Value (cash price) is under 3,000; Director always. Previously the test used the net amount financed. Reject stays tied to the same limit.
- Confirm Delivery now needs the supplier **Delivery docket** (new Attach field on the application). No supplier invoice upload: the Accounts Officer still creates and submits the Purchase Invoice at Receive Delivery Documents.
- The deposit must be recorded and submitted before Approved moves to Contract Signing (it is still checked at compliance sign-off).
- Application Assessment is no longer added as a customer document, so Download All Documents does not include it. It stays attached to the application.
- Read & Sign CIRA Authority Form button shows only in Draft and Initiated.
- Co-applicants: read-only panel on the Loan Application (name, state, CIRA signed, KYC complete, link); banner on the Co-Applicant form linking back to the main application; blocking messages now name the co-applicant; new "Co-app" column (None / Pending / Approved) in Portfolio Control.
- Fix: Prepare Independent Fee Invoice opened a draft that failed with "Item Name / UOM / UOM Conversion Factor is required". The draft line now carries item name, description, UOM and conversion factor.
- Needs install + migrate (workflow, custom field and client script are fixtures). Not site-tested.

## 0.0.7.dev12 — HP GL Trace, spouse rules, Loan Purpose off

- New read-only report **HP GL Trace** (Director, Finance Manager, Accounts Officer): every GL line behind a loan or application, customer and supplier side (deposit receipt, disbursement, gross-booking journal, demands, accruals, repayments, adjustments, write-off, fee invoices and their receipts, CHD purchase invoice and its payment). Filters: Loan, Application, Since (date/time), voucher type, account, include supplier side. Views: Lines, By account, By voucher. Check column flags an unbalanced voucher or a Sales Invoice with no VAT line.
- Fix: submitting as Married failed with "a.refresh_input is not a function". The mandatory rule sat on the Spouse Details section break. It is removed (also repaired on migrate) and the form script now gives any layout control a no-op `refresh_input`.
- Spouse Details still shows only when Married; spouse first name, surname, mobile, employer and employer contact are mandatory then.
- New read-only report **HP Fee VAT Check** (Director, Finance Manager, Accounts Officer): every submitted SMS / Call / Field Visit invoice with the VAT it booked, the VAT-inclusive 12.5% split it should have (2.50 = 2.22 + 0.28; 25.00 = 22.22 + 2.78, same method as the documentation fee), the route (Independent / Legacy) and a one-word status (OK, No VAT, Account, Check). Read-only: it corrects nothing.
- Servicing fees (VAT-inclusive, split revenue/VAT): the independent fee route already posts Dr 1120 / Cr income / Cr 2310 correctly and blocks any fee invoice that is not on that route. devcom's SINV-00001 (7.50) and SINV-00002 (25.00) were raised on the older Loan-linked route with no tax row; they stay untouched and are listed by the check. Turn the route on with Company > Independent fees enabled.
- Loan Connections now show servicing-fee invoices: Sales Invoice has its own "Servicing fees" group, found through the reference Loan field (the native Loan field is not used, so balances and schedule are untouched). Legacy invoices linked through the native Loan field are no longer listed there; HP GL Trace and HP Fee VAT Check still show them.
- Loan Purpose is hidden and not mandatory (HP-only). The dev10 "HP" resolver stays in case a value is ever sent.

## 0.0.7.dev11 — Portfolio Control (Director/Manager snapshot)

- New read-only report **Portfolio Control**: one line per application/loan, traffic light, worst first. Filters: Location, Stage, Light, Bucket, show closed/rejected. Short one-word columns: Light, Stage, Bucket (Current/Grace/D30/D60/D90/NPA), PI (None/Open/Part/Paid), Deliv (No/Pending/Yes).
- Light: Closed green; active loan current green, in 7-day grace orange, 8+ days red; any earlier stage red when nothing has happened for more than 72 h, otherwise orange. Delivery is taken from the workflow state "Delivered - Awaiting Documents" (Confirm Delivery).
- New workspace **Portfolio Control** with five number cards. Report, workspace and cards are limited to Director, Finance Manager and Loan Manager (checked again on the server).
- Set-based queries (no per-loan lookups). No ledger or status writes. Not site-tested.

## 0.0.7.dev10 — four-digit amounts, Loan Purpose "HP"

- Grid amounts of 1,000 or more no longer turn into NaN. Cause: two legacy grid handlers (income/expense/obligation and purchase-item grids) did `Number(cell.value)` on the cell after Frappe reformatted it to "1,000.00". The migrate-time repair now rewrites both to `flexiSafeNumber`, and the fixture script is corrected.
- "Could not find Loan Purpose: HP": `HP`/`Hire Purchase` typed in Loan Purpose now resolves to a single "Hire Purchase" master (created only if missing) before link validation. Other unknown values are still rejected normally.

## 0.0.7.dev9 — public submit: every click gets a visible answer

- Submit and Next buttons are never disabled and never get Bootstrap's `disabled` class (it ignores clicks silently). A click while checking, saving or after saving now shows a message instead of nothing.
- Duplicate-customer block is a visible click guard, not a dead button.
- Duplicate lookup and pre-save checks time out after 20 s with a message; the form stays editable and retry is allowed.
- A stuck native `window.saving` flag now gives a message and a safe retry. A failure before any request starts is treated as safe to retry rather than "uncertain".
- Required-field errors show once (no second dialog).
- Coordinator marker is now `dev9`; the managed-script upgrade cuts from either `dev8` or `dev9`, so an upgraded site never has two coordinators.
- Local Chromium regressions (synthetic native-save model) added; not Frappe site acceptance. Nothing deployed.

## 0.0.7.dev8 — source-only reliability and independent-fee candidate

- Single native-save submit coordinator, no recursive clicks, explicit failure/uncertain retry states; grid ownership and zero-price row preservation.
- Native master-ID geography filters/server guards; public callable API guard.
- Assessment actions available at KYC review stages; valid saved CIRA hides redundant signing; combined-pack UI simplified.
- Explicit conflict-safe native rollout preview for six document masters, catalogue/template and guarded non-inventory defaults; no auto-apply.
- Independent service invoices/allocated receipts, reference-only links, same invoice/value date, exact inclusive VAT, event uniqueness/authority and native-trigger rejection. Feature OFF pending policy/native isolation tests.
- Locked native LPO creation replaces permission-bypassing legacy generator; existing approval method/gates retained; no legacy state reset.
- Read-only manager overview and separate fee/legacy exception statement summaries; actual-booking chronology and flat-rate labels.
- Full prior rework register and all unperformed native/lifecycle/role/PDF tests retained in docs. No remote/site actions.

## 0.0.7.dev7 — consolidated acceptance rework

- Isolate PDF rendering from saved assessment document and verify persisted evidence.
- One combined six-form paper-pack recording action; preserve private PDFs, hashes, human attestations, same-day signing and manager review.
- Name missing legal-document scans instead of reporting an unrelated privacy error.
- Clear native financial handoff links and deposit draft/submitted status; remove duplicate deposit button implementations.
- Gate LPO/Active/Closed transitions on actual native financial completion, including update-after-submit.
- Both LPO approval roles submit the exact linked PO through a native synchronous task with permissions and retry safety.
- Reclass uses actual native posting date; no native backdated GL override.
- Stage-specific document menus, safe test email default, approved1195 chart amendment, deterministic master groups and reference-only operational configuration.
- Native telemetry warning remains documented, not monkey-patched. No deployment/production financial acceptance.

## v0.0.6 (November 2026) — Gross HP rebuild, setup and settlement

- Gross Hire Purchase model on native Lending: loan at 0% for the balance after deposit; one booking
  journal at disbursement; monthly straight-line interest release; scheduled late-payment charge
  (Loan Product fields, 2.5% a month, 7-day grace, stops at 90 days); penalties recognised on closure.
- Ledger accounts are found by account number (`hp_settings.account`), so the Chart of Accounts
  Importer's naming does not matter. New `setup_data/chart_of_accounts_flexi.csv` (107 accounts).
- `hp_setup.setup_masters`: roles, Company loan accounting and NPA 90, CHD supplier, HP Product item,
  Loan Product HP-STD, demand offset order. Dry run by default.
- `hp_settlement`: Rule of 78 early-settlement quote and rebate posting; write-off clearance of deferred
  interest and penalties (hooked on Loan Write Off submit).
- `hp_permissions`: minimal-access role matrix, plan first, apply on approval. No delete rights.
- Deposit is a Payment Entry (button "Record Deposit Payment"); the Sales Invoice route is removed.
- HP Customer Statement reads the deposit Payment Entry and shows rebates and waivers.
- Removed duplicate stray report folder and the old deposit invoice client script.

## v2.3.0 (November 2026) — Configuration Fixes & Print Format Resolution

### Fixes
- **HP Customer Statement report:** Fixed `adjustment_amount` → `amount`
  (Lending v16.8.0 renamed the field on Loan Balance Adjustment)
- **Print Formats renamed** to match Loan Document Template references:
  - Test Agreement → Hire Purchase Agreement
  - Schedule 1 Test → Schedule 1
  - Form 1 Test → Form 1
  - Form2 Test → Form 2
  - Consent Test → Consent Form
  - Summary Test → Summary of Financial Obligations
  - CIRA Authority Form imported from pre-prod
- **Loan Document Template:** Added `print_format` custom field (Link → Print Format)
  - This field was present on pre-prod but missing from dev/app fixtures
  - Required by FLEXI DOCUMENT PREVIEW script to generate customer documents

### Fixtures Updated
- `custom_field.json` — 184 fields (added Loan Document Template.print_format)
- `property_setter.json` — 9 setters (Province/City/Suburb title_field + search_fields)
- `server_script.json` — 30 scripts (updated Flat Repayment Schedule Sync for all frequencies)
- `print_format.json` — 8 formats (production names, not test names)
- `loan_document_template.json` — 6 templates (with print_format values set)

## v2.2.0 (November 2026) — Multi-Frequency Flat-Rate Support

### Breaking Change: Loan Product Schedule Type
- Changed from `Flat Interest Rate` → `Monthly as per repayment start date`
- This matches pre-prod and removes the Lending module's restriction that
  blocked Weekly and Bi-Weekly (Fortnightly) repayment frequencies
- The comfort_homes app's `Flexi Flat Repayment Schedule Sync` script
  overrides the reducing-balance schedule with flat-rate amounts

### Updated: `Flexi Flat Repayment Schedule Sync` Server Script
- **Previously:** Only handled `repayment_frequency == "Monthly"`
- **Now:** Handles Weekly (7-day), Bi-Weekly (14-day), and Monthly
- Calculates equal principal + equal interest per period for ALL frequencies
- Uses the correct instalment amount from the Loan Application:
  - Weekly → `custom_flexi_weekly_instalment_amount`
  - Bi-Weekly → `custom_flexi_fortnightly_instalment_amount`
  - Monthly → `custom_flexi_monthly_instalment_amount`

### Updated: `interest_override.py`
- Simplified: triggers on any Loan with `custom_flat_daily_interest > 0`
  (no longer checks schedule type — works for both Flat Interest Rate and
  Monthly as per repayment start date)
- Supports all repayment frequencies for term calculation

### Why This Change
The Lending module hard-validates at `loan.py` line 245:
```python
if self.repayment_schedule_type == "Flat Interest Rate":
    if self.repayment_frequency not in ("Monthly", "Yearly"):
        frappe.throw("Flat Interest Rate loans can only have monthly and yearly repayment frequency")
```
Flexi customers choose Weekly, Fortnightly, or Monthly repayment. Using
`Monthly as per repayment start date` bypasses this restriction while the
comfort_homes override script ensures the schedule remains flat-rate.

This matches the pre-prod site's configuration where all 16 Loan Products
use `Monthly as per repayment start date`.

## v2.1.0 (November 2026) — Flat-Rate Daily Accrual Override

### New Module: `interest_override.py`
- **Flat daily accrual** for "Flat Interest Rate" schedule loans
- Overrides the Lending module's declining-balance daily accrual with a constant
  daily rate: `total_term_interest ÷ days_in_term`
- Example: $158.62 ÷ 365 = **$0.4345/day** (constant, matches HP agreement)
- Three hooks:
  - `Loan → before_validate`: Calculates and stores flat daily rate on new loans
  - `Loan Repayment Schedule → on_update`: Recalculates rate when schedule is finalised
  - `Loan Interest Accrual → before_validate`: Overrides the accrual amount
- Non-flat-rate loans are unaffected (hook checks `repayment_schedule_type`)

### New Custom Field
- `Loan.custom_flat_daily_interest` (Currency, hidden, read-only)
  - Stores the pre-calculated daily rate
  - Set automatically at loan creation / schedule generation
  - Used by the accrual override

### Why This Change
The Lending module's "Flat Interest Rate" schedule generates equal monthly
instalments but accrues interest daily on the declining balance. This creates
a mismatch between:
- **Customer statement**: $13.22 interest per month (flat)
- **GL income statement**: $13.30 in month 1, declining to $1.20 in month 12

For Flexi's straightforward HP business, the GL should match the customer
agreement. This override ensures constant daily interest recognition.

### Impact
| Metric | Before (declining) | After (flat) |
|--------|-------------------|-------------|
| Daily GL interest | Variable ($0.43→$0.36→...) | **$0.43 every day** |
| Monthly income | Front-loaded | **$13.22 constant** |
| Total interest | $158.62 | **$158.62 (unchanged)** |
| Customer payments | Unchanged | Unchanged |

---


## v2.0.0 (November 2026) — Path B (Native-Aligned)

### Architecture
- Adopted **Path B**: works WITH the native Frappe Lending module
- Interest: native daily accrual (no deferral, no 2013 account)
- Fees: native Loan Charges + Item Tax Template (auto VAT)
- Disbursement account: 1004 BSP Bank (net of charges)
- Native penalty disabled (product `penalty_interest_rate = 0`)

### New Modules
- **`penalty.py`** — Custom HP penalty calculator
  - 2.2% of each overdue instalment amount
  - Applied once per scheduled payment date after 7-day grace
  - Runs as daily scheduled job (`daily_long`)
  - VAT-exempt
  - Uses Loan Balance Adjustment with traceable remarks

- **`comfort_homes/report/hp_customer_statement/`** — Script Report
  - Gross customer view: items + fees − deposit − payments = balance
  - Aggregates Lending module's principal/interest/charges into unified statement
  - Shows purchase items, admin fee, doc fee, interest, deposits, repayments, penalties

### Configuration Changes (for new sites)
- Company: `book_advance_payments_in_separate_party_account = 1`
- Company: `days_past_due_threshold = 90` (was 9)
- Company: `enable_perpetual_inventory = 0` (Flexi holds no stock)
- Company: IFRS 9 three-stage ECL classification configured
- Products: `penalty_interest_rate = 0` (custom penalty replaces native)
- Products: `repayment_schedule_type = "Flat Interest Rate"` (native)
- Products: `disbursement_account = 1004 BSP Bank` (was 1150)
- Products: Loan Charges configured (Admin Fee 2.5% + Doc Fee $25)
- Item Tax Template: "HP Doc Fee VAT 12.5%" on Documentation Fee
- HP Product: `is_stock_item = 0`
- Loan Deposit item: `income_account = 2010 Advance Payment`

### Inherited from v1 (Anuradha145/comfort-homes version-16)
- `api.py` — Bank statement import, deposit SI, reconciliation
- `co_applicant.py` — Co-Applicant linking
- `hooks.py` — Doc events, fixtures, Jinja helpers
- `loan_application_workflow.py` — Financial calculations, workflow guards
- `loan_mapping.py` — Application → Loan → Disbursement → PO value flow
- `print_helpers.py` — Jinja helpers for print formats
- `signed_pack.py` — Document signing workflow
- `webform_setup.py` — Public web form setup
- All fixtures (custom fields, print formats, workflows, etc.)

### v2.0.1 Fixes (November 2026)

**signed_pack.py** — Frappe v16 compatibility:
- Print Format fixtures: boolean strings '0'/'1' → integers 0/1 (fixes "Raw Commands required" error)
- `sync_reviewed_print_formats`: try/except on insert/save
- `_ensure_assessment_document_template`: filter to valid columns only (fixes "Unknown column 'print_format'" error)
- `_agreement_rows`: dynamic field list based on schema
- DOCUMENT_PRINT_FORMATS loop: check `has_field` before setting print_format

**Loan Product Configuration Note:**
- Documentation Fee Loan Charge amount = **$22.22** (net, VAT-exclusive)
- Item Tax Template "HP Doc Fee VAT 12.5%" adds $2.78 VAT → SI total = $25.00 VIP
- The `custom_flexi_documentation_fee` field on Loan Application remains $25 (VIP, customer-facing)
- The Loan Product charge stores the net amount for correct accounting split

**Validation Test Findings:**
- Loan Charges must be placed on `loan_disbursement_charges` (Disbursement), not just `loan_charges` (Loan)
- The comfort_homes app's `apply_loan_values_to_disbursement` hook should auto-copy charges
- Workflow roles (Director, Finance Manager, etc.) must be created before workflow can progress
