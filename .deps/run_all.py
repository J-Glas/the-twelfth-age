import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENV = dict(os.environ)
ENV["PYTHONPATH"] = str(ROOT / ".deps/py")
GODOT = ["godot", "--headless", "--path", "game", "--script"]
PY = [sys.executable]

def g(script, *args):
    return GODOT + ["res://tests/" + script, *args]

SUITES = {
    "balance": PY + ["tests/balance_check.py"],
    "roster_fourth_unit": PY + ["tests/roster_fourth_unit_check.py"],
    "sun_archer_role": PY + ["tests/sun_archer_role_check.py"],
    "assets": None,
    "smoke": g("scene_smoke.gd"),
    "sim": g("match_sim.gd", "--", "--seed=12345"),
    "guide": g("guide_check.gd"),
    "i18n": PY + ["tests/i18n_check.py"],
    "era_roster": g("era_roster.gd"),
    "turret_mounts": g("turret_mounts.gd"),
    "guide_playtest": g("guide_playtest.gd"),
    "duel": g("duel.gd"),
    "perf": g("perf.gd"),
    "probe": g("opencode_probe.gd"),
    "acceptance": g("opencode_acceptance.gd"),
    "difficulty": g("difficulty.gd"),
    "package": PY + ["tests/package_release_check.py"],
    "export": None,
    "soak": PY + ["tests/soak_check.py"],
    "class_names": PY + ["tests/class_name_collision_check.py"],
    "keyboard_shortcuts": g("keyboard_shortcuts.gd"),
    "hud_crunch": g("hud_crunch_check.gd"),
    "issue232_feedback": g("issue232_feedback.gd"),
    "issue232_pixel_candidate": PY + ["pipelines/issue232_pixel_grid_candidate.py", "--check"],
    "duplication": PY + ["tests/duplication_check.py"],
    "turret_balance": PY + ["-m", "unittest", "tests.test_turret_balance"],
    "music": None,
}

def run(name):
    if name == "assets":
        commands = [PY + [p] for p in [
            "tests/audio_check.py", "tests/asset_integrity.py",
            "tests/animation_audit_check.py", "tests/animation_data_check.py",
            "tests/crunch_era16_asset_check.py"]]
    elif name == "music":
        commands = [PY + ["tests/music_check.py"], g("music_crossfade.gd")]
    elif name == "export":
        return {"suite": name, "status": "BLOCKED", "checks": 0,
                "detail": "PowerShell and Windows export toolchain unavailable on Linux"}
    else:
        commands = [SUITES[name]]
    rows = []
    for command in commands:
        result = subprocess.run(command, cwd=ROOT, env=ENV, text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        row = {"command": command, "exitCode": result.returncode, "lines": []}
        for line in result.stdout.splitlines():
            if line.startswith("{"):
                try:
                    row["lines"].append(json.loads(line))
                except json.JSONDecodeError:
                    pass
        row["tail"] = result.stdout.splitlines()[-8:]
        rows.append(row)
    status = "PASS" if all(row["exitCode"] == 0 for row in rows) else "FAIL"
    return {"suite": name, "status": status, "commands": rows}

names = sys.argv[1:] or list(SUITES)
rows = []
for name in names:
    row = run(name)
    rows.append(row)
    Path(".deps/suites-" + names[0] + ".json").write_text(json.dumps(rows, indent=2))
    print(name, row["status"], flush=True)
Path(".deps/suites-" + names[0] + ".json").write_text(json.dumps(rows, indent=2))
print(json.dumps({"pass": sum(r["status"] == "PASS" for r in rows),
                  "fail": sum(r["status"] == "FAIL" for r in rows),
                  "blocked": sum(r["status"] == "BLOCKED" for r in rows)}))
