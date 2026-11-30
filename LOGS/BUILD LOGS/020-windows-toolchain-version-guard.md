# 2026-11-30 — Windows build accidentally used Gradle 8.13 / JDK 23

## Reproduction
Technician's Pixel 10 Pro XL (ADB serial confirmed online) was connected. In a new PowerShell session, `scripts/Build-Android.ps1` invoked `gradle` from PATH, which reported Gradle 8.13 / Java 23. Android Gradle Plugin 9.1.1 rejected Gradle 8.13 (minimum 9.3.1). The operator then executed `adb install -r app/build/outputs/apk/debug/app-debug.apk`, which succeeded because a stale APK from a prior build remained in the output directory. Therefore installation was **not** evidence the current checkout compiled.

## Correction
Prefer the verified side-by-side JDK 17 and Gradle 9.3.1 installed in `%LOCALAPPDATA%\\Neverklear\\Development`. Validate versions explicitly before compiling, select JVM only for this script, then restore PATH/JAVA_HOME/GRADLE_HOME. Preserve installed SDK 37 and Build Tools 36.0.0. Remove an existing debug APK **before** compilation so failed builds cannot accidentally be followed by installation of an old output. Continue Java compiler / Gradle strict deprecation gates, lint, JVM tests, signature verification, and SHA-256 output.

## Validation
This is a Windows PowerShell build-tool resolution regression. Script logic reviewed; execution on the technician's Windows workstation remains pending. Android device permission/acquisition not yet tested by this fix.
