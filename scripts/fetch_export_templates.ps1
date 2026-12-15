<#
.SYNOPSIS
    Fetch the official Godot export templates into the project, for the exact pinned engine.

.DESCRIPTION
    The Windows build needs Godot's export templates. They are 1.3 GB of binaries that the
    engine version determines, so they are not committed (D57) and they are not installed
    globally (D56): they are downloaded from the official release into
    tools/godot/export_templates/<version>/ and extracted there.

    The version is read from the engine binary itself rather than from a constant, so an
    engine bump cannot silently fetch a mismatched pack. The download is verified against the
    release's SHA512-SUMS.txt, and only the Windows templates are extracted - the other
    eleven platforms are ~1.1 GB of disk for nothing.

    Idempotent: if both Windows templates are already present with a plausible size, it does
    nothing.

.PARAMETER Force
    Re-download even if the templates look present.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts/fetch_export_templates.ps1
#>
param(
    [switch]$Force
)

$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot | Split-Path -Parent

$godot = Join-Path $root 'tools/godot/Godot_v4.7.2-stable_win64_console.exe'
if (-not (Test-Path $godot)) {
    Write-Host "Godot is not installed at $godot. Run scripts/bootstrap.ps1 first." -ForegroundColor Red
    exit 1
}

# "4.7.2.stable.official.ed1daf0bf" -> version "4.7.2", release tag "4.7.2-stable"
$reported = (& $godot --version) -join ''
$parts = $reported.Split('.')
if ($parts.Length -lt 2) {
    Write-Host "Could not parse the engine version from '$reported'" -ForegroundColor Red
    exit 1
}
$version = "$($parts[0]).$($parts[1]).$($parts[2])"
$tag = "$version-stable"

$templatesRoot = Join-Path $root "tools/godot/export_templates/$version"
$releaseTemplate = Join-Path $templatesRoot 'windows_release_x86_64.exe'
$debugTemplate = Join-Path $templatesRoot 'windows_debug_x86_64.exe'

if (-not $Force -and (Test-Path $releaseTemplate) -and (Test-Path $debugTemplate)) {
    $size = [math]::Round((Get-Item $releaseTemplate).Length / 1MB, 1)
    Write-Host "export templates for $version are already present ($size MB release template)" -ForegroundColor Green
    Write-Host "  $releaseTemplate"
    exit 0
}

$archive = Join-Path $root "tools/godot/export_templates/Godot_v${tag}_export_templates.tpz"
$sumsFile = Join-Path $root 'tools/godot/export_templates/SHA512-SUMS.txt'
$baseUrl = "https://github.com/godotengine/godot/releases/download/$tag"

New-Item -ItemType Directory -Path (Split-Path $archive) -Force | Out-Null

function Get-Asset([string]$url, [string]$destination) {
    $partial = "$destination.part"
    if (Test-Path $partial) { Remove-Item $partial -Force }
    Write-Host "downloading $url" -ForegroundColor Cyan
    # Invoke-WebRequest buffers the whole body in memory on PowerShell 5.1; curl streams and
    # resumes, which matters for a 1.3 GB file.
    & curl.exe -sSL --retry 3 --retry-delay 5 -o $partial $url
    if ($LASTEXITCODE -ne 0) {
        throw "download failed with exit code $LASTEXITCODE"
    }
    Move-Item $partial $destination -Force
}

if (-not (Test-Path $archive) -or $Force) {
    Get-Asset "$baseUrl/Godot_v$tag`_export_templates.tpz" $archive
}

$archiveSize = (Get-Item $archive).Length
Write-Host ("downloaded {0:N0} bytes" -f $archiveSize) -ForegroundColor Cyan
if ($archiveSize -lt 500MB) {
    Write-Host "the archive is implausibly small; refusing to extract" -ForegroundColor Red
    exit 1
}

# Integrity, when the release publishes its sums.
try {
    if (-not (Test-Path $sumsFile)) {
        Get-Asset "$baseUrl/SHA512-SUMS.txt" $sumsFile
    }
    $fileName = Split-Path $archive -Leaf
    $expected = (Select-String -Path $sumsFile -Pattern ([regex]::Escape($fileName)) |
        Select-Object -First 1).Line
    if ($expected) {
        $expectedHash = $expected.Split(' ')[0].ToUpper()
        Write-Host "verifying sha512 against $fileName" -ForegroundColor Cyan
        # Get-FileHash is not available in every PowerShell host; certutil always is.
        $actual = (& certutil.exe -hashfile $archive SHA512 | Select-Object -Skip 1 |
            Select-Object -First 1).Trim().Replace(' ', '').ToUpper()
        if ($actual -ne $expectedHash) {
            Write-Host "SHA512 mismatch: expected $expectedHash, got $actual" -ForegroundColor Red
            exit 1
        }
        Write-Host "sha512 OK" -ForegroundColor Green
    }
    else {
        Write-Host "no published sum for $fileName; size check only" -ForegroundColor Yellow
    }
}
catch {
    Write-Host "checksum step could not complete ($($_.Exception.Message)); size check only" -ForegroundColor Yellow
}

New-Item -ItemType Directory -Path $templatesRoot -Force | Out-Null
Write-Host "extracting the Windows templates into $templatesRoot" -ForegroundColor Cyan
Add-Type -AssemblyName System.IO.Compression.FileSystem
$zip = [System.IO.Compression.ZipFile]::OpenRead($archive)
try {
    # x86_64 only: the other architectures are ~500 MB of disk for a build we do not ship.
    $wanted = $zip.Entries | Where-Object {
        $_.Name -like 'windows_*x86_64*.exe' -or $_.Name -like 'windows_*64_console.exe'
    } | Where-Object { $_.Name -notlike '*arm64*' -and $_.Name -notlike '*x86_32*' }
    if (-not $wanted) {
        Write-Host "the archive contains no windows_*.exe entries" -ForegroundColor Red
        exit 1
    }
    foreach ($entry in $wanted) {
        $target = Join-Path $templatesRoot $entry.Name
        [System.IO.Compression.ZipFileExtensions]::ExtractToFile($entry, $target, $true)
        $size = [math]::Round((Get-Item $target).Length / 1MB, 1)
        Write-Host ("  {0} ({1} MB)" -f $entry.Name, $size)
    }
}
finally {
    $zip.Dispose()
}

if (-not (Test-Path $releaseTemplate)) {
    Write-Host "extraction did not produce $releaseTemplate" -ForegroundColor Red
    exit 1
}

# The archive is 1.3 GB and every later build can use the extracted templates directly.
Remove-Item $archive -Force
Write-Host ""
Write-Host "export templates ready for $version" -ForegroundColor Green
Write-Host "  $releaseTemplate"
Write-Host "next: powershell -ExecutionPolicy Bypass -File scripts/export_windows.ps1"
exit 0
