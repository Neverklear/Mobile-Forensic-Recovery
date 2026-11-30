# Requires Android SDK Platform 37, Build Tools 36.0.0, Gradle 9.3.1 and JDK 17.
# Prefer the dedicated Neverklear toolchain without altering the workstation's default tools.
$ErrorActionPreference = 'Stop'
$originalJavaHome = $env:JAVA_HOME
$originalGradleHome = $env:GRADLE_HOME
$originalPath = $env:Path
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    $toolsRoot = Join-Path $env:LOCALAPPDATA 'Neverklear\Development'
    $preferredJdk = Join-Path $toolsRoot 'jdk-17'
    $preferredGradle = Join-Path $toolsRoot 'gradle-9.3.1\bin\gradle.bat'

    if (Test-Path (Join-Path $preferredJdk 'bin\java.exe')) {
        $javaHome = $preferredJdk
    } elseif ($env:JAVA_HOME -and (Test-Path (Join-Path $env:JAVA_HOME 'bin\java.exe'))) {
        $javaHome = $env:JAVA_HOME
    } else {
        throw "JDK 17 is missing. Install it into $preferredJdk or configure JAVA_HOME."
    }
    $env:JAVA_HOME = $javaHome
    $env:Path = "$(Join-Path $javaHome 'bin');$originalPath"
    $javaExe = Join-Path $javaHome 'bin\java.exe'
    # Consume all native output: Select-Object -First 1 may close the pipe early.
    $javaVersionLines = @(& $javaExe --version)
    $javaExitCode = $LASTEXITCODE
    $javaVersion = if ($javaVersionLines.Count -gt 0) {
        ([string]$javaVersionLines[0]).Trim()
    } else {
        ''
    }
    if ($javaExitCode -ne 0) {
        throw "Java version command failed (exit code $javaExitCode): $javaExe"
    }
    if ($javaVersion -notmatch '^(?:openjdk|java)\s+17(?:\.|\s|$)') {
        throw "This project requires JDK 17, but $javaExe reported: $javaVersion"
    }

    if (Test-Path $preferredGradle) {
        $gradleExe = $preferredGradle
    } else {
        $command = Get-Command gradle -ErrorAction SilentlyContinue
        if (-not $command) {
            throw "Gradle 9.3.1 is missing. Install it into $(Split-Path -Parent (Split-Path -Parent $preferredGradle))."
        }
        $gradleExe = $command.Source
    }
    $gradleVersion = & $gradleExe --version | Out-String
    if ($LASTEXITCODE -ne 0 -or $gradleVersion -notmatch '(?m)^Gradle\s+9\.3\.1\s*$') {
        throw "This project requires Gradle 9.3.1. Found a different version at $gradleExe. Do not change the global Gradle 8.13 installation used by the games."
    }
    Write-Host "Java selected: $javaExe"
    Write-Host "Gradle selected: $gradleExe"
    Write-Host $javaVersion
    Write-Host ($gradleVersion.Trim())

    $sdk = $env:ANDROID_HOME
    if (-not $sdk) { $sdk = $env:ANDROID_SDK_ROOT }
    if (-not $sdk) { $sdk = Join-Path $env:LOCALAPPDATA 'Android\Sdk' }
    if (-not (Test-Path $sdk)) { throw "Android SDK not found at $sdk." }
    $platform = @('android-37.0','android-37') | Where-Object {
        Test-Path (Join-Path $sdk "platforms\$_\android.jar")
    }
    if (-not $platform) { throw 'Install Android SDK Platform 37.0 in SDK Manager.' }
    $signer = Join-Path $sdk 'build-tools\36.0.0\apksigner.bat'
    if (-not (Test-Path $signer)) { throw 'Install SDK Build Tools 36.0.0.' }

    # Never allow an older debug APK to masquerade as a successful new build.
    $apk = Join-Path (Get-Location).Path 'app\build\outputs\apk\debug\app-debug.apk'
    if (Test-Path $apk) {
        Write-Host "Removing stale debug APK before rebuild: $apk"
        Remove-Item -LiteralPath $apk -Force -ErrorAction Stop
    }
    & $gradleExe --no-daemon --warning-mode fail :app:assembleDebug :app:lintDebug :app:testDebugUnitTest
    if ($LASTEXITCODE -ne 0) { throw 'Android compilation, lint, or tests failed. No APK should be installed.' }
    if (-not (Test-Path $apk)) { throw 'Expected newly built debug APK not found.' }

    & $signer verify --verbose $apk
    if ($LASTEXITCODE -ne 0) { throw 'APK signature verification failed.' }
    Get-FileHash -Path $apk -Algorithm SHA256 | Format-List
    Write-Host "Verified debug test APK: $apk"
    Write-Warning 'Experimental debug APK; use a synthetic test device or authorized synthetic test data only.'
} finally {
    $env:JAVA_HOME = $originalJavaHome
    $env:GRADLE_HOME = $originalGradleHome
    $env:Path = $originalPath
    Pop-Location
}
