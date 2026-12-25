"""Regression checks for release-toolchain integrity gates."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OFFICIAL_GODOT_WINDOWS_SHA512 = (
    "83decd58fdf67b9d657958a1ae6bf1929c20785315a81effe245874cdc57acb709bf868"
    "e00778a96984338c1b29dafdb453c6847747694621c6ecf5da2259993"
)


def test_windows_actions_are_immutable_sha_pins() -> None:
    workflow = (ROOT / ".github/workflows/windows-test.yml").read_text(encoding="utf-8")
    actions = re.findall(r"uses:\s+([^\s]+)", workflow)
    assert actions
    assert all(re.search(r"@[0-9a-f]{40}$", action) for action in actions), actions


def test_bootstrap_verifies_official_godot_digest_before_extract() -> None:
    script = (ROOT / "scripts/bootstrap.ps1").read_text(encoding="utf-8")
    assert f"GodotSha512    = '{OFFICIAL_GODOT_WINDOWS_SHA512}'" in script
    install = script.split("function Install-Godot {", 1)[1].split("function Install-Models", 1)[0]
    verify_at = install.index("Get-FileHash -LiteralPath $tmp -Algorithm SHA512")
    extract_at = install.index("Expand-Archive -LiteralPath $tmp")
    assert verify_at < extract_at
    assert "if ($actual -ne $Pin.GodotSha512)" in script


def test_template_checksum_failure_is_fatal() -> None:
    script = (ROOT / "scripts/fetch_export_templates.ps1").read_text(encoding="utf-8")
    assert "size check only" not in script
    assert 'throw "no published SHA512 sum for $fileName"' in script
    assert 'Write-Host "checksum step failed; refusing to extract' in script
    verify_at = script.index("$actual = (& certutil.exe -hashfile $archive SHA512")
    extract_at = script.index("[System.IO.Compression.ZipFile]::OpenRead($archive)")
    assert verify_at < extract_at
