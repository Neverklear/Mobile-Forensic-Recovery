# Anticipated risks — not observed runtime errors

| Risk | Handling / required follow-up |
|---|---|
| Permission denied / installer restrictions / MDM | Stop, explain limitation; no bypass. |
| Provider returns null, absent columns, denied queries | Explicit issue counters; preserve available rows. |
| Android 17 RCS or OTP filtering | Disclose non-completeness; compare visible source; use official owner-approved export when available. |
| OEM MMS URI or schema variations | Record warnings; test each OEM and document differences. |
| Missing / unreadable media | Mark unavailable; preserve metadata. Mid-stream I/O failure invalidates export. |
| Live changes / duplicate messages | Keep source IDs and raw timestamps; no deduplication or atomic snapshot claim. |
| Locked profile / work profile / multi-SIM | Current authorized profile only; preserve sub_id when present. |
| Large archive / disk full / memory pressure | Stream attachment bytes, stage in cache; stop on I/O failure; validate size limits and manifest memory behavior. |
| App backgrounded, lock, process death | Cancel on stop; no persistent background collection. Process death may leave private temporary or incomplete output; document cleanup. |
| Unexpected SAF provider | Reject nonstandard authorities; test OEM local picker. |
| Interrupted transfer / altered ZIP | Readback SHA-256 and independent workstation hash. Quarantine partial output. |
| Device clock incorrect / DST | Raw dates and device time zone; independent time reference in custody notes. |
| Plaintext archive | Authorized encrypted workstation/storage; no cloud upload. |
| Court challenge | Independent forensic review and validation; no admissibility guarantee. |
| Build or signing failure | Record exact environment and output; no release until reproducibly built and tested. |

