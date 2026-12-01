# Build a non-debuggable, signed APK for local sideload distribution.
# Never commit the keystore or pass signing passwords as command arguments.
[CmdletBinding()]
param(
    [string]$KeystorePath = "",
    [string]$KeyAlias = "neverklear-mobile",
    [switch]$CreateKey
)
$ErrorActionPreference = "Stop"
$root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
if (-not $env:LOCALAPPDATA) { throw "LOCALAPPDATA not available; run this on Windows." }
if (-not $KeystorePath) {
    $KeystorePath = Join-Path $env:LOCALAPPDATA "Neverklear\Signing\mobile-forensics-release.jks"
}
Push-Location $root
$oldJava = $env:JAVA_HOME
$oldPath = $env:Path
try {
    $toolRoot = Join-Path $env:LOCALAPPDATA "Neverklear\Development"
    $preferredJdk = Join-Path $toolRoot "jdk-17"
    if (Test-Path (Join-Path $preferredJdk "bin\java.exe")) {
        $env:JAVA_HOME = $preferredJdk
    }
    if (-not $env:JAVA_HOME -or -not (Test-Path (Join-Path $env:JAVA_HOME "bin\java.exe"))) {
        throw "JDK 17 required. Configure JAVA_HOME or install Neverklear\Development\jdk-17."
    }
    $env:Path = (Join-Path $env:JAVA_HOME "bin") + ";" + $oldPath
    # Java 17 --version writes to stdout; PowerShell 5 treats -version
    # stderr as a terminating NativeCommandError under Stop preferences.
    $javaVersion = & (Join-Path $env:JAVA_HOME "bin\java.exe") --version | Out-String
    if ($javaVersion -notmatch '(?m)^(?:openjdk|java) 17\.') {
        throw "JDK 17 is required. Found: $javaVersion"
    }
    $preferredGradle = Join-Path $toolRoot "gradle-9.3.1\bin\gradle.bat"
    $gradleExe = if (Test-Path $preferredGradle) { $preferredGradle } else {
        (Get-Command gradle -ErrorAction Stop).Source
    }
    $gradleVersion = (& $gradleExe --version | Out-String)
    if ($LASTEXITCODE -ne 0 -or $gradleVersion -notmatch '(?m)^Gradle\s+9\.3\.1\s*$') {
        throw "Gradle 9.3.1 required."
    }
    $sdk = if ($env:ANDROID_HOME) { $env:ANDROID_HOME } elseif ($env:ANDROID_SDK_ROOT) {
        $env:ANDROID_SDK_ROOT
    } else { Join-Path $env:LOCALAPPDATA "Android\Sdk" }
    $tools = Join-Path $sdk "build-tools\36.0.0"
    $zipalign = Join-Path $tools "zipalign.exe"
    $apksigner = Join-Path $tools "apksigner.bat"
    foreach ($file in @($zipalign,$apksigner)) {
        if (-not (Test-Path $file)) { throw "Android Build Tools 36.0.0 missing: $file" }
    }
    $keytool = Join-Path $env:JAVA_HOME "bin\keytool.exe"
    if (-not (Test-Path $KeystorePath)) {
        if (-not $CreateKey) {
            throw "Signing keystore not found: $KeystorePath. First run with -CreateKey."
        }
        New-Item -ItemType Directory -Path (Split-Path $KeystorePath) -Force | Out-Null
        Write-Host "Creating a persistent RELEASE signing key. Back up this keystore securely."
        & $keytool -genkeypair -keystore $KeystorePath -storetype PKCS12 -alias $KeyAlias -keyalg RSA -keysize 3072 -validity 3650
        if ($LASTEXITCODE -ne 0) { throw "Signing key creation failed." }
    }
    $unsigned = Join-Path $root "app\build\outputs\apk\release\app-release-unsigned.apk"
    $outputDir = Join-Path $root "dist\android"
    New-Item -ItemType Directory -Force -Path $outputDir | Out-Null
    $aligned = Join-Path $outputDir "neverklear-aligned-unsigned.apk"
    $signed = Join-Path $outputDir "Neverklear-Mobile-Forensics-sideload.apk"
    foreach ($f in @($unsigned,$aligned,$signed)) {
        if (Test-Path $f) { Remove-Item -LiteralPath $f -Force }
    }
    & $gradleExe --no-daemon --warning-mode fail :app:assembleRelease :app:lintRelease :app:testReleaseUnitTest
    if ($LASTEXITCODE -ne 0) { throw "Android release compile, lint or tests failed." }
    if (-not (Test-Path $unsigned)) { throw "Expected unsigned release APK missing." }
    & $zipalign -f -p 4 $unsigned $aligned
    if ($LASTEXITCODE -ne 0) { throw "zipalign failed." }
    # apksigner prompts for a password interactively: no secrets in source or history.
    & $apksigner sign --ks $KeystorePath --ks-key-alias $KeyAlias --out $signed $aligned
    if ($LASTEXITCODE -ne 0) { throw "APK signing failed." }
    & $apksigner verify --verbose --print-certs $signed
    if ($LASTEXITCODE -ne 0) { throw "Signed APK verification failed." }
    Write-Host "Signed sideload APK: $signed" -ForegroundColor Green
    Get-FileHash -LiteralPath $signed -Algorithm SHA256 | Format-List
    Write-Warning "Device-side SMS permissions and USB content-read transfer MUST be validated before distribution."
    Write-Warning "Keep the signing keystore backed up; future updates require this same key."
} finally {
    $env:JAVA_HOME = $oldJava
    $env:Path = $oldPath
    Pop-Location
}
