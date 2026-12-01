# Neverklear Mobile Forensic Recovery

An experimental, locally operated Android logical-message acquisition tool with
a Windows workstation UI and an authorized Android companion. Created by
Neverklear Technologies.

The application can collect **Android Telephony-provider-readable** SMS,
MMS, attached pictures/videos and some RCS-like provider rows, subject to
the permissions and restrictions of the device. It creates SHA-256-verifiable
evidence ZIPs, readable conversation reports, and independently saved media.
It **cannot** guarantee all RCS messages, deleted recovery, full physical
extraction, authenticated GPS, or court admissibility.

## Main features

- Windows application with Clean, Matrix and Cherry Blossom themes.
- Two independent ways to browse: All conversations or One phone contact.
- Selectable dates, SMS/MMS types, pictures and videos.
- Consent-controlled Android USB collection; status/progress and cancellation.
- Readable SMS/MMS HTML reports, separate media exports and PDF.
- Original ZIP and individual media SHA-256 integrity verification.
- Local-only evidence processing; no account or cloud service is required.

## Software requirements

Windows 10/11, Python 3.11+ to run source, ADB platform-tools available on
PATH, USB debugging and an authorized/consenting Android device.
Android API 29–37 is targeted, but broad OEM and release-APK validation is
not complete. JDK 17, Gradle 9.3.1 and Android SDK API 37 / Build Tools
36.0.0 are needed to build the companion.

## Run the Windows program from source

    python -m pip install -r desktop/requirements.txt
    python -m unittest discover -s desktop -p "test_*.py"
    python desktop/viewer.py

## Compile Windows EXE

In Windows PowerShell from the repository directory:

    powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\Build-Windows.ps1 -Format onedir

For a single EXE:

    powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\Build-Windows.ps1 -Format onefile

Use -IconPath "C:\Path\Your-Original-Icon.ico" to embed a higher-resolution
Windows executable icon. The default is generated from the tracked artwork.
Binaries are unsigned until code-signed by the distributor. ADB is separate.

## Compile signed sideload APK (not Google Play)

First create your persistent local release signing key:

    powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\Build-Sideload-Apk.ps1 -CreateKey

For subsequent builds:

    powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\Build-Sideload-Apk.ps1

Output: dist/android/Neverklear-Mobile-Forensics-sideload.apk.
Safeguard the keystore; the same signing key is needed for updates.
The release APK uses a DUMP-protected ContentProvider to stream only
authorized USB files, not the debug-only adb run-as operation.

**IMPORTANT:** The non-debuggable APK transport and restricted SMS permission
path require real-device validation before public binaries should be offered.
See docs/PUBLIC_RELEASE.md and docs/VALIDATION.md for the acceptance checklist.

## Technical documentation

- docs/ARCHITECTURE.md — Android and desktop source code design
- docs/PUBLIC_RELEASE.md — build commands, signing, release safety gates
- docs/VALIDATION.md — Android version tests and remaining limitations
- docs/RCS-COVERAGE.md — what RCS messaging access can and cannot prove
- SECURITY.md — report vulnerabilities, protect device/customer data
- CONTRIBUTING.md — synthetic fixtures and source contribution guidelines
- NOTICE — attribution and source-use restrictions

## Evidence privacy and authenticity

Never upload real customer messages, photos, unredacted reports or cases into
public GitHub issues. Keep case files on access-controlled/encrypted storage.
Hashing verifies byte consistency; it does not certify source completeness,
sender identity, message authorship or a legally sufficient custody chain.
Always operate under authorization.

## Rights and support

Source publication by itself is not an open-source licence. A general reuse
licence has not yet been selected by the project owner. Project marks and
artwork remain reserved. Refer to NOTICE.

Project website and support: https://www.neverklear.tech
