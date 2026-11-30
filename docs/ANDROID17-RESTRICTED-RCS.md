# Android 17 restricted RCS access via ADB: direct Neverklear provider acquisition

## Confirmed AOSP behavior (Android 17)
The Android 17 TelephonyProvider's `ProviderUtil.canReadRestrictedMessages` checks AppOpsManager.OP_READ_RESTRICTED_MESSAGES. Google Messages can store end-to-end encrypted RCS records as restricted MMS-like rows; normal third-party READ_SMS may silently omit them. ADB with owner authorization can explicitly allow the operation for the existing Neverklear app, without root, making Neverklear the default SMS app, or changing how Google Messages sends/receives messages.

Source: https://android.googlesource.com/platform/packages/providers/TelephonyProvider/+/refs/tags/android-17.0.0_r1/src/com/android/providers/telephony/ProviderUtil.java

Independent field issue: https://github.com/tmo1/sms-ie/issues/374 — Android 17 encrypted RCS messages hidden from SMS I/E unless default SMS app or `appops set <package> READ_RESTRICTED_MESSAGES allow`. User confirmed retrieved messages after explicit ADB grant. Android 16 support is OEM/build-dependent.

## Neverklear workflow

1. Authorized USB debugging + existing debug Neverklear companion with SMS and optional Contacts permission and trusted USB switch.
2. Click **Load conversations and contacts**. For supported Android builds, the desktop checks the restricted-message operation over ADB. The custodian explicitly approves a one-time read-access grant in the Neverklear desktop dialog. ADB sets `READ_RESTRICTED_MESSAGES allow` for package `com.neverklear.mobileforensics`. The app checks success before loading.
3. The **existing** USB Telephony provider catalog reads accessible SMS and MMS-like records. Selected threads are exported via the already-running native Android Exporter and hashed to the PC case folder. The PDF is a derived copy with original ZIP hash.
4. The desktop allows a separate explicit **Revoke access** action, which restores the OS default AppOp. It never changes the default SMS role, never sends messages, and never changes Google Messages settings.

## Evidence caveats

- This grant increases visibility of restricted records stored in TelephonyProvider; it does **not** unlock arbitrary private Google Messages databases, directly decrypt encrypted network traffic, or establish full message history.
- Platform/OEM behavior may differ. Check RCS contacts against Google Messages on the owner's phone. A visible message absent from the export must be recorded as an acquisition limitation.
- Android's MMS provider is reused for some RCS records. Unless the provider supplies and we validate explicit per-record transport metadata, the viewer must call those messages **MMS/RCS provider records**, not assert every record is MMS or confirm every record is RCS.
- The AppOp grant can survive app/ADB disconnection. Revoke after each investigation if required by custody policy. Forensically, the on-device permission change is a **documented acquisition state change**, not a noninvasive image. The workstation capture should record when the grant happened and its current status.
- The one-time privileged change requires explicit operator approval; Neverklear must not enable it automatically or conceal it in a default checkbox.
