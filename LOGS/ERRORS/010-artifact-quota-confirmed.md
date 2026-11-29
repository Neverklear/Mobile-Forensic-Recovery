# APK publication failure — 2026-11-29
Run 46313613226, build job 141505360020, source commit eff32c696ca0b4cd0d1011e2ca080b1ccc8c0700.
SDK installation, compilation, lint and APK signature verification succeeded. Build log: BUILD SUCCESSFUL in 1m 40s; v2 signature true, one signer. SHA-256 569b1b7460f008148f30f42a4faed9d33c05296fccae46958a74e048958a3d3d.
Publish debug APK failed: Failed to CreateArtifact: Artifact storage quota has been hit. Unable to upload any new artifacts. No downloadable artifact was confirmed.
Correction: separate publication status from compilation status in job summary, retain artifacts seven days going forward, add local build and signature verification script. Upload remains attempted and a warning is emitted on failure. No artifacts deleted, billing not changed. External quota still unresolved. Retest pending.
