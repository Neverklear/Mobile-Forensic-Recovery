# 2026-11-30 — Acquisition controls hidden behind conversation table

## User report
A Windows screenshot at 1600×900 showed the `Acquisition` tab with the contacts-first result `A1. ICE Wife Megan`, "1 selected • 10 available", a conversation table containing mostly unchecked threads, and **no visible acquisition/authorization buttons**. The missing call-to-action made the workflow seem broken or hard to understand.

## Root cause and fix
The `ttk.Frame` for conversations uses `pack(fill="both", expand=True)`. The separate `ttk.LabelFrame` for export destination, "I confirm authorization", and Acquire had been packed *after* the expanding frame. Depending on available screen height/Windows scaling, it could be allocated no visible height.

- Pack the acquisition-action frame **before** the expandable conversation table, under the date controls. This ensures folder selection, consent, Acquire, and Cancel remain on screen at modest display resolutions.
- Move the selection instruction and `Select all contact threads` / `Clear selection` controls **above** the conversation table so they are visible at the moment of selection.
- Add `Show checked conversation` next to the selected count. It clears table search if necessary, scrolls to the first checked row, highlights that row, and **does not alter** message scope or the checkmarks.

## Operator workflow
1. On `Acquisition`, select phone, case, date range and SMS/MMS media.
2. Click `Load ALL conversations` **or** `Load ONE contact's conversations` and select the phone contact. Contact mode only loads relevant message threads.
3. Use the table's left checkbox column to include/exclude conversations; `Show checked conversation` locates the selected row and `Select all contact threads` restores the whole contact's scope.
4. In the always-visible `ACQUISITION ACTIONS` bar, choose the case export folder, tick authorization and click `Acquire selected contact threads`.
5. Follow the phase/progress indicator, then open `Review & Export` to browse the verified records and save separate texts, MMS/media and evidence case packages.

## Validation
The fix is desktop-only. The synthetic Python suite and Tk smoke tests are triggered by GitHub CI. No Android APK rebuild is required. Confirm Windows visual behavior at 1366×768 and 1600×900; GUI screenshots and physical USB testing remain valuable. Neither the Android provider scope nor ZIP/hash verification changed.
