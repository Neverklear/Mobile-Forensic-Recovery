# Research notes — 2026-11-29

- Android 17 is API 37: https://developer.android.com/about/versions/17/setup-sdk
- AGP 9.1.1 supports API 37, requires Gradle 9.3.1 and JDK 17: https://developer.android.com/build/releases/agp-9-1-0-release-notes
- READ_SMS is dangerous and hard-restricted; the installer must permit it and the user must grant access. No assumption of access on any device: https://developer.android.com/reference/android/Manifest.permission#READ_SMS
- Telephony provider contracts: https://developer.android.com/reference/android/provider/Telephony ; https://developer.android.com/reference/android/provider/Telephony.Mms.Part
- MMS part and address URI behavior depends on provider implementation. The compatibility paths require tests on each OEM. SMS timestamps normally use milliseconds; MMS timestamps normally use seconds. Retain raw values.
- Android 17 OTP restrictions apply even to apps holding SMS permissions in relevant cases. Respect filtering; do not attempt to override it: https://developer.android.com/about/versions/17/behavior-changes-all ; https://developer.android.com/about/versions/17/behavior-changes-17
- SyncTech documents its XML fields, restricted RCS records and Android 17 conversation gaps: https://www.synctech.com.au/sms-backup-restore/fields-in-xml-backup-files/ ; https://www.synctech.com.au/faqs/why-are-some-messages-missing-from-the-backup/
- Samsung RCS duplication is documented: https://www.synctech.com.au/faqs/messages-duplicated-samsung/
- SAF supports local and remote providers. This implementation asks for local-only and accepts only standard local Android storage authorities; some OEM providers will be rejected intentionally: https://developer.android.com/training/data-storage/shared/documents-files
- No independent proof that another app's internal implementation is identical. This is a clean-room implementation based on documented public interfaces.

