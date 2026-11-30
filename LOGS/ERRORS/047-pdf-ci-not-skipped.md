# 047 — PDF CI validation
2026-11-30: Desktop synthetic suite reported 55 tests with one skipped because the runner did not have ReportLab. Added python3-reportlab to the existing Ubuntu desktop apt setup so the synthetic PDF test renders actual %PDF bytes and non-overwrite checks execute. Does not affect the Android APK or local Windows toolchain. Follow-up CI confirmation required.
