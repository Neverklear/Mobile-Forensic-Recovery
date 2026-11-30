# 2026-11-30 — repository privacy hardening

Static finding: .gitignore did not exclude transfer sidecars, derived HTML/CSV, some phone XML backups, databases, PKCS#12 keys and environment secrets, risking accidental public exposure. Added targeted ignore patterns and a GitHub Actions tracked-file guard. No customer data was introduced or inspected. Gate is a path-based defense, not a full secret-content scanner; existing and future commits require human review.
