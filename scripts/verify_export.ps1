<#
.SYNOPSIS
    Verify the exported Windows build actually runs a match.

.DESCRIPTION
    The "export" verification suite (REQ-E01, REQ-E02, REQ-E04, REQ-H08). Three outcomes, and
    they are not interchangeable:

      exit 0  PASS     the executable exists, embeds its data, starts, plays a full match
                       through the shipped code path, restarts cleanly, and names its product,
                       version and copyright from inside the artefact
      exit 3  BLOCKED  no build can exist because the export templates are not installed
      exit 1  FAIL     a build exists but does not work

    The build is asked to prove itself rather than being taken on trust: it is launched with
    `--selftest`, which drives game/scripts/selftest.gd inside the shipped binary - the same
    Battle code a player runs, with no test harness in the pack. The verdict is read from a
    file, not from stdout, because a windowed release build is not attached to a console.

    The release metadata is read from the artefact in two independent carriers - the Windows
    version resource and the packed project settings the build reports about itself - and the
    two have to agree. Nothing here is read from `game/project.godot`.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts/verify_export.ps1
#>
param(
    # Background by default. A windowed start renders through the Compatibility
    # renderer, which the headless pass never touches, but it also takes the
    # foreground; so it runs only when a human asks for it (AGENTS.md, D67).
    [switch]$Interactive,
    [string]$ExePath = '',
    [string]$GodotPath = '',
    [string]$TemplatesDir = ''
)

$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot | Split-Path -Parent

function Report([string]$status, [int]$code, [string]$detail, [int]$checks = 1) {
    $payload = [pscustomobject]@{
        suite  = 'export'
        status = $status
        checks = $checks
        detail = $detail
    }
    Write-Host ($payload | ConvertTo-Json -Compress)
    exit $code
}

# Run Godot hidden so background verification never flashes a console window.
function Get-GodotVersionHidden {
    param([string]$Exe)
    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = $Exe
    $psi.Arguments = '--version'
    $psi.UseShellExecute = $false
    $psi.CreateNoWindow = $true
    $psi.RedirectStandardOutput = $true
    $psi.RedirectStandardError = $true
    $proc = New-Object System.Diagnostics.Process
    $proc.StartInfo = $psi
    [void]$proc.Start()
    $null = $proc.StandardError.ReadToEndAsync()
    $text = $proc.StandardOutput.ReadToEnd()
    $proc.WaitForExit()
    return ($text -split "`r?`n" | Where-Object { $_ -ne '' }) -join ''
}

$localGodot = Join-Path $root 'tools/godot/Godot_v4.7.2-stable_win64_console.exe'
$godot = $localGodot
if (-not [string]::IsNullOrWhiteSpace($GodotPath)) {
    $godot = $GodotPath
}
elseif (-not [string]::IsNullOrWhiteSpace($env:THE_TWELFTH_AGE_GODOT) -and (Test-Path $env:THE_TWELFTH_AGE_GODOT)) {
    $godot = $env:THE_TWELFTH_AGE_GODOT
}
elseif (-not (Test-Path $localGodot)) {
    $cmd = Get-Command 'Godot_v4.7.2-stable_win64_console.exe' -ErrorAction SilentlyContinue
    if ($cmd -and $cmd.Source) {
        $godot = $cmd.Source
    }
}

$version = '4.7.2'
if (Test-Path $godot) {
    $reported = Get-GodotVersionHidden -Exe $godot
    $parts = $reported.Split('.')
    if ($parts.Length -ge 3) {
        $version = "$($parts[0]).$($parts[1]).$($parts[2])"
    }
}

$templateName = 'windows_release_x86_64.exe'
$templateCandidates = @()
if (-not [string]::IsNullOrWhiteSpace($TemplatesDir)) {
    $templateCandidates += (Join-Path $TemplatesDir $templateName)
}
if (-not [string]::IsNullOrWhiteSpace($env:THE_TWELFTH_AGE_EXPORT_TEMPLATES)) {
    $templateCandidates += (Join-Path $env:THE_TWELFTH_AGE_EXPORT_TEMPLATES $templateName)
}
$templateCandidates += (Join-Path $root "tools/godot/export_templates/$version/$templateName")
$godotDir = Split-Path -Parent $godot
if (-not [string]::IsNullOrWhiteSpace($godotDir)) {
    $templateCandidates += (Join-Path $godotDir "export_templates/$version/$templateName")
}
if (-not [string]::IsNullOrWhiteSpace($env:APPDATA)) {
    $templateCandidates += (Join-Path $env:APPDATA "Godot/export_templates/$version.stable/$templateName")
}
$template = $templateCandidates | Where-Object { Test-Path $_ } | Select-Object -First 1

$exe = if (-not [string]::IsNullOrWhiteSpace($ExePath)) { $ExePath } else { Join-Path $root 'game/export/windows/TheTwelfthAge.exe' }

if (-not (Test-Path $exe)) {
    if (-not $template) {
        Report 'BLOCKED' 3 "no build and no export templates for $version; run scripts/fetch_export_templates.ps1 then scripts/export_windows.ps1"
    }
    Report 'FAIL' 1 "no build at game/export/windows/TheTwelfthAge.exe; run scripts/export_windows.ps1"
}

$size = [math]::Round((Get-Item $exe).Length / 1MB, 1)
if ($size -lt 20) {
    Report 'FAIL' 1 "the executable is only $size MB, so the PCK is probably not embedded"
}

# REQ-K05, the half that the assets suite cannot see: the *build* must carry the icon.
# Measured on this project: a build exported with `application/icon=""` carries the engine
# default - one icon group whose largest image is 773 bytes (the 16/32 px engine mark).
# A build carrying the 256 px application icon is far larger, so the size floor separates
# "we set the preset" from "the binary really has it". The preset is checked here too,
# because the preset is what decides the next build.
$presets = Join-Path $root 'game/export_presets.cfg'
$iconLine = Select-String -Path $presets -Pattern '^application/icon="(.*)"$' |
    Select-Object -First 1
$iconValue = if ($iconLine) { $iconLine.Matches[0].Groups[1].Value } else { '' }
if ([string]::IsNullOrWhiteSpace($iconValue)) {
    Report 'FAIL' 1 'export_presets.cfg has application/icon="" : the next build ships the engine default icon'
}
$iconPath = Join-Path $root ('game/' + ($iconValue -replace '^res://', ''))
if (-not (Test-Path $iconPath)) {
    Report 'FAIL' 1 "the preset names $iconValue but game/$($iconValue -replace '^res://','') does not exist"
}

$pe = Join-Path $root 'tests/pe_icon_check.py'
$python = Join-Path $root 'tools/venv/Scripts/python.exe'
if (-not (Test-Path $python)) { $python = 'python' }
if (Test-Path $pe) {
    $iconVerdict = & $python $pe $exe --min-size 1024 2>&1
    $iconCode = $LASTEXITCODE
    if ($iconCode -ne 0) {
        Report 'FAIL' 1 "the built binary does not carry the application icon: $($iconVerdict -join ' ')"
    }
}

# The packaged file list. Godot's pack keeps every resource path as text in its index, and
# the PCK is embedded in this executable, so the index is inside the file. Streaming the
# search keeps a 110 MB binary out of memory and stays deterministic: found or not found.
function Test-PackEntry {
    param([string]$Path, [string]$Name)
    $chunkSize = 4MB
    $keep = $Name.Length - 1
    $stream = [System.IO.File]::OpenRead($Path)
    try {
        $buffer = New-Object byte[] ($chunkSize + $keep)
        $carry = 0
        while ($true) {
            $read = $stream.Read($buffer, $carry, $chunkSize)
            if ($read -le 0) { return $false }
            $length = $carry + $read
            $text = [System.Text.Encoding]::ASCII.GetString($buffer, 0, $length)
            if ($text.IndexOf($Name, [System.StringComparison]::Ordinal) -ge 0) { return $true }
            if ($keep -gt 0) { [System.Array]::Copy($buffer, $length - $keep, $buffer, 0, $keep) }
            $carry = $keep
        }
    }
    finally { $stream.Dispose() }
}

# REQ-H03: the notice that must accompany copies of the MIT-licensed engine has to be in
# the build, not only in the source tree. The self-test proves it is readable inside the
# running build; this proves the pack index carries it.
$notice = 'THIRD_PARTY_NOTICES.txt'
if (-not (Test-PackEntry -Path $exe -Name $notice)) {
    Report 'FAIL' 1 "the packaged file list does not contain $notice (REQ-H03)"
}

$verdictPath = Join-Path $env:TEMP ("thetwelfthage_selftest_" + [guid]::NewGuid().ToString('N') + ".json")
$stdoutPath = "$verdictPath.stdout"
try {
    Write-Host "running $exe --headless --selftest ($size MB)" -ForegroundColor Cyan
    # No --seconds= here on purpose. The self-test reads its own limit from the balance
    # data that is packed into the build (game/scripts/selftest.gd), so the artefact is
    # checked against the rules it actually ships. Passing a number here pinned the
    # check to a literal that went stale when the pacing ceiling moved from 600 s to
    # 1080 s (issue #25) and made a healthy build report a false failure.
    $argumentList = @('--headless', '--', '--selftest', "--selftest-out=$verdictPath")
    $process = Start-Process -FilePath $exe -ArgumentList $argumentList -PassThru -Wait `
        -NoNewWindow -RedirectStandardOutput $stdoutPath
    $code = $process.ExitCode

    $verdict = $null
    if (Test-Path $verdictPath) {
        $raw = (Get-Content -Path $verdictPath -Raw).Trim()
        if ($raw) { try { $verdict = $raw | ConvertFrom-Json } catch { $verdict = $null } }
    }

    if (-not $verdict) {
        $tail = ''
        if (Test-Path $stdoutPath) {
            $tail = ((Get-Content -Path $stdoutPath -Tail 3) -join ' ')
        }
        Report 'FAIL' 1 "the build produced no self-test verdict (exit $code). stdout: $tail"
    }

    if ($verdict.status -ne 'PASS') {
        Report 'FAIL' 1 ("the build self-test failed: " + ($verdict.failed -join '; '))
    }
    if ($code -ne 0) {
        Report 'FAIL' 1 "the build reported PASS but exited with code $code"
    }

    # REQ-H08: the release metadata is read from the artefact, not from the source tree, and it
    # is read from two carriers that the packager writes independently:
    #
    #   - the Windows version resource stamped into the executable (ProductName, FileVersion,
    #     LegalCopyright, CompanyName), readable from the file without running it;
    #   - the project settings packed into the PCK, which the build itself reports in the
    #     self-test verdict.
    #
    # Neither is trusted alone: if the preset and the packed settings disagree, one of them is
    # stale, so the artefact has to name the same product, version and copyright in both.
    $meta = $verdict.metadata
    if (-not $meta) {
        Report 'FAIL' 1 "the build reported no release metadata at all (REQ-H08)"
    }
    $info = [System.Diagnostics.FileVersionInfo]::GetVersionInfo($exe)
    $productName = [string]$info.ProductName
    if ($productName -ne [string]$meta.name) {
        Report 'FAIL' 1 ("the executable's product name is '$productName' but the packed project " +
            "settings say '$($meta.name)' (REQ-H08)")
    }
    # Windows stores the version as up to four numeric fields, so a packed '0.3.0' may come back
    # as '0.3.0' or '0.3.0.0'. Compare the three semantic fields and nothing else.
    $stamped = ([string]$info.ProductVersion).Split('.')
    $packed = ([string]$meta.version).Split('.')
    $sameVersion = $stamped.Length -ge 2
    for ($i = 0; $i -lt 3 -and $sameVersion; $i++) {
        if ($i -lt $packed.Length) {
            if ([string]$stamped[$i] -ne [string]$packed[$i]) { $sameVersion = $false }
        }
    }
    if (-not $sameVersion) {
        Report 'FAIL' 1 ("the executable is stamped version '$($info.ProductVersion)' but the " +
            "packed project settings say '$($meta.version)' (REQ-H08)")
    }
    $copyright = ([string]$info.LegalCopyright).Trim()
    if ($copyright -eq '' -or $copyright -ne ([string]$meta.copyright).Trim()) {
        Report 'FAIL' 1 ("the executable's copyright line is '$copyright' but the packed project " +
            "settings say '$($meta.copyright)' (REQ-H08)")
    }
    if (([string]$info.CompanyName).Trim() -eq '') {
        Report 'FAIL' 1 "the executable names no company or author in its version resource (REQ-H08)"
    }

    # Stage two: start it the way a player does. Headless never touches the renderer, so a
    # build whose Compatibility renderer is broken would pass stage one and fail on the desk.
    # Ephemeral copy: the suite must not rewrite a committed artefact on every run.
    # reports/_* is ignored, and a deliberate capture is saved to the committed name once.
    $windowed = 'windowed rendering PENDING (background mode)'
    if (-not $Interactive) {
        Write-Host 'windowed render check: PENDING - background mode never opens a window.' -ForegroundColor Yellow
        Write-Host '  run scripts/verify_export.ps1 -Interactive to exercise it on request.' -ForegroundColor Yellow
    }
    else {
        $shot = Join-Path $root 'reports/_export_build_screenshot.png'
        # Off-screen plus a windowless console: the renderer still runs, the desktop is not taken.
        $gui = Start-Process -FilePath $exe -ArgumentList @('--position', '-4000,-4000', '--windowed') -PassThru
        try {
            Start-Sleep -Seconds 8
            if ($gui.HasExited) {
                Report 'FAIL' 1 "the build exited with code $($gui.ExitCode) when started with a window"
            }
            try {
                Add-Type -AssemblyName System.Windows.Forms, System.Drawing
                $bounds = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
                $bitmap = New-Object System.Drawing.Bitmap $bounds.Width, $bounds.Height
                $graphics = [System.Drawing.Graphics]::FromImage($bitmap)
                $graphics.CopyFromScreen($bounds.Location, [System.Drawing.Point]::Empty, $bounds.Size)
                $bitmap.Save($shot, [System.Drawing.Imaging.ImageFormat]::Png)
                $graphics.Dispose()
                $bitmap.Dispose()
                Write-Host "captured $shot" -ForegroundColor Cyan
            }
            catch {
                Write-Host "screenshot unavailable: $($_.Exception.Message)" -ForegroundColor Yellow
            }
        }
        finally {
            if (-not $gui.HasExited) { Stop-Process -Id $gui.Id -Force }
        }
        $windowed = 'started windowed off-screen'
    }

    $detail = (("started headless without the editor, played {0}s, result '{1}', " +
        "both sides reached era {2}/{3}, {4} units trained, restarted cleanly; ") +
        "the pack carries {5} and the build reads it; the artefact names itself '{6}' {7}, " +
        "{8}, in both its version resource and its packed settings; {9}") -f
        $verdict.simulated_seconds, $verdict.result, $verdict.player_era, $verdict.enemy_era,
        $verdict.units_trained, $notice, $productName, $meta.version, $copyright, $windowed
    Report 'PASS' 0 $detail 20
}
finally {
    Remove-Item $verdictPath -Force -ErrorAction SilentlyContinue
    Remove-Item $stdoutPath -Force -ErrorAction SilentlyContinue
}
