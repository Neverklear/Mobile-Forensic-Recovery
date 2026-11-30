# 048 — Windows "fileno" error during direct USB catalog pull
Date: 2026-11-30

Live Pixel 10 Pro XL test: the one-window desktop app connects to authorized ADB device but "Load conversations and contacts" raised `fileno`. Root cause: desktop/usb_bridge.py::catalog constructed `io.BytesIO` and passed it to `private_file`, which starts `subprocess.Popen(stdout=destination)`. BytesIO has no OS file descriptor and Popen requires fileno. The Android bridge was reached; the fault occurs before copying any catalog bytes, not an Android permission denial.

Correction: use an OS-backed `tempfile.TemporaryFile(mode="w+b")` as the Popen stdout sink, verify max 8 MiB and whole-file SHA-256 before JSON parsing, and automatically close/delete the temporary file on completion/error. No raw conversation metadata saved to workstation case folder before the existing separately verified catalog output. Added full default-path regression tests that assert the stdout target exposes fileno and hash mismatches are rejected; preexisting injected test reader is retained. Desktop-only correction; no APK reinstall required. Hardware retest still required.
