# 2026-11-30 — case provenance / stale stage correction

Static finding: initial logical ZIP manifest lacked the operator's case reference and a timestamp for the in-app authorization acknowledgment, making subsequent case association ambiguous. Added case ID validation and a timestamp in the manifest; it is device-provided and cannot prove authorization or clock accuracy. Added pure JVM JUnit regression tests, invoked in CI and local PowerShell build.

Static privacy finding: failed/process-killed exports could leave temporary ZIPs in private application cache; deleteOnExit is not reliable across Android process death. On fresh app launch, remove only app-owned acquisition-*.zip temporary files older than 72 hours. Never touch external exported files or SMS/MMS provider. This is ordinary file deletion, not secure flash erasure. Compile, unit and physical device tests pending.
