# 2026-11-30 — Visible acquisition progress and contact-thread checkboxes

## Field report
The investigator loaded the contacts-first catalog for an authorized phone, selected a single named contact and saw 10 matching conversations, then clicked **Acquire ONLY selected contact**. The UI offered no visible progress because its live status label was below the window's visible viewport. All matching threads displayed checkmarks but could not be unchecked: only the legacy manual-selection mode handled table toggles. The source catalog included a single high-volume thread with thousands of accessible SMS/MMS/RCS-like records and MMS binary inclusion enabled, making a long-running operation plausible without confirming actual progress.

## Desktop-only corrections
- Added a prominent, animated **Acquisition activity** bar directly beneath the catalog's source label, above the messages table, so it remains visible without scrolling.
- Added current stage, elapsed MM:SS, processed SMS, MMS and MMS part counts. Displayed per-type catalog totals are only estimates; **no fake percentage or completion time** is claimed.
- Stage transitions include phone permission probe, phone preparing export, accepted phone job, active export, ZIP USB transfer/hash verification, done, error and PDF derivation.
- The **Cancel acquisition** control is enabled only after Android accepts a job ID, then disabled on success/failure/idle; until then a prepare/request may still be underway.
- Enabled per-thread checkbox selection in **contact** mode while retaining the phone-origin contact ID. Clicking the checkbox column, double-clicking a non-checkbox column, Enter or Space toggles one thread. Changes clear the authorization acknowledgement and never widen the phone-scoped selection.
- **Select all contact threads** restores the full contact-matched set; **Clear selection** empties it. Both respect active-operation locks.
- Removed a restriction that formerly rejected any contact selection smaller than all matched threads. Existing Python acquisition-plan and Android provider checks still refuse an empty choice and reject IDs unrelated to the chosen contact.
- The running desktop process cannot hot-load code; close it *after the current acquisition completes or is cancelled*, pull the latest branch and relaunch. This change is desktop-only, and does not require reinstalling the Android debug companion if the contacts-first version is already installed.

## Follow-up validation
- Python syntax and synthetic unit tests run through GitHub Android-alpha build workflow; record CI result separately before claiming pass.
- Physical Pixel USB export with MMS media: verify animated bar, phase and elapsed, contact checkbox exclusion, acquisition job/cancel states, ZIP hash, and PDF output.
- Do not claim a deterministic percent of media bytes, full recovery, or that a long-running phone export is necessarily healthy.
