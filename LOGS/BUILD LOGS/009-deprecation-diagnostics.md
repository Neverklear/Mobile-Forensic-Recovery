# Diagnostic instrumentation — 2026-11-30

User's local Windows build (Gradle 9.3.1, JDK 17, SDK API 37.0) completed 43 tasks successfully but printed a generic javac deprecated-API note for MainActivity and a generic Gradle 10 incompatibility message. Neither identified source lines. Added Java compiler -Xlint:deprecation and Gradle --warning-mode all in local build script and CI; preserving the API 37 toolchain and existing behavior. Await CI detailed warnings before migrating APIs or identifying plugin deprecations.

Prior CI (46316970517) succeeded, but default warning aggregation did not reveal exact ownership. No warnings suppressed or Gradle versions changed.
