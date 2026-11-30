# 029 — Group-heavy export; on-device conversation selection / contacts
2026-11-30

A Pixel 10 Pro XL seven-day export manifest showed 4 SMS and 99 MMS; most readable message records in the supplied sample were group MMS. The application lacked pre-acquisition contact/conversation selection, and the Python viewer printed raw MMS address maps and SMIL presentation text.

Added the SMS/MMS conversation picker using Telephony Threads IDs and canonical SMS/MMS participant addresses. Optional READ_CONTACTS permission adds PhoneLookup name annotations only for selected participants; no bulk contact dump. New selected-thread scope uses bound thread_id SQL arguments and independent per-row verification. If an OEM refuses selected thread query filters, acquisition now fails closed. The manifest records exact selected thread IDs and optional lookup label provenance; this is a subset not full evidence. Unit tests cover SQL args/local filters/invalid selection.

RCS support remains unverified/not implemented; Google Messages RCS may be absent from Android SMS/MMS provider data. A seven-day test cannot validate direct RCS completeness. A future physical device test must confirm thread provider compatibility and contact labels.
