# Explicit all / contact / manual acquisition workflow — 2026-11-30

Branch: `development/logical-export`.

## Implementation
- Desktop section 3 now offers radio buttons: **All conversations in date range**, **Only a specific contact**, **Manual conversation selection**.
- Default All mode keeps the entire loaded conversation catalog visible and requests all accessible messages in the chosen date and SMS/MMS scope in one native Android ZIP, including when more than 50 threads are visible. Full scope requires a second explicit confirmation.
- Contact mode opens **Choose contact(s)…** and selects only threads linked to the chosen name/number, clearing any previous manual selection. Up to 50 explicit threads remain allowed by the phone. A contact with multiple phone numbers must have all relevant entries selected.
- Manual mode maintains the existing double-click/checkmarked thread selection and 50-thread limit. Search only filters what is shown, not the full acquisition scope.
- New `desktop/acquisition_modes.py` keeps all-versus-selected selection deterministic and testable. `desktop/usb_bridge.py` adds an `all_threads` flag, with mutual-exclusion validation.
- Android `UsbControlProvider.start()` explicitly allows all threads only with `all_threads=true`, rechecks accessible messages and date bounds, and retains `AcquisitionScope`'s unfiltered thread behavior. An empty selection with no full-scope flag is rejected. Up to 200 observed address labels are carried into the full-scope evidence manifest.
- Contact index no longer labels everyday conversations as group chats from a second MMS address alone; UI explains that full matching threads may contain other people.
- Existing SHA-256, archive verification, permission-state custody record, PDF export, date presets, custom dates, and Android 17 restricted-message AppOp are retained.

## Test cases added/updated
`desktop/test_acquisition_modes.py`: full scope with 72 threads, subset isolation, empty/invalid selection fail-closed, custom-date options, maximum selected-thread count.

`desktop/test_contact_selection.py`: two observed addresses do not prove a group, explicitly confirmed group metadata, duplicate rows and aliases.

`desktop/test_usb_bridge.py`: explicit `all_threads` boolean, no selected IDs mixed with full scope.

`app/src/test/java/com/neverklear/mobileforensics/AcquisitionThreadFilterTest.java`: empty selected-thread set, custom date bounds, all-thread inclusion.

## Run on Windows PowerShell (repository root)
```powershell
git fetch origin
git switch development/logical-export
git pull --ff-only origin development/logical-export
python -m pip install -r .\desktop\requirements.txt
python -m unittest discover -s .\desktop -p "test_*.py"
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\Build-Android.ps1
adb devices -l
adb install -r .\app\build\outputs\apk\debug\app-debug.apk
.\Launch-Neverklear.cmd
```
Requires local Android SDK API 37 / Build Tools 36.0.0 / JDK 17 / Gradle 9.3.1 as described in README. If `adb install -r` rejects a mismatched debug signing key, do not silently erase application data; inspect the installed app and preserve existing test evidence before selecting a reinstall method.

## Status
Code committed; device-side Android build, complete desktop test suite and physical USB/RCS validation have not been executed within this conversation. Perform tests before handling customer evidence.
