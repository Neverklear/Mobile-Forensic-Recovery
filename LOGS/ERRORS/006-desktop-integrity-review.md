# Desktop static review — 2026-11-29

Identified by inspection, not reproduced against customer data:
- Reopening the path for the whole-archive hash after reading entries could bind the displayed hash to a different file. Use one open file handle, hash before and after, compare optionally with the external custody hash.
- A self-consistent manifest could contain orphan MMS child entries or absent attachment links. Validate each parent and payload relationship.
- Malformed hash strings were not explicitly rejected. Validate hexadecimal SHA-256.
- GUI verification blocked the event loop; run verification in a worker, marshal results back via a queue and cap preview at 500 records. Reports still include all records.
- Missing direction and search controls: added direction labels, message/participant search and exact thread filter.
- Added synthetic regression cases for external hash, orphan attachment, valid MMS payload, direction and timestamps. Tests pending CI at time of commit.
