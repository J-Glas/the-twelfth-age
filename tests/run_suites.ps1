<#
.SYNOPSIS
    Run the deterministic verification suites for The Twelfth Age.

.DESCRIPTION
    This script is the single place that knows how a suite is executed. Tasks in
    docs/BACKLOG.json name a suite ("smoke", "sim", "balance", "assets", "export") and the
    autonomous controller calls this script; adding a suite is an edit here, not in thirty
    task records.

    Every suite prints its own machine-readable JSON line. This wrapper collects them,
    writes reports/_suites.json (git-ignored, it is a run artefact) and exits non-zero if
    any suite failed, so a caller cannot mistake a red run for a green one.

.PARAMETER Suite
    all (default) or one of the suite names in ValidateSet below.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File tests/run_suites.ps1 -Suite smoke
#>
param(
    [ValidateSet('all', 'smoke', 'sim', 'balance', 'assets', 'export', 'package', 'duel', 'perf',
                  'soak', 'soak_live', 'probe', 'probe_pause', 'probe_turret', 'probe_xp',
                  'acceptance', 'base_defence', 'controller', 'artq', 'guide', 'guide_playtest',
                  'difficulty', 'mega_balance', 'era_feedback', 'sun_archer_role', 'class_names', 'i18n', 'era_roster',
                  'era_up', 'keyboard_shortcuts', 'hud_crunch', 'issue232_feedback',
                  'issue232_pixel_candidate', 'duplication', 'roster_fourth_unit', 'turret_mounts',
                  'turret_balance', 'music', 'special_cinematic')]
    [string]$Suite = 'all',
    # Background by default: no suite may open a window on the owner's desktop. The
    # windowed-render stage of the export check is opt-in through this switch (AGENTS.md).
    [switch]$Interactive
)

$ErrorActionPreference = 'Stop'

# Native tools write progress and warnings to stderr, and with ErrorActionPreference=Stop
# PowerShell 5.1 turns a native stderr line into a terminating error. This wrapper keeps
# stderr as data, which is what it is.
function Invoke-Native {
    param([string]$Exe, [string[]]$Arguments)
    # Background execution policy (AGENTS.md): an automated child process must never put a
    # window on the owner's desktop. A console child of a console-less parent allocates its
    # own console window and takes the foreground, which is what made every headless suite
    # flash a black box over whatever the owner was doing. CreateNoWindow plus redirected
    # streams keeps the run invisible and still captures the JSON line this runner parses.
    # stdout is read synchronously and stderr asynchronously so neither buffer can fill and
    # deadlock the child.
    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = $Exe
    $quoted = @($Arguments | ForEach-Object { if ($_ -match '\s') { '"' + $_ + '"' } else { $_ } })
    $psi.Arguments = ($quoted -join ' ')
    $psi.UseShellExecute = $false
    $psi.CreateNoWindow = $true
    $psi.RedirectStandardOutput = $true
    $psi.RedirectStandardError = $true
    $psi.WorkingDirectory = (Get-Location).Path
    $proc = New-Object System.Diagnostics.Process
    $proc.StartInfo = $psi
    [void]$proc.Start()
    $pendingError = $proc.StandardError.ReadToEndAsync()
    $text = $proc.StandardOutput.ReadToEnd()
    $proc.WaitForExit()
    $out = @($text -split "`r?`n")
    $errText = ''
    if ($pendingError) { $errText = $pendingError.Result }
    if ($errText) { $out += @($errText -split "`r?`n") }
    return @{ Output = @($out | Where-Object { $_ -ne '' }); Code = $proc.ExitCode }
}

$root = Split-Path -Parent $PSScriptRoot
Push-Location $root
try {
    $godot = Join-Path $root 'tools/godot/Godot_v4.7.2-stable_win64_console.exe'
    $python = Join-Path $root 'tools/venv/Scripts/python.exe'
    if (-not (Test-Path $python)) { $python = 'python' }

    # One import pass before the suites. A PNG that the sync has just written is not loadable
    # until Godot has imported it, and a suite that cannot load a frame reads the placeholder
    # instead - which is how a freshly synced roster measured as "no readable face region"
    # until the import ran. The pass is idempotent and cheap when nothing changed.
    if ((Test-Path $godot) -and ($Suite -eq 'all' -or $Suite -eq 'smoke' -or $Suite -eq 'assets' -or $Suite -eq 'issue232_feedback' -or $Suite -eq 'music')) {
        Invoke-Native $godot @('--headless', '--path', 'game', '--import') | Out-Null
    }

    # The independent suites (task T-H01) arrive as committed deliverables from the OpenCode
    # research track. The probe asserts the *correct* behaviour, so a failing label is a
    # reproduced defect. It reports every defect in one run; -Only is how a single repair
    # task can go green without claiming the other defects are fixed.
    function Invoke-Probe {
        param([string]$Only = '')
        $harness = Join-Path $root 'game/tests/opencode_probe.gd'
        if (-not (Test-Path $harness)) {
            return @{ Output = @('{"suite":"opencode_probe","status":"BLOCKED","checks":1,"detail":"game/tests/opencode_probe.gd has not been imported yet (task T-H01)"}'); Code = 3 }
        }
        $r = Invoke-Native $godot @('--headless', '--path', 'game', '--script', 'res://tests/opencode_probe.gd')
        if (-not $Only) { return $r }
        $json = $null
        foreach ($line in $r.Output) {
            if ($line -is [string] -and $line.TrimStart().StartsWith('{')) {
                try { $json = $line | ConvertFrom-Json } catch { $json = $null }
            }
        }
        $open = @()
        if ($json -and $json.PSObject.Properties.Name -contains 'failed') {
            $open = @($json.failed | Where-Object { [string]$_ -like "$Only*" })
        }
        if ($open.Count -gt 0) {
            Write-Host ("still open: " + ($open -join '; ')) -ForegroundColor Red
            return @{ Output = @($r.Output); Code = 1 }
        }
        return @{ Output = @($r.Output); Code = 0 }
    }
    function Invoke-Acceptance {
        $harness = Join-Path $root 'game/tests/opencode_acceptance.gd'
        if (-not (Test-Path $harness)) {
            return @{ Output = @('{"suite":"opencode_acceptance","status":"BLOCKED","checks":1,"detail":"game/tests/opencode_acceptance.gd has not been imported yet (task T-H01)"}'); Code = 3 }
        }
        return Invoke-Native $godot @('--headless', '--path', 'game', '--script', 'res://tests/opencode_acceptance.gd')
    }

    $suites = if ($Suite -eq 'all') {
        @('balance', 'roster_fourth_unit', 'sun_archer_role', 'assets', 'smoke', 'sim', 'guide', 'i18n', 'era_roster',
          'era_up', 'turret_mounts', 'guide_playtest', 'duel', 'perf', 'probe', 'acceptance', 'difficulty', 'mega_balance', 'package',
          'export', 'soak', 'class_names', 'keyboard_shortcuts', 'hud_crunch',
          'issue232_feedback', 'issue232_pixel_candidate', 'duplication', 'turret_balance', 'music',
          'special_cinematic')
    } else {
        @($Suite)
    }

    $results = @()
    foreach ($name in $suites) {
        Write-Host ""
        Write-Host "=== suite: $name ===" -ForegroundColor Cyan
        $started = Get-Date
        $output = @()
        $code = 0

        switch ($name) {
            'smoke' {
                if (-not (Test-Path $godot)) { $code = 127; $output += "godot not found: $godot" }
                else {
                    $r = Invoke-Native $godot @('--headless', '--path', 'game', '--script', 'res://tests/scene_smoke.gd')
                    $output = $r.Output; $code = $r.Code
                }
            }
            'keyboard_shortcuts' {
                $r = Invoke-Native $godot @('--headless', '--path', 'game', '--script', 'res://tests/keyboard_shortcuts.gd')
                $output = $r.Output; $code = $r.Code
            }
            'hud_crunch' {
                $harness = Join-Path $root 'game/tests/hud_crunch_check.gd'
                if (-not (Test-Path $godot)) { $code = 127; $output += "godot not found: $godot" }
                elseif (-not (Test-Path $harness)) {
                    $output = @('{"suite":"hud_crunch","status":"BLOCKED","checks":1,"detail":"game/tests/hud_crunch_check.gd does not exist"}')
                    $code = 3
                }
                else {
                    $r = Invoke-Native $godot @('--headless', '--path', 'game', '--script', 'res://tests/hud_crunch_check.gd')
                    $output = $r.Output; $code = $r.Code
                }
            }
            'issue232_feedback' {
                $r = Invoke-Native $godot @('--headless', '--path', 'game', '--script', 'res://tests/issue232_feedback.gd')
                $output = $r.Output; $code = $r.Code
            }
            'issue232_pixel_candidate' {
                $r = Invoke-Native $python @('pipelines/issue232_pixel_grid_candidate.py', '--check')
                $output = $r.Output; $code = $r.Code
            }
            'sim' {
                if (-not (Test-Path $godot)) { $code = 127; $output += "godot not found: $godot" }
                else {
                    $r = Invoke-Native $godot @('--headless', '--path', 'game', '--script', 'res://tests/match_sim.gd', '--', '--seed=12345')
                    $output = $r.Output; $code = $r.Code
                }
            }
            'guide' {
                # Player-experience lane: the field guide, first-battle briefing and guided
                # practice read their data and drive their scenes without a window.
                $harness = Join-Path $root 'game/tests/guide_check.gd'
                if (-not (Test-Path $godot)) { $code = 127; $output += "godot not found: $godot" }
                elseif (-not (Test-Path $harness)) {
                    $output = @('{"suite":"guide","status":"BLOCKED","checks":1,"detail":"game/tests/guide_check.gd does not exist yet"}')
                    $code = 3
                }
                else {
                    $r = Invoke-Native $godot @('--headless', '--path', 'game', '--script', 'res://tests/guide_check.gd')
                    $output = $r.Output; $code = $r.Code
                }
            }
            'guide_playtest' {
                # Real-scene interaction for the player-experience scenes; automated
                # interaction is not human playtesting (T-P06 stays open).
                $harness = Join-Path $root 'game/tests/guide_playtest.gd'
                if (-not (Test-Path $godot)) { $code = 127; $output += "godot not found: $godot" }
                elseif (-not (Test-Path $harness)) {
                    $output = @('{"suite":"guide_playtest","status":"BLOCKED","checks":1,"detail":"game/tests/guide_playtest.gd does not exist yet"}')
                    $code = 3
                }
                else {
                    $r = Invoke-Native $godot @('--headless', '--path', 'game', '--script', 'res://tests/guide_playtest.gd')
                    $output = $r.Output; $code = $r.Code
                }
            }
            'balance' {
                $r = Invoke-Native $python @('tests/balance_check.py')
                $output = $r.Output; $code = $r.Code
            }
            'turret_balance' {
                $r = Invoke-Native $python @('-m', 'unittest', 'tests.test_turret_balance')
                $output = $r.Output; $code = $r.Code
            }
            'roster_fourth_unit' {
                $r = Invoke-Native $python @('tests/roster_fourth_unit_check.py')
                $output = $r.Output; $code = $r.Code
            }
            'i18n' {
                # Issue #77: DE/EN localization parity (same keys, same {placeholders}, no
                # empty strings, no duplicate keys). Pure Python, no Godot.
                $r = Invoke-Native $python @('tests/i18n_check.py')
                $output = $r.Output; $code = $r.Code
            }
            'sun_archer_role' {
                # Issue #24: the Sun Archer's lane role - a declared preferred target that
                # is a real counter in the combat matrix and is read by the targeting rule.
                $harness = Join-Path $root 'tests/sun_archer_role_check.py'
                if (-not (Test-Path $harness)) {
                    $output = @('{"suite":"sun_archer_role","status":"BLOCKED","checks":1,"detail":"tests/sun_archer_role_check.py does not exist"}')
                    $code = 3
                }
                else {
                    $r = Invoke-Native $python @('tests/sun_archer_role_check.py')
                    $output = $r.Output; $code = $r.Code
                }
            }
            'assets' {
                # The art-integration checks, including the animation audits: the pixel
                # audit (tests/animation_audit_check.py) and the animation data check
                # (tests/animation_data_check.py) must run with the assets suite, so a
                # frozen or unwired cycle is a red suite and not a silent one.
                $output = @(); $code = 0
                foreach ($check in @('tests/audio_check.py', 'tests/asset_integrity.py', 'tests/animation_audit_check.py', 'tests/animation_data_check.py', 'tests/crunch_era16_asset_check.py')) {
                    $r = Invoke-Native $python @($check)
                    $output += $r.Output
                    if ($r.Code -ne 0) { $code = $r.Code }
                }
            }
            'music' {
                $output = @(); $code = 0
                $r = Invoke-Native $python @('tests/music_check.py')
                $output += $r.Output
                if ($r.Code -ne 0) { $code = $r.Code }
                if (-not (Test-Path $godot)) {
                    $output += "godot not found: $godot"
                    if ($code -eq 0) { $code = 127 }
                }
                else {
                    $r = Invoke-Native $godot @('--headless', '--path', 'game', '--script', 'res://tests/music_crossfade.gd')
                    $output += $r.Output
                    if ($r.Code -ne 0) { $code = $r.Code }
                }
            }
            'duel' {
                $harness = Join-Path $root 'game/tests/duel.gd'
                if (-not (Test-Path $harness)) {
                    # No harness yet: this is BLOCKED, not PASS and not a code failure.
                    $output = @('{"suite":"duel","status":"BLOCKED","checks":1,"detail":"game/tests/duel.gd does not exist yet"}')
                    $code = 3
                }
                else {
                    $r = Invoke-Native $godot @('--headless', '--path', 'game', '--script', 'res://tests/duel.gd')
                    $output = $r.Output; $code = $r.Code
                }
            }
            'base_defence' {
                $harness = Join-Path $root 'game/tests/base_defence.gd'
                if (-not (Test-Path $harness)) {
                    $output = @('{"suite":"base_defence","status":"BLOCKED","checks":1,"detail":"game/tests/base_defence.gd does not exist yet"}')
                    $code = 3
                }
                else {
                    $r = Invoke-Native $godot @('--headless', '--path', 'game', '--script', 'res://tests/base_defence.gd')
                    $output = $r.Output; $code = $r.Code
                }
            }
            'difficulty' {
                # The five-tier ladder (docs/GAME_DESIGN_SPEC.md §3, WP3). Deterministic and
                # headless: it plays whole scripted matches on every rung and compares the
                # results, so it is slow by design (whole matches across five tiers and policies).
                $harness = Join-Path $root 'game/tests/difficulty.gd'
                if (-not (Test-Path $godot)) { $code = 127; $output += "godot not found: $godot" }
                elseif (-not (Test-Path $harness)) {
                    $output = @('{"suite":"difficulty","status":"BLOCKED","checks":1,"detail":"game/tests/difficulty.gd does not exist yet"}')
                    $code = 3
                }
                else {
                    $r = Invoke-Native $godot @('--headless', '--path', 'game', '--script', 'res://tests/difficulty.gd')
                    $output = $r.Output; $code = $r.Code
                }
            }
            'mega_balance' {
                $harness = Join-Path $root 'game/tests/mega_balance.gd'
                if (-not (Test-Path $godot)) { $code = 127; $output += "godot not found: $godot" }
                elseif (-not (Test-Path $harness)) {
                    $output = @('{"suite":"mega_balance","status":"BLOCKED","checks":1,"detail":"game/tests/mega_balance.gd does not exist yet"}')
                    $code = 3
                }
                else {
                    $r = Invoke-Native $godot @('--headless', '--path', 'game', '--script', 'res://tests/mega_balance.gd')
                    $output = $r.Output; $code = $r.Code
                }
            }
            'perf' {
                $harness = Join-Path $root 'game/tests/perf.gd'
                if (-not (Test-Path $harness)) {
                    $output = @('{"suite":"perf","status":"BLOCKED","checks":1,"detail":"game/tests/perf.gd does not exist yet"}')
                    $code = 3
                }
                else {
                    $r = Invoke-Native $godot @('--headless', '--path', 'game', '--script', 'res://tests/perf.gd')
                    $output = $r.Output; $code = $r.Code
                }
            }
            'soak' {
                # The committed gate for the 15-minute soak (docs/qa/SOAK_TEST.md): it parses
                # the recorded soak log and asserts the documented beta thresholds. Pure Python,
                # no Godot, so it runs on any machine in a second.
                #
                # The live 15-minute soak is a separate, opt-in suite (`soak_live`): a 900 s
                # wall-clock run does not belong in the fast `all` sweep, and the two gates
                # have different jobs - one judges a recorded measurement, the other produces
                # a fresh one. PowerShell's `switch` runs every matching branch, so a single
                # 'soak' case could not host both without the second silently replacing the
                # first result. They are separate cases for that reason.
                $harness = Join-Path $root 'tests/soak_check.py'
                if (-not (Test-Path $harness)) {
                    $output = @('{"suite":"soak","status":"BLOCKED","checks":1,"detail":"tests/soak_check.py does not exist yet"}')
                    $code = 3
                }
                else {
                    $r = Invoke-Native $python @('tests/soak_check.py')
                    $output = $r.Output; $code = $r.Code
                }
            }
            'soak_live' {
                # The live soak produces a fresh 15-minute measurement: it runs full default
                # matches through the real frame loop and asserts the performance floors. It
                # is opt-in because it costs 900 s of wall clock; the recorded-fixture gate
                # above is what the fast sweep judges.
                $harness = Join-Path $root 'tests/soak_perf.py'
                if (-not (Test-Path $harness)) {
                    $output = @('{"suite":"soak_live","status":"BLOCKED","checks":1,"detail":"tests/soak_perf.py does not exist yet"}')
                    $code = 3
                }
                else {
                    $r = Invoke-Native $python @('tests/soak_perf.py', '--mode', 'godot')
                    $output = $r.Output; $code = $r.Code
                }
            }
            'probe' {
                $r = Invoke-Probe
                $output = $r.Output; $code = $r.Code
            }
            'probe_pause' {
                $r = Invoke-Probe -Only 'PAUSE'
                $output = $r.Output; $code = $r.Code
            }
            'probe_turret' {
                $r = Invoke-Probe -Only 'TURRET'
                $output = $r.Output; $code = $r.Code
            }
            'probe_xp' {
                $r = Invoke-Probe -Only 'XP'
                $output = $r.Output; $code = $r.Code
            }
            'acceptance' {
                $r = Invoke-Acceptance
                $output = $r.Output; $code = $r.Code
            }
            'controller' {
                # REQ-F06 / T-J01: the controller's own invariants, checked without a model
                # session. BLOCKED until the checker exists, never silently green.
                $harness = Join-Path $root 'tests/controller_check.py'
                if (-not (Test-Path $harness)) {
                    $output = @('{"suite":"controller","status":"BLOCKED","checks":1,"detail":"tests/controller_check.py does not exist yet (task T-J01)"}')
                    $code = 3
                }
                else {
                    $r = Invoke-Native $python @('tests/controller_check.py')
                    $output = $r.Output; $code = $r.Code
                }
            }
            'class_names' {
                # A GDScript class-name collision stops the project from parsing, and a
                # parse error is invisible to every other gate: the build scripts and the
                # art gates still pass, and only a player sees a game that will not start.
                # This gate reads the sources and flags an inner class that hides a global
                # one. It needs no engine, so it runs on any machine in under a second.
                $harness = Join-Path $root 'tests/class_name_collision_check.py'
                if (-not (Test-Path $harness)) {
                    $output = @('{"suite":"class_names","status":"BLOCKED","checks":1,"detail":"tests/class_name_collision_check.py does not exist yet"}')
                    $code = 3
                }
                else {
                    $r = Invoke-Native $python @('tests/class_name_collision_check.py')
                    $output = $r.Output; $code = $r.Code
                }
            }
            'duplication' {
                # The duplication guard: no new exact 8-line block shared by two files
                # outside the block-specific deferred list in the checker. Pure Python,
                # no Godot, so it runs on any machine in under a second.
                $harness = Join-Path $root 'tests/duplication_check.py'
                if (-not (Test-Path $harness)) {
                    $output = @('{"suite":"duplication","status":"BLOCKED","checks":1,"detail":"tests/duplication_check.py does not exist yet"}')
                    $code = 3
                }
                else {
                    $r = Invoke-Native $python @('tests/duplication_check.py')
                    $output = $r.Output; $code = $r.Code
                }
            }
            'era_roster' {
                # Crunch 2026-12-16: 4 units + 3 turrets per era, old-era field units
                # cleared on advance (both sides), turrets stay standing.
                $harness = Join-Path $root 'game/tests/era_roster.gd'
                if (-not (Test-Path $godot)) { $code = 127; $output += "godot not found: $godot" }
                elseif (-not (Test-Path $harness)) {
                    $output = @('{"suite":"era_roster","status":"BLOCKED","checks":1,"detail":"game/tests/era_roster.gd does not exist yet"}')
                    $code = 3
                }
                else {
                    $r = Invoke-Native $godot @('--headless', '--path', 'game', '--script', 'res://tests/era_roster.gd')
                    $output = $r.Output; $code = $r.Code
                }
            }
            'era_up' {
                # Issue #235: the era-up celebration banner, enemy warning, persistent
                # era display and the twelve era symbols (also wired into smoke).
                $harness = Join-Path $root 'game/tests/era_up_check.gd'
                if (-not (Test-Path $godot)) { $code = 127; $output += "godot not found: $godot" }
                elseif (-not (Test-Path $harness)) {
                    $output = @('{"suite":"era_up","status":"BLOCKED","checks":1,"detail":"game/tests/era_up_check.gd does not exist yet"}')
                    $code = 3
                }
                else {
                    $r = Invoke-Native $godot @('--headless', '--path', 'game', '--script', 'res://tests/era_up_check.gd')
                    $output = $r.Output; $code = $r.Code
                }
            }
            'turret_mounts' {
                # Issue #241: per-era base anchors, enemy mirroring and shot origins.
                $harness = Join-Path $root 'game/tests/turret_mounts.gd'
                if (-not (Test-Path $godot)) { $code = 127; $output += "godot not found: $godot" }
                elseif (-not (Test-Path $harness)) {
                    $output = @('{"suite":"turret_mounts","status":"BLOCKED","checks":1,"detail":"game/tests/turret_mounts.gd does not exist yet"}')
                    $code = 3
                }
                else {
                    $r = Invoke-Native $godot @('--headless', '--path', 'game', '--script', 'res://tests/turret_mounts.gd')
                    $output = $r.Output; $code = $r.Code
                }
            }
            'special_cinematic' {
                # Issue #237: the era special cinematic (build-up -> descent -> impact ->
                # aftermath, 5-10 s at 1x, damage at impact only, both sides).
                $harness = Join-Path $root 'game/tests/special_cinematic.gd'
                if (-not (Test-Path $godot)) { $code = 127; $output += "godot not found: $godot" }
                elseif (-not (Test-Path $harness)) {
                    $output = @('{"suite":"special_cinematic","status":"BLOCKED","checks":1,"detail":"game/tests/special_cinematic.gd does not exist yet"}')
                    $code = 3
                }
                else {
                    $r = Invoke-Native $godot @('--headless', '--path', 'game', '--script', 'res://tests/special_cinematic.gd')
                    $output = $r.Output; $code = $r.Code
                }
            }
                    $output = $r.Output; $code = $r.Code
                }
            }
            'era_feedback' {
                # Task-41 / REQ-I04: the era-advance banner, sound cue and event-log entry,
                # checked statically against the real GDScript and JSON (no Godot needed).
                $harness = Join-Path $root 'tests/era_feedback_check.py'
                if (-not (Test-Path $harness)) {
                    $output = @('{"suite":"era_feedback","status":"BLOCKED","checks":1,"detail":"tests/era_feedback_check.py does not exist yet"}')
                    $code = 3
                }
                else {
                    $r = Invoke-Native $python @('tests/era_feedback_check.py')
                    $output = $r.Output; $code = $r.Code
                }
            }
            'artq' {
                # The pixel gates from tests/phase03_qa.py as a suite of their own. Deliberately
                # NOT part of -Suite all: these measure provisional art, and a red art gate must
                # not block a code task (AGENTS.md). A red run here is a real finding, not a
                # pipeline failure.
                #
                # phase03_qa.py writes a report and exits 0 whatever the gates say, so judging
                # its exit code reported PASS with 0 checks while two gates were failing. The
                # suite therefore reads the report it just wrote and counts the gate verdicts.
                $r = Invoke-Native $python @('tests/phase03_qa.py')
                $output = $r.Output
                $reportPath = Join-Path $root 'reports/phase03_qa.json'
                if (-not (Test-Path $reportPath)) {
                    $output += '{"suite":"artq","status":"BLOCKED","checks":1,"detail":"phase03_qa.py wrote no report"}'
                    $code = 3
                }
                else {
                    $qa = Get-Content -Path $reportPath -Raw | ConvertFrom-Json
                    $totals = $qa.summary.gate_totals
                    $checks = 0
                    $failed = @()
                    foreach ($gate in $totals.PSObject.Properties) {
                        $v = $gate.Value
                        $checks += [int]$v.PASS + [int]$v.FAIL + [int]$v.'NOT VERIFIED' + [int]$v.'NOT APPLICABLE'
                        if ([int]$v.FAIL -gt 0) { $failed += ("{0}={1}" -f $gate.Name, $v.FAIL) }
                    }
                    $status = if ($failed.Count -gt 0) { 'FAIL' } else { 'PASS' }
                    $detail = if ($failed.Count -gt 0) { 'open pixel gates: ' + ($failed -join ', ') } else { 'every pixel gate passes' }
                    $output += (@{ suite = 'artq'; status = $status; checks = $checks; failed = $failed; detail = $detail } | ConvertTo-Json -Compress)
                    $code = if ($failed.Count -gt 0) { 1 } else { 0 }
                }
            }
            'package' {
                # Structural packaging is platform-independent because the checker uses a
                # fixture executable. It does not claim the real Windows export ran.
                $harness = Join-Path $root 'tests/package_release_check.py'
                if (-not (Test-Path $harness)) {
                    $output = @('{"suite":"package_release","status":"BLOCKED","checks":1,"detail":"tests/package_release_check.py does not exist"}')
                    $code = 3
                }
                else {
                    $r = Invoke-Native $python @('tests/package_release_check.py')
                    $output = $r.Output; $code = $r.Code
                }
            }
            'export' {
                $script = Join-Path $root 'scripts/verify_export.ps1'
                if (Test-Path $script) {
                    $verifyArgs = @('-ExecutionPolicy', 'Bypass', '-File', $script)
                    if ($Interactive) { $verifyArgs += '-Interactive' }
                    $r = Invoke-Native 'powershell' $verifyArgs
                    $output = $r.Output; $code = $r.Code
                } else {
                    $code = 1
                    $output = @('scripts/verify_export.ps1 is missing')
                }
            }
        }

        $duration = [math]::Round(((Get-Date) - $started).TotalSeconds, 1)
        if (-not $Quiet) { $output | Where-Object { $_ -notmatch '^(WARNING|ERROR): |^   at: ' } | Write-Host }

        $json = $null
        foreach ($line in $output) {
            if ($line -is [string] -and $line.TrimStart().StartsWith('{')) {
                try { $json = $line | ConvertFrom-Json } catch { $json = $null }
            }
        }
        # Exit code 3 means BLOCKED (a prerequisite the project cannot legally supply
        # itself, such as the Godot export templates). BLOCKED is not PASS and it is not a
        # code failure either: it is named, reported, and it does not mask the other suites.
        $status = if ($code -eq 0) { 'PASS' } elseif ($code -eq 3) { 'BLOCKED' } else { 'FAIL' }
        $checks = if ($json -and $json.PSObject.Properties.Name -contains 'checks') { $json.checks } else { 0 }
        $results += [pscustomobject]@{
            suite    = $name
            status   = $status
            exitCode = $code
            checks   = $checks
            seconds  = $duration
        }
        $colour = switch ($status) { 'PASS' { 'Green' } 'BLOCKED' { 'Yellow' } default { 'Red' } }
        Write-Host ("-> {0}: {1} ({2} checks, {3}s)" -f $name, $status, $checks, $duration) -ForegroundColor $colour
    }

    $reportDir = Join-Path $root 'reports'
    if (-not (Test-Path $reportDir)) { New-Item -ItemType Directory -Path $reportDir | Out-Null }
    $payload = [pscustomobject]@{
        generatedAt = (Get-Date).ToString('o')
        suites      = $results
        status      = if ($Suite -eq 'soak' -and $results[0].status -eq 'BLOCKED') { 'BLOCKED' }
        elseif (@($results | Where-Object { $_.status -eq 'FAIL' }).Count -eq 0) {
            if (@($results | Where-Object { $_.status -eq 'BLOCKED' }).Count -gt 0) { 'PASS_WITH_BLOCKED' } else { 'PASS' }
        } else { 'FAIL' }
    }
    $payload | ConvertTo-Json -Depth 5 | Set-Content -Path (Join-Path $reportDir '_suites.json') -Encoding UTF8

    Write-Host ""
    $overallColour = switch ($payload.status) { 'PASS' { 'Green' } 'PASS_WITH_BLOCKED' { 'Yellow' } default { 'Red' } }
    Write-Host ("OVERALL: {0}" -f $payload.status) -ForegroundColor $overallColour
    if ($payload.status -eq 'FAIL') { exit 1 }
    if ($payload.status -in @('BLOCKED', 'PASS_WITH_BLOCKED')) { exit 3 }
    exit 0
}
finally {
    Pop-Location
}
