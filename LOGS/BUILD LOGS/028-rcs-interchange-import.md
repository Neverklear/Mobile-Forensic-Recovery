# 030 — RCS import and source boundaries (2026-11-30)
User requested RCS support. Google Android Enterprise RCS archival documentation dated 2026-10-23 limits its event interface to Google Messages on fully managed devices; work profiles and ordinary consumer Pixels are unsupported. No general historical RCS read API is offered to third-party READ_SMS apps.

Added rcs_import.py: strict offline normalized JSON interchange parsing, source provenance claims, UTC validation, event/thread IDs, filename/size/record count limits, optional SHA-256 and input rehash. Does not extract device-private app data, modify messaging apps, decrypt RCS or assert protocol authenticity. Synthetic unit tests added. GUI and source-specific report integration to follow in separate commit. No Android APK changes.
