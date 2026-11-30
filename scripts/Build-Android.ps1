$ErrorActionPreference = 'Stop'
Set-Location (Split-Path -Parent $PSScriptRoot)
if (-not (Get-Command gradle -ErrorAction SilentlyContinue)) { throw 'Install Gradle 9.3.1 and add it to PATH.' }
if (-not (Get-Command java -ErrorAction SilentlyContinue)) { throw 'Install JDK 17 and configure JAVA_HOME.' }
$sdk = $env:ANDROID_HOME
if (-not $sdk) { $sdk = $env:ANDROID_SDK_ROOT }
if (-not $sdk) { throw 'Configure ANDROID_HOME to your Android SDK directory.' }
$platform = @('android-37.0','android-37') | Where-Object { Test-Path (Join-Path $sdk "platforms/$_/android.jar") }
if (-not $platform) { throw 'Install Android SDK Platform 37.0 in SDK Manager.' }
$signer = Join-Path $sdk 'build-tools/36.0.0/apksigner.bat'
if (-not (Test-Path $signer)) { throw 'Install SDK Build Tools 36.0.0.' }
& gradle --version
if ($LASTEXITCODE -ne 0) { throw 'Gradle version check failed.' }
& gradle --no-daemon --warning-mode fail :app:assembleDebug :app:lintDebug :app:testDebugUnitTest
if ($LASTEXITCODE -ne 0) { throw 'Android build or lint failed.' }
$apk = Join-Path (Get-Location) 'app/build/outputs/apk/debug/app-debug.apk'
if (-not (Test-Path $apk)) { throw 'Expected debug APK not found.' }
& $signer verify --verbose $apk
if ($LASTEXITCODE -ne 0) { throw 'APK signature verification failed.' }
Get-FileHash -Path $apk -Algorithm SHA256 | Format-List
Write-Host "Debug test APK: $apk"
Write-Warning 'Experimental debug APK; use a synthetic test device only.'
