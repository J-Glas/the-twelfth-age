<#
.SYNOPSIS
    Run Mistral Vibe one task ID at a time from docs/TASKS.md.

.DESCRIPTION
    Enforces single-task execution for Open Beta v0.1 so T-002 (CC0 unit packs)
    does not block code, visual fixes, or gameplay tasks (T-003 through T-011).
    Stops immediately if any task fails to reach DONE or leaves dirty files.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts/run_vibe_tasks.ps1 -Tasks T-003
    powershell -ExecutionPolicy Bypass -File scripts/run_vibe_tasks.ps1
    powershell -ExecutionPolicy Bypass -File scripts/run_vibe_tasks.ps1 -IncludeArt
#>
param(
    [string[]]$Tasks = @('T-003', 'T-004', 'T-005', 'T-006', 'T-007', 'T-008', 'T-009', 'T-010', 'T-011'),
    [switch]$IncludeArt,
    [int]$MaxTurns = 80,
    [switch]$DryRun
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

if ($IncludeArt -and ($Tasks -notcontains 'T-002')) {
    $Tasks = $Tasks + @('T-002')
}

$basePromptPath = Join-Path $root 'reports\_beta_work.txt'
$tasksPath = Join-Path $root 'docs\TASKS.md'

if (-not (Test-Path $basePromptPath)) {
    throw "Missing worker prompt template: $basePromptPath"
}
if (-not (Test-Path $tasksPath)) {
    throw "Missing task ledger: $tasksPath"
}

function Get-TaskStatus {
    param([string]$TaskId, [string]$Path)
    $pattern = "^\|\s*$([regex]::Escape($TaskId))\s*\|\s*([A-Z]+)\s*\|"
    foreach ($line in (Get-Content -Path $Path -Encoding UTF8)) {
        if ($line -match $pattern) {
            return $Matches[1]
        }
    }
    return $null
}

function Get-DirtyPaths {
    $lines = git status --porcelain
    $dirty = @()
    foreach ($line in $lines) {
        if ([string]::IsNullOrWhiteSpace($line)) { continue }
        if ($line -match '^\?\?\s+(\.elc\.json|reports/_.*)$') { continue }
        $dirty += $line
    }
    return $dirty
}

$basePrompt = Get-Content -Path $basePromptPath -Raw -Encoding UTF8

foreach ($taskId in $Tasks) {
    $status = Get-TaskStatus -TaskId $taskId -Path $tasksPath
    if (-not $status) {
        Write-Host "[ERROR] Task $taskId not found in docs/TASKS.md." -ForegroundColor Red
        exit 1
    }
    if ($status -eq 'DONE') {
        Write-Host "[SKIP] $taskId is already DONE." -ForegroundColor DarkGray
        continue
    }
    if ($status -eq 'BLOCKED') {
        Write-Host "[STOP] $taskId is BLOCKED. Resolve it before running more tasks." -ForegroundColor Red
        exit 1
    }

    if (-not $DryRun) {
        $dirty = Get-DirtyPaths
        if ($dirty.Count -gt 0) {
            Write-Host "[STOP] Working tree is dirty before ${taskId}:" -ForegroundColor Red
            $dirty | ForEach-Object { Write-Host "  $_" -ForegroundColor Red }
            exit 1
        }
    }

    $taskPromptPath = Join-Path $root "reports\_vibe_task_$taskId.txt"
    $header = @(
        "TARGET TASK FOR THIS RUN: $taskId ONLY."
        "Execute ONLY $taskId from docs/TASKS.md. Stop immediately after $taskId is committed or marked BLOCKED."
        ""
    ) -join "`r`n"
    Set-Content -Path $taskPromptPath -Value ($header + $basePrompt) -Encoding UTF8

    if ($DryRun) {
        Write-Host "[DRY-RUN] $taskId ($status): vibe --prompt-file `"$taskPromptPath`" --auto-approve --max-turns $MaxTurns --output text" -ForegroundColor Cyan
        continue
    }

    Write-Host "[RUN] Starting $taskId (max $MaxTurns turns)..." -ForegroundColor Yellow
    & vibe --prompt-file $taskPromptPath --auto-approve --max-turns $MaxTurns --output text
    $vibeExit = $LASTEXITCODE

    $afterStatus = Get-TaskStatus -TaskId $taskId -Path $tasksPath
    if ($vibeExit -ne 0 -or $afterStatus -ne 'DONE') {
        Write-Host "[FAIL] $taskId ended with exit=$vibeExit status=$afterStatus. Stopping runner." -ForegroundColor Red
        exit 1
    }

    $afterDirty = Get-DirtyPaths
    if ($afterDirty.Count -gt 0) {
        Write-Host "[FAIL] $taskId left uncommitted files after completion:" -ForegroundColor Red
        $afterDirty | ForEach-Object { Write-Host "  $_" -ForegroundColor Red }
        exit 1
    }

    Write-Host "[PASS] $taskId is DONE and committed cleanly." -ForegroundColor Green
}
