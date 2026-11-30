# 054 — Android 10 (API 29) MMS participant catalog lint failure

2026-11-30 — Local Windows Gradle 9.3.1/JDK17 build failed `:app:lintDebug` at UsbControlProvider.java line 149: `Telephony.Mms.Addr.getAddrUriForMessage(String)` requires API 30 while this application targets Android 10+ (minSdk 29).

Resolution: The read-only USB catalog participant query now uses `Uri.parse("content://mms/"+messageId+"/addr")`, the exact same validated numeric-message-ID provider endpoint used by the existing Exporter.addresses() implementation. Input remains guarded by `[1-9][0-9]{0,17}`; this is not user-provided arbitrary content. It works with the existing API 29 provider query interface and preserves Android 10 support. No lint suppression, minSdk increase, root, SMS-role or source-evidence changes. Android build/lint and hardware validation follow.

The 67 reported lint warnings are separate non-blocking findings; do not hide them by introducing a lint baseline.
