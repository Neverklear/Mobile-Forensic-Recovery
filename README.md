# Neverklear Mobile Forensic Recovery

**0.1.0-alpha — experimental; not validated for evidentiary use.**

A visible, owner-authorized Android logical export tool. No internet permission, root, default-SMS role switching, background service, device unlock, or private-app database access. The application uses Android's ordinary runtime permission and respects provider restrictions. It never modifies the source message store.

## Build

On Windows, the recommended entrypoint is `powershell -File .\\scripts\\Build-Android.ps1` (or `.\\scripts\\Build-Android.ps1` from PowerShell). The script chooses JDK 17 and Gradle 9.3.1 from `%LOCALAPPDATA%\\Neverklear\\Development` when present, validates the versions, removes an old debug APK before building, and restores the original environment afterward. It deliberately does **not** reconfigure the global Java 23 / Gradle 8.13 toolchain used by other Neverklear games. If a build fails, **do not install the previous APK**: rerun after fixing the build. The command requires an already installed Android SDK Platform 37.0 and Build Tools 36.0.0.

Install JDK 17, Gradle 9.3.1 and Android SDK platform 37 (Android Studio Panda 3 patch 1 or newer). Set ANDROID_HOME or local.properties. Run:
```powershell
gradle --version
gradle :app:assembleDebug :app:lintDebug
```
The debug APK is expected at app/build/outputs/apk/debug/app-debug.apk. Use a synthetic test phone first. Debug signing is not a production release. A Gradle wrapper and release signing are not yet included. CI run 46313613226 compiled and linted commit eff32c696ca0b4cd0d1011e2ca080b1ccc8c0700 and verified its debug APK signature. Artifact publication failed due to the GitHub account storage quota; no downloadable APK from that run is available. For a local build, use the commands above or scripts/Build-Android.ps1.

## Operator workflow
1. Obtain documented authorization; photograph device condition and document clock/time zone, device state and any installation or configuration changes. Consult a qualified examiner before altering a device intended for court.
2. On a test device, install the APK normally, launch it visibly, have the owner/custodian confirm consent, choose source categories and grant Android's message permission if available. A denied or restricted permission is a stop condition. Do not bypass it.
3. Confirm export, select a new file in local device storage or Downloads and remain in the app. The archive is staged in app-private cache and then copied to the selected destination. SHA-256 readback verification is required for success.
4. Transfer the explicitly exported ZIP through normal USB file transfer or other authorized local means. Hash the ZIP independently on the workstation (PowerShell Get-FileHash -Algorithm SHA256). Match the displayed hash. Preserve the original and document transfer/custody; work on a copy.
5. Use the desktop viewer: python desktop/viewer.py. Select the ZIP, optionally enter the independently recorded SHA-256, verify entry hashes, review warnings, filter the preview by thread or text and navigate through all matching pages, and save either a full or explicitly labeled filtered HTML report with raw timestamps, attachment inventory and a displayed report SHA-256. Print to PDF if desired. Optionally import an authorized UTF-8 contact labels CSV (header address,name). Matching is exact and labels are separate, unverified annotations; original addresses remain unchanged. The CSV digest is included in derived reports.
6. Compare visible conversations, timestamps, participants and attachment counts against the device; document inaccessible sources and discrepancies. Never describe this as a full physical extraction.

Archive contents: SMS JSON records; MMS message, address and part JSON records; available raw part bytes; manifest with raw timestamp units, device clock/build metadata, issue counts, source counts and entry hashes. Thread IDs are provider IDs; no cross-device identity claims. Missing columns and denied providers are warnings, not silently converted to empty strings. Manifest is not self-hashed; record the whole ZIP hash externally. Archive is plaintext; protect it at rest. A live provider is not an atomic snapshot.

See docs/VALIDATION.md and LOGS/ERRORS. Do not commit customer data, case metadata, APK signing keys, or exported evidence to this public repository.


For a local verification-only summary without displaying message contents, run `python desktop/verify_archive.py path/to/archive.zip --sha256 EXPECTED_DIGEST`. An independent digest is optional, but without it only internal archive consistency is checked. Exit 2 means verification failed. Do not send case output to public CI or GitHub.

## Deprecation regression checks

The build enforces Java compiler warnings as errors (`-Xlint:deprecation -Werror`) and treats Gradle deprecations as failures (`--warning-mode fail`) on both CI and the Windows build script. Run 46437513452 on source commit 16085d7645c83d4124469b0ab7e2de8f2a04a357 already built successfully without either source-level warning under `--warning-mode all`; the new strict flags require independent retesting. SDK Manager CLI and third-party GitHub Actions Node.js warnings are separate external tooling warnings, not silently ignored.

## USB workstation handoff

The desktop viewer now detects connected, authorized ADB devices and can retrieve **only a specifically named ZIP** already created by the companion app in the phone Download or Documents folder. The technician confirms authorization; the app now computes the original ZIP's SHA-256 **on the phone using ADB shell sha256sum** and checks it against the workstation-transferred copy. No 64-character hash entry is needed. An optional independently recorded SHA-256 can still be supplied for additional acquisition provenance.  The USB bridge does not install applications, change permissions, read private messages, or delete device files. Failed/mismatched transfers remain as clearly named local partial files for quarantine. A verified transfer is published without overwriting existing files. The workstation must use protected local case storage. Source export, permission and completeness still require actual device tests; this is not a way around READ_SMS restrictions.

## Case reference and consent timestamp

Each new acquisition requires an operator-supplied case/ticket ID and a visible authorization acknowledgment. The archive manifest now includes that ID and the **device-clock** timestamp of acknowledgment. This is context and workflow evidence, not identity or legal-authority verification. Operator must maintain a separate custody record and independently verify device clock. The app attempts to remove its own cache-staging ZIPs older than 72 hours when launched. This never deletes the source SMS/MMS store or operator-selected exported ZIP; secure flash erasure is not implied.

## High-volume reports and workstation transfer log

Full and filtered HTML reports are written incrementally by a background worker. The viewer verifies that the source ZIP still matches the previously verified whole-file SHA-256 both before and after writing. Reports use new-file-only writes; failures require quarantining any partially created derived file. An authorized USB transfer also generates a separate local JSON transfer record with workstation time, selected device serial, explicit source path and verified digests. These logs are case records, not cryptographic signatures or proof of legal authority.

## Export one verified MMS attachment

The desktop viewer lists available raw MMS binary parts from a fully verified archive. Choose a part and save it as a **new** derived file. The utility rechecks the original ZIP digest, verifies the selected part against its manifest SHA-256 and atomically publishes the output without overwriting another file. Failed files are left with a partial/quarantine suffix; they are not considered evidence. It does not decode MMS media in place or assert that every attachment is accessible through Android's provider. Keep the original ZIP unchanged.

## Repository evidence safeguards

Case archives, contact exports, transfer sidecars, derived HTML, database files, private keys and local environment secrets must never be committed to this public repository. The expanded ignore rules reduce accidental staging, and CI now checks tracked paths for forbidden evidence/secret patterns. These safeguards **do not replace** code review, secrets scanning, encrypted case storage or customer privacy procedures.

## Acquisition progress visibility (Android)

The acquisition screen now displays phase (SMS/MMS query, entry writing, payload stream, ZIP hash, local copy, readback), running record and attachment-byte counters, elapsed time and a notice if no progress callback has arrived for 30 seconds. This makes a slow content provider visible without displaying message text or addresses. The notice indicates **potential** stalls, not proof of a hung process. Progress counters are live snapshots, not claims of completeness; only successful final SHA-256 readback validates transfer integrity. New Java unit tests check progress formatting. Physical Pixel verification pending.

## Selective acquisitions (Android)

The phone UI now defaults to the last **30 days** and **excludes large MMS binary payloads** to make initial testing faster and reduce private-data exposure. The operator can choose 7, 30, 90, 365 days or all accessible history, SMS and/or MMS, and whether to include actual MMS photo/video/file bytes. MMS address and part metadata and inline message text are still exported when MMS is selected but binary payloads are excluded. The ZIP manifest records the chosen cutoff (device-clock UTC), scope duration, binary inclusion choice, and number of binary payloads deliberately omitted. Date filtering uses parameterized Android provider queries and independently checks returned dates; if a provider rejects SQL selection it falls back to local filtering with a manifest warning. SMS timestamps use milliseconds, MMS timestamps seconds. The phone clock is **not independently verified**, and a scoped result never proves source completeness. To isolate individual conversations, use the verified desktop viewer's conversation/thread filter after acquisition; device-side contact selection remains unimplemented. Device test/Android CI are pending.

## Automatic phone/workstation SHA-256 transfer check

Manual hash transcription is not required for ADB handoff. The desktop viewer obtains SHA-256 from the selected public Downloads/Documents ZIP on the Android device using the authorized ADB shell, pulls the ZIP to a quarantined partial path, recomputes SHA-256 locally, and validates ZIP contents and manifest inventory before non-overwriting publication. The computed digest is displayed with the viewer's message count and recorded in the transfer JSON. A separate **optional** out-of-band independent digest is still accepted and cross-checked; the transfer log distinguishes this stronger check from source-via-ADB matching. ADB-on-phone and ADB transfer can demonstrate transfer integrity but are not independently signed/attested source evidence. No app changes or new Android permissions are needed.

## Auto-discover timestamped phone export ZIPs

The Android app creates unique filenames such as `neverklear-evidence-1796056188519.zip`, which are displayed through Windows MTP as `This PC\\Pixel...\\Internal shared storage\\Download\\...`. ADB instead addresses these as `/sdcard/Download/neverklear-evidence-1796056188519.zip`. The viewer now discovers ONLY timestamp-formatted Neverklear ZIPs in `/sdcard/Download` and `/sdcard/Documents`, sorts by embedded timestamp (newest first), and populates a read-only dropdown. On an individually detected phone discovery runs automatically; a manual **Find exports** refresh is also available. No export is selected or transferred automatically. Operator must select the exact ZIP and confirm USB transfer authorization. Independent SHA-256 input remains optional; phone/workstation hashes and internal ZIP validation occur automatically. Discovery reads filenames only and does not alter files or source messages.

## Direct USB import into a workstation case folder

The phone export dropdown identifies the **source** archive. Previously, pressing **Pull & verify ZIP** opened a Windows Save As dialog, which could remember the phone's MTP Downloads folder and mislead the operator into writing the copy back to the phone. The viewer now displays a workstation destination folder, defaults to `%LOCALAPPDATA%\\Neverklear\\ForensicImports` on Windows, and provides a **Choose PC case folder** control for an existing protected case workspace. With an explicitly selected phone ZIP and authorized transfer, the destination filename is derived automatically from the original timestamped export. The default folder is created on first use; custom folders must already exist. Duplicate ZIPs or transfer sidecars are never overwritten. A successful transfer displays its local path, phone/workstation SHA-256 match and verified archive. This convenience default is **not encrypted**; operators should use their approved encrypted or access-controlled case location for real evidence. The source phone ZIP is never modified or deleted.

## On-phone conversation picker and optional contacts mapping

The Android app now lists accessible **SMS/MMS** conversation IDs from `Telephony.Threads.CONTENT_URI`; it resolves corresponding canonical participant phone numbers where Android's provider permits. Tap **Select conversations / contacts** to choose up to 50 thread IDs before choosing an export destination. The default remains all SMS/MMS threads until a subset is explicitly applied, and the confirmation dialog identifies the scope. Each SMS/MMS provider query applies the selected thread filter, and a second row-level check prevents excluded thread IDs from being written. An OEM that rejects selected-thread filtering causes a **fail-closed** acquisition, never a silent all-thread fallback. Date-only filter fallback continues within selected IDs. The archive manifest records exact thread IDs and scope, and the desktop viewer can still validate the original ZIP. Thread IDs are local provider identifiers, not identities. The picker is capped at 1,000 threads and will reject an incomplete listing rather than pretend it is exhaustive.

The **Enable saved contact names (optional)** button separately requests Android `READ_CONTACTS`; only phone-number matches for conversation participants are looked up through `ContactsContract.PhoneLookup`. For a selected subset, these optional names are saved as explicitly unverified annotations in the manifest. No full phone address book is dumped or uploaded; raw provider phone numbers are preserved. Do not rely on name matches as identity evidence. If contacts permission is denied, the picker shows raw numbers or thread IDs.

This is **not an RCS importer**. RCS-only history in Google Messages can be missing even when Android SMS/MMS providers work; iPhone→Android conversations may be RCS or fallback SMS/MMS. Read `docs/RCS-COVERAGE.md` before claiming any complete chat history. Device testing for conversation-provider compatibility is still required.

## RCS interchange review (external source only)

The desktop viewer now has an **Import external RCS JSON** button. It validates `docs/RCS-INTERCHANGE.md`, hashes the unchanged source JSON, and explicitly marks messages as *externally asserted* RCS records, not as messages recovered by our Pixel app. Authenticity, completeness and protocol identity are not attested. This is separate from Google's fully managed Android Enterprise forward RCS archival event API.

## Authorized conversation catalog for desktop selection

The Android UI now offers **Save conversation catalog for PC (no message bodies)**. After on-device permission and consent, it reads only the SMS/MMS conversation/thread index with optionally matched phone contact names, writes `neverklear-catalog-<epoch>.json` to a user-chosen local Download/Documents document, and verifies the complete file's SHA-256 readback. The catalog includes thread IDs, participant numbers/names, case reference, device/API and explicit RCS coverage warnings but no message bodies. This is a privacy-sensitive plaintext metadata file; store in protected local case storage. The export never changes provider messages or Google Messages defaults. The desktop catalog selector and scoped acquisition request workflow are being added separately. SMS/MMS thread index capability remains subject to physical Pixel confirmation.

## Phone review of desktop-planned acquisitions

The Android app now imports a local `neverklear.acquisition_request.v1` JSON via **Load desktop selection request**. It validates case, device model/API, 1–50 thread IDs, date/media selections and live provider thread membership. It refuses any unavailable selected ID rather than falling back to all messages. An on-screen confirmation only fills the UI and **clears the prior consent checkbox**. The operator must review, reacknowledge authorization, and explicitly choose where to export. No RCS-only data is acquired by this request format.

## Desktop metadata catalog transfer and request handoff

The desktop catalog module can list only `neverklear-catalog-<epoch>.json` files in the authorized phone's Downloads/Documents, pull one with phone-side/workstation SHA-256 equality and preserve the source catalog in the protected case folder, then push a selected `neverklear-request-<UUID>.json` to public phone Downloads with whole-file readback comparison. This is **not** a hidden acquisition: the operator must select/authorize the catalog and request, then review and approve the request within the phone app before exporting data. No SMS/MMS/RCS body is transferred by the catalog/request handoff.

## Desktop conversation planner

Click **Plan selective acquisition** in the desktop viewer. The separate planning window can locate a metadata-only catalog in the phone's public Downloads/Documents, copy it with SHA-256 integrity verification, or open a local catalog JSON. A searchable contact/number/thread list supports selecting up to 50 SMS/MMS conversations. Choose a date window, SMS/MMS sources and optional binary attachments. **Generate scoped request** stores a new nonoverwriting `neverklear-request-UUID.json` in the protected PC case folder. **Send request to Pixel** transfers only the request to device Downloads and verifies its SHA-256. The phone then requires **Load desktop selection request**, a live thread-ID validation, scope review, fresh consent, and an explicit export destination before any message bodies can be acquired. This workflow does not list or retrieve Google Messages private RCS-only chats.

## Readable conversations and source metadata

The desktop viewer now has a **Conversations** tab with a left-hand thread/participant list (names are optional and unverified), chronological message text, sender reference, timestamps and SMS/MMS/RCS-external source labels. Acquisition manifest and raw metadata live in a separate **Evidence details** tab rather than appearing before every message. MMS presentation SMIL is excluded from the readable text view without modifying the original ZIP. **Save conversation HTML** produces a second, human-readable offline, escaped report while retaining the original raw HTML report option and source-file SHA-256 pre/post checks. External RCS imported files are visibly marked unverified.

## Optional owner-visible web conversation capture (consumer RCS research)

An experimental, no-network, operator-triggered script at `desktop/rcs_web_capture.js` captures only **already rendered** messages from a paired Google Messages for web conversation, labeled as an unverified external source. It generates the `neverklear.rcs.interchange.v1` JSON consumed by **Import external RCS JSON**. It is NOT a Google Messages private database extractor, does not identify SMS vs RCS transport, and may omit older history, media and unsupported timestamps. Instructions and scope/custody caveats are in `docs/RCS-WEB-CAPTURE.md`.

## Alpha USB-only desktop bridge

The debug Android companion now exposes a restricted `ContentProvider.call` command bridge at `content://com.neverklear.mobileforensics.usb`. It is limited by both `android.permission.DUMP` and a runtime check for Android SHELL_UID (ADB); the operator must also grant Android READ_SMS and explicitly check **Allow trusted USB desktop acquisition** once on the phone. The switch remains revocable. The bridge can return filtered conversation metadata (SMS/MMS counts, recent preview, saved contact-name matches) as a private file, and can acquire explicitly selected thread IDs/date ranges into the app's own private storage. ADB `run-as` may stream these private files on a debuggable Android build; release apps will need a different securely authenticated USB transport. This does **not** read Google Messages private RCS data. Provider output is SHA-256-checked during PC transfer. USB catalog previews can contain sensitive text and must never be logged or published.

## Direct USB client

The desktop now has a debug-ADB client in `desktop/usb_bridge.py` that reads permitted date-scoped SMS/MMS conversation metadata and contact references from the installed companion, acquires explicitly selected conversation IDs into private app files and streams/hash-verifies the ZIP into a PC case folder. No phone/PC catalog/request JSON save dialogs. Phone operator grants Android SMS/Contacts permissions and switches on trusted desktop USB access once; this remains revocable. `adb run-as` only works with a debuggable APK, and this is not RCS-only extraction.

## One-click derived PDF export

`desktop/pdf_report.py` produces a readable grouped conversation report with case/device metadata, original SHA-256, UTC timestamps, source and identity limitations, and page numbers. It never edits the verified ZIP and checks the ZIP digest before/after; new PDFs cannot overwrite existing evidence. Install `desktop/requirements.txt` once for ReportLab. Unicode fonts are used when system fonts are available. A PDF is a **derived report**, not the raw original artifact.

## Default simple desktop workflow

`python desktop/viewer.py` now opens one screen: Detect phone; choose 7/30/90/365 days/all history and SMS/MMS/media; Load conversations/contact names; double-click to select threads; Acquire selected; verify the phone ZIP automatically; Export to PDF. The first time, on Android grant SMS/Contacts and check **Allow trusted USB desktop acquisition**; revoke that switch when done. No catalog/request files or Android output picker involved. The old evidence review UI remains available at `python desktop/viewer.py --classic`. The private USB bridge requires an installed debuggable APK and does not extract RCS-only messages.

## Exact date-range acquisition

The streamlined desktop now accepts optional precise **From/Through** local dates in YYYY-MM-DD. If both are supplied, it converts their boundaries to inclusive start/exclusive next-day UTC epoch milliseconds and sends the identical bounds for phone catalog and selected-message acquisition; if blank, the 7/30/90/365 days/all presets apply. Android enforces provider SQL bounds when supported and independently verifies every exported SMS millisecond/MMS second timestamp. The archive manifest records exact UTC boundaries, and the desktop refuses to acquire with a changed scope unless the catalog is refreshed. PC and phone timezones/clocks are not independently attested.

## Start the streamlined Windows application

After updating and installing the debuggable Android companion once, double-click **Launch-Neverklear.cmd** in the repository root. It detects an installed Python runtime, installs the optional PDF reporting package if absent, and starts the default single-window USB acquisition workflow. On the phone, initially grant READ_SMS/optional READ_CONTACTS and enable **Allow trusted USB desktop acquisition** (revoke when finished). Thereafter, the PC handles metadata preview, selected SMS/MMS ZIP and verified PDF without manually saving device catalog/request files. The UI also provides **Open case folder** and **Import authorized RCS JSON**, explicitly marked as external and unverified. No historical private RCS-only messages are acquired through this USB route.

## Windows USB metadata transfer fix (fileno)

Direct USB catalog transfer uses an OS-backed temporary binary stream, not `io.BytesIO`, because Windows `subprocess.Popen(stdout=...)` needs a real file handle. The temporary catalog is bounded and SHA-256 checked before it is accepted. This fix is desktop-only; an already-installed current debug APK does not need reinstalling for this issue.

## Pixel catalog compatibility: repeated Android thread rows

Some Telephony thread providers return repeated `thread_id` entries. Direct USB catalog transfer now preserves the exact original phone JSON and SHA-256 while consolidating duplicate IDs **only for the desktop conversation selector**. Message counts are never summed between repeated IDs. Different participant phone-number references are retained, conflicting contact names are displayed as unresolved, and any preview/count discrepancies are reported. This is a desktop-only improvement; it does not alter source messages, acquisition ZIPs, or the installed Android APK.

## Pixel participant/preview recovery (Android companion)

The Android USB companion now indexes conversation IDs from actually readable date-scoped SMS and MMS records—not solely the OEM combined Threads index, which may duplicate IDs or omit participating messages. It merges SMS `address`, a bounded number of MMS `content://mms/<id>/addr` participant records and optional canonical thread recipients; saved contact names are looked up on the phone only when `READ_CONTACTS` was explicitly granted. It also reads plain-text MMS part previews where available, without transferring attachment bytes. Placeholder MMS addresses are excluded and unresolved contacts remain raw phone numbers. The USB catalog reports missing participants and MMS preview lookup errors rather than pretending that every contact is resolved. On acquisition, the chosen thread IDs are revalidated against the currently accessible SMS/MMS records in the same date/source scope. Existing exported evidence ZIPs and records are unchanged. This Android change requires rebuilding the APK and is pending live Pixel verification.

## Single-screen Google Messages browser capture (experimental)

The main desktop screen now includes **Open paired browser**, **Capture opened chat** and **Close browser**. The first time for a case, use Google's normal Messages for web pairing. Select an authorized conversation in the paired browser and click Capture in Neverklear. It pages older web-visible history up to the selected date boundary or a safety limit, writes a non-overwriting source JSON with SHA-256, and enables the same transcript/PDF review. Google's browser can display SMS/MMS and RCS, so **no captured record is automatically classified as confirmed RCS**. It cannot retrieve private Google Messages databases, unsynced history, original attachment bytes or prove completeness. The per-case browser profile may contain private session state; see `docs/GOOGLE-MESSAGES-WEB-CAPTURE.md`. This desktop-only feature does not require rebuilding the APK.

## Native Android 17 RCS provider access (preferred; no web browser)

Neverklear's **Load conversations and contacts** now checks the Android 17 restricted-message AppOp on the USB-connected phone. The first time it detects Android 17 and an unconfirmed grant, it offers a one-time explicit custodian approval. If approved, ADB sets `READ_RESTRICTED_MESSAGES allow` for our existing app, then loads the same date-scoped native SMS/MMS provider catalog. This can reveal previously hidden encrypted RCS rows stored by Google Messages as restricted provider records. No Google web pairing, browser, new APK, default SMS role switch, or new file handoff. The **RCS access** button permits optional enable/revoke; revoke restores the platform default. The PDF and UI label provider rows as MMS/RCS-possible without claiming independently verified per-message transport or completeness. See `docs/ANDROID17-RESTRICTED-RCS.md`. The previous Google Messages web prototype is retained as research-only source files and removed from the standard UI/dependency install.


## Two independent USB acquisition entry points (contacts-first)

After selecting the phone and a preset or exact date range, choose ONE of two buttons:

- **Load ALL conversations:** Requests the date-scoped full conversation catalog and displays every accessible thread. **Acquire ALL conversations** requests all provider-readable records in scope. The optional manual-selection control is available only *after* loading all, for targeted individual thread work.
- **Load ONE contact's conversations:** First calls the Android companion's `contacts` USB command, which reads **phonebook contact names and telephone numbers only**. It does **not** request the full message catalog. Search for a contact by name or number and choose one. The phone then resolves that contact's message thread IDs using lightweight recipient/date metadata and queries only those threads for message previews and counts. Only the matched catalog is sent to the PC. **Acquire ONLY selected contact** exports only that contact's matching threads for the exact same date scope. This path uses an explicit phone contact ID, independently revalidated during export; it cannot fall back to all conversations.

Matching uses exact normalized phone numbers (including NANP +1 formatting), not fuzzy last-seven-digit suffixes. It can miss messages whose telephone-number metadata is absent or inconsistent. One contact can map to several thread IDs; a full selected thread may include other people in group chats. Records outside the accessible Android Telephony provider, including some private RCS history, cannot be promised. Never treat phonebook labels as independently verified identities.

**The updated Android debug APK is required** for the contacts-first USB command. To install and test from Windows PowerShell in the repository root:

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

Regrant READ_CONTACTS on the phone and enable its trusted desktop USB switch if needed. The contact choice is made before any message catalog loads. Do not acquire real evidence until the Android build, test suite and a physical Pixel test confirm correct selection, hash integrity and PDF scope. See `LOGS/BUILD LOGS/065-contacts-first-acquisition.md`.


## Readable case package — texts, MMS, and verified court review evidence

The desktop USB workflow now **automatically** produces a separate, verified
review folder after the phone evidence ZIP has been acquired and checked.
You do not need to dig through raw JSON or a mixed single report.

```
Case_CASEID_UTC_UNIQUE/
  Text_Messages.html                  SMS + readable MMS/RCS-like text
  MMS_and_Pictures.html               MMS conversations and linked photos/media
  Evidence/
    Original_Acquisition.zip          Verified byte-for-byte acquired ZIP
    Media/                            SHA-256-verified MMS binaries, when present
    SHA256SUMS.txt                    File-by-file hash inventory
    Source_Manifest.json              Acquired metadata and ZIP entry hashes
    Media_Metadata.json               MIME, byte counts, hashes, optional EXIF GPS
    USB_Transfer_Audit.json           If collected by USB
    Chain_of_Custody.csv              Automated package entry, not a fabricated custody chain
    READ_ME_FIRST.txt
```

Open either HTML report in a browser; it is readable, searchable, and printable.
These files are derivatives of the verified acquisition, never the original source.
A full PDF report remains available as an optional desktop action. The app also
offers **Create readable case package** for an existing verified ZIP and **Open
case package** after generation.

Source and media are SHA-256 verified, including independent verification of
the ZIP and every embedded ZIP entry. Extracted media retain the source bytes.
Photo GPS information is included **only when actually present as embedded EXIF
metadata**; missing GPS/location is explicitly not inferred. Phone or message
origin and authorship are not independently established. The bundle is designed
for review and evidentiary preservation, not an assurance of court admissibility.

From PowerShell, in the repo root:

```powershell
git fetch origin
git switch development/logical-export
git pull --ff-only origin development/logical-export
python -m pip install -r .\desktop\requirements.txt
python -m unittest discover -s .\desktop -p "test_*.py"
.\Launch-Neverklear.cmd
```

To check a produced package against its inventory and re-verify its original
ZIP (use the actual Case_... path):

```powershell
python .\desktop\case_package.py "C:\Path\To\Case_CASEID_UTC_UNIQUE"
```

Record the separately calculated SHA-256 of `Evidence/SHA256SUMS.txt` in your
investigator notes. Preserve the package unmodified and maintain the full,
actual chain of custody separately; the auto-generated CSV is only a starting
record. Full details: `LOGS/BUILD LOGS/067-readable-court-review-package.md`.

## Readable message dates and independent MMS media saving

For messages saved in the readable case reports, Android Unix timestamps are
converted into **workstation-local calendar date/time (with time-zone label)
plus UTC**. Raw provider epoch values and units remain unchanged in the
acquisition ZIP in `Evidence/Original_Acquisition.zip`.

The desktop acquisition window includes a **Case export folder** field with
**Browse…**. Select the existing destination folder **before starting
acquisition**. The verified source ZIP, derived case folder and optional PDF
are saved under that location; your original phone evidence remains untouched.

A separate **Save MMS pictures/videos…** button is available after loading
a verified source ZIP (newly acquired or opened from an existing case). Choose
**Pictures only** or **Pictures and videos**, then choose a completely
independent output folder. Each actually acquired image/video becomes its own
file under a new `MMS_Pictures_...` or `MMS_Pictures_and_Videos_...` folder,
named from its message UTC timestamp plus thread and part IDs. The tool never
recompresses the files, and does not require opening/searching HTML.

The new folder includes `Media_Export_Index.csv` with source references and
SHA-256 values, `Skipped_Media.csv` for media absent from the acquisition,
`SHA256SUMS.txt`, and `README.txt`. The source ZIP is verified before and
after exporting; no files or folders are overwritten. Media not acquired
because the MMS media option was disabled cannot be recreated. The message
time in a filename is **not** proof of when the photo was taken.

Update the desktop installation with:

```powershell
git fetch origin
git switch development/logical-export
git pull --ff-only origin development/logical-export
python -m pip install -r .\desktop\requirements.txt
python -m unittest discover -s .\desktop -p "test_*.py"
.\Launch-Neverklear.cmd
```

See `LOGS/BUILD LOGS/068-readable-dates-export-folder-and-mms-media.md`.


## Branded Clean, Matrix and Cherry Blossom desktop / Android interface

Windows desktop now opens to just **Acquire** and **Results & Export**
tabs. An on-demand **Help → Quick start guide** dialog replaces the old Guide
tab, while **Tools** contains Android permission/RCS actions and optional
manual thread selection. Exact dates are hidden until Custom dates is expanded.
The searchable conversation table fills the center, and the authorization,
destination and Acquire buttons stay in a fixed bottom bar. Progress appears
only during an operation and is shown on both tabs. Use the **File** menu
for the verified ZIP, export folder, case package, pictures/videos, and Exit;
use **View → Themes** to choose **Clean**, **Matrix**, or
**Cherry Blossom**. The theme remains selected between launches in a
standalone local UI preferences file; **no case or phone data are stored**.

The top-right **Help** button, **Help → Neverklear website** menu action,
and **F1** open <https://www.neverklear.tech>. The GUI uses the supplied
Neverklear forensic icon and retained native Tk/ttk widgets for reliability.

The Android companion now uses branded sections for case authorization,
message scope, conversation controls, and the verified export. Tap
**Appearance: ...** at the top to choose any of the same themes; the
choice is stored separately from the trusted desktop permission and case
data. The **Help & Support** button opens the same website using the
Android browser. Theme changes are blocked during collection or scanning
to avoid interrupting an active forensic process.

### Desktop update

```powershell
git fetch origin
git switch development/logical-export
git pull --ff-only origin development/logical-export
python -m pip install -r .\desktop\requirements.txt
python -m unittest discover -s .\desktop -p "test_*.py"
.\Launch-Neverklear.cmd
```

### Android rebuild (required for updated Android theme and icon)

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\Build-Android.ps1
$env:Path = "$env:LOCALAPPDATA\Android\Sdk\platform-tools;$env:Path"
adb devices -l
adb install -r .\app\build\outputs\apk\debug\app-debug.apk
```

Do not install a stale APK if the Android build fails. Build/lint
checks and the desktop's Xvfb GUI theme/tab smoke test run in GitHub
Actions; a physical Android/Windows visual review remains necessary.
No changes were made to the SMS/MMS/accessible RCS extraction algorithms,
USB evidence format, SHA-256 validation, or storage permissions.
Read `LOGS/BUILD LOGS/070-ux-research-and-three-themes.md` for the
library comparison and validation checklist.

## Minimal desktop workbench (current layout)

The **Acquire** tab focuses on a single case flow: Phone → Message scope → Conversations → Acquire. Use **All conversations** or **Choose one contact…** to select genuinely different phone-side retrieval paths, then check the specific conversations to include if needed. An expandable **Custom dates…** control and the **Tools** menu keep unusual controls out of the default workflow. A pinned bottom bar shows the number of conversations and estimated SMS/MMS records, a selectable evidence destination, authorization and a clearly labeled Acquire action. The idle progress panel is hidden, leaving more room for the conversation table. During phone transfer or report/media export, progress is visible on both tabs.

The **Results & Export** tab has four primary actions: open a verified ZIP, save readable case reports, save individual photos/videos, or open the generated case folder. Separate PDF and authorized external RCS import remain available in the File menu. Clean, Matrix and Cherry Blossom themes and the `https://www.neverklear.tech` Help link are unchanged.

UI validation includes headless smoke tests at 1100×720 and 1250×780. See `LOGS/BUILD LOGS/072-minimal-acquisition-workbench.md`; real Windows display scaling and Pixel end-to-end verification are still needed.
