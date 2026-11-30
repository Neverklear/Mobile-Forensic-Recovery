# 023 — JDK 17 Windows preflight false negative
Date: 2026-11-30

Technician workstation selected JDK 17 and Java printed: openjdk 17.0.21.1 2026-11-17.
That version matches the regex but the build script falsely rejected it.
Possible cause: PowerShell Select-Object -First 1 can terminate Java stdout before the process exits, causing nonzero LASTEXITCODE; previous code merged the exit-code and version conditions.
The original native exit code was not logged, so the root cause is not conclusively demonstrated.

Correction: collect all native Java --version output before inspecting LASTEXITCODE and distinguish command failure from wrong JDK major version.
Keep SDK 37, Gradle 9.3.1, JDK 17 and side-by-side installation. Workstation retest required; Linux CI does not exercise this PowerShell branch.
