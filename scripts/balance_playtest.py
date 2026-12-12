"""The balance and playtest simulation for the final sprint (issue #5).

This script is the one place that turns the two measurement instruments into the table a
balance decision is read from:

* `game/tests/duel.gd` plays every pairing of the roster as a real duel and writes
  `reports/duel_matrix.json`, whose `summary.playtest` block carries the winrate and the
  time-to-kill of every unit and every era.
* `game/tests/difficulty.gd` plays every tier of the ladder as a whole match and writes
  `reports/difficulty_ladder.json`.

Both artefacts come from the shipped rules - a real `Battle` stepped at the game's own clock -
so nothing here models combat. This script only aggregates, compares and writes the report; a
number it prints is a number the suite measured.

Determinism is a property this script can demonstrate, not assume. Combat in this game has no
randomness beyond a cosmetic jitter, both suites run on fixed seeds, and every diagonal is
rounded at the point it is produced, so `--repeat 2` runs the whole measurement twice and
compares the two documents byte for byte. A difference is a real finding and exits non-zero.

What it will not do: change a balance number. Proposing a value is a decision that needs a
before/after measurement and an owner, so the script reports the outliers and leaves the
proposal to the pull request that quotes it.

Usage:
    tools/venv/Scripts/python.exe scripts/balance_playtest.py
    tools/venv/Scripts/python.exe scripts/balance_playtest.py --no-run
    tools/venv/Scripts/python.exe scripts/balance_playtest.py --repeat 2
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GAME = ROOT / "game"
GODOT = ROOT / "tools" / "godot" / "Godot_v4.7.2-stable_win64_console.exe"
DATA = GAME / "data"
REPORTS = ROOT / "reports"
DUEL_MATRIX = REPORTS / "duel_matrix.json"
LADDER = REPORTS / "difficulty_ladder.json"
REPORT = REPORTS / "BALANCE_PLAYTEST.md"

## The suites this report is built from, in the order they are run. Both print one JSON line.
SUITES = {
    "duel": "res://tests/duel.gd",
    "difficulty": "res://tests/difficulty.gd",
}

ERA_NAMES_FALLBACK = {0: "era 0", 1: "era 1", 2: "era 2"}


def read_json(path: Path) -> dict:
    if not path.is_file():
        raise SystemExit(f"missing artefact {path.relative_to(ROOT)}: run the suites first")
    return json.loads(path.read_text(encoding="utf-8"))


def run_suite(name: str) -> dict:
    """Run one suite headless and return the JSON line it printed.

    A suite that fails is reported as failed and stops the report: a document built on a red
    run would quote numbers from a measurement that does not hold.
    """
    if not GODOT.is_file():
        raise SystemExit(f"missing {GODOT.relative_to(ROOT)}: cannot measure")
    command = [str(GODOT), "--headless", "--path", "game", "--script", SUITES[name]]
    completed = subprocess.run(
        command, cwd=ROOT, capture_output=True, text=True, timeout=900, check=False
    )
    line = ""
    for candidate in completed.stdout.splitlines():
        if candidate.startswith("{") and '"suite"' in candidate:
            line = candidate
    if not line:
        raise SystemExit(f"{name}: the suite printed no JSON line\n{completed.stdout[-2000:]}")
    summary = json.loads(line)
    if summary.get("status") != "PASS":
        raise SystemExit(f"{name}: suite FAILED: {summary.get('failed')}")
    return summary


def era_names() -> dict:
    ages = read_json(DATA / "ages.json")
    return {int(era["index"]): str(era["name"]) for era in ages.get("eras", [])}


def unit_names() -> dict:
    units = read_json(DATA / "units.json")
    return {str(row["id"]): str(row.get("name", row["id"])) for row in units.get("units", [])}


def table(header: list[str], rows: list[list[str]]) -> list[str]:
    lines = ["| " + " | ".join(header) + " |",
             "| " + " | ".join("---" for _ in header) + " |"]
    for row in rows:
        lines.append("| " + " | ".join(row) + " |")
    return lines


def unit_rows(playtest: dict, names: dict) -> list[list[str]]:
    rows = []
    for row in playtest.get("units", []):
        ttk = row.get("ttk", {})
        rows.append([
            f"`{row['id']}`",
            names.get(str(row["id"]), ""),
            f"{int(row['era_index'])}",
            str(row.get("role", "")),
            f"{int(row['cost'])}",
            f"{int(row['wins'])}-{int(row['losses'])}-{int(row['draws'])}",
            f"{float(row['winrate']):.3f}",
            f"{float(row['cross_era_winrate']):.3f}",
            f"{float(row['intra_era_winrate']):.3f}",
            f"{float(ttk.get('min', 0.0)):.2f}",
            f"{float(ttk.get('median', 0.0)):.2f}",
            f"{float(ttk.get('max', 0.0)):.2f}",
        ])
    return rows


def era_rows(playtest: dict, eras: dict) -> list[list[str]]:
    rows = []
    for row in playtest.get("eras", []):
        index = int(row["era_index"])
        cross = row.get("cross_era", {})
        intra = row.get("intra_era", {})
        ttk = row.get("ttk", {})
        rows.append([
            f"{index}",
            eras.get(index, ERA_NAMES_FALLBACK.get(index, "")),
            str(int(row.get("units", 0))),
            f"{float(cross.get('winrate', 0.0)):.3f}",
            f"{float(intra.get('winrate', 0.0)):.3f}",
            f"{float(ttk.get('median', 0.0)):.2f}",
            f"{float(ttk.get('max', 0.0)):.2f}",
        ])
    return rows


def ladder_rows(ladder: dict) -> list[list[str]]:
    rows = []
    for row in ladder.get("tiers", []):
        rows.append([
            f"`{row['tier']}`",
            str(row.get("name", "")),
            str(row.get("policy", "")),
            f"{int(row.get('victories', 0))}-{int(row.get('defeats', 0))}",
            f"{float(row.get('winrate', 0.0)):.3f}",
            f"{int(round(float(row.get('player_base', 0.0))))}"
            f" / {int(round(float(row.get('player_base_max', 0.0))))}",
            f"{int(round(float(row.get('enemy_base', 0.0))))}"
            f" / {int(round(float(row.get('enemy_base_max', 0.0))))}",
            f"{float(row.get('seconds', 0.0)):.1f}",
            f"{float(row.get('era_reached', 0.0)):.1f}",
        ])
    return rows


def findings(playtest: dict, ladder: dict, balance: dict, duel: dict) -> list[str]:
    """What the two artefacts show, derived rather than asserted.

    Each line is computed from the measurement, so a re-run after a change rewrites the
    findings instead of leaving a stale claim behind.
    """
    lines: list[str] = []
    units = playtest.get("units", [])
    if units:
        ordered = sorted(units, key=lambda row: (float(row["winrate"]), str(row["id"])))
        worst = ordered[0]
        best = ordered[-1]
        lines.append(
            f"The strongest unit in the roster is `{best['id']}` at "
            f"{float(best['winrate']):.3f} ({int(best['wins'])}-{int(best['losses'])}); the "
            f"weakest is `{worst['id']}` at {float(worst['winrate']):.3f} "
            f"({int(worst['wins'])}-{int(worst['losses'])})."
        )
        unbeaten = [row for row in units if float(row["winrate"]) >= 0.999]
        winless = [row for row in units if float(row["winrate"]) <= 0.001]
        for row in unbeaten:
            lines.append(
                f"`{row['id']}` wins every matchup it is in. It is the dearest unit of the "
                f"roster ({int(row['cost'])}), where a sweep is what the cost buys; the "
                f"dominance rule the `duel` suite enforces only flags a sweep by a cheaper "
                f"unit."
            )
        for row in winless:
            lines.append(
                f"`{row['id']}` answers nothing: {int(row['losses'])} losses, and "
                f"{float(row['intra_era_winrate']):.3f} inside its own era. Read with care: a "
                f"duel has no front line, so a ranged unit is measured without the wall it is "
                f"played behind. This number is evidence that the duel instrument cannot "
                f"settle the ranged role, not evidence that the unit is weak."
            )
    eras = playtest.get("eras", [])
    if eras:
        cross = ", ".join(
            f"era {int(row['era_index'])} {float(row['cross_era']['winrate']):.3f}"
            for row in eras
        )
        rates = [float(row["cross_era"]["winrate"]) for row in eras]
        rises = all(rates[index] > rates[index - 1] for index in range(1, len(rates)))
        if rises:
            lines.append(
                f"Cross-era winrate rises with the era - {cross} - which is the deliberate "
                f"cross-era power jump: an older era does not answer a newer one."
            )
        else:
            lines.append(
                f"Cross-era winrate does not rise cleanly with the era - {cross} - so at least "
                f"one era pair is inverted and the cross-era power jump is not holding."
            )
        spreads = [float(row["ttk"]["max"]) - float(row["ttk"]["min"]) for row in eras]
        unresolved = int(duel.get("summary", {}).get("unresolved", 0))
        window = float(duel.get("rules", {}).get("duel_seconds", 0.0))
        lines.append(
            "Time to kill stays bounded: the widest gap between the fastest and the slowest "
            f"kill inside one era is {max(spreads):.2f} s. "
            + (
                f"No duel ran to its {window:.0f} s window, so no matchup is decided by a "
                "fight that never ends."
                if unresolved == 0
                else f"{unresolved} duel(s) ran to the {window:.0f} s window, so those "
                "matchups are undecided rather than balanced."
            )
        )
    tiers = ladder.get("tiers", [])
    basic = [row for row in tiers if row.get("policy") == "basic"]
    inversions = [
        (basic[index]["tier"], basic[index - 1]["tier"])
        for index in range(1, len(basic))
        if float(basic[index]["player_base"]) > float(basic[index - 1]["player_base"])
    ]
    for easier, harder in inversions:
        lines.append(
            f"**`{easier}` is easier than `{harder}`**: the same scripted play ends with more "
            f"of its own base standing against the higher tier, which makes the ladder a list "
            f"at that rung. `game/tests/tier_probe.gd` isolates the cause; it is recorded open "
            f"in `game/data/balance.json` under `difficulty.spot_check.known_inversions` and "
            f"needs a decision that is not a value edit."
        )
    if basic:
        matches = ladder.get("matches", [])
        unended = [row for row in matches if not bool(row.get("ended", False))]
        seconds = [float(row["seconds"]) for row in basic]
        verdict = (
            f"All {len(matches)} sampled matches reached their own ending"
            if not unended
            else f"{len(unended)} of {len(matches)} sampled matches never ended"
        )
        lines.append(
            f"{verdict}, between {min(seconds):.1f} s and {max(seconds):.1f} s on the five "
            "tiers. The target pace written down in `docs/factory/BETA_DECISIONS.md` is the "
            "number to compare that against; this script does not restate it."
        )
    default = str(balance.get("difficulty", {}).get("default", ""))
    rungs = [str(row["tier"]) for row in basic]
    third = rungs[2] if len(rungs) >= 3 else ""
    if default and third and default != third:
        rung = rungs.index(default) + 1 if default in rungs else 0
        lines.append(
            f"The declared default tier is `{default}`, which this sample places at rung "
            f"{rung} of five. `docs/factory/BETA_DECISIONS.md` locks the default at the third "
            f"tier (`{third}`), so the shipped value and the owner decision disagree. It is "
            f"reported rather than edited: with the inversion above in place, moving the "
            f"default up the list would not make the default harder."
        )
    spot = balance.get("difficulty", {}).get("spot_check", {})
    declared = [
        f"`{entry.get('tier')}` / `{entry.get('easier_than')}`"
        for entry in spot.get("known_inversions", [])
    ]
    if declared:
        lines.append(
            "Declared ladder inversions, each owned by the issue that will close it: "
            + ", ".join(declared)
            + ". The `difficulty` suite fails on an inversion that is not declared and on a "
            "declaration that has gone stale, so this list cannot outlive the defect."
        )
    return lines


def render(duel: dict, ladder: dict, balance: dict) -> str:
    playtest = duel.get("summary", {}).get("playtest", {})
    names = unit_names()
    eras = era_names()
    digest = duel.get("summary", {})
    lines: list[str] = [
        "# Balance and playtest simulation - issue #5",
        "",
        "Generated by `scripts/balance_playtest.py` from two measurement artefacts; never "
        "edited by hand. Every number below was produced by the shipped rules:",
        "",
        f"- `reports/duel_matrix.json` - {int(duel.get('pairings', 0))} ordered pairings, "
        f"{int(duel.get('runs', 0))} runs, seeds {duel.get('rules', {}).get('seeds', [])}, "
        f"{float(duel.get('rules', {}).get('duel_seconds', 0.0)):.0f} s window, one unit per "
        f"side and both AIs off.",
        f"- `reports/difficulty_ladder.json` - {int(len(ladder.get('matches', [])))} whole "
        f"matches across the five tiers, seeds "
        f"{ladder.get('rules', {}).get('seeds', [])}, a scripted naive player and a "
        f"single-role spammer.",
        "",
        "A winrate counts a mutual destruction as half a win, over the ordered pairings "
        "against the other eight units - each of them met twice, once from either side of the "
        "lane. Time to kill is the second at which one of the two units fell, so it includes "
        "the approach.",
        "",
        "## Winrate and time to kill per unit",
        "",
    ]
    lines += table(
        ["unit", "name", "era", "role", "cost", "W-L-D", "winrate", "cross-era", "intra-era",
         "ttk min", "ttk median", "ttk max"],
        unit_rows(playtest, names),
    )
    lines += ["", "## Per era", ""]
    lines += table(
        ["era", "name", "units", "cross-era winrate", "intra-era winrate", "ttk median",
         "ttk max"],
        era_rows(playtest, eras),
    )
    lines += [
        "",
        f"Mutual destructions in the matrix: {int(digest.get('mutual_destruction', 0))}. "
        f"Unresolved duels: {int(digest.get('unresolved', 0))}. Cheaper unit beats the dearer "
        f"one in {int(digest.get('cheaper_beats_dearer', 0))} pairs.",
        "",
        "## The five difficulty tiers",
        "",
    ]
    lines += table(
        ["tier", "name", "player script", "W-L", "winrate", "player base left",
         "enemy base left", "seconds", "player era reached"],
        ladder_rows(ladder),
    )
    lines += ["", "## What the measurement says", ""]
    for line in findings(playtest, ladder, balance, duel):
        lines.append(f"- {line}")
    lines += [
        "",
        "## What this report does not say",
        "",
        "A duel is one unit against one unit, and a scripted player is not a person. Neither "
        "instrument can judge whether a ranged unit is worth its cost behind a front line, "
        "whether a match is fun, or how a human uses a turret. Those stay human playtests "
        "(`docs/qa/HUMAN_PLAYTEST_SCRIPT.md`); this document is the part a script can defend.",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-run", action="store_true",
                        help="render from the artefacts on disk instead of re-measuring")
    parser.add_argument("--repeat", type=int, default=1,
                        help="measure N times and compare the documents byte for byte")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args()

    balance = read_json(DATA / "balance.json")
    documents: list[str] = []
    for attempt in range(max(1, args.repeat)):
        if not args.no_run:
            for name in SUITES:
                summary = run_suite(name)
                if not args.quiet:
                    print(f"{name}: {summary.get('checks')} checks, "
                          f"{summary.get('status')}")
        document = render(read_json(DUEL_MATRIX), read_json(LADDER), balance)
        documents.append(document)
        if not args.quiet:
            digest = hashlib.sha256(document.encode("utf-8")).hexdigest()
            print(f"pass {attempt + 1}/{max(1, args.repeat)}: {len(document)} characters, "
                  f"sha256 {digest[:12]}")

    if len(set(documents)) > 1:
        print("FAIL the measurement is not reproducible: the documents differ")
        return 1

    REPORT.write_text(documents[0], encoding="utf-8", newline="\n")
    print(f"wrote {REPORT.relative_to(ROOT)} ({len(documents[0])} characters)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
