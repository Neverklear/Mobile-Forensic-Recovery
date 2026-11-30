# 016 — Full audit: emulator and archive integrity

Date: 2026-11-30. Confirmed run 46316970527: nine of nine jobs reached AVD startup, then hung at the device hardware profile prompt and timed out; emulator logs displayed unknown AVD smoke. Fix explicitly sets pixel_6 profile, adds AVD existence assertion and a 90-second creation timeout. These have not yet been validated by a successful run.

Static security findings: hostile ZIP input previously lacked decompression-ratio defenses; viewer accepted a ZIP entry named sms even when embedded JSON declared source=mms. Added checks and two synthetic regression tests. Correctness on real evidence remains unverified.
