<#
.SYNOPSIS
    Build and package the reproducible Windows release ZIP for The Twelfth Age.

.DESCRIPTION
    Builds TheTwelfthAge.exe (unless -SkipBuild is set), stages only the three approved player
    files, writes a deterministic ZIP archive, emits SHA256 and manifest files, and verifies
    the extracted build from a fresh temporary folder.

.PARAMETER ReleaseLabel
    Release tag included in the archive and folder names (default: OpenBeta-v0.1).

.PARAMETER OutputDir
    Destination directory for the ZIP, .sha256, and .manifest.json files.

.PARAMETER GodotPath
    Optional path to Godot_v4.7.2-stable_win64_console.exe.

.PARAMETER TemplatesDir
    Optional directory containing Godot Windows export templates.

.PARAMETER SkipBuild
    Package the existing game/export/windows/TheTwelfthAge.exe without rebuilding.

.PARAMETER SkipFreshTest
    Skip extracting the ZIP into a fresh folder and running verify_export.ps1.

.PARAMETER Interactive
    Pass -Interactive through to verify_export.ps1 during fresh-folder verification.
#>
param(
    [string]$ReleaseLabel = 'OpenBeta-v0.1',
    [string]$OutputDir = '',
    [string]$GodotPath = '',
    [string]$TemplatesDir = '',
    [switch]$SkipBuild,
    [switch]$SkipFreshTest,
    [switch]$Interactive
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Push-Location $root

$stagingRoot = Join-Path $env:TEMP ('the_twelfth_age_stage_' + [guid]::NewGuid().ToString('N'))
$freshRoot = Join-Path $env:TEMP ('the_twelfth_age_fresh_' + [guid]::NewGuid().ToString('N'))

function Invoke-HiddenProcess {
    param([string]$FileName, [string[]]$Arguments)
    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = $FileName
    $quoted = @($Arguments | ForEach-Object {
        if ($_ -match '[\s"]') { '"' + ($_ -replace '"', '\"') + '"' } else { $_ }
    })
    $psi.Arguments = ($quoted -join ' ')
    $psi.UseShellExecute = $false
    $psi.CreateNoWindow = $true
    $psi.RedirectStandardOutput = $true
    $psi.RedirectStandardError = $true
    $psi.WorkingDirectory = $root
    $proc = New-Object System.Diagnostics.Process
    $proc.StartInfo = $psi
    [void]$proc.Start()
    $errTask = $proc.StandardError.ReadToEndAsync()
    $outText = $proc.StandardOutput.ReadToEnd()
    $proc.WaitForExit()
    $errText = if ($errTask) { $errTask.Result } else { '' }
    $lines = @()
    if ($outText) { $lines += @($outText -split "`r?`n") }
    if ($errText) { $lines += @($errText -split "`r?`n") }
    return @{
        Code   = $proc.ExitCode
        Output = @($lines | Where-Object { $_ -ne '' })
    }
}

function Get-FileSha256Hex {
    param([string]$Path)
    $sha = [System.Security.Cryptography.SHA256]::Create()
    $stream = [System.IO.File]::OpenRead($Path)
    try {
        $hashBytes = $sha.ComputeHash($stream)
        return ([System.BitConverter]::ToString($hashBytes)).Replace('-', '').ToLowerInvariant()
    }
    finally {
        $stream.Dispose()
        $sha.Dispose()
    }
}

function Write-Utf8NoBom {
    param([string]$Path, [string]$Text)
    [System.IO.File]::WriteAllText($Path, $Text, (New-Object System.Text.UTF8Encoding($false)))
}

try {
    if ([string]::IsNullOrWhiteSpace($OutputDir)) {
        $OutputDir = Join-Path $root 'game/export/release'
    }
    if (-not (Test-Path $OutputDir)) {
        New-Item -ItemType Directory -Path $OutputDir -Force | Out-Null
    }

    if (-not $SkipBuild) {
        $exportScript = Join-Path $root 'scripts/export_windows.ps1'
        $exportArgs = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $exportScript)
        if (-not [string]::IsNullOrWhiteSpace($GodotPath)) {
            $exportArgs += @('-GodotPath', $GodotPath)
        }
        if (-not [string]::IsNullOrWhiteSpace($TemplatesDir)) {
            $exportArgs += @('-TemplatesDir', $TemplatesDir)
        }
        Write-Host 'building Windows release executable...' -ForegroundColor Cyan
        $build = Invoke-HiddenProcess -FileName 'powershell.exe' -Arguments $exportArgs
        foreach ($line in $build.Output) { Write-Host $line }
        if ($build.Code -ne 0) {
            exit $build.Code
        }
    }

    $exeSource = Join-Path $root 'game/export/windows/TheTwelfthAge.exe'
    $noticeSource = Join-Path $root 'game/THIRD_PARTY_NOTICES.txt'
    $readmeSource = Join-Path $root 'docs/release/PLAYER_README.txt'

    foreach ($required in @($exeSource, $noticeSource, $readmeSource)) {
        if (-not (Test-Path $required)) {
            throw "Required release input is missing: $required"
        }
    }

    $verInfo = [System.Diagnostics.FileVersionInfo]::GetVersionInfo($exeSource)
    $gitRes = Invoke-HiddenProcess -FileName 'git' -Arguments @('rev-parse', '--short', 'HEAD')
    $gitCommit = if ($gitRes.Code -eq 0 -and $gitRes.Output.Count -gt 0) {
        $gitRes.Output[0].Trim()
    } else {
        'unknown'
    }

    $folderName = "TheTwelfthAge-$ReleaseLabel"
    $archiveName = "$folderName-win64.zip"
    $archivePath = Join-Path $OutputDir $archiveName
    $shaPath = "$archivePath.sha256"
    $manifestPath = Join-Path $OutputDir "$folderName-win64.manifest.json"

    # Stage only the three approved player files in a clean directory.
    $stageFolder = Join-Path $stagingRoot $folderName
    New-Item -ItemType Directory -Path $stageFolder -Force | Out-Null

    $stagedSpecs = @(
        @{ Source = $exeSource;    Rel = "$folderName/TheTwelfthAge.exe" },
        @{ Source = $noticeSource; Rel = "$folderName/THIRD_PARTY_NOTICES.txt" },
        @{ Source = $readmeSource; Rel = "$folderName/README.txt" }
    )
    foreach ($item in $stagedSpecs) {
        $dest = Join-Path $stagingRoot $item.Rel
        Copy-Item -LiteralPath $item.Source -Destination $dest -Force
    }

    # Verify the staged tree contains only the expected player files and no dev artefacts.
    $stagedFiles = @(Get-ChildItem -Path $stagingRoot -Recurse -File | Sort-Object FullName)
    $forbiddenPattern = '\.(py|gd|pdb|env|safetensors)$|(^|/)(tools|tests|\.git)(/|$)|console\.exe$'
    $manifestFiles = @()
    foreach ($file in $stagedFiles) {
        $rel = $file.FullName.Substring($stagingRoot.Length + 1).Replace('\', '/')
        if ($rel -match $forbiddenPattern) {
            throw "Forbidden entry found in staged release tree: $rel"
        }
        $manifestFiles += [pscustomobject]@{
            path   = $rel
            bytes  = [int64]$file.Length
            sha256 = Get-FileSha256Hex -Path $file.FullName
        }
    }
    $expectedRelPaths = @($stagedSpecs | ForEach-Object { $_.Rel } | Sort-Object)
    $actualRelPaths = @($manifestFiles | ForEach-Object { $_.path } | Sort-Object)
    if (($expectedRelPaths -join '|') -ne ($actualRelPaths -join '|')) {
        throw "Staged file list mismatch: expected [$($expectedRelPaths -join ', ')], got [$($actualRelPaths -join ', ')]"
    }

    # Write a deterministic ZIP archive with sorted paths and a fixed UTC timestamp.
    Add-Type -AssemblyName System.IO.Compression
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    if (Test-Path $archivePath) { Remove-Item -LiteralPath $archivePath -Force }
    $fixedTime = New-Object System.DateTimeOffset(2026, 12, 13, 0, 0, 0, [System.TimeSpan]::Zero)

    $zipStream = [System.IO.File]::Open($archivePath, [System.IO.FileMode]::CreateNew)
    try {
        $archive = New-Object System.IO.Compression.ZipArchive($zipStream, [System.IO.Compression.ZipArchiveMode]::Create, $false)
        try {
            foreach ($entryInfo in ($manifestFiles | Sort-Object path)) {
                $fullSource = Join-Path $stagingRoot ($entryInfo.path.Replace('/', '\'))
                $entry = $archive.CreateEntry($entryInfo.path, [System.IO.Compression.CompressionLevel]::Optimal)
                $entry.LastWriteTime = $fixedTime
                $inStream = [System.IO.File]::OpenRead($fullSource)
                try {
                    $outStream = $entry.Open()
                    try {
                        $inStream.CopyTo($outStream)
                    }
                    finally {
                        $outStream.Dispose()
                    }
                }
                finally {
                    $inStream.Dispose()
                }
            }
        }
        finally {
            $archive.Dispose()
        }
    }
    finally {
        $zipStream.Dispose()
    }

    $archiveBytes = [int64](Get-Item -LiteralPath $archivePath).Length
    $archiveSha256 = Get-FileSha256Hex -Path $archivePath
    Write-Utf8NoBom -Path $shaPath -Text "$archiveSha256 *$archiveName`n"

    $freshVerdict = [pscustomobject]@{
        status      = 'NOT_VERIFIED'
        checks      = 0
        detail      = 'fresh-folder verification was skipped'
        interactive = [bool]$Interactive
    }

    if (-not $SkipFreshTest) {
        New-Item -ItemType Directory -Path $freshRoot -Force | Out-Null
        [System.IO.Compression.ZipFile]::ExtractToDirectory($archivePath, $freshRoot)

        # Confirm extracted files match the manifest byte for byte before running the executable.
        $extracted = @(Get-ChildItem -Path $freshRoot -Recurse -File | Sort-Object FullName)
        if ($extracted.Count -ne $manifestFiles.Count) {
            throw "Extracted file count $($extracted.Count) does not match manifest $($manifestFiles.Count)"
        }
        foreach ($item in $manifestFiles) {
            $extractedPath = Join-Path $freshRoot ($item.path.Replace('/', '\'))
            if (-not (Test-Path $extractedPath)) {
                throw "Missing file after ZIP extraction: $($item.path)"
            }
            $extractedHash = Get-FileSha256Hex -Path $extractedPath
            if ($extractedHash -ne $item.sha256) {
                throw "SHA256 mismatch after extraction for $($item.path)"
            }
        }

        $freshExe = Join-Path $freshRoot ($folderName + '\TheTwelfthAge.exe')
        $verifyScript = Join-Path $root 'scripts/verify_export.ps1'
        $verifyArgs = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $verifyScript, '-ExePath', $freshExe)
        if (-not [string]::IsNullOrWhiteSpace($GodotPath)) {
            $verifyArgs += @('-GodotPath', $GodotPath)
        }
        if (-not [string]::IsNullOrWhiteSpace($TemplatesDir)) {
            $verifyArgs += @('-TemplatesDir', $TemplatesDir)
        }
        if ($Interactive) {
            $verifyArgs += '-Interactive'
        }

        Write-Host "verifying extracted build in fresh folder: $freshExe" -ForegroundColor Cyan
        $verify = Invoke-HiddenProcess -FileName 'powershell.exe' -Arguments $verifyArgs
        foreach ($line in $verify.Output) { Write-Host $line }

        $verifyJson = $null
        foreach ($line in $verify.Output) {
            if ($line.TrimStart().StartsWith('{')) {
                try { $verifyJson = $line | ConvertFrom-Json } catch { $verifyJson = $null }
            }
        }
        if ($verify.Code -ne 0 -or $null -eq $verifyJson -or $verifyJson.status -ne 'PASS') {
            $detail = if ($verifyJson -and $verifyJson.detail) { $verifyJson.detail } else { 'verify_export.ps1 failed' }
            throw "Fresh-folder verification failed (exit $($verify.Code)): $detail"
        }

        $freshVerdict = [pscustomobject]@{
            status      = [string]$verifyJson.status
            checks      = [int]$verifyJson.checks
            detail      = [string]$verifyJson.detail
            interactive = [bool]$Interactive
        }
    }

    $manifest = [pscustomobject]@{
        releaseLabel           = $ReleaseLabel
        archiveName            = $archiveName
        archiveBytes           = $archiveBytes
        archiveSha256          = $archiveSha256
        gitCommit              = $gitCommit
        binaryProductName      = ([string]$verInfo.ProductName).Trim()
        binaryProductVersion   = ([string]$verInfo.ProductVersion).Trim()
        binaryFileVersion      = ([string]$verInfo.FileVersion).Trim()
        binaryCopyright        = ([string]$verInfo.LegalCopyright).Trim()
        binaryCompany          = ([string]$verInfo.CompanyName).Trim()
        files                  = $manifestFiles
        freshFolderVerification = $freshVerdict
    }
    Write-Utf8NoBom -Path $manifestPath -Text (($manifest | ConvertTo-Json -Depth 6) + "`n")

    $summaryPayload = [pscustomobject]@{
        suite                 = 'package_windows_zip'
        status                = 'PASS'
        archive               = $archivePath
        bytes                 = $archiveBytes
        sha256                = $archiveSha256
        files                 = $manifestFiles.Count
        freshFolderStatus     = $freshVerdict.status
        freshFolderChecks     = $freshVerdict.checks
    }
    Write-Host ($summaryPayload | ConvertTo-Json -Compress)
    Write-Host "packaged $archivePath ($archiveBytes bytes, sha256=$archiveSha256)" -ForegroundColor Green
    exit 0
}
finally {
    if (Test-Path $stagingRoot) {
        Remove-Item -LiteralPath $stagingRoot -Recurse -Force -ErrorAction SilentlyContinue
    }
    if (Test-Path $freshRoot) {
        Remove-Item -LiteralPath $freshRoot -Recurse -Force -ErrorAction SilentlyContinue
    }
    Pop-Location
}
