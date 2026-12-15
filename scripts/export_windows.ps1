<#
.SYNOPSIS
    Build the standalone Windows prototype from a clean checkout, once.

.DESCRIPTION
    One command, one preset, one output path (REQ-E04). The build embeds the PCK, so the
    result is a single directory that runs without the Godot editor and without the project
    source.

    Export templates live inside the project (D56): this script resolves them from
    tools/godot/export_templates/<version>/ and injects the absolute path into the preset for
    the duration of the build only, restoring the committed preset afterwards. That keeps the
    preset portable (it holds no machine-specific path) while the templates stay in the
    checkout and nothing is installed into the user profile.

    If no template is found the script exits 3 (BLOCKED) and says exactly what to run. It
    never downloads anything itself.

.PARAMETER Debug
    Export with the debug template instead of the release one.

.PARAMETER GodotPath
    Optional path to Godot_v4.7.2-stable_win64_console.exe.

.PARAMETER TemplatesDir
    Optional directory that holds windows_release_x86_64.exe and windows_debug_x86_64.exe.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts/export_windows.ps1
#>
param(
    [switch]$Debug,
    [string]$GodotPath = '',
    [string]$TemplatesDir = ''
)

$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot | Split-Path -Parent
Push-Location $root
$presetPath = Join-Path $root 'game/export_presets.cfg'
$originalPreset = $null
try {
    # Resolve the Godot console binary from parameter, env var, project tools, or PATH.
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
    # Background execution policy: CreateNoWindow keeps the console binary invisible while
    # its output is still captured. Never '& $godot ...' here: that allocates a console.
    function Invoke-GodotHidden {
        param([string]$Exe, [string[]]$Arguments, [switch]$Echo)
        $psi = New-Object System.Diagnostics.ProcessStartInfo
        $psi.FileName = $Exe
        $psi.Arguments = (@($Arguments | ForEach-Object { if ($_ -match '\s') { '"' + $_ + '"' } else { $_ } }) -join ' ')
        $psi.UseShellExecute = $false
        $psi.CreateNoWindow = $true
        $psi.RedirectStandardOutput = $true
        $psi.RedirectStandardError = $true
        $proc = New-Object System.Diagnostics.Process
        $proc.StartInfo = $psi
        [void]$proc.Start()
        $errTask = $proc.StandardError.ReadToEndAsync()
        $text = $proc.StandardOutput.ReadToEnd()
        $proc.WaitForExit()
        if ($Echo) { Write-Host $text }
        if ($proc.ExitCode -ne 0) {
            Write-Host ($errTask.Result) -ForegroundColor Red
            throw "godot exited $($proc.ExitCode)"
        }
        return @($text -split "`r?`n")
    }
    if (-not (Test-Path $godot)) {
        Write-Host "Godot is not installed at $godot. Run scripts/bootstrap.ps1 first." -ForegroundColor Red
        exit 1
    }

    $reported = (Invoke-GodotHidden -Exe $godot -Arguments @('--version')) -join ''
    $parts = $reported.Split('.')
    $version = "$($parts[0]).$($parts[1]).$($parts[2])"
    $flavour = if ($Debug) { 'debug' } else { 'release' }
    $templateName = "windows_${flavour}_x86_64.exe"

    # Search explicit parameter, env var, project-local tools, Godot sibling folder, and user profile.
    $candidates = @()
    if (-not [string]::IsNullOrWhiteSpace($TemplatesDir)) {
        $candidates += (Join-Path $TemplatesDir $templateName)
    }
    if (-not [string]::IsNullOrWhiteSpace($env:THE_TWELFTH_AGE_EXPORT_TEMPLATES)) {
        $candidates += (Join-Path $env:THE_TWELFTH_AGE_EXPORT_TEMPLATES $templateName)
    }
    $candidates += (Join-Path $root "tools/godot/export_templates/$version/$templateName")
    $godotDir = Split-Path -Parent $godot
    if (-not [string]::IsNullOrWhiteSpace($godotDir)) {
        $candidates += (Join-Path $godotDir "export_templates/$version/$templateName")
    }
    if (-not [string]::IsNullOrWhiteSpace($env:APPDATA)) {
        $candidates += (Join-Path $env:APPDATA "Godot/export_templates/$version.stable/$templateName")
    }
    $candidates = @($candidates | Select-Object -Unique)
    $template = $candidates | Where-Object { Test-Path $_ } | Select-Object -First 1
    if (-not $template) {
        Write-Host "BLOCKED: no Windows $flavour export template for Godot $version." -ForegroundColor Yellow
        Write-Host "  looked in:" -ForegroundColor Yellow
        $candidates | ForEach-Object { Write-Host "    $_" -ForegroundColor Yellow }
        Write-Host "  fetch them with:" -ForegroundColor Yellow
        Write-Host "    powershell -ExecutionPolicy Bypass -File scripts/fetch_export_templates.ps1" -ForegroundColor Yellow
        exit 3
    }
    # Godot's ConfigFile parser reads a quoted value as an escaped string, so a Windows
    # path full of backslashes is a parse error ('U' after a backslash is not an escape).
    # Forward slashes are valid everywhere Godot takes a path.
    $template = $template.Replace([char]92, [char]47)
    Write-Host "using template: $template" -ForegroundColor Cyan

    $outDir = Join-Path $root 'game/export/windows'
    if (-not (Test-Path $outDir)) { New-Item -ItemType Directory -Path $outDir -Force | Out-Null }
    $outFile = Join-Path $outDir 'TheTwelfthAge.exe'
    if (Test-Path $outFile) { Remove-Item $outFile -Force }

    # Write UTF-8 without a BOM: PowerShell 5.1's Set-Content -Encoding UTF8 prepends one,
    # and a BOM on the first line makes Godot's ConfigFile parser reject the whole preset.
    function Write-Preset([string]$path, [string]$text) {
        [System.IO.File]::WriteAllText($path, $text, (New-Object System.Text.UTF8Encoding($false)))
    }

    # Inject the resolved template path for this build only.
    $originalPreset = Get-Content -Path $presetPath -Raw
    # Both slots get the template we resolved, so a debug export works with the same file.
    $patched = $originalPreset -replace 'custom_template/debug="[^"]*"', "custom_template/debug=`"$template`""
    $patched = $patched -replace 'custom_template/release="[^"]*"', "custom_template/release=`"$template`""
    Write-Preset $presetPath $patched

    # Run one headless import pass so fresh checkouts without game/.godot/ export all assets.
    Write-Host "running headless import pass..." -ForegroundColor Cyan
    [void](Invoke-GodotHidden -Exe $godot -Arguments @('--headless', '--path', 'game', '--import'))

    $mode = if ($Debug) { '--export-debug' } else { '--export-release' }
    Write-Host "exporting $mode -> $outFile" -ForegroundColor Cyan
    # Headless and windowless: an export must never take the foreground (AGENTS.md, D67).
    try {
        [void](Invoke-GodotHidden -Exe $godot -Arguments @('--headless', '--path', 'game',
            $mode, 'Windows Desktop', $outFile) -Echo)
    }
    catch {
        # A PowerShell function does not set $LASTEXITCODE, so the exit status has to come
        # from the launcher itself or the guard reads null and calls a success a failure.
        Write-Host "export failed: $($_.Exception.Message)" -ForegroundColor Red
        exit 1
    }
    if (-not (Test-Path $outFile)) {
        Write-Host "export reported success but produced no file" -ForegroundColor Red
        exit 1
    }

    $size = [math]::Round((Get-Item $outFile).Length / 1MB, 1)
    if ($size -lt 20) {
        Write-Host "the executable is only $size MB; the PCK is probably not embedded" -ForegroundColor Red
        exit 1
    }
    Write-Host "built $outFile ($size MB, PCK embedded)" -ForegroundColor Green
    Write-Host "verify it with: powershell -ExecutionPolicy Bypass -File scripts/verify_export.ps1"
    exit 0
}
finally {
    # The committed preset carries no machine-specific path. Restore it byte for byte.
    if ($null -ne $originalPreset) {
        Write-Preset $presetPath $originalPreset
    }
    Pop-Location
}
