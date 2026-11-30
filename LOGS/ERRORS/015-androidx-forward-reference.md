# AndroidX migration compile failure — 2026-11-30

Run 46437106842, job 141911914616, source 28bb35b3242392cff8cb1da87282973b2a6d720a: :app:compileDebugJavaWithJavac FAILED. Exactly two errors at MainActivity.java:25: illegal forward reference on the field initializer for the permission launcher; callback accessed status before its field declaration. Existing deprecated getSystemWindowInsets emitted one warning. This was introduced in AndroidX callback migration and is a source-level compile regression.

Corrective action: move UI/status/cancellation field declarations ahead of the launcher initializers (which are registered unconditionally), remove duplicates, retain the same consent and permission checks. Previously committed WindowInsetsCompat and Gradle assignment fixes remain in place. Retest pending; do not claim successful modern Android build until CI completes.

## Verified correction — 2026-11-30
Run 46437513452 at commit 16085d7645c83d4124469b0ab7e2de8f2a04a357: Java compilation/lint succeeded; forward reference no longer present. APK signed (v2). Android device runtime and UI consent/picker scenarios remain untested.
