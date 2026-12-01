# 070 — Android branded UI compilation review

## Field/build observation
Strict Android Gradle configuration enables `-Xlint:deprecation -Werror`. The first branded UI helper introduced use of deprecated `Window.setStatusBarColor`, `Window.setNavigationBarColor`, and the legacy `View.systemUiVisibility` flags. CI treated warnings as errors. A scoped `@SuppressWarnings("deprecation")` was applied only to the Android 10–17 compatibility method. The rest of the project's strict compiler rules remain active.

The first Android MainActivity restructuring also had two adjacent Java string literals in the explanatory note, without concatenation operators. CI reported `MainActivity.java:178: ')' expected`. Both string operators were corrected in a follow-up commit.

## What was and was not changed
Visual card layout, app icon, per-app theme colors and help navigation only. No changes to USB provider commands, SMS or MMS queries, RCS AppOp handling, evidence ZIP format, manifests, SHA-256, permission prompts, consent logic, backup controls, or request validation.

## Regression requirements
- Android compile + lint + unit-test jobs need to complete on the current branch SHA, not just a previous commit.
- Desktop tests now also run a virtual-display Tk UI smoke test: starts the actual application without ADB, visits each tab and cycles Clean, Matrix and Cherry Blossom, then reports a success marker.
- Physical Android test on supported devices remains required to confirm widget contrast, scrolling, keyboard, dark system bar behavior and whether Android browsers can open the Help website.

## Notes
Theme preference is stored separately from forensic case data. Switching theme is refused while collection/catalog scanning is running. Help uses external browser via `ACTION_VIEW` and does not request app internet access.
