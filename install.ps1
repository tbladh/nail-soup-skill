<#
.SYNOPSIS
Installs Nail Soup into user-level agent skill directories.
.DESCRIPTION
With no harness selectors, installs under .agents/skills for Codex.
Explicit harness switches select only those targets. Each installation is staged
and replaces the complete skill folder after confirmation, or with -Yes.
Python 3 is required. No cluster provisioning is performed.
.PARAMETER All
Selects the default five-harness set.
.PARAMETER Codex
Installs under .agents/skills.
.PARAMETER Claude
Installs under .claude/skills.
.PARAMETER Cursor
Installs under .cursor/skills.
.PARAMETER Kiro
Installs under .kiro/skills.
.PARAMETER Cline
Installs under .cline/skills.
.PARAMETER Copilot
Installs under .copilot/skills.
.PARAMETER Windsurf
Installs under .codeium/windsurf/skills.
.PARAMETER Yes
Replaces existing installations without prompting.
.PARAMETER InstallHome
Overrides NAIL_SOUP_INSTALL_HOME and the normal user-home target root.
.EXAMPLE
.\install.ps1 -Codex -Yes
.EXAMPLE
.\install.ps1 -Copilot -Windsurf -InstallHome .build/test-home -Yes
#>
[CmdletBinding()]
param(
    [switch]$All,
    [switch]$Codex,
    [switch]$Claude,
    [switch]$Cursor,
    [switch]$Kiro,
    [switch]$Cline,
    [switch]$Copilot,
    [switch]$Windsurf,
    [switch]$Yes,
    [string]$InstallHome
)

$ErrorActionPreference = "Stop"
$DefaultRepoArchiveUrl = "https://github.com/tbladh/nail-soup-skill/archive/refs/heads/main.zip"
$script:ArchiveTempDir = $null
$RenderRoot = $null

function Read-Defaults {
    param([string]$Path)

    $values = @{}
    foreach ($line in Get-Content -LiteralPath $Path) {
        $trimmed = $line.Trim()
        if (!$trimmed -or $trimmed.StartsWith("#")) {
            continue
        }
        $key, $value = $trimmed -split "=", 2
        if (!$value) {
            throw "Invalid config line: $line"
        }
        $values[$key.Trim()] = $value.Trim().Trim('"')
    }
    return $values
}

function Resolve-RepoRoot {
    $localRoot = $PSScriptRoot
    if ($localRoot -and (Test-Path -LiteralPath (Join-Path $localRoot "config/defaults.env"))) {
        return $localRoot
    }

    $archiveUrl = if ($env:NAIL_SOUP_REPO_ARCHIVE_URL) { $env:NAIL_SOUP_REPO_ARCHIVE_URL } else { $DefaultRepoArchiveUrl }
    if (!$archiveUrl) { throw "Remote bootstrap is not configured for this draft. Run from a local checkout." }
    $script:ArchiveTempDir = Join-Path ([System.IO.Path]::GetTempPath()) ("nail-soup-install-" + [guid]::NewGuid())
    New-Item -ItemType Directory -Path $script:ArchiveTempDir | Out-Null
    $archivePath = Join-Path $script:ArchiveTempDir "repo.zip"

    Invoke-WebRequest -Uri $archiveUrl -OutFile $archivePath
    Expand-Archive -LiteralPath $archivePath -DestinationPath $script:ArchiveTempDir
    $root = Get-ChildItem -LiteralPath $script:ArchiveTempDir -Directory |
        Where-Object { Test-Path -LiteralPath (Join-Path $_.FullName "config/defaults.env") } |
        Select-Object -First 1
    if (!$root) {
        throw "Could not find a Nail Soup repository in $archiveUrl."
    }
    return $root.FullName
}

function Invoke-Python {
    param([string[]]$Arguments)

    $candidates = @(
        @{ Command = "python3"; Prefix = @() },
        @{ Command = "python"; Prefix = @() },
        @{ Command = "py"; Prefix = @("-3") }
    )
    foreach ($candidate in $candidates) {
        if (Get-Command $candidate.Command -ErrorAction SilentlyContinue) {
            try {
                & $candidate.Command @($candidate.Prefix + @('-c', 'import sys; sys.exit(0 if sys.version_info.major == 3 else 1)')) *> $null
            } catch { continue }
            if ($LASTEXITCODE -ne 0) { continue }
            & $candidate.Command @($candidate.Prefix + $Arguments)
            if ($LASTEXITCODE -ne 0) {
                throw "Python failed with exit code $LASTEXITCODE."
            }
            return
        }
    }
    throw "Nail Soup installer needs Python 3, but no Python launcher was found on PATH."
}

function Confirm-Replace {
    param([string]$Harness, [string]$Path)

    if (!(Test-Path -LiteralPath $Path) -or $Yes) {
        return $true
    }
    if (![Environment]::UserInteractive) {
        Write-Warning "Skipped ${Harness}: installer input is not interactive. Rerun with -Yes to replace $Path."
        return $false
    }
    try {
        if ([Console]::IsInputRedirected) {
            Write-Warning "Skipped ${Harness}: installer input is not interactive. Rerun with -Yes to replace $Path."
            return $false
        }
    } catch {
        Write-Warning "Skipped ${Harness}: installer input could not be checked. Rerun with -Yes to replace $Path."
        return $false
    }
    $reply = Read-Host "Replace existing $Harness install at $Path? [y/N]"
    return $reply -match "^(y|yes)$"
}

function Install-One {
    param(
        [string]$Harness,
        [string]$RootDir,
        [string]$SkillName,
        [string]$RenderedSkillDir
    )

    New-Item -ItemType Directory -Force -Path $RootDir | Out-Null
    $destination = Join-Path $RootDir $SkillName
    if (!(Confirm-Replace -Harness $Harness -Path $destination)) {
        Write-Output "Skipped $Harness."
        return
    }

    $stage = Join-Path $RootDir (".$SkillName.new.$PID")
    $backup = Join-Path $RootDir (".$SkillName.previous.$PID")
    Remove-Item -LiteralPath $stage, $backup -Recurse -Force -ErrorAction SilentlyContinue
    Copy-Item -LiteralPath $RenderedSkillDir -Destination $stage -Recurse -Force

    if (Test-Path -LiteralPath $destination) {
        Move-Item -LiteralPath $destination -Destination $backup
    }
    try {
        Move-Item -LiteralPath $stage -Destination $destination
    } catch {
        if (Test-Path -LiteralPath $backup) {
            Move-Item -LiteralPath $backup -Destination $destination
        }
        throw "Could not install $Harness; restored the previous install."
    }

    Remove-Item -LiteralPath $backup -Recurse -Force -ErrorAction SilentlyContinue
    Write-Output "Installed ${Harness}: $destination"
}

try {
    if ([string]::IsNullOrWhiteSpace($InstallHome)) {
        $InstallHome = if ($env:NAIL_SOUP_INSTALL_HOME) { $env:NAIL_SOUP_INSTALL_HOME } else { [Environment]::GetFolderPath("UserProfile") }
    }

    $repoRoot = Resolve-RepoRoot
    $config = Read-Defaults -Path (Join-Path $repoRoot "config/defaults.env")
    $RenderRoot = Join-Path ([System.IO.Path]::GetTempPath()) ("nail-soup-render-" + [guid]::NewGuid())
    New-Item -ItemType Directory -Path $RenderRoot | Out-Null
    $renderArgs = @(
        (Join-Path $repoRoot "scripts/render_skill.py"),
        "--repo-root", $repoRoot,
        "--output-dir", $RenderRoot
    )
    $renderedSkillDir = ((Invoke-Python -Arguments $renderArgs | Select-Object -Last 1) -as [string]).Trim()
    if (!(Test-Path -LiteralPath $renderedSkillDir -PathType Container)) {
        throw "Rendered skill directory not found: $renderedSkillDir"
    }

    $targets = @()
    if ($Codex) { $targets += "codex" }
    if ($Claude) { $targets += "claude" }
    if ($Cursor) { $targets += "cursor" }
    if ($Kiro) { $targets += "kiro" }
    if ($Cline) { $targets += "cline" }
    if ($Copilot) { $targets += "copilot" }
    if ($Windsurf) { $targets += "windsurf" }
    if ($All) { $targets = @("codex", "claude", "cursor", "kiro", "cline") }
    elseif (!$targets) { $targets = @("codex") }

    foreach ($target in $targets) {
        switch ($target) {
            "codex" { Install-One -Harness "Codex" -RootDir (Join-Path $InstallHome ".agents/skills") -SkillName $config.PRODUCT_NAME -RenderedSkillDir $renderedSkillDir }
            "claude" { Install-One -Harness "Claude" -RootDir (Join-Path $InstallHome ".claude/skills") -SkillName $config.PRODUCT_NAME -RenderedSkillDir $renderedSkillDir }
            "cursor" { Install-One -Harness "Cursor" -RootDir (Join-Path $InstallHome ".cursor/skills") -SkillName $config.PRODUCT_NAME -RenderedSkillDir $renderedSkillDir }
            "kiro" { Install-One -Harness "Kiro" -RootDir (Join-Path $InstallHome ".kiro/skills") -SkillName $config.PRODUCT_NAME -RenderedSkillDir $renderedSkillDir }
            "cline" { Install-One -Harness "Cline" -RootDir (Join-Path $InstallHome ".cline/skills") -SkillName $config.PRODUCT_NAME -RenderedSkillDir $renderedSkillDir }
            "copilot" { Install-One -Harness "GitHub Copilot" -RootDir (Join-Path $InstallHome ".copilot/skills") -SkillName $config.PRODUCT_NAME -RenderedSkillDir $renderedSkillDir }
            "windsurf" { Install-One -Harness "Windsurf" -RootDir (Join-Path (Join-Path (Join-Path $InstallHome ".codeium") "windsurf") "skills") -SkillName $config.PRODUCT_NAME -RenderedSkillDir $renderedSkillDir }
        }
    }

} finally {
    if ($script:ArchiveTempDir) { Remove-Item -LiteralPath $script:ArchiveTempDir -Recurse -Force -ErrorAction SilentlyContinue }
    if ($RenderRoot) { Remove-Item -LiteralPath $RenderRoot -Recurse -Force -ErrorAction SilentlyContinue }
}
