# Source architecture

## Android app

- MainActivity.java handles consent, user permissions, USB trust and themes.
- UsbControlProvider.java is protected by Android DUMP permission plus
  shell UID, READ_SMS and user-enabled trust. Exposes phone-side contact
  catalog, message catalog, scope validation, job status and read-only files.
- PhoneContactIndex.java resolves phone contacts independently of message
  retrieval; matching address metadata is processed on-device.
- AcquisitionRequest/AcquisitionScope validate thread IDs, dates and types.
- Exporter.java writes provider-readable SMS/MMS rows, attachments and ZIP
  integrity fields.

## Windows app

- viewer.py is the entry point; quick_acquire.py is the main two-tab UI.
- usb_bridge.py uses ADB shell content read to stream Android provider files,
  validates transfer SHA-256 and refuses unsafe file names.
- case_package.py writes human-readable text and MMS reports with an
  original, independently checked ZIP and integrity/custody metadata.
- media_export.py saves original MMS photos/videos with individual hashes.
- pdf_report.py writes an optional PDF.
- ui_themes.py implements Clean / Matrix / Cherry Blossom appearances.

## Trust and limitations

A user authorizes USB debugging, permissions and in-app trust before desktop
acquisition. The Android companion resolves the scope and generates source
files. Desktop compares the phone SHA-256 and transferred ZIP manifest hashes.
Derived reports do not replace original evidence. Source is live logical
Android Telephony provider data, not a full physical image; deleted SMS,
inaccessible private RCS stores, and independent message origin verification
are not provided. Android release-mode transfer needs physical validation.

For tests, use synthetic data and representative authorized Android versions.
See docs/VALIDATION.md and docs/PUBLIC_RELEASE.md.
