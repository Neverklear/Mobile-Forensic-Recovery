# Public release checklist

**Status: source build preparation is complete, but general-public signed APK
distribution requires physical-device validation.** Passing compilation,
lint and synthetic tests is NOT evidence of complete SMS/MMS/RCS recovery.

## Merge vs making a repository public

- development/logical-export is currently the test branch, not a branch
  literally named testing. main is its ancestor; a fast-forward merge preserves
  history and does NOT change visibility.
- The original private GitHub repository includes a large history and internal
  LOGS and Actions output. Changing it to public would expose those old
  commits/logs, even if the HEAD source is sanitized.
- Prefer scripts/Create-PublicSnapshot.ps1 for public sharing: it exports only
  source and public docs, excluding LOGS, archives and Git history, and
  initializes a new repository. Keep the internal original private.
- Do not advertise this software as certified forensic evidence extraction.

## Windows EXE (Windows PowerShell)

Prerequisites: Windows 10/11; Python 3.11+; stable internet for packaging
dependencies; Android platform-tools (adb.exe) separately on PATH.

    powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\Build-Windows.ps1 -Format onedir

Or a portable single EXE, which can start more slowly:

    powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\Build-Windows.ps1 -Format onefile

Default output is dist/Neverklear-Mobile-Forensics, containing the main EXE,
or dist/Neverklear-Mobile-Forensics.exe. The script runs desktop tests,
bundles themes, resources and the forensic app icon, then prints the EXE
SHA-256. Use -IconPath with your original high-resolution Windows .ico
if you prefer it to the tracked fallback PNG icon.

The resulting EXE is UNSIGNED until you apply a trusted Windows code-signing
certificate. SmartScreen can warn; do not tell people to disable Windows
security as a workaround. Test the frozen binary on a clean Windows PC.

## Android sideload APK, no store involved

Prerequisites: JDK 17, Gradle 9.3.1, Android SDK platform 37 and Build Tools
36.0.0. The script creates a private signing keystore outside Git, only if
CreateKey is provided. Back it up safely.

    powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\Build-Sideload-Apk.ps1 -CreateKey

For future signed updates omit CreateKey, using the same signing keystore:

    powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\Build-Sideload-Apk.ps1

Output: dist/android/Neverklear-Mobile-Forensics-sideload.apk.
The script aligns, signs, verifies signature and prints the SHA-256 digest.
With consent and only after passing the device test gate, sideload using:

    adb devices -l
    adb install -r .\dist\android\Neverklear-Mobile-Forensics-sideload.apk

The old Android debug APK used adb run-as. Newer code uses Android shell
content read --uri against a DUMP-protected ContentProvider with a shell UID
check and in-app trust. This is intended to work without a debuggable APK,
but it has NOT been confirmed with an actual signed release installation.

## Mandatory device acceptance gate

- Install a properly signed, NON-debuggable release APK on a physical Pixel
  and a representative second Android OEM device.
- Confirm Android READ_SMS and READ_CONTACTS permission grants under the
  real sideload installer; READ_SMS can be restricted and require special
  allowlisting or device-specific action.
- Confirm Windows can load the contacts-only directory, selected-contact
  catalog, all-threads catalog and acquire real synthetic SMS/MMS attachments
  using only ContentProvider streaming (no adb run-as).
- Confirm a revoked trust switch or SMS permission, invalid content URI,
  network/disconnect, cancellation and corrupted ZIP fail safely.
- Compare counts, timestamps, direction, attachment bytes, SHA-256 hashes,
  HTML/PDF reports and exported media. Verify location is only extracted
  when actual embedded EXIF GPS is present.
- Confirm Windows EXE and sideload APK work together on a clean machine,
  including ADB discovery and stable directory/file permissions.
- Record OS/API/device build, installer method, APK and EXE hashes, source
  commit and synthetic test steps in docs/VALIDATION.md or a separate
  sanitized acceptance record. No real customer's messages in GitHub.
- Migration from a debug-signed APK to a differently signed release usually
  cannot use a direct APK update; preserve/export authorized evidence first.

## Source and security review before PUBLIC visibility

Run tests and HEAD preflight:

    python -m unittest discover -s .\desktop -p "test_*.py"
    python .\scripts\audit_public_snapshot.py .

Create a clean single-commit public source snapshot:

    powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\Create-PublicSnapshot.ps1 -Destination "D:\Neverklear-Public-Source"

Review every file, dependency licence and README before pushing this new
checkout to a **separate GitHub repository**. Do not change the original
private repository's visibility merely because main was updated.

The owner must choose whether the public code is source-visible only or
licensed open-source; no general reuse licence is yet granted. Copyright
and brand marks are not automatically free to reuse.

## Evidence and RCS disclaimers

Exports are live Android logical-provider records, not deleted-message or
physical recovery. RCS-only provider coverage is incomplete and cannot be
certified by a message count. Hashes support byte integrity, not sender
identity, device location or court admissibility. Protect plaintext evidence
and document the actual chain of custody.

Support: https://www.neverklear.tech
