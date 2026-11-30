# 2026-11-30 — report memory/custody audit

Static issue: HTML reports were built as a huge string and written synchronously on Tk's UI thread; large histories could block the graphical interface. Implemented streaming row fragments on a worker thread with source ZIP SHA-256 verification before and after writing, exclusive output file creation and output digest. Added regression tests for tampering, escaping, output digest and no overwrite.

USB handoff initially returned only the verified ZIP. Added exclusive local JSON transfer sidecar with workstation clock, selected ADB serial and source path, whole-file SHA-256 and verification state. Sidecar is not signed and does not prove identity or admissibility. Physical Windows filesystem and device tests pending.
