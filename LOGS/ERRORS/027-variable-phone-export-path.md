# 027 — Variable timestamped phone ZIP paths

Reported Windows MTP path: This PC\\Pixel 10 Pro XL\\Internal shared storage\\Download\\neverklear-evidence-1796056188519.zip. Previously the desktop viewer defaulted to a non-existent static filename: /sdcard/Download/neverklear-evidence.zip.

Correction: only list neverklear-evidence-<13-20-digit-timestamp>.zip in phone Download/Documents folders over authorized ADB using restricted find commands. Display newest-first paths in a readonly combobox. The exact selection and explicit per-transfer authorization are still mandatory. No automatic picking, pulling, app permissions, deletion, recursion into other directories or file-content reads. Fresh mock discovery tests cover numeric matching, path order, optional missing Documents, wrong serial, and error states. Physical Pixel verification pending.

Users may still open a local ZIP manually. Whole-file SHA-256 still generated and verified during USB handoff and independently recorded SHA-256 may be supplied optionally.
