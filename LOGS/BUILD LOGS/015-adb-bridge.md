# 2026-11-30 — desktop USB bridge

Added a defensive ADB source-ZIP-only handoff and connected it to the desktop Tk interface. Device enumeration, explicit consent, trusted selected serial, source file path, hash comparison and verified ZIP structure are required. Added tests; no external app data access is attempted. Verify and GUI tests in CI pending. Android SDK and release configuration unchanged.
