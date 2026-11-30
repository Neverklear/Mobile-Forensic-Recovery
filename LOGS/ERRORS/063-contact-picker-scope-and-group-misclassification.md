# User-reported contact picker scope mismatch — 2026-11-30

## Symptoms
The contact picker displayed many individual SMS/MMS correspondents as `GROUP`, prompting a group warning even for ordinary contacts. The desktop's old workflow was entirely selective, with an effective 50-conversation ceiling, and did not offer a clear **all conversations versus one contact** choice.

## Analysis
The phone catalog aggregates canonical participants, observed SMS addresses and bounded MMS address rows. An MMS/RCS message can include the handset's own phone number as well as the other participant. Therefore two distinct observed addresses are not proof of a group conversation. Desktop contact indexing inferred group status from address count alone.

## Resolution
Removed implicit multi-address-to-group classification; only an explicitly confirmed group field can trigger a group label (none is currently supplied by this Android catalog). The desktop contact chooser states that selection acquires complete matching threads and may include other participants, without false group warnings. Added three explicit acquisition modes: all available threads, contact-matched threads, or manual thread selection. Full scope is a separate, explicit ADB request and never a fallback for missing contact selections.

## Safety and compatibility
- `all_threads=true` is an explicit Android companion command. A missing/empty thread selection without it fails closed.
- Full scope can exceed the old 50 selected-thread limit but stays bounded by Android provider safeguards and the selected date/source range.
- The new full-scope feature **requires rebuilding and reinstalling the updated debug APK**; desktop-only updates are insufficient.
- Existing RCS AppOp behavior remains untouched; the platform may still omit inaccessible RCS-only history.
- A single direct contact selection still acquires a whole thread, not message-level per-sender filtering.
- Do not infer that a contact label authenticates a person or that every address is a separate participant.

## Validation remaining
Run all Python and Android tests on the checked-out branch and perform an authorized USB test on the physical Pixel, checking that All and Contact give different expected totals. Compare extracted data, file hashes, and the PDF. Do not claim tested source completeness or production readiness before these checks.
