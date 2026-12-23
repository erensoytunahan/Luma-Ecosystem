param(
    [ValidateSet("auto", "all", "antigravity", "codex", "claude", "cursor", "windsurf")]
    [string[]]$Targets = @("auto"),
    [switch]$Uninstall
)

$ErrorActionPreference = "Stop"

$RootDir = (Resolve-Path -LiteralPath (Split-Path -Parent $MyInvocation.MyCommand.Path)).Path
$Modules = @("luma-web", "luma-desk", "luma-build", "luma-life")
$HomeDir = [Environment]::GetFolderPath("UserProfile")
$MarkerName = ".luma-managed"

function Test-LumaOwnedDestination {
    param(
        [string]$Destination,
        [string]$ExpectedSource
    )

    if (-not (Test-Path -LiteralPath $Destination)) {
        return $false
    }

    $item = Get-Item -LiteralPath $Destination -Force
    if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) {
        $targets = @($item.Target)
        foreach ($t in $targets) {
            if ($t -and ($t.TrimEnd('\') -ieq $ExpectedSource.TrimEnd('\'))) {
                return $true
            }
        }
        return $false
    }

    $markerPath = Join-Path $Destination $MarkerName
    if (Test-Path -LiteralPath $markerPath) {
        $recorded = (Get-Content -LiteralPath $markerPath -Raw).Trim()
        return ($recorded -ieq $ExpectedSource)
    }

    return $false
}

function Install-DirLink {
    param(
        [string]$Source,
        [string]$Destination
    )

    $ResolvedSource = (Resolve-Path -LiteralPath $Source).Path

    if ($Uninstall) {
        if (Test-LumaOwnedDestination -Destination $Destination -ExpectedSource $ResolvedSource) {
            $item = Get-Item -LiteralPath $Destination -Force
            if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) {
                $item.Delete()
            } else {
                Remove-Item -LiteralPath $Destination -Recurse -Force
            }
            Write-Host "  [removed] $Destination"
        } elseif (Test-Path -LiteralPath $Destination) {
            Write-Host "  [skip] $Destination is not managed by Luma Ecosystem"
        }
        return
    }

    $Parent = Split-Path -Parent $Destination
    if (-not (Test-Path -LiteralPath $Parent)) {
        New-Item -ItemType Directory -Path $Parent -Force | Out-Null
    }

    if (Test-Path -LiteralPath $Destination) {
        if (Test-LumaOwnedDestination -Destination $Destination -ExpectedSource $ResolvedSource) {
            $item = Get-Item -LiteralPath $Destination -Force
            if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) {
                $item.Delete()
            } else {
                Remove-Item -LiteralPath $Destination -Recurse -Force
            }
        } else {
            Write-Host "  [skip] $Destination already exists and is not managed by Luma Ecosystem"
            return
        }
    }

    try {
        New-Item -ItemType Junction -Path $Destination -Target $ResolvedSource | Out-Null
        Write-Host "  [linked]  $Destination -> $ResolvedSource"
    } catch {
        Copy-Item -LiteralPath $ResolvedSource -Destination $Destination -Recurse -Force
        Set-Content -LiteralPath (Join-Path $Destination $MarkerName) -Value $ResolvedSource -Encoding UTF8
        Write-Host "  [copied]  $Destination <- $ResolvedSource"
    }
}

function Install-SkillsInto {
    param([string]$DestRoot)
    foreach ($mod in $Modules) {
        $skillsRoot = Join-Path $RootDir "$mod\skills"
        if (-not (Test-Path -LiteralPath $skillsRoot)) { continue }
        Get-ChildItem -LiteralPath $skillsRoot -Directory | ForEach-Object {
            $skillName = $_.Name
            $src = $_.FullName
            Install-DirLink -Source $src -Destination (Join-Path $DestRoot $skillName)
        }
    }
}

function Install-Antigravity {
    Write-Host "==> Antigravity"
    foreach ($mod in $Modules) {
        $src = Join-Path $RootDir $mod
        $dst = Join-Path $HomeDir ".gemini\config\plugins\$mod"
        Install-DirLink -Source $src -Destination $dst
    }
}

function Install-Codex {
    Write-Host "==> Codex"
    Install-SkillsInto -DestRoot (Join-Path $HomeDir ".codex\skills")
    Install-SkillsInto -DestRoot (Join-Path $HomeDir ".agents\skills")
}

function Install-Claude {
    Write-Host "==> Claude Code"
    Install-SkillsInto -DestRoot (Join-Path $HomeDir ".claude\skills")
}

function Install-Windsurf {
    Write-Host "==> Windsurf"
    Install-SkillsInto -DestRoot (Join-Path $HomeDir ".codeium\windsurf\skills")
}

function Install-Cursor {
    Write-Host "==> Cursor"
    $ruleDir = Join-Path $HomeDir ".cursor\rules"
    $ruleFile = Join-Path $ruleDir "luma-ecosystem.mdc"
    $marker = "# luma-managed: $RootDir"
    if ($Uninstall) {
        if ((Test-Path -LiteralPath $ruleFile) -and ((Get-Content -LiteralPath $ruleFile -Raw) -like "*$marker*")) {
            Remove-Item -LiteralPath $ruleFile -Force
            Write-Host "  [removed] $ruleFile"
        } elseif (Test-Path -LiteralPath $ruleFile) {
            Write-Host "  [skip] $ruleFile is not managed by Luma Ecosystem"
        }
        return
    }
    if (-not (Test-Path -LiteralPath $ruleDir)) {
        New-Item -ItemType Directory -Path $ruleDir -Force | Out-Null
    }
    if ((Test-Path -LiteralPath $ruleFile) -and -not ((Get-Content -LiteralPath $ruleFile -Raw) -like "*$marker*")) {
        Write-Host "  [skip] $ruleFile already exists and is not managed by Luma Ecosystem"
        return
    }
    $content = @"
---
description: Luma Ecosystem adaptive local assistant rules
alwaysApply: true
---
$marker
When ~/.luma-life/profile.json exists, read it first and adapt language, explanation depth (beginner/learner/pro), domain terminology, and learned preferences.
Keep personal notes, tasks, and custom upgrades inside ~/.luma-life/.
Always ask before destructive actions, cite sources for web claims, and run a test before claiming code work done.
"@
    Set-Content -LiteralPath $ruleFile -Value $content -Encoding UTF8
    Write-Host "  [written] $ruleFile"
}

if ($Uninstall -and $Targets.Count -eq 1 -and $Targets[0] -eq "auto") {
    $Targets = @("all")
}

$Expanded = @()
foreach ($t in $Targets) {
    if ($t -eq "auto") {
        $det = @()
        if (Test-Path -LiteralPath (Join-Path $HomeDir ".gemini")) { $det += "antigravity" }
        if ((Test-Path -LiteralPath (Join-Path $HomeDir ".codex")) -or (Test-Path -LiteralPath (Join-Path $HomeDir ".agents"))) { $det += "codex" }
        if (Test-Path -LiteralPath (Join-Path $HomeDir ".claude")) { $det += "claude" }
        if (Test-Path -LiteralPath (Join-Path $HomeDir ".cursor")) { $det += "cursor" }
        if (Test-Path -LiteralPath (Join-Path $HomeDir ".codeium\windsurf")) { $det += "windsurf" }
        if ($det.Count -eq 0) { $det = @("antigravity", "codex") }
        Write-Host "==> Auto-detected AI tools: $($det -join ' ')"
        $Expanded += $det
    } elseif ($t -eq "all") {
        $Expanded += @("antigravity", "codex", "claude", "cursor", "windsurf")
    } else {
        $Expanded += $t
    }
}

foreach ($t in $Expanded) {
    switch ($t) {
        "antigravity" { Install-Antigravity }
        "codex"       { Install-Codex }
        "claude"      { Install-Claude }
        "cursor"      { Install-Cursor }
        "windsurf"    { Install-Windsurf }
    }
}

$StateDir = Join-Path $HomeDir ".luma-life"
$CliPathFile = Join-Path $StateDir "cli_path"
$CliScript = Join-Path $RootDir "luma-life\scripts\luma_life.py"
$FilesCliPathFile = Join-Path $StateDir "files_cli_path"
$FilesCliScript = Join-Path $RootDir "luma-desk\scripts\luma_files.py"
$GateCliPathFile = Join-Path $StateDir "gate_cli_path"
$GateCliScript = Join-Path $RootDir "luma-build\scripts\luma_gate.py"
$McpPathFile = Join-Path $StateDir "mcp_server_path"
$McpScript = Join-Path $RootDir "luma-life\scripts\luma_mcp.py"

Write-Host ""
if ($Uninstall) {
    foreach ($pair in @(
        @($CliPathFile, $CliScript),
        @($FilesCliPathFile, $FilesCliScript),
        @($GateCliPathFile, $GateCliScript),
        @($McpPathFile, $McpScript)
    )) {
        if ((Test-Path -LiteralPath $pair[0]) -and ((Get-Content -LiteralPath $pair[0] -Raw).Trim() -ieq $pair[1])) {
            Remove-Item -LiteralPath $pair[0] -Force
        }
    }
    Write-Host "[OK] Luma Ecosystem removed."
} else {
    if (-not (Test-Path -LiteralPath $StateDir)) {
        New-Item -ItemType Directory -Path $StateDir -Force | Out-Null
    }
    Set-Content -LiteralPath $CliPathFile -Value $CliScript -Encoding UTF8
    Set-Content -LiteralPath $FilesCliPathFile -Value $FilesCliScript -Encoding UTF8
    Set-Content -LiteralPath $GateCliPathFile -Value $GateCliScript -Encoding UTF8
    Set-Content -LiteralPath $McpPathFile -Value $McpScript -Encoding UTF8
    Write-Host "[OK] Luma Ecosystem installed."
    Write-Host "Verify setup : python `"$RootDir\doctor.py`""
    Write-Host "Live web app : python `"$CliScript`" app"
    Write-Host "MCP config   : python `"$CliScript`" mcp-config"
}
