<#
.SYNOPSIS
    Render real in-engine frames to reports/screenshots/ for visual verification.

.DESCRIPTION
    A headless Godot run has no rasteriser, so it can never produce evidence about layout,
    sprite facing or overlap. This driver starts the engine with its renderer on an
    off-screen window (-4000,-4000), waits for the capture script to write its PNG and
    exits. The window is never on the owner's desktop and takes no focus away from anything
    he is doing; the console child is windowless (AGENTS.md background rules).

.PARAMETER Scene
    battle | menu | credits.

.PARAMETER Out
    File name inside reports/screenshots/.

.PARAMETER Sim
    Simulated match seconds before the frame is taken.

.PARAMETER Era
    Optional era index; both sides are advanced to it before the capture.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts/shoot.ps1 -Scene battle -Out m2_hud.png -Sim 90
#>
param(
    [string]$Scene = 'battle',
    [string]$Out = 'shot.png',
    [double]$Sim = 60,
    [int]$Era = -1,
    [int]$Lineup = 0,
    [double]$Camera = 0.0,
    [int]$Special = 0,
    [double]$Supplies = -1,
    [int]$Turrets = 0,
    [int]$Paused = 0,
    [string]$End = '',
    [int]$Settings = 0,
    [switch]$Reimport
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$godot = Join-Path $root 'tools/godot/Godot_v4.7.2-stable_win64_console.exe'
if (-not (Test-Path $godot) -and -not [string]::IsNullOrWhiteSpace($env:THE_TWELFTH_AGE_GODOT) -and (Test-Path $env:THE_TWELFTH_AGE_GODOT)) {
    $godot = $env:THE_TWELFTH_AGE_GODOT
}
$dir = Join-Path $root 'reports/screenshots'
New-Item -ItemType Directory -Force -Path $dir | Out-Null
$shot = Join-Path $dir $Out
if (Test-Path $shot) { Remove-Item $shot -Force }

if ($Reimport) {
    $impPsi = New-Object System.Diagnostics.ProcessStartInfo
    $impPsi.FileName = $godot
    $impPsi.Arguments = '--headless --path game --import'
    $impPsi.UseShellExecute = $false
    $impPsi.CreateNoWindow = $true
    $impPsi.RedirectStandardOutput = $true
    $impPsi.RedirectStandardError = $true
    $impPsi.WorkingDirectory = $root
    $impProc = New-Object System.Diagnostics.Process
    $impProc.StartInfo = $impPsi
    [void]$impProc.Start()
    $null = $impProc.StandardError.ReadToEndAsync()
    $null = $impProc.StandardOutput.ReadToEnd()
    $impProc.WaitForExit()
    if ($impProc.ExitCode -ne 0) {
        Write-Host "GODOT IMPORT FAILED: exit $($impProc.ExitCode)" -ForegroundColor Red
        exit $impProc.ExitCode
    }
}

$psi = New-Object System.Diagnostics.ProcessStartInfo
$psi.FileName = $godot
$psi.Arguments = (@('--path', 'game', '--rendering-method', 'gl_compatibility',
        '--position', '-4000,-4000', '--windowed',
        '--script', 'res://tests/capture.gd', '--',
        "--scene=$Scene", "--out=reports/screenshots/$Out", "--sim=$Sim",
        "--era=$Era", "--lineup=$Lineup", "--camera=$Camera", "--special=$Special",
        "--supplies=$Supplies", "--turrets=$Turrets", "--paused=$Paused",
        "--end=$End", "--settings=$Settings") -join ' ')
$psi.UseShellExecute = $false
$psi.CreateNoWindow = $true
$psi.RedirectStandardOutput = $true
$psi.RedirectStandardError = $true
$psi.WorkingDirectory = $root
$proc = New-Object System.Diagnostics.Process
$proc.StartInfo = $psi
[void]$proc.Start()
$errTask = $proc.StandardError.ReadToEndAsync()
$text = $proc.StandardOutput.ReadToEnd()
$proc.WaitForExit()
$errText = ''
if ($errTask) { $errText = $errTask.Result }
foreach ($line in (($text + "`n" + $errText) -split "`r?`n")) {
    if ($line -match 'captured|simulated|capture failed|SCRIPT ERROR') { Write-Host $line }
}
if (-not (Test-Path $shot)) {
    Write-Host "SHOT MISSING: $shot" -ForegroundColor Red
    exit 1
}
$size = (Get-Item $shot).Length
Write-Host "rendered $shot ($size bytes)" -ForegroundColor Cyan
