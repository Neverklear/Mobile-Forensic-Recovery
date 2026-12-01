# Export a separate NEW-history public source checkout. Does not change visibility.
[CmdletBinding()]
param([Parameter(Mandatory=$true)][string]$Destination)
$ErrorActionPreference = "Stop"
$root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Push-Location $root
try {
    $git = (Get-Command git -ErrorAction Stop).Source
    & $git rev-parse --is-inside-work-tree | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "Run from a real Git clone." }
    if (@(& $git status --porcelain).Count -ne 0) {
        throw "Working tree must be clean before public export."
    }
    # Detached CI merge refs print no branch name; do not call Trim on null.
    $sourceBranch = [string](& $git branch --show-current)
    $sourceBranch = $sourceBranch.Trim()
    $detachedCI = ($env:GITHUB_ACTIONS -eq "true" -and [string]::IsNullOrWhiteSpace($sourceBranch))
    if ($sourceBranch -notin @("main","development/logical-export") -and -not $detachedCI) {
        throw "Use main or development/logical-export (detached HEAD permitted only in CI)."
    }
    $where = [IO.Path]::GetFullPath($Destination)
    if ($where.StartsWith($root + [IO.Path]::DirectorySeparatorChar,[StringComparison]::OrdinalIgnoreCase)) {
        throw "Choose a folder outside the source Git repository."
    }
    if (Test-Path $where) { throw "Destination already exists: $where" }
    New-Item -ItemType Directory -Path (Split-Path -Parent $where) -Force | Out-Null
    $scratch = Join-Path $env:TEMP ("neverklear-public-" + [guid]::NewGuid().ToString("N") + ".zip")
    try {
        # Strict allowlist: no LOGS folder, original Git history, secrets or case exports.
        $whitelist = @(".github", ".gitignore", "Launch-Neverklear.cmd", "README.md", "app", "desktop", "docs", "scripts", "build.gradle", "settings.gradle", "SECURITY.md", "CONTRIBUTING.md", "NOTICE")
        & $git archive --format=zip "--output=$scratch" HEAD -- $whitelist
        if ($LASTEXITCODE -ne 0) { throw "Git archive failed." }
        Expand-Archive -LiteralPath $scratch -DestinationPath $where
        # Publish a concise source README; keep the long internal project
        # history in the private repository. No internal Git history is copied.
        Copy-Item -LiteralPath (Join-Path $where "docs\PUBLIC_README.md") -Destination (Join-Path $where "README.md") -Force
        & python (Join-Path $where "scripts\audit_public_snapshot.py") $where
        if ($LASTEXITCODE -ne 0) {
            Remove-Item -LiteralPath $where -Recurse -Force
            throw "Public snapshot scan failed; nothing was published."
        }
        & $git -C $where init -b main
        if ($LASTEXITCODE -ne 0) { throw "Git init failed." }
        & $git -C $where add --all
        if ($LASTEXITCODE -ne 0) { throw "Git add failed." }
        & $git -C $where commit -m "Initial sanitized public source snapshot"
        if ($LASTEXITCODE -ne 0) {
            Write-Warning "Set Git user.name and user.email then commit in the new directory."
        }
        Write-Host "Fresh-history public SOURCE ONLY directory: $where" -ForegroundColor Green
        Write-Warning "Do not make the original private repository public: it has internal development history and CI logs."
        Write-Warning "Review all files, external dependencies and distribution rights before pushing."
    } finally {
        Remove-Item -LiteralPath $scratch -Force -ErrorAction SilentlyContinue
    }
} finally {
    Pop-Location
}
