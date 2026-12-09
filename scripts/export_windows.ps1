<#
.SYNOPSIS
    Build the Windows prototype from a clean checkout, once.

.DESCRIPTION
    One command, one preset, one output path (REQ-E04). It does not download anything: the
    Godot export templates are a toolchain prerequisite, and if they are absent this script
    says so and stops with exit code 3 (BLOCKED) instead of inventing a build.

    Install the templates once, matching the pinned engine version:

        tools\godot\Godot_v4.7.2-stable_win64_console.exe --headless --install-export-templates
        # or unzip Godot_v4.7.2-stable_export_templates.tpz into
        #   %APPDATA%\Godot\export_templates\4.7.2.stable\

.PARAMETER Debug
    Export the debug template instead of the release one.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts/export_windows.ps1
#>
param(
    [switch]$Debug
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Push-Location $root
try {
    $godot = Join-Path $root 'tools/godot/Godot_v4.7.2-stable_win64_console.exe'
    if (-not (Test-Path $godot)) {
        Write-Host "Godot is not installed at $godot. Run scripts/bootstrap.ps1 first." -ForegroundColor Red
        exit 1
    }

    $version = '4.7.2.stable'
    $templates = Join-Path $env:APPDATA "Godot/export_templates/$version"
    $marker = Join-Path $templates 'windows_release_x86_64.exe'
    if ($Debug) { $marker = Join-Path $templates 'windows_debug_x86_64.exe' }
    if (-not (Test-Path $marker)) {
        Write-Host "BLOCKED: Godot export templates for $version are not installed." -ForegroundColor Yellow
        Write-Host "  expected: $marker" -ForegroundColor Yellow
        Write-Host "  The build cannot be produced without them and this script will not fetch them." -ForegroundColor Yellow
        exit 3
    }

    $outDir = Join-Path $root 'game/export/windows'
    if (-not (Test-Path $outDir)) { New-Item -ItemType Directory -Path $outDir -Force | Out-Null }
    $outFile = Join-Path $outDir 'AgeEvolution.exe'
    $mode = if ($Debug) { '--export-debug' } else { '--export-release' }

    Write-Host "exporting $mode -> $outFile" -ForegroundColor Cyan
    & $godot --headless --path game $mode 'Windows Desktop' $outFile
    if ($LASTEXITCODE -ne 0) {
        Write-Host "export failed with exit code $LASTEXITCODE" -ForegroundColor Red
        exit 1
    }
    if (-not (Test-Path $outFile)) {
        Write-Host "export reported success but produced no file" -ForegroundColor Red
        exit 1
    }

    $size = [math]::Round((Get-Item $outFile).Length / 1MB, 1)
    Write-Host "built $outFile ($size MB)" -ForegroundColor Green
    exit 0
}
finally {
    Pop-Location
}
