# Release gate — physical signed-APK verification remains pending

| OS | API | Required result | Current status |
|---|---:|---|---|
| Android 10 | 29 | install, consent, SMS/MMS, local export | Not tested |
| Android 11 | 30 | same; scoped storage | Not tested |
| Android 12 | 31 | same; permission denial | Not tested |
| Android 12L | 32 | same; large screen | Not tested |
| Android 13 | 33 | same; picker | Not tested |
| Android 14 | 34 | same; lifecycle | Not tested |
| Android 15 | 35 | same; edge-to-edge | Not tested |
| Android 16 | 36 | same; device policies | Not tested |
| Android 17 | 37 | same; restricted records/OTP, window insets | Not tested |

Test on physical Pixel, Samsung, Motorola, other OEMs and emulators where available. Use synthetic messages only. Fixture cases: Unicode, emoji, multiline, empty/null body, long SMS, incoming/outgoing/draft/failed, group MMS with mixed media, missing part, dual SIM, unusual dates, thread changes, RCS-only threads, zero rows, denied/revoked permission, no SIM, locked/work profile, device storage full, destination rejected, output interrupted, app killed, rotation, screen lock, cancellation, corrupt ZIP, malformed manifest, duplicate names, tampered entry, very large history. Verify raw IDs, timestamps and hashes, not just displayed totals.

Record device model/build, install method, app commit, APK SHA-256, fixture counts and discrepancies, action sequence and result. A missing source or filtered item is never a pass for completeness. Android compatibility cannot be certified from compilation alone. Before case use: independent review, repeatability, validated reporting, signed release, documented custody procedure and case-specific counsel/examiner review. No real evidence on CI.

Known constraints: a contacts-only directory and selected-contact USB catalog are implemented but require OEM permission/device validation; deleted recovery, other messaging apps and separate private RCS database acquisition are not implemented. There is no atomic snapshot, complete crash-safe cleanup, proven broad OEM compatibility or audited production key-management process. Report/viewer resource limits apply. Physical non-debuggable APK and protected ContentProvider file-transfer verification remain required. Complete these or explicitly accept scope limits before release.


## Verified build baseline

Run 46313613226 compiled and linted commit eff32c696ca0b4cd0d1011e2ca080b1ccc8c0700, verified a debug APK signature and passed ten desktop tests. Artifact storage quota prevented publication. Runtime results must be separately recorded per API.

## Startup smoke testing

The emulator startup matrix covers APIs 29–37. Each job builds its own debug APK, installs it on a disposable emulator and checks the initial activity UI without granting message permissions or reading messages. A startup pass does not validate SMS/MMS access or completeness. Record actual results separately; physical-device tests remain required.

## Additional verified baseline

Run 46316284390 at 7b36437c670f9f5196d1ef4c41b12996c170583d: compilation/lint and v2 signature verification passed; 13 desktop tests passed. APK publication still failed from artifact quota. SHA-256 of the CI debug APK was 0257b32e8e00f2bf5f682aaf682896b3dfd1b8981d8df1f6e398e9a09033a480. This digest identifies the runner output, not a downloadable file or a later local build. Startup matrix 46316284506 had two jobs in progress and seven queued when checked; no runtime results yet.

## Audit finding: emulator job failures

Run 46316970527 failed at AVD creation in all nine matrix jobs, with a custom hardware profile prompt and an unknown AVD name. This is a broken test setup, not a confirmed Android runtime failure. We have added a selected hardware profile and AVD listing assertion, so failures should now surface within the AVD creation step. Actual tests still need to pass.


## Current public-source merge gate

The development branch supports a non-debuggable release-APK ContentProvider
read-only stream guarded by Android DUMP, shell UID, READ_SMS and the in-app
USB trust switch. This code passing compilation and unit tests is not equivalent
to a verified physical sideload install or end-to-end message transfer.

A Windows EXE must be built on Windows and smoke-tested after packaging. The
corresponding Android signed APK needs a private release signing key, outside
the source tree. If these checks have not been recorded for an actual phone,
the release is source-ready only, not a generally distributable binary pair.

Use docs/PUBLIC_RELEASE.md for the acceptance steps and official instructions
to produce a separate clean-history public repository. The original private
repository contains internal commit history and CI logs, which cannot be
cleared by merely deleting files from current HEAD.
