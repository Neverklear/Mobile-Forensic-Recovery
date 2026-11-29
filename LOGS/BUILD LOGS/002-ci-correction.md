# 2026-11-29 — initial CI result and review corrections

- Initial commit 9efdfc3208b2e7fe97f0bd7853722dd5b2d06586 was pushed to development/logical-export.
- Draft PR #1 created. GitHub reported 17 new files and 669 added lines.
- CI run 46307571591 failed before compilation because sdkmanager was absent. JDK and Gradle setup succeeded. See ERRORS/004-ci-sdkmanager-missing.md.
- Corrected CI environment and made desktop test job independent.
- Static review: indexed MMS child entries to avoid repeated full archive scans, imposed a metadata memory budget, and changed runtime failures during an open ZIP stream into fatal I/O failures. These changes are not runtime-validated.
- Outstanding: full Android build, lint, device tests, signing, large-history stress tests, desktop UI rendering, and independent forensic validation.
