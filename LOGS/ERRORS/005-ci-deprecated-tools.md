# CI deprecated SDK package — 2026-11-29

Observed in run 46307674240 at 378fc2d5969af17675962d18f856e147f7c5031e. The Android setup action successfully located sdkmanager and accepted SDK licenses, then called sdkmanager tools, which returned "Warning: Failed to find package 'tools'" and exit code 1. Compile/lint/upload skipped. Independent desktop job passed its two synthetic tests.

Cause: upstream setup-android v3 defaults include a retired SDK package. See https://github.com/android-actions/setup-android/issues/537 and https://github.com/android-actions/setup-android/blob/main/README.md.

Fix: specify packages: 'platform-tools' explicitly; keep the pinned SDK install step. Retest pending at time of commit.
