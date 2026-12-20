param(
    [string]$RepoRoot = "."
)
$ErrorActionPreference = "Stop"
$scriptPath = Join-Path $PSScriptRoot "apply_phase2_2_ratified.py"
if (-not (Test-Path -LiteralPath $scriptPath)) {
    throw "Missing integration script: $scriptPath"
}
$python = Get-Command python -ErrorAction SilentlyContinue
if (-not $python) {
    throw "Python 3 was not found on PATH. Install Python 3 or add it to PATH, then retry."
}
& $python.Source $scriptPath --repo-root $RepoRoot
if ($LASTEXITCODE -ne 0) {
    throw "Phase 2.2 integration failed with exit code $LASTEXITCODE. No commit or push was performed."
}
