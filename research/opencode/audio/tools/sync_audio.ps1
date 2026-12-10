<#
.SYNOPSIS
    Copy the Age Evolution audio pack into a Godot project's assets directory.

.DESCRIPTION
    Copy-only. Creates the target directory, copies sfx/, ambience/, music/ and
    SOUND_MANIFEST.json, and reports what it did. Never deletes, never renames,
    never edits a scene or a script, never touches another file.

    Without -Apply it is a dry run that prints the plan.

    The target must be inside a directory that contains project.godot, so a
    mistyped path cannot scatter WAV files somewhere else on disk.

.EXAMPLE
    .\tools\sync_audio.ps1 -Target "C:\Users\jensg\agentic-coding\age-evolution\game\assets\audio"

.EXAMPLE
    .\tools\sync_audio.ps1 -Target "...\game\assets\audio" -Apply
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$Target,

    [switch]$Apply
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot

function Fail([string]$message) {
    Write-Host "REFUSED: $message" -ForegroundColor Red
    exit 1
}

# --- guards ---------------------------------------------------------------
foreach ($needed in @('sfx', 'ambience', 'music', 'SOUND_MANIFEST.json')) {
    if (-not (Test-Path (Join-Path $root $needed))) {
        Fail "the pack is incomplete: $needed is missing next to tools/"
    }
}

$targetPath = [System.IO.Path]::GetFullPath($Target)
$probe = $targetPath
$found = $null
while ($probe -and -not $found) {
    if (Test-Path (Join-Path $probe 'project.godot')) { $found = $probe }
    $parent = Split-Path -Parent $probe
    if ($parent -eq $probe -or [string]::IsNullOrEmpty($parent)) { break }
    $probe = $parent
}
if (-not $found) {
    Fail "no project.godot above '$Target'. Point -Target inside the Godot project."
}

# --- plan -----------------------------------------------------------------
$items = @()
foreach ($dir in @('sfx', 'ambience', 'music')) {
    $source = Join-Path $root $dir
    Get-ChildItem $source -Recurse -File -Filter *.wav | ForEach-Object {
        $relative = $_.FullName.Substring($root.Length + 1)
        $items += [pscustomobject]@{
            Source = $_.FullName
            Relative = $relative
            Bytes = $_.Length
        }
    }
}
$items += [pscustomobject]@{
    Source = (Join-Path $root 'SOUND_MANIFEST.json')
    Relative = 'SOUND_MANIFEST.json'
    Bytes = (Get-Item (Join-Path $root 'SOUND_MANIFEST.json')).Length
}

$total = ($items | Measure-Object -Property Bytes -Sum).Sum
Write-Host "Godot project : $found"
Write-Host "Target        : $targetPath"
Write-Host "Files         : $($items.Count)  ($([math]::Round($total / 1MB, 2)) MB)"
Write-Host ""

if (-not $Apply) {
    Write-Host "Dry run. Nothing was written. Re-run with -Apply to copy." -ForegroundColor Yellow
    foreach ($item in $items | Select-Object -First 5) {
        Write-Host ("  would copy {0}" -f $item.Relative)
    }
    if ($items.Count -gt 5) { Write-Host ("  ... and {0} more" -f ($items.Count - 5)) }
    exit 0
}

# --- copy -----------------------------------------------------------------
$copied = 0
$skipped = 0
foreach ($item in $items) {
    $destination = Join-Path $targetPath $item.Relative
    $directory = Split-Path -Parent $destination
    if (-not (Test-Path $directory)) {
        New-Item -ItemType Directory -Path $directory -Force | Out-Null
    }
    if (Test-Path $destination) {
        $existing = Get-Item $destination
        if ($existing.Length -eq $item.Bytes -and
            (Get-FileHash $existing.FullName).Hash -eq (Get-FileHash $item.Source).Hash) {
            $skipped++
            continue
        }
    }
    Copy-Item -LiteralPath $item.Source -Destination $destination -Force
    $copied++
}

Write-Host "Copied $copied file(s), $skipped already identical." -ForegroundColor Green
Write-Host "Next: open the project in Godot once so the WAVs import, then follow GODOT_INTEGRATION.md."
