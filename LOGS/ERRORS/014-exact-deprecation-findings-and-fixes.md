# Verified Java / Gradle deprecation warnings — 2026-11-30

Reproducible evidence: GitHub Actions run 46436772271, build job 141910749869 at diagnostic commit f1e77f409f05e489a2b281eb79bb5b87996531ff. Build succeeded with -Xlint:deprecation and --warning-mode all.

1. Java: MainActivity.java:35 [deprecation] android.view.WindowInsets.getSystemWindowInsets() is deprecated. Exact triggering line: android.graphics.Insets bars = i.getSystemWindowInsets(). Correction uses AndroidX ViewCompat.setOnApplyWindowInsetsListener and WindowInsetsCompat.Type.systemBars() with stable androidx.core:core:1.19.1, supporting API 29+; preserves system bar padding without deprecated platform calls. Source: https://developer.android.com/reference/androidx/core/view/WindowInsetsCompat
2. Gradle: app/build.gradle:3 used Gradle-specific Groovy space assignment (namespace '...'), scheduled for removal in Gradle 10. Correction converts namespace, compileSdk, defaultConfig and compileOptions values, and release minifyEnabled to explicit assignments. Source: https://docs.gradle.org/9.3.1/userguide/upgrading_version_8.html#groovy_space_assignment_syntax

The diagnostic build also emitted Android SDK Manager CLI deprecation (upstream tool migration) and GitHub Actions Node.js 20 deprecation from third-party actions. These are separate tooling notices, not Java / Gradle-10 warnings; not concealed or claimed fixed.

Previous commit 28bb35b3242392cff8cb1da87282973b2a6d720a independently migrated deprecated-style Activity request codes to AndroidX Activity Result APIs even though javac only flagged window insets. This follow-up addresses the exact compiler warning. CI compilation, verification, lint and device UI retest pending for this revision.

## Verified outcome — 2026-11-30
Run 46437513452 (job 141913359832) at commit 16085d7645c83d4124469b0ab7e2de8f2a04a357: BUILD SUCCESSFUL in 1m 32s, javac deprecation warning absent, Gradle Groovy assignment warning absent and no Gradle 10 deprecation summary. APK v2 signature verification passed. Digest: 5ed46f75fb69a28ce6176cfb9c4971ec233e4d960a62568767fdb9544e9aa400. Desktop 17/17 synthetic tests passed (job 141913359025). Artifact upload still failed due GitHub quota. Added -Werror/--warning-mode fail guards in next commit, retest pending.
