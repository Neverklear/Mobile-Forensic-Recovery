# Explicit Google Messages for web visible-conversation capture (ALPHA)

This method addresses a different device situation than Android Enterprise RCS archival: an owner may **pair their own Android device with Google Messages for web**, view a particular conversation, and save messages that have actually rendered in that browser. This is not a protected-device extractor, Google API, encryption bypass or full historical RCS database export. Google documents the pairing procedure at https://support.google.com/messages/answer/7611075 .

## How to use in a lab
1. In Chrome or Edge, pair the device with https://messages.google.com/web as the owner. Follow Google's normal account/device consent prompts. Do not use shared/public browser profiles; unpair when finished.
2. Open **one authorized conversation** in Messages for web. Scroll back manually if older history is needed, understanding that the browser may not load the whole thread.
3. Open DevTools Console (F12). Inspect `desktop/rcs_web_capture.js` in this repository and paste its complete source in the Console. It does not contact a third-party server.
4. Run `NeverklearCaptureVisible({days:7})` or `NeverklearCaptureVisible({days:0})` to download a JSON of the currently rendered, timestamped conversation messages. `days` filters the currently loaded DOM; it does **not** request historical data beyond what is rendered.
5. Open the JSON in the Neverklear desktop viewer using **Import external RCS JSON**. Review timestamps and body against the phone before using a derived report. Record who paired the browser, the machine, browser profile, scope, omissions and unpairing.

Output uses `neverklear.rcs.interchange.v1` with source provenance noting browser capture. Source message transport is not independently established: Google Messages web can show **SMS, MMS and RCS**. Hence the importer marks it 'externally asserted RCS' and cannot distinguish true RCS from fallback. It does not download attachments: media content is represented as descriptive placeholders. Reactions, edits/deletions, read receipts, rich replies, hidden history and unsupported browser-language date labels may be missing. English UI timestamps are expected. Unparseable timestamps are *omitted and counted*, not replaced with fabricated message dates. A changed Google Messages DOM may cause a short or empty capture.

**Privacy:** Scripts run on a page containing personal conversations. Never paste third-party code you have not inspected. This script reads the active rendered page only, contains no fetch/XMLHttpRequest/network calls, never reads cookies or Google account credentials, and downloads a local JSON. Protect the unencrypted result and never commit it to GitHub.

The enterprise RCS archival API (https://developer.android.com/work/dpc/rcs-messages-archival) is a different, managed-device, prospective message-event mechanism. Neither route proves forensic completeness, and neither changes the current SMS/MMS-only device exporter.
