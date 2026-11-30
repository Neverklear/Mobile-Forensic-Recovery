# Paired-browser capture of historical Google Messages chats (alpha)

**Scope:** Google Messages for web can display conversation history belonging to a normally paired owner's phone, including conversations that use RCS. Unlike the Android READ_SMS/MMS provider, it is not confined to SMS/MMS records. However, the browser also displays SMS/MMS, and the web UI does **not attest which protocol each message used**. These records are labeled "Google Messages web, source transport unverified", not "RCS confirmed" or "device database extracted".

## Desktop workflow

Open the Neverklear desktop software; set case ID, dates and message options. Click **Open paired Messages web**. The first time for that case, pair using Google's normal on-screen account or QR prompts. Select the desired chat in that browser. Click **Capture open web conversation** in Neverklear. The app uses Playwright with your locally installed Edge or Chrome to read *only that selected web conversation* and load older messages using Google's normal "Load more" control until it passes the requested start date, hits a paging limit, or stops receiving older batches. It then saves a new JSON file in the PC case folder, verifies its SHA-256, opens the transcript and enables the PDF report button. Repeat capture for other desired conversations without pairing again while the session is active.

The paired browser uses a **separate, persistent per-case profile** at the OS user's local app-data location under `Neverklear/WebPairing/<case-reference>`. This contains Google Messages synced chat caches, possible account/session cookies, and other sensitive data. Protect it; unpair from Google Messages when finished and use an approved secure-storage retention policy. No login information, Google credentials, cookie values, or browser profile is copied into the evidence JSON or GitHub. The capture script performs no network requests itself; the legitimate Google web client necessarily syncs messages with the phone.

## Evidence and limitations

- Original bytes: `neverklear-web-visible-<random>.json`, with the recorded conversation label, individual UTC timestamps, message text/direction, original available aria-label observations, undated message observations, source method, local time zone, exact counts, paging attempts, end reason, and SHA-256.
- A source date window controls pagination and included dated messages. Exact From/Through dates in the desktop UI are honored, as are last-7/30/90/365 presets. An unset start covers all browser-reachable loaded history, but is capped at 80 load-more actions by default. This is *not completeness verification*.
- Missing/undated messages are separately recorded as unparsed observations; they are not inserted into a falsely dated PDF.
- Photo/video/audio bytes, reactions, edits, deletions, unsynced messages, inaccessible/older browser history and unsupported locale-specific timestamps may be absent. Media appearances have placeholder text.
- This is a **live, mutable browser rendering** of account-visible data, not a forensic image, tamper-proof source signature, or independent authentication of participant identity or transport protocol.
- A paired consumer account may display no messages, may require reconnecting, or may be blocked from pairing by account/device policies. Never alter phone messaging defaults, clear app data or reset the device to attempt capture.

## Dependencies and testing

`desktop/requirements.txt` installs Python Playwright; the system must already have Microsoft Edge or Google Chrome. We have synthetic checks for the source format, hashing, input bounds, and normalized import. An actual paired Pixel test is required to validate Google's changing browser DOM and to compare every material transcript with Google Messages on the phone.

Source references: https://support.google.com/messages/answer/7611075 (Google pairing); https://developer.android.com/work/dpc/rcs-messages-archival (separate managed-device forward-only API); https://github.com/s0meguy1/messages-takeout (MIT research reference regarding web DOM pagination). Never represent this feature as enterprise archival or a full encrypted RCS database export.
