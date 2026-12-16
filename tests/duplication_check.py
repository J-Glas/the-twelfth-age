"""Duplication guard for the Python tooling (scripts/, tests/, pipelines/).

Deterministic audit 2026-12-16 found real copy-paste across the standalone
Python suites (each redefining the harness, engine lookup or packager helpers
that tests/checklib.py / scripts/build_release.py already own). This guard
fails when a new exact 8-line block (stripped lines, no blanks or comments)
appears in two places, so duplication cannot silently grow back.

DEFERRED pairs are known findings deliberately not fixed in a behaviour-
preserving crunch pass; each entry names the pair to dedup in a follow-up.
They are an explicit worklist, not a permanent exemption: removing a pair
from the list without removing the blocks makes this suite fail.

    python3 tests/duplication_check.py

Prints one JSON line: {"suite": "duplication", "status": ..., "checks": N, "failed": [...]}
"""

from __future__ import annotations

import hashlib
from collections import defaultdict
from pathlib import Path

from checklib import check, finish

ROOT = Path(__file__).resolve().parents[1]
SCAN_DIRS = ("scripts", "tests", "pipelines")
BLOCK_LINES = 8
SAME_FILE_MIN_GAP = 40

DEFERRED_PAIRS = {
    frozenset({"scripts/balance_sim.py", "tests/soak_perf.py"}),
    frozenset({"scripts/phase03_produce.py", "tests/phase03_perf.py"}),
    frozenset({"tests/checklib.py", "tests/release_smoke.py"}),
    frozenset({"tests/phase03_qa.py", "tests/phase03_select.py"}),
    frozenset({"tests/release_smoke.py", "tests/test_smoke_evidence.py"}),
    frozenset({"tests/test_ai_match_smoke.py", "tests/test_match_smoke.py"}),
    frozenset({"tests/test_match_smoke.py", "tests/test_smoke_evidence.py"}),
    frozenset({"pipelines/phase10_hud_pixel.py", "pipelines/phase12_unit_portraits.py"}),
}


def scan_files() -> list[Path]:
    files: list[Path] = []
    for dirname in SCAN_DIRS:
        files.extend(sorted((ROOT / dirname).rglob("*.py")))
    return [path for path in files if path.name != "duplication_check.py"]


def find_duplications(files: list[Path]) -> list[tuple[frozenset, list[tuple[str, int]]]]:
    blocks: dict[str, list[tuple[str, int]]] = defaultdict(list)
    for path in files:
        relative = path.relative_to(ROOT).as_posix()
        lines = [line.strip() for line in path.read_text(encoding="utf-8", errors="ignore").splitlines()]
        for start in range(len(lines) - BLOCK_LINES + 1):
            block = lines[start:start + BLOCK_LINES]
            if any(not line or line.startswith("#") for line in block):
                continue
            digest = hashlib.sha1("\n".join(block).encode()).hexdigest()
            blocks[digest].append((relative, start + 1))
    by_pair: dict[frozenset, list[tuple[str, int]]] = {}
    for locations in blocks.values():
        if len(locations) < 2:
            continue
        files_involved = {name for name, _ in locations}
        distant_same_file = (
            len(files_involved) == 1
            and max(line for _, line in locations) - min(line for _, line in locations) > SAME_FILE_MIN_GAP
        )
        if len(files_involved) < 2 and not distant_same_file:
            continue
        pair = frozenset(files_involved)
        # Overlapping 8-line windows of one longer copy surface as several
        # blocks; report the pair once, at its first location in each file.
        known = by_pair.setdefault(pair, [])
        for name in sorted(files_involved):
            if not any(seen == name for seen, _ in known):
                known.append(min(loc for loc in locations if loc[0] == name))
    return sorted(by_pair.items(), key=lambda item: sorted(item[0]))


def main() -> int:
    findings = find_duplications(scan_files())
    unexpected = [(pair, locs) for pair, locs in findings if pair not in DEFERRED_PAIRS]
    deferred = [pair for pair, _ in findings if pair in DEFERRED_PAIRS]
    for pair, locations in unexpected:
        where = ", ".join(f"{name}:{line}" for name, line in sorted(locations)[:4])
        check(False, f"duplicated block shared by {' <-> '.join(sorted(pair))}", where)
    check(not unexpected, "no duplicated 8-line block outside the deferred list",
          f"{len(unexpected)} unexpected duplication finding(s); "
          f"{len(set(deferred))} deferred pair(s) still open")
    return finish("duplication", extra={"deferred_pairs": len(set(deferred))})


if __name__ == "__main__":
    raise SystemExit(main())
