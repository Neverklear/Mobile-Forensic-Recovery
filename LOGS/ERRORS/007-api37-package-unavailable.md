# API 37 SDK package unavailable — 2026-11-29

Run 46311282954, Android job 141498015097, commit 4b303dc9983c86404815d18db8c50872609dc4f2. Android setup and Gradle succeeded, confirming the previous fix. SDK step failed: Warning: Failed to find package 'platforms;android-37' (exit 1). Compile and lint skipped; no APK uploaded.

Official setup instructions (https://developer.android.com/about/versions/17/setup-sdk) specify compileSdk 37 and targetSdk 37 and describe the Cinnamon Bun SDK. The runner's command-line tools were revision 16.0 and package availability through its default channel is not proven. Update to setup-android v4, query all official SDK channels, preserve package inventory as CI artifact and attempt the exact API 37 package. No unverified mirror, downgraded target, or substitute APK. Retest pending.
