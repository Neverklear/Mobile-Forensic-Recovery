# Independent ALL vs ONE-contact loading — 2026-11-30

## Requirement and behavior
The previous desktop implementation loaded ALL conversations first, then filtered by name. This did not meet the requested independent workflows. Two buttons now precede catalog loading:

1. **Load ALL conversations**: original all-provider catalog, all-message acquisition with explicit operator approval; optional manual thread selection only within this branch.
2. **Load ONE contact's conversations**: fetch on-device Contacts directory (without requesting messages); select one contact ID; phone discovers matching thread IDs from canonical recipient and date-filtered SMS/MMS address metadata; queries previews only for matching IDs; transfers a hash-verified **contact-scoped** catalog; exports only those revalidated IDs. Both paths use the common preset/exact date controls and verified ZIP/PDF routines.

The Android companion introduces PhoneContactIndex and an explicit contacts command; desktop usb_bridge adds digest-verified contacts transfer, schema checks, contact-ID validation and scoped requests. Existing RCS AppOp is unchanged. Contact discovery may need to inspect **recipient and timestamp metadata across the phone**, but does not retrieve other conversations' message bodies or previews. OEM fallbacks may miss RCS-only threads, and MMS address fallback can be ambiguous; the tool must never claim completeness or identity authenticity.

## Audit and tests
- Synthetic desktop contact directory and contract tests added to test_usb_bridge.py
- Pure contact number normalization tests added as PhoneContactIndexTest.java
- CI desktop job now explicitly compiles Python source files before running all unittest modules
- Android requires rebuild because phone bridge endpoints changed
- Fail-closed checks: contact_id cannot coexist with all_threads, contact catalog identifies contact_id, desktop validates provenance and selected ID set, Android revalidates contact matching at acquisition time, missing in-range messages return an error
- Source evidence remains SHA-256 verified and reports are derived copies

## Remaining work
Confirm successful latest Android compile/lint/unit tests and desktop CI tests; physically test contacts-only directory, one-to-one SMS/MMS and Android 17 restricted RCS on an authorized Pixel; verify a contact-only ZIP includes no unexpected threads, and compare PDF to source. OEM-specific behavior may require refinement. No claim of end-to-end device validation is made.
