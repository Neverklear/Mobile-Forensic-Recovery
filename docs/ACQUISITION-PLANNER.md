# Desktop-to-phone SMS/MMS acquisition planning

The phone exports a **conversation catalog** JSON by explicit user action, using Android's Telephony threads provider and optional contact-name lookup. This is a **metadata-only** list: thread IDs and phone numbers, with optional saved names. RCS-only chats are NOT guaranteed in this provider.

The desktop validates this catalog, lets the operator choose named conversations, a date range (7/30/90/365 days, or all dates), SMS/MMS source toggles and whether to include media payloads, and generates a **neverklear.acquisition_request.v1** JSON. It includes an independent SHA-256 of the source catalog for custody correlation, selected thread IDs, device identifiers, case reference, consent summary and request ID. No message content is sent to the desktop until the on-phone app explicitly confirms the request and writes an export.

The phone must revalidate thread IDs and obtain a renewed on-screen authorization acknowledgment before reading selected message providers; a request does not silently grant message or contacts permissions. Unsupported selected-thread filtering must fail closed.

Never infer RCS support based only on a visible Google Messages conversation. See docs/RCS-COVERAGE.md and docs/RCS-INTERCHANGE.md.
