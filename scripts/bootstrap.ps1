# The Twelfth Age - project-local bootstrap (Windows, PowerShell 7 or 5.1)
#
# Rebuilds the toolchain that docs/DEPENDENCIES.md pins, entirely inside this
# project directory: no admin rights, no PATH or registry changes, no global
# installs, localhost only, no paid services.
#
# It is idempotent: every step is skipped when the artefact is already there, so
# running it on a working checkout does nothing. Nothing here deletes or
# overwrites an existing installation unless -Force is given for that step.
#
#   pwsh -File scripts/bootstrap.ps1 -Step status     # report what is present
#   pwsh -File scripts/bootstrap.ps1 -Step all        # toolchain + models
#   pwsh -File scripts/bootstrap.ps1 -Step tools      # toolchain only
#   pwsh -File scripts/bootstrap.ps1 -Step models     # model weights only
#
# Status of this script: reviewed and syntax-validated, and every command in it is
# the one the working installation was built with (see docs/DEPENDENCIES.md). It
# has NOT been executed end-to-end on a clean machine, because that would mean
# reinstalling a working toolchain; that first run is the remaining verification
# step and it is recorded as such in docs/REPRODUCIBILITY.md.

[CmdletBinding()]
param(
    [ValidateSet('status', 'all', 'tools', 'models', 'venv', 'godot')]
    [string]$Step = 'status',
    [switch]$Force
)

$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
Set-Location $Root

# --- pins (single source of truth: docs/DEPENDENCIES.md) ---------------------
$Pin = [ordered]@{
    GodotVersion   = '4.7.2-stable'
    GodotZip       = 'Godot_v4.7.2-stable_win64.exe.zip'
    GodotUrl       = 'https://github.com/godotengine/godot/releases/download/4.7.2-stable/Godot_v4.7.2-stable_win64.exe.zip'
    GodotSha512    = '83decd58fdf67b9d657958a1ae6bf1929c20785315a81effe245874cdc57acb709bf868e00778a96984338c1b29dafdb453c6847747694621c6ecf5da2259993'
    ComfyTag       = 'v0.47.5'
    ComfyUrl       = 'https://github.com/Comfy-Org/ComfyUI.git'
    ForgeCommit    = '3a398aa2da4fde1982061c9d9b5b5ac1aaf799e2'
    ForgeUrl       = 'https://github.com/Noamcelermajer/comfyui-text-to-sprite-mcp.git'
    UvVersion      = '0.13.13'
    UvZip          = 'uv-x86_64-pc-windows-msvc.zip'
    UvUrl          = 'https://github.com/astral-sh/uv/releases/download/0.13.13/uv-x86_64-pc-windows-msvc.zip'
    PythonVersion  = '3.12'
    TorchIndex     = 'https://download.pytorch.org/whl/cu128'
    TorchPins      = @('torch==2.9.1+cu128', 'torchvision==0.24.1+cu128', 'torchaudio')
    ProjectPkgs    = @('pillow==13.0.0', 'scipy', 'numpy', 'requests')
}

$Python = Join-Path $Root 'tools\venv\Scripts\python.exe'
$Comfy  = Join-Path $Root 'tools\comfyui'
$Forge  = Join-Path $Root 'tools\sprite-forge'
$Uv     = Join-Path $Root 'tools\uv\uv.exe'
$Py312  = Join-Path $Root 'tools\python312'
$Godot  = Join-Path $Root 'tools\godot\Godot_v4.7.2-stable_win64.exe'

function Write-Step($text) { Write-Host "`n== $text" -ForegroundColor Cyan }
function Test-Have($path) { Test-Path -LiteralPath $path }

function Show-Status {
    Write-Step 'toolchain status'
    $rows = @(
        @{ name = 'uv';                path = $Uv;                                  hint = 'bootstrap.ps1 -Step tools' },
        @{ name = 'CPython 3.12';      path = $Py312;                                hint = 'bootstrap.ps1 -Step tools' },
        @{ name = 'project venv';      path = $Python;                               hint = 'bootstrap.ps1 -Step venv' },
        @{ name = 'ComfyUI';           path = (Join-Path $Comfy 'main.py');          hint = 'bootstrap.ps1 -Step tools' },
        @{ name = 'ComfyUI venv';      path = (Join-Path $Comfy 'venv\Scripts\python.exe'); hint = 'bootstrap.ps1 -Step tools' },
        @{ name = 'Sprite Forge';      path = (Join-Path $Forge 'forge.py');        hint = 'bootstrap.ps1 -Step tools' },
        @{ name = 'Godot 4.7.2';       path = $Godot;                                hint = 'bootstrap.ps1 -Step godot' },
        @{ name = 'FLUX.2 Klein 4B';   path = (Join-Path $Comfy 'models\diffusion_models\flux-2-klein-4b-fp8.safetensors'); hint = 'bootstrap.ps1 -Step models' }
    )
    foreach ($r in $rows) {
        $ok = Test-Have $r.path
        $mark = 'MISSING'
        $hint = $r.hint
        if ($ok) { $mark = 'present'; $hint = '' }
        $color = 'Yellow'
        if ($ok) { $color = 'Green' }
        Write-Host ("  {0,-18} {1,-8} {2}" -f $r.name, $mark, $hint) -ForegroundColor $color
    }
    Write-Host ''
    Write-Host 'Model weights are never committed; the manifest with sizes, licences and SHA256'
    Write-Host 'is tools/MODELS.md.' -ForegroundColor DarkGray
}

function Install-Uv {
    if ((Test-Have $Uv) -and -not $Force) { Write-Host '  uv present, skipped'; return }
    Write-Step "uv $($Pin.UvVersion)"
    $tmp = Join-Path $env:TEMP $Pin.UvZip
    Invoke-WebRequest -Uri $Pin.UvUrl -OutFile $tmp
    New-Item -ItemType Directory -Force -Path (Join-Path $Root 'tools\uv') | Out-Null
    Expand-Archive -LiteralPath $tmp -DestinationPath (Join-Path $Root 'tools\uv') -Force
    Remove-Item $tmp -Force
    & $Uv --version
}

function Install-Python312 {
    if ((Test-Have $Py312) -and -not $Force) { Write-Host '  CPython 3.12 present, skipped'; return }
    Write-Step "CPython $($Pin.PythonVersion) (project-local)"
    & $Uv python install $Pin.PythonVersion --install-dir $Py312
}

function Install-ProjectVenv {
    if ((Test-Have $Python) -and -not $Force) { Write-Host '  project venv present, skipped'; return }
    Write-Step 'project venv (Pillow, numpy, scipy, requests)'
    python -m venv (Join-Path $Root 'tools\venv')
    & $Python -m pip install --disable-pip-version-check $Pin.ProjectPkgs
}

function Install-Comfy {
    if ((Test-Have (Join-Path $Comfy 'main.py')) -and -not $Force) {
        Write-Host '  ComfyUI present, skipped'
    } else {
        Write-Step "ComfyUI $($Pin.ComfyTag)"
        git clone --branch $Pin.ComfyTag --depth 1 $Pin.ComfyUrl $Comfy
    }
    $comfyPy = Join-Path $Comfy 'venv\Scripts\python.exe'
    if ((Test-Have $comfyPy) -and -not $Force) { Write-Host '  ComfyUI venv present, skipped'; return }
    Write-Step 'ComfyUI venv (torch cu128, then requirements.txt at the pinned tag)'
    Push-Location $Comfy
    try {
        & $Uv venv --python (Join-Path $Py312 'cpython-3.12.16-windows-x86_64-none\python.exe') venv
        $env:VIRTUAL_ENV = Join-Path $Comfy 'venv'
        & $Uv pip install @($Pin.TorchPins) --index-url $Pin.TorchIndex
        & $Uv pip install -r requirements.txt
    } finally { Pop-Location }
}

function Install-Forge {
    if ((Test-Have (Join-Path $Forge 'forge.py')) -and -not $Force) {
        Write-Host '  Sprite Forge present, skipped'
    } else {
        Write-Step "Sprite Forge $($Pin.ForgeCommit.Substring(0,7))"
        git clone $Pin.ForgeUrl $Forge
        Push-Location $Forge
        try { git checkout $Pin.ForgeCommit } finally { Pop-Location }
    }
}

function Install-Godot {
    if ((Test-Have $Godot) -and -not $Force) { Write-Host '  Godot present, skipped'; return }
    Write-Step "Godot $($Pin.GodotVersion)"
    $tmp = Join-Path $env:TEMP $Pin.GodotZip
    Invoke-WebRequest -Uri $Pin.GodotUrl -OutFile $tmp
    $actual = (Get-FileHash -LiteralPath $tmp -Algorithm SHA512).Hash.ToLowerInvariant()
    if ($actual -ne $Pin.GodotSha512) {
        throw "Godot SHA512 mismatch; refusing to extract the unverified archive."
    }
    New-Item -ItemType Directory -Force -Path (Join-Path $Root 'tools\godot') | Out-Null
    Expand-Archive -LiteralPath $tmp -DestinationPath (Join-Path $Root 'tools\godot') -Force
    Remove-Item $tmp -Force
}

function Install-Models {
    Write-Step 'model weights via the Sprite Forge setup command (Apache-2.0 / MIT only)'
    $env:SPRITEFORGE_COMFY = $Comfy
    & $Python (Join-Path $Forge 'forge.py') setup
    Write-Host '  weights land in tools/comfyui/models; they are never committed'
}

function Test-Doctor {
    Write-Step 'doctor'
    & $Python (Join-Path $Forge 'forge.py') doctor
    & $Python tests\smoke_gpu.py
}

switch ($Step) {
    'status' { Show-Status }
    'venv'   { Install-ProjectVenv }
    'godot'  { Install-Godot }
    'models' { Install-Models }
    'tools'  {
        Install-Uv; Install-Python312; Install-ProjectVenv
        Install-Comfy; Install-Forge; Install-Godot
        Test-Doctor
        Show-Status
    }
    'all'    {
        Install-Uv; Install-Python312; Install-ProjectVenv
        Install-Comfy; Install-Forge; Install-Godot
        Install-Models; Test-Doctor
        Show-Status
    }
}
