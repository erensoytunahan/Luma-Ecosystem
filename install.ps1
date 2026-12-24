param(
    [ValidateSet("auto", "all", "antigravity", "codex", "claude", "cursor", "windsurf")]
    [string[]]$Targets = @("auto"),
    [switch]$Uninstall
)

$ErrorActionPreference = "Stop"

$RootDir = (Resolve-Path -LiteralPath (Split-Path -Parent $MyInvocation.MyCommand.Path)).Path
$Setup = Join-Path $RootDir "luma_setup.py"
$Options = @($Targets)
if ($Uninstall) {
    if ($Targets -contains "auto") { $Options = @("all") }
    $Options += "--uninstall"
}
if (Get-Command py -ErrorAction SilentlyContinue) {
    & py -3 -B $Setup @Options
} elseif (Get-Command python -ErrorAction SilentlyContinue) {
    & python -B $Setup @Options
} else {
    Write-Host "Install Python 3.10+ from python.org and try again."
    exit 1
}
exit $LASTEXITCODE
