# External RCS interchange importer (alpha v1)

**Not an RCS extractor.** This is a read-only import of messages already obtained through a separately authorized and documented source. The importer cannot fetch Google Messages' private RCS database and cannot attest that third-party data is genuine, complete or even RCS.

Up to 50 MiB / 20,000 records per JSON file. UTF-8, explicit UTC timestamps. Optional independently recorded entire-file SHA-256 checked before parsing; original file is never modified. The provided source provenance is treated as a CLAIM.

Example synthetic JSON:

```json
{
 "schema":"neverklear.rcs.interchange.v1",
 "provenance":{
  "method":"authorized_manual_export",
  "source_tool":"Documented independent extraction tool",
  "source_description":"How, when and under what permission it was acquired",
  "acquired_utc":"2026-11-30T16:00:00Z"
 },
 "messages":[{
  "message_id":"synthetic-msg-1","conversation_id":"synthetic-thread-1",
  "timestamp_utc":"2026-11-30T16:00:01Z",
  "sender":"+15550001111","participants":["+15550002222"],
  "direction":"incoming","event":"message","text":"Synthetic example",
  "attachments":[{"filename":"photo.png","mime_type":"image/png",
    "sha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"}]
 }]
}
```

`provenance.method` is either `authorized_manual_export` or `managed_enterprise_archive`. `event` is `message`, `edit`, `delete`, or `reaction`; direction is `incoming`, `outgoing`, or `unknown`. Attachments are metadata only, and their SHA-256 values remain unverified claims. Source tool adapters for real vendor formats are not yet implemented. Do not manufacture a document purporting to be from Google Messages; populate the provenance fields with the true documented source.

Google's official RCS archival mechanism (https://developer.android.com/work/dpc/rcs-messages-archival) requires fully managed Android Enterprise, Google Messages as default, and EMM managed configuration `messages_archival`. It delivers forward message events to an authorized archiver foreground service and is not a historical consumer-Pixel export API. A fully managed enterprise capture agent is a separate unvalidated milestone, not available on this current personal Pixel.
