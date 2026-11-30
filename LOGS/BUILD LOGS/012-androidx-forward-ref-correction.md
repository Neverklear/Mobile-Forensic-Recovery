# 2026-11-30 — AndroidX compile regression correction

Inspected failed job 141911914616 at commit 28bb35b3242392cff8cb1da87282973b2a6d720a: two Java illegal forward references to status within the RequestPermission launcher initializer. Moved state field declarations before launcher registrations without changing export or consent behavior. Rebuild pending. Logged exact failure in ERRORS/015-androidx-forward-reference.md.

## Verified follow-up
Commit 16085d7645c83d4124469b0ab7e2de8f2a04a357 passed Android build and lint in run 46437513452; 17 desktop tests passed, APK signature verified. Both original deprecation warnings are absent from Gradle/Java output. APK artifact upload failed due quota, separate from compilation. New strict regression guard flags pending test.
