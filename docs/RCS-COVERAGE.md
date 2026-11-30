# RCS, iPhone and SMS/MMS coverage — 2026-11-30

## Verified Pixel 10 Pro XL lab observation
Android 17 / API 37. Seven-day logical export requested both SMS/MMS and excluded MMS media. Manifest reported 4 SMS, 99 MMS, 138 parts, 556 address rows, 20 deliberately omitted binary payloads and no source warnings. The viewer verified the ZIP/phone USB transfer. This is a **selected seven-day provider subset**, not a complete history.

The exported sample predominantly shows multi-recipient MMS. There is no positive evidence that the missing one-to-one messages are deleted; the most important possibility is that they are RCS in Google Messages, which standard SMS/MMS provider queries do not guarantee to include.

## Current supported acquisition
The application queries the public Android Telephony SMS and MMS ContentProviders with explicit user permission, optionally narrowed by timestamp and thread ID. It does not access Google Messages private databases, bypass Android protections, alter the default messaging app, intercept notifications or import RCS-only history. Some Android implementations may make subsets of RCS-associated records visible through permitted messaging interfaces; never infer protocol identity or RCS completeness from message text alone.

Android→iPhone communication on supported carrier/OS can be RCS (not necessarily exported here) or SMS/MMS fallback (potentially exported). iMessage-only chats are not in scope on an Android phone.

Android enterprise has a specialized managed Google Messages RCS archival workflow for enrolled devices; that is not this ordinary consumer READ_SMS acquisition app. Enabling notification listeners, changing SMS default role or rooting a customer's device simply to extract data is out of scope.

## Independent validation tasks
- Compare one known direct Google Messages RCS thread with local provider thread index and per-thread export.
- Compare one known SMS-only direct thread, one MMS group thread and one iPhone→Android chat whose protocol is confirmed in Google Messages.
- Record date/time, transport indicator visible in Google Messages, raw provider thread ID and any missing records without exposing message bodies.
- If RCS history is needed, evaluate user-controlled official export/migration workflows or managed archival mechanisms with their provenance limitations. Do not claim support without test evidence.

Official references:
- https://developer.android.com/reference/android/provider/Telephony.Threads
- https://developer.android.com/reference/android/provider/ContactsContract.PhoneLookup
- https://developer.android.com/work/dpc/rcs-messages-archival
- https://support.google.com/messages/answer/9487020
- https://support.apple.com/en-ie/104972
