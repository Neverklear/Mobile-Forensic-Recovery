# Fourth CI attempt — 2026-11-29

Run 46311430758, build job 141498484744, commit 9c6aa0915819e33d7ebbee5c75ca78d6c16a0a02. Setup-android v4 and Gradle provisioning succeeded. SDK install still reported Failed to find package 'platforms;android-37'. Diagnostic upload independently failed: "Artifact storage quota has been hit." No compilation occurred. Desktop tests passed.

Research: Google AI Edge Gallery's workflow installs platforms;android-37.0. Google Flutter SDK maintenance instructions note the minor API suffix. Official AGP 9.1.1 supports API 37.0 and Gradle 9.3.1. See https://github.com/google-ai-edge/gallery/blob/main/.github/workflows/build_android.yaml and https://developer.android.com/build/releases/agp-9-1-0-release-notes.

Correction: choose exact 37.0 or 37 platform only if listed by official SDK manager; log relevant package names directly instead of consuming artifact quota. Compile/target remain 37. Record APK signature verification and SHA-256 before attempting artifact upload. Quota remains an account-level blocker; no existing artifacts deleted and no billing settings changed. Retest pending.
