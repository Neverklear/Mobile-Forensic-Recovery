# 028 — Save As dialog displayed phone MTP Downloads (2026-11-30)

On a Pixel 10 Pro XL USB acquisition, the technician selected a specific Neverklear ZIP from the newly added ADB export dropdown and clicked Pull & verify ZIP. Windows Save As opened inside This PC > Pixel > Internal shared storage > Download. This was a second **destination** selector, not the source selector, and risked confusion or accidentally trying to save a PC copy back to the phone.

Fix: derive workstation output filename from the validated, selected timestamped phone path. Display a read-only workstation folder in the USB panel, using Windows LocalAppData/Neverklear/ForensicImports as the convenience default and an explicit Choose PC case folder button. Never use the MTP location as the automatic destination. Auto-create the default folder only when a transfer is requested; a custom folder must already exist. Refuse existing archive or transfer sidecar without overwrite. Report verified local path on success; retain source and workstation SHA-256 verification and sidecar. No need to rebuild the Android application. Added pure mocked directory/path tests.

Trade-off: LocalAppData is not encrypted by this application. Operators must use secure storage policies for sensitive customer cases. This fix is desktop-only, and physical Windows UI/Pixel transfer still requires testing.
