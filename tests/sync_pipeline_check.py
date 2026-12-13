"""Regression checks for the Godot reimport hooks and single-task Vibe runner."""

from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SYNC_SCRIPT = ROOT / "scripts" / "sync_game_assets.py"
SHOOT_SCRIPT = ROOT / "scripts" / "shoot.ps1"
RUNNER_SCRIPT = ROOT / "scripts" / "run_vibe_tasks.ps1"


def load_sync_module():
    spec = importlib.util.spec_from_file_location("sync_game_assets", SYNC_SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules["sync_game_assets"] = module
    spec.loader.exec_module(module)
    return module


def main() -> int:
    sync = load_sync_module()
    checks = 0
    failed: list[str] = []

    def expect(condition: bool, name: str) -> None:
        nonlocal checks
        checks += 1
        if not condition:
            failed.append(name)

    # 1. --check must never invoke Godot --import.
    with mock.patch.object(sync, "pack_gate", return_value=0), \
         mock.patch.object(sync, "load_acceptance", return_value={"units": {}}), \
         mock.patch.object(sync, "plan", return_value=([{"op": 1}], {"units": {}})), \
         mock.patch.object(sync, "plan_art", return_value=([], {"art": {}, "phases": {}})), \
         mock.patch.object(sync, "plan_packs", return_value={}), \
         mock.patch.object(sync, "plan_post_pack_art", return_value=([], {}, {})), \
         mock.patch.object(sync, "check", return_value=[]), \
         mock.patch.object(sync, "check_art", return_value=[]), \
         mock.patch.object(sync, "refresh_godot_import") as mock_import:
        code = sync.main(["--check"])
        expect(code == 0, "--check returns 0 when clean")
        expect(mock_import.call_count == 0, "--check never calls refresh_godot_import")

    # 2. Sync with copied files invokes refresh_godot_import unless --no-import is passed.
    with mock.patch.object(sync, "pack_gate", return_value=0), \
         mock.patch.object(sync, "load_acceptance", return_value={"units": {}}), \
         mock.patch.object(sync, "plan", return_value=([{"op": 1}], {"units": {}})), \
         mock.patch.object(sync, "plan_art", return_value=([], {"art": {}, "phases": {}})), \
         mock.patch.object(sync, "plan_packs", return_value={}), \
         mock.patch.object(sync, "plan_post_pack_art", return_value=([], {}, {})), \
         mock.patch.object(sync, "apply", return_value={"frames": 1, "copied": 1, "unchanged": 0, "pruned": 0}), \
         mock.patch.object(sync, "refresh_godot_import", return_value=0) as mock_import:
        code = sync.main([])
        expect(code == 0, "sync with copied files succeeds when import succeeds")
        expect(mock_import.call_count == 1, "sync calls refresh_godot_import when files change")

    with mock.patch.object(sync, "pack_gate", return_value=0), \
         mock.patch.object(sync, "load_acceptance", return_value={"units": {}}), \
         mock.patch.object(sync, "plan", return_value=([{"op": 1}], {"units": {}})), \
         mock.patch.object(sync, "plan_art", return_value=([], {"art": {}, "phases": {}})), \
         mock.patch.object(sync, "plan_packs", return_value={}), \
         mock.patch.object(sync, "plan_post_pack_art", return_value=([], {}, {})), \
         mock.patch.object(sync, "apply", return_value={"frames": 1, "copied": 1, "unchanged": 0, "pruned": 0}), \
         mock.patch.object(sync, "refresh_godot_import", return_value=0) as mock_import:
        code = sync.main(["--no-import"])
        expect(code == 0, "--no-import succeeds")
        expect(mock_import.call_count == 0, "--no-import skips refresh_godot_import")

    # 2b. phase09 post-pack art overrides raw pack operations on the same target path.
    shared_target = sync.ART_TARGET / "battlefield" / "field_mythic_dawn.png"
    pack_op = {"source": sync.ROOT / "assets" / "packs" / "dummy.png", "target": shared_target, "phase": "pack"}
    p09_op = {"source": sync.ROOT / "assets" / "phase09" / "battlefield" / "field_mythic_dawn.png",
              "target": shared_target, "phase": "phase09"}
    p09_entry = {"battlefield/field_mythic_dawn.png": {"bytes": 1, "sha256": "abc", "status": "PROVISIONAL",
                                                       "phase": "phase09", "origin": "local_pixel_regrid"}}
    captured_ops: list[list[dict]] = []

    def fake_check_art(ops, _manifest):
        captured_ops.append(ops)
        return []

    with mock.patch.object(sync, "pack_gate", return_value=0), \
         mock.patch.object(sync, "load_acceptance", return_value={"units": {}}), \
         mock.patch.object(sync, "plan", return_value=([{"op": 1}], {"units": {}})), \
         mock.patch.object(sync, "plan_art", return_value=([], {"art": {}, "phases": {}})), \
         mock.patch.object(sync, "plan_packs", return_value={shared_target: pack_op}), \
         mock.patch.object(sync, "plan_post_pack_art", return_value=([p09_op], p09_entry, {"phase09": {}})), \
         mock.patch.object(sync, "check", return_value=[]), \
         mock.patch.object(sync, "check_art", side_effect=fake_check_art):
        with mock.patch.object(Path, "stat", return_value=mock.Mock(st_size=2)), \
             mock.patch.object(sync, "sha256", return_value="def"):
            code = sync.main(["--check"])
            expect(code == 0, "merged phase09 check succeeds")
            expect(len(captured_ops) == 1 and len(captured_ops[0]) == 1
                   and captured_ops[0][0]["phase"] == "phase09",
                   "phase09 overrides raw pack for the same target path")

    gate_source = '''from __future__ import annotations
from dataclasses import dataclass, field


@dataclass
class Report:
    blocking: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    packs: list[str] = field(default_factory=list)
    frames: int = 0


def validate(_root):
    return Report()
'''
    with tempfile.TemporaryDirectory() as temporary:
        gate_path = Path(temporary) / "dataclass_gate.py"
        gate_path.write_text(gate_source, encoding="utf-8")
        with mock.patch.object(sync, "PACK_GATE", gate_path):
            expect(sync.pack_gate() == 0,
                   "pack_gate imports a dataclass gate on Python 3.13")

    # 3. shoot.ps1 exposes -Reimport and run_vibe_tasks.ps1 dry-runs cleanly.
    shoot_text = SHOOT_SCRIPT.read_text(encoding="utf-8")
    expect("[switch]$Reimport" in shoot_text and "--import" in shoot_text,
           "shoot.ps1 supports -Reimport with Godot --import")

    shell = shutil.which("powershell") or shutil.which("pwsh")
    if shell:
        proc = subprocess.run(
            [shell, "-ExecutionPolicy", "Bypass", "-File", str(RUNNER_SCRIPT), "-DryRun"],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        expect(proc.returncode == 0, "run_vibe_tasks.ps1 -DryRun exits 0")
        expect("T-004" in proc.stdout and "T-011" in proc.stdout,
               "run_vibe_tasks.ps1 -DryRun schedules T-004 through T-011")
        expect("--max-turns 80" in proc.stdout,
               "run_vibe_tasks.ps1 defaults to --max-turns 80")
    else:
        runner_text = RUNNER_SCRIPT.read_text(encoding="utf-8")
        expect("[switch]$DryRun" in runner_text,
               "run_vibe_tasks.ps1 exposes -DryRun")
        expect("'T-004'" in runner_text and "'T-011'" in runner_text,
               "run_vibe_tasks.ps1 schedules T-004 through T-011")
        expect("[int]$MaxTurns = 80" in runner_text and "--max-turns $MaxTurns" in runner_text,
               "run_vibe_tasks.ps1 defaults to --max-turns 80")

    print(json.dumps({
        "suite": "sync_pipeline",
        "checks": checks,
        "failed": failed,
        "status": "PASS" if not failed else "FAIL",
    }))
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
