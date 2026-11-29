# Desktop static review — 2026-11-29

Inspection: previous GUI limited preview to first 500 matching records with no way to page further; filtered report used current un-applied input fields rather than displayed filter state; fractional/boolean timestamp values could be coerced to integers; external digest matching was not distinguished from internal consistency in the report.

Correction: page navigation with 100 records per page, applied filter state shared by preview/report, strict integral raw timestamps, and explicit external digest match status. Added verification-only CLI output and four synthetic regression cases. No direct Android acquisition changes. Retests pending. These are source-review findings, not confirmed device failures.
