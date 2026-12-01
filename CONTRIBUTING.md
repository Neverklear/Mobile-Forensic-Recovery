# Contributing

Contribute focused changes with synthetic test data only. Never open a PR
containing live SMS/MMS, real photos, contacts, signing material, serial
numbers, or identifying case details.

Run before submitting:

    python -m unittest discover -s desktop -p "test_*.py"
    gradle --no-daemon :app:assembleDebug :app:lintDebug :app:testDebugUnitTest

For Android USB changes also test a NON-debuggable signed APK on a consenting
physical phone. A green emulator startup test or debug build is not sufficient.
Document source provider and OS version, message/attachment scope, hashes,
permission failures and regression test results.

Keep original ZIP content and SHA-256 integrity checks unmodified. Avoid
overstating RCS availability, data completeness or court admissibility.

Viewing public source does not itself grant reuse or distribution rights.
Neverklear has not yet selected a general open-source licence. Please contact
the copyright holder before submitting code intended for redistribution.
