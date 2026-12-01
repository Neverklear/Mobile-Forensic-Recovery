# Readable message timestamps, export folder picker and stand-alone MMS media — 2026-11-30

## Report readability
The two generated `Text_Messages.html` and `MMS_and_Pictures.html` reports now display timestamp values such as `1795552212` as a calendar date, 12-hour clock, workstation-local time-zone label and UTC time. The raw provider timestamp and its declared units remain **unchanged** in the original evidence ZIP's SMS/MMS JSON. The derived HTML hides the raw epoch to make the review documents approachable; any missing/invalid source date is shown as unknown rather than guessed.

## Choose where to export a case
A new `Case export folder` field and `Browse…` button appear directly above the desktop Acquire controls. The selected root is used for the phone's initial verified ZIP and automatic readable case-package folder; manually generated packages and optional PDF also use this root. The field defaults to the original protected case directory; it never changes the original source device records. Use a secure storage location and preserve existing evidence. The picker accepts an existing directory only, and never deletes old outputs.

## Save just the pictures and videos
After acquiring a verified ZIP, or reopening one with `Open prior verified ZIP`, use `Save MMS pictures/videos…` to open an independent export dialog. Choose:
- `Pictures only` (default), or
- `Pictures and videos`.

Click `Browse…` to select a distinct output root for personal sharing or investigator work. The program then creates a new uniquely named folder with one independently saved file per captured MMS picture/video (including multiple parts in the same MMS), plus:
- `Media_Export_Index.csv` (relative file, UTC message time, source thread, MIME, original filename unverified, source archive entry, SHA-256),
- `Skipped_Media.csv` (matching image/video parts excluded by scope or unavailable),
- `SHA256SUMS.txt` (hash inventory for every output except itself, with original source ZIP hash), and
- `README.txt` (source/hash/coverage limitations).

Images and videos are copied byte-for-byte from the independently verified ZIP. Media is *not* recompressed, watermarked, resized, modified, or mixed with raw non-image MMS payloads. File names use the source **message time in UTC**, thread ID, MMS/part ID, and a safe extension inferred from source MIME; these timestamps must **not** be interpreted as the time the picture was actually taken. Unknown MIME types are not guessed from untrusted original filenames. If no binary parts were captured because the earlier operator unchecked `Include MMS photos/videos`, the UI explains that such media cannot be recovered from the old ZIP and must be included in a new authorized acquisition.

## Security and evidentiary scope
The existing source ZIP and court case package remain unchanged. No output files are overwritten; separate export folders are created every time. Provider-supplied filenames never determine filesystem paths. All exported binaries are independently SHA-256 checked against the source manifest and read back after saving; the source ZIP is rehashed before finishing. Media export is a **derived personal/working copy**, not a replacement for original case evidence or a new chain-of-custody claim. For court use, preserve original ZIP and existing acquisition + transfer sidecars. Location EXIF if available remains in Media_Metadata.json of the full evidence package; the independent media exporter does not invent GPS coordinates.

## Tests and commands
```powershell
git fetch origin
git switch development/logical-export
git pull --ff-only origin development/logical-export
python -m pip install -r .\desktop\requirements.txt
python -m unittest discover -s .\desktop -p "test_*.py"
.\Launch-Neverklear.cmd
```

New tests verify readable local/UTC dates, unchanged raw epoch inside ZIP, independently saved and hashed MMS JPEG + MP4 media, images-only mode, no transcode/overwrites, safely renamed attacker-controlled filenames, absent media reporting and wrong-source-digest rejection. Synthetic tests are not a substitute for testing the actual Pixel. **No Android APK rebuild is required** for these desktop-only UI/export changes if the latest contacts-first companion is already installed.
