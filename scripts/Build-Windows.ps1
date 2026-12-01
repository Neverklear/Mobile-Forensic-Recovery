# Build a self-contained Windows desktop application and embed an EXE icon.
[CmdletBinding()]
param(
    [ValidateSet("onedir","onefile")][string]$Format = "onedir",
    [string]$IconPath = "",
    [switch]$SkipTests
)
$ErrorActionPreference = "Stop"
$root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Push-Location $root
try {
    if ($env:OS -ne "Windows_NT") { throw "This EXE build must run on Windows." }
    $python = (Get-Command python -ErrorAction Stop).Source
    $venv = Join-Path $root ".venv-build"
    if (-not (Test-Path (Join-Path $venv "Scripts\python.exe"))) {
        & $python -m venv $venv
        if ($LASTEXITCODE -ne 0) { throw "Creating virtual environment failed." }
    }
    $buildPython = Join-Path $venv "Scripts\python.exe"
    & $buildPython -m pip install --disable-pip-version-check -r ".\desktop\requirements.txt" "pyinstaller>=6.15,<7"
    if ($LASTEXITCODE -ne 0) { throw "Packaging dependencies failed to install." }
    if (-not $SkipTests) {
        & $buildPython -m unittest discover -s ".\desktop" -p "test_*.py"
        if ($LASTEXITCODE -ne 0) { throw "Desktop tests failed; no executable will be packaged." }
    }
    $assetFolder = Join-Path $root "desktop\assets"
    $defaultIcon = Join-Path $assetFolder "neverklear.ico"
    if ($IconPath) {
        $selectedIcon = (Resolve-Path -LiteralPath $IconPath -ErrorAction Stop).Path
    } elseif (Test-Path $defaultIcon) {
        $selectedIcon = $defaultIcon
    } else {
        # Fallback to tracked logo. For higher resolution use your ICO -IconPath.
        $source = Join-Path $assetFolder "neverklear.png"
        if (-not (Test-Path $source)) { throw "Missing desktop/assets/neverklear.png" }
        $generated = Join-Path $root "build\neverklear-generated.ico"
        New-Item -ItemType Directory -Force -Path (Split-Path $generated) | Out-Null
        $makeIcon = @'
from PIL import Image
import sys
im = Image.open(sys.argv[1]).convert("RGBA")
im.save(sys.argv[2], format="ICO", sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])
'@
        # Windows PowerShell 5.1 strips nested quotes passed through python -c;
        # writing the helper to a temporary script preserves valid Python.
        $makeIconScript = Join-Path $root "build\neverklear-make-icon.py"
        [IO.File]::WriteAllText($makeIconScript,$makeIcon,[Text.Encoding]::UTF8)
        & $buildPython $makeIconScript $source $generated
        if ($LASTEXITCODE -ne 0) { throw "ICO generation failed." }
        $selectedIcon = $generated
    }
    $args = @(
        "-m","PyInstaller","--noconfirm","--clean",
        "--$Format","--windowed","--name","Neverklear-Mobile-Forensics",
        "--icon",$selectedIcon,"--paths",".\desktop",
        "--add-data","desktop\assets;assets",
        ".\desktop\viewer.py"
    )
    & $buildPython @args
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller compilation failed." }
    $exe = if ($Format -eq "onefile") {
        Join-Path $root "dist\Neverklear-Mobile-Forensics.exe"
    } else {
        Join-Path $root "dist\Neverklear-Mobile-Forensics\Neverklear-Mobile-Forensics.exe"
    }
    if (-not (Test-Path $exe)) { throw "Build completed without expected EXE: $exe" }
    Write-Host "Windows package: $exe" -ForegroundColor Green
    Get-FileHash -LiteralPath $exe -Algorithm SHA256 | Format-List
    Write-Warning "Unsigned executable: Windows SmartScreen may warn. Code-sign before broad distribution."
    Write-Warning "Android platform-tools (adb.exe) must be installed separately and available on PATH."
} finally {
    Pop-Location
}
