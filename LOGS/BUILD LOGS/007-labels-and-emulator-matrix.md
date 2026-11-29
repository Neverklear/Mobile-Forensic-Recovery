# 2026-11-29 — contact annotations and startup test matrix
- Added optional exact-match operator-supplied contact labels in desktop GUI and derived reports; raw records stay unchanged, CSV SHA-256 included, duplicate addresses rejected. Three synthetic regression cases added, total 13.
- Added startup smoke matrix covering API 29–37 using disposable emulators. API 37 needs minor-version SDK package naming and 4 GB emulator memory (https://developer.android.com/studio/releases/emulator). Matrix does not grant permissions or read messages. 
- All new test results pending at commit time; no device-level acquisition validation, production signing, or court-readiness certification.
