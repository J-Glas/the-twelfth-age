"""Run python3 tests/test_early_game_smoke.py for headless opening evidence.

The Python battle harness uses canonical game data. Verify the packaged GUI
launch separately on a Windows desktop.
"""

import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "reports" / "_early_game_smoke" / "report.json"
SEED = 37
COMMAND = "python3 tests/test_early_game_smoke.py"


def play_opening():
    sys.path.insert(0, str(ROOT))
    from scripts.balance_sim import DT, BalanceSimulation, load_data

    match = BalanceSimulation(load_data(), SEED)
    player, enemy = match.sides
    if match.ended or match.time != 0 or len(match.bases) != 2:
        raise AssertionError("Invalid starting match")
    orders = ["mythic_minotaur", "mythic_sun_archer"]
    for unit in orders:
        if not match._train_unit(0, unit):
            raise AssertionError(f"Training rejected for {unit}")

    for _ in range(int(60 / DT)):
        match.step()
        if match.ended:
            raise AssertionError("Match ended before opening combat")
        damage = sum(player.damage_by_unit[unit] for unit in orders)
        if damage > 0 and enemy.damage_taken > 0:
            if not all(player.trained_by_unit[unit] for unit in orders) or not enemy.units_trained:
                raise AssertionError("Expected both orders and enemy deployment before combat")
            return {
                "train_orders": orders,
                "enemy_trained": enemy.units_trained,
                "first_player_hit_seconds": round(match.time, 3),
                "player_unit_damage": damage,
            }
    raise AssertionError("No player unit hit within 60 simulated seconds")


def run_smoke(path=REPORT):
    report = {"status": "FAIL", "command": COMMAND, "harness": "scripts/balance_sim.py", "seed": SEED}
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        report["commit"] = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True, creationflags=flags
        ).strip()
        # Isolate the simulation so a crash or hang still produces failure evidence.
        result = subprocess.run(
            [sys.executable, __file__, "--worker"], cwd=ROOT, capture_output=True,
            text=True, timeout=30, creationflags=flags,
        )
        report["exit_code"] = result.returncode
        if result.returncode or result.stderr.strip():
            report["error"] = result.stderr.strip() or "Simulation exited abnormally"
        else:
            report["opening"] = json.loads(result.stdout)
            report["status"] = "PASS"
    except (OSError, subprocess.SubprocessError, ValueError) as exc:
        report["error"] = str(exc)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


class EarlyGameSmoke(unittest.TestCase):
    def test_opening(self):
        report = run_smoke()
        self.assertEqual(report["status"], "PASS", report)

    def test_crash_and_error_output_fail(self):
        for code, error in [(-1, ""), (0, "ERROR: simulation failure")]:
            result = subprocess.CompletedProcess([], code, "{}", error)
            with (
                self.subTest(code=code),
                patch("subprocess.check_output", return_value="abc"),
                patch("subprocess.run", return_value=result),
            ):
                path = Mock()
                report = run_smoke(path)
                self.assertEqual(report["status"], "FAIL")
                self.assertEqual(json.loads(path.write_text.call_args.args[0]), report)


if __name__ == "__main__":
    if sys.argv[1:] == ["--worker"]:
        print(json.dumps(play_opening(), allow_nan=False))
    else:
        evidence = run_smoke()
        print(REPORT)
        print(json.dumps(evidence, indent=2))
        sys.exit(0 if evidence["status"] == "PASS" else 1)
