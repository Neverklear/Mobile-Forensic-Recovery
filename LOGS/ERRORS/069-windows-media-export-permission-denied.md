# Windows MMS export folder access denied — 2026-11-30

## Field report
After saving individual pictures/videos, the operator could export successfully but could not open the newly created folder in File Explorer until changing the folder's permissions manually.

## Root cause assessment
Both `desktop/media_export.py` and `desktop/case_package.py` created temporary output folders with `Path.mkdir(mode=0o700)` and renamed them into their final folders. Python 3.13+ specifically interprets `0o700` on Windows as a restrictive Windows ACL granting access only to the creating user and administrators. This can block Explorer running under a different token/security context; it is a likely cause, not a device-confirmed ACL trace.

## Fix
`desktop/export_permissions.py` centralizes folder creation. On Windows, call `Path.mkdir()` with no restrictive mode, so new media and court-package folders inherit the NTFS ACL of the user-selected destination. On POSIX use `mode=0o700` to retain owner-only evidence storage. The code does not invoke `icacls`, give Everyone access, change parent permissions, rewrite old evidence, or silently override Windows security policy.

## Scope and follow-up
The fix applies to **new exports only**. Previously generated folders are unchanged; use an authorized folder-owner/administrator account to repair existing ACLs if necessary. If the destination has restrictive inherited ACLs, or the export process is run under a different Windows account than Explorer, access may still be denied; inspect the owner/inheritance rather than automatically weakening security. Prefer running the program normally under the same Windows account used to browse the destination.

Synthetic tests check the Windows-mode call does not pass `0o700`, that POSIX continues to request `0o700`, and that folder creation refuses to overwrite an existing directory. Complete Windows Explorer validation is outstanding.

## Update
```powershell
git fetch origin
git switch development/logical-export
git pull --ff-only origin development/logical-export
python -m unittest discover -s .\desktop -p 'test_*.py'
.\Launch-Neverklear.cmd
```

No Android APK rebuild is required; only desktop files changed.
