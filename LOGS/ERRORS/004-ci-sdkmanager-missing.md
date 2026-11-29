# CI SDK setup failure — 2026-11-29

Observed at commit 9efdfc3208b2e7fe97f0bd7853722dd5b2d06586.
GitHub Actions run 46307571591, job 141486326621.
Runner: ubuntu-latest resolved to Ubuntu 26.04.1; Temurin 17 and Gradle 9.3.1 provisioned successfully.
Reproduce: initial PR workflow, SDK step, sdkmanager "platforms;android-37" "build-tools;36.0.0".
Actual error: sdkmanager: command not found (exit 127).
Impact: compile, lint, desktop tests and artifact upload were skipped.
Correction: pin Ubuntu 24.04 and provision Android command-line tools explicitly with android-actions/setup-android@v3. Separate desktop tests into an independent job; install Tkinter for that job.
Retest: new workflow triggered by branch update; outcome not yet verified at time of this entry.
Run: https://github.com/Neverklear/Mobile-Forensic-Recovery/actions/runs/46307571591
