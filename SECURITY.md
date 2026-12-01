# Security policy

Neverklear Mobile Forensic Recovery handles sensitive private SMS/MMS, contact
names, media, and device identifiers. Treat all extracted files as protected
personal evidence.

Report vulnerabilities through https://www.neverklear.tech and request a
private disclosure channel. Do NOT paste real customer messages, photos,
serial numbers, case files, credentials or signing keys into public issues.

## Required safeguards

- Never commit real acquired evidence, case ZIPs, contacts, local metadata,
  signing keystores, or customer screenshots.
- Keep signing keys outside Git and back them up securely. Updates require
  the same APK signing key.
- Use encrypted, access-controlled storage for plaintext evidence exports.
- The exported USB provider requires Android DUMP permission, shell UID, SMS
  permission and the in-app USB trust switch. No arbitrary app access.
- USB debugging and debug-signed APKs are technician-only risk surfaces.
- SHA-256 establishes byte integrity but not completeness, authorship, GPS
  authenticity or legal admissibility.
- Use test phones and synthetic evidence for issue reproduction.

## Support status

The non-debuggable sideload transfer is implemented and has passed compilation;
a physical-device release-mode transfer test is still REQUIRED before
distributing signed APKs. See docs/PUBLIC_RELEASE.md.

Use only with device-owner authorization and applicable law.
