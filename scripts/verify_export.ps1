<#
.SYNOPSIS
    Verify the exported Windows build: it exists, and it starts.

.DESCRIPTION
    This is the "export" verification suite (REQ-E01, E02). Three outcomes are possible and
    they are not interchangeable:

      exit 0  PASS     the executable exists and started, ran a few frames and exited
      exit 3  BLOCKED  the export templates are not installed, so no build can exist
      exit 1  FAIL     a build exists but does not start

    A blocked build is reported as BLOCKED, never as a pass. The suite runner keeps the
    blocked state visible and does not fail the other suites for it.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts/verify_export.ps1
#>
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot

function Report([string]$status, [int]$code, [string]$detail) {
    $payload = [pscustomobject]@{
        suite  = 'export'
        status = $status
        checks = 1
        detail = $detail
    }
    Write-Host ($payload | ConvertTo-Json -Compress)
    exit $code
}

$version = '4.7.2.stable'
$template = Join-Path $env:APPDATA "Godot/export_templates/$version/windows_release_x86_64.exe"
$exe = Join-Path $root 'game/export/windows/AgeEvolution.exe'

if (-not (Test-Path $exe)) {
    if (-not (Test-Path $template)) {
        Report 'BLOCKED' 3 "no build and no export templates for $version; run scripts/export_windows.ps1 after installing them"
    }
    Report 'FAIL' 1 "no build at game/export/windows/AgeEvolution.exe; run scripts/export_windows.ps1"
}

Write-Host "found $exe" -ForegroundColor Cyan
$process = Start-Process -FilePath $exe -ArgumentList '--headless', '--quit-after', '120' `
    -PassThru -Wait -NoNewWindow
if ($process.ExitCode -ne 0) {
    Report 'FAIL' 1 "the build exited with code $($process.ExitCode)"
}
Report 'PASS' 0 "the build started headless and exited cleanly"
