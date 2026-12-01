# Simple readable case package — 2026-11-30

## Purpose
The earlier Neverklear output contained a forensic ZIP and a dense mixed-message PDF, making it difficult to browse and deliver in a case file. This change creates a compact **human-readable review package** after successful, SHA-256-verified USB acquisition. It does not alter, replace or repackage the original acquired ZIP in place.

## Folder layout
```
Case_CASEID_YYYYMMDDTHHMMSSZ_<unique>/
  Text_Messages.html
  MMS_and_Pictures.html
  Evidence/
    Original_Acquisition.zip
    SHA256SUMS.txt
    Source_Manifest.json
    Media_Metadata.json
    Chain_of_Custody.csv
    READ_ME_FIRST.txt
    USB_Transfer_Audit.json             # if source sidecar exists
    Media/
      MMS_0_Part_0.jpg                   # only if a binary was in ZIP
      ...
```

- `Text_Messages.html`: SMS plus human-readable MMS/RCS-like provider text; avoids invisibly excluding chat text on phones whose RCS-like records appear under the MMS provider.
- `MMS_and_Pictures.html`: MMS source records and readable message text, extracted file links and image previews, time in UTC, raw source entry and SHA-256.
- `Evidence/Original_Acquisition.zip`: full byte-for-byte original file copied only after its original digest and all embedded entry digests pass independent verification. The original file in its initial case storage path is retained.
- `Evidence/Media`: only binary MMS parts with `payload_status=stream_copied` and an exact, verified `payload_entry`. Each extracted media binary is SHA-256 checked against the source manifest. Files are given safe deterministic derived names; hostile phone-provided filenames never become paths.
- `Source_Manifest.json`: copy of original acquisition manifest for convenient review; originals remain inside ZIP.
- `Media_Metadata.json`: source media entry, byte count, MIME type, source and copied SHA-256, optionally embedded EXIF GPS coordinates. Coordinates are **not verified as actual phone or message location**. If metadata is unavailable, location is unknown, not inferred.
- `SHA256SUMS.txt`: all generated package files excluding the inventory itself. Covers reports, ZIP, media and metadata.
- `Chain_of_Custody.csv`: honest automated case-packaging entry only, requiring the investigator to document actual transfer, collection, examiner, storage and custody events. Does not claim an authenticated chain or legal admissibility.

The package is automatically generated **after** successful direct USB verification. Investigators can also open a prior verified ZIP in the desktop app and use `Create readable case package`. `Open case package` opens its folder. The optional existing full PDF report remains available separately.

## Integrity and limitations
- ZIP and internal hashes are checked by the existing verifier, the source ZIP is independently checked again during copy, media bytes are checked before reporting, and the original is checked after output generation.
- No existing case-package files are overwritten; a unique UTC folder name is created.
- Interrupted or failed package builds remove the partial *derived* folder and leave the separately verified original ZIP untouched.
- HTML content is escaped; contact labels and remote content never become untrusted filesystem names. HTML is intended for offline viewing/printing.
- Source is live logical Telephony-provider access, not a physical acquisition. Some deleted data, restricted/private RCS history, source timestamps, participant identities and photos may be unavailable.
- GPS coordinates are read only from embedded EXIF metadata in successfully acquired media and not verified. Pillow is installed through `desktop/requirements.txt`; no internet/geolocation service is consulted.
- Success of integrity hashing alone does NOT establish provenance, message authorship, completeness, continuous custody or courtroom admissibility.

## Testing
```powershell
git fetch origin
git switch development/logical-export
git pull --ff-only origin development/logical-export
python -m pip install -r .\desktop\requirements.txt
python -m unittest discover -s .\desktop -p "test_*.py"
.\Launch-Neverklear.cmd
```

The case-package generator is desktop-only. No new phone-side APK is required if the contacts-first Android USB companion is already installed. Tests include synthetic SMS, MMS attachments, HTML escaping, SHA-256 verification, unique output folders, unchanged ZIP and tampered-source rejection. Physical Pixel end-to-end evidence-package verification is still required.

## Field validation
1. Acquire a small controlled contact and compare original source ZIP message counts against both reports.
2. Verify every media hash using SHA256SUMS and ZIP manifest.
3. Ensure unavailable media are explicitly marked, not shown as successfully acquired.
4. Confirm coordinates appear only when real embedded EXIF GPS metadata exists.
5. Add actual examiner and custody records to Chain_of_Custody.csv, documenting additions and rehashing the working package after changes.
6. Store the preserved original ZIP in protected, access-controlled evidence storage.
