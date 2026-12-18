<#
.SYNOPSIS
    Autonomous development controller for Age Evolution.

.DESCRIPTION
    Runs bounded Vibe sessions against the project's own backlog until the wall-clock
    deadline, the prototype is done, or you stop it. Every session is verified by the
    deterministic suites in tests/ before anything is committed.

.PARAMETER Hours
    Wall-clock budget for this run. Default 4.

.PARAMETER UntilComplete
    Keep going past the milestone boundaries until no unblocked work remains.

.PARAMETER MaxSessions
    Stop after this many sessions even if the budget remains. 0 means unlimited.

.PARAMETER Task
    Run only this backlog task id (for example T-D02), then stop.

.PARAMETER Resume
    Continue from docs/DEV_STATE.json with the budget given by -Hours.

.PARAMETER Status
    Print milestone, task, requirements, time, tokens, tests, commits, blockers, build.

.PARAMETER Stop
    Ask the running controller to stop after the current session.

.EXAMPLE
    .\develop.ps1 -Hours 4

.EXAMPLE
    .\develop.ps1 -Hours 48 -UntilComplete

.EXAMPLE
    .\develop.ps1 -Status
#>
param(
    [double]$Hours = 4,
    [switch]$UntilComplete,
    [int]$MaxSessions = 0,
    [string]$Task = '',
    [switch]$Resume,
    [switch]$Status,
    [switch]$Stop,
    [switch]$DryRun,
    [switch]$Quiet,
    # Background is the default: nothing this controller starts may open a window on the
    # owner's desktop. -Interactive is the explicit opt-in for a manual playtest (AGENTS.md).
    [switch]$Interactive
)

$ErrorActionPreference = 'Stop'
# Background execution policy (AGENTS.md, D67): every child process is launched without a
# console window unless the caller asked for an interactive session. Inherited by
# develop.py, by every suite, and by every Godot or exported binary it starts.
if ($Interactive) { $env:AGEEVO_BACKGROUND = '0' } else { $env:AGEEVO_BACKGROUND = '1' }
# develop.ps1 sits at the repository root, so the root is this script's own folder.
$root = $PSScriptRoot

$python = Join-Path $root 'tools/venv/Scripts/python.exe'
if (-not (Test-Path $python)) {
    $python = (Get-Command python -ErrorAction SilentlyContinue).Source
}
if (-not $python) {
    Write-Host "No Python found. Run scripts/bootstrap.ps1 first." -ForegroundColor Red
    exit 1
}

$script = Join-Path $root 'scripts/develop.py'

if ($Status) {
    & $python $script status
    exit $LASTEXITCODE
}

if ($Stop) {
    & $python $script stop
    exit $LASTEXITCODE
}

if ($Resume) {
    Write-Host "resuming from docs/DEV_STATE.json with a $Hours hour budget" -ForegroundColor Cyan
}

$arguments = @($script, 'run', '--hours', "$Hours")
if ($UntilComplete) { $arguments += '--until-complete' }
if ($MaxSessions -gt 0) { $arguments += '--max-sessions', "$MaxSessions" }
if ($Task -ne '') { $arguments += '--task', $Task }
if ($DryRun) { $arguments += '--dry-run' }

& $python @arguments
exit $LASTEXITCODE
