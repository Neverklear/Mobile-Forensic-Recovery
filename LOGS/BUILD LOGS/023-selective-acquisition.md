# 025 — Large unfiltered Pixel acquisition / selective export (2026-11-30)

Pixel 10 Pro XL acquisition exceeded 20 minutes; staging ZIP was increasing from 2,860,338,427 to 3,013,555,821 bytes over 30 seconds. The existing app only supports SMS/MMS checkbox selection, so a user had no date or MMS-media control. The current running export must be allowed to complete or cancelled by its user; this change does not change the already running process.

New options: last 7/30/90/365 days or all accessible history; include SMS and/or MMS independently; opt into copying MMS binary attachments (default excludes binaries). Use parameterized Telephony provider SQL selection 'date >= ?' and an independent row filter (SMS milliseconds; MMS seconds). On IllegalArgumentException, repeat the provider query without selection and record date_filter_fallback in manifest issues. The app records case ID, acquisition cutoff, all scope toggles, excluded MMS binary count, and integrity manifest as before. The ZIP format is unchanged and the desktop verifier accepts existing extra manifest keys.

Tests: pure Java AcquisitionScopeTest checks seconds/milliseconds, invalid date filtering, all dates, invalid window. Physical Pixel integration and CI compile must pass before classifying the new build as validated. No phone message source alteration, no SMS/MMS bypass, no claim of evidentiary completeness.

Important: MMS 'metadata only' still includes inline text data and addresses. Unencrypted ZIPs are highly sensitive. Cancelled or failed outputs should not be used; the user should remove incomplete destination files through authorized custody procedure.
