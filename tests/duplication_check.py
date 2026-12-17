"""Duplication guard for the Python tooling (scripts/, tests/, pipelines/).

Deterministic audit 2026-12-16 found real copy-paste across the standalone
Python suites (each redefining the harness, engine lookup or packager helpers
that tests/checklib.py / scripts/build_release.py already own). This guard
fails when a new exact 8-line block (stripped lines, no blanks or comments)
appears in two places, so duplication cannot silently grow back.

DEFERRED entries are known findings deliberately not fixed in a behaviour-
preserving crunch pass; each entry names the pair to dedup in a follow-up.
Exemptions are block-specific, keyed by (frozenset(pair), block_digest):
a *new* duplicated block between a deferred pair is unexpected and fails,
even though the pair is known. They are an explicit worklist, not a
permanent exemption: removing an entry without removing the block makes
this suite fail, and a deferred entry that matches nothing any more is
stale and also fails (remove its digest when the block is deduped).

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

# Block-specific deferred exemptions, grouped by pair for readability. The key
# enforced below is (frozenset(pair), block_digest); digests below are from the
# 2026-12-16 current run, and the trailing comment is that run's normalised
# first location in each file (informational: moving a block keeps its digest,
# editing its content does not). Overlapping windows of one longer copy each
# have their own digest, so a longer copy contributes several entries.
_DEFERRED_BY_PAIR: dict[frozenset, tuple[str, ...]] = {
    frozenset({"pipelines/phase10_hud_pixel.py", "pipelines/phase12_unit_portraits.py"}): (
        "f105a62850dd662148f006482e3ab5923cd0cb0b",  # phase10_hud_pixel.py:365 <-> phase12_unit_portraits.py:142
        "8259609a98973c3dd02137df7f7a7f24d4735777",  # phase10_hud_pixel.py:366 <-> phase12_unit_portraits.py:143
        "1823b7c261349dd1d1e0974ac7a02c0c186e73cf",  # phase10_hud_pixel.py:367 <-> phase12_unit_portraits.py:144
        "755b997465f4b53be3caa5b9626b10ec38d36ffe",  # phase10_hud_pixel.py:368 <-> phase12_unit_portraits.py:145
        "62d17ef7b4fbabfa069b285a9e7311ee60ed2446",  # phase10_hud_pixel.py:369 <-> phase12_unit_portraits.py:146
        "2ef678cdab3e3645c6514d6f169f822e1934f721",  # phase10_hud_pixel.py:370 <-> phase12_unit_portraits.py:147
        "5e0484172cf6710ace0e2dc519fd3bdd21590fdd",  # phase10_hud_pixel.py:371 <-> phase12_unit_portraits.py:148
    ),
    frozenset({"scripts/balance_sim.py", "tests/soak_perf.py"}): (
        "e9f6abd37c1046e4e49bf4ca121c4aac6b3aef1a",  # balance_sim.py:74 <-> soak_perf.py:111
        "26d9a62826f1a481a7efd51da3e54963d5c185bf",  # balance_sim.py:75 <-> soak_perf.py:112
        "21e74b4d79c6d14c45027c4cc475c0e885aa8288",  # balance_sim.py:76 <-> soak_perf.py:113
        "3467130b9e193b196a5831305edb395672d58fbc",  # balance_sim.py:77 <-> soak_perf.py:114
        "cc6199914cf824cd395f11871da26c1a54874a88",  # balance_sim.py:78 <-> soak_perf.py:115
        "3c24472d86cb557589b5219f8b22e63f2e2afccb",  # balance_sim.py:79 <-> soak_perf.py:116
        "d300e40cbb91250aaec3507b09fd83a76a5bcf7e",  # balance_sim.py:80 <-> soak_perf.py:117
        "20b29bd1ef611a59815c9132d3823791d7126e95",  # balance_sim.py:81 <-> soak_perf.py:118
    ),
    frozenset({"scripts/phase03_produce.py", "tests/phase03_perf.py"}): (
        "dd12b2f7e470109de2ae479793ecdf6204a51f64",  # phase03_produce.py:315 <-> phase03_perf.py:87
        "e845b8cc5b71b9b6a54dce156fe009b2dd9ede7b",  # phase03_produce.py:316 <-> phase03_perf.py:88
    ),
    frozenset({"tests/checklib.py", "tests/release_smoke.py"}): (
        "511d530a75b7d41edf186fde73e42b8fb320bbac",  # checklib.py:26 <-> release_smoke.py:67
    ),
    frozenset({"tests/phase03_qa.py", "tests/phase03_select.py"}): (
        "a4a04e85ef11a3b81e6469f11fdd9eb933fcce1f",  # phase03_qa.py:213 <-> phase03_select.py:49
        "99e40ad852caa3c374dbe6a3b1524678befece6e",  # phase03_qa.py:214 <-> phase03_select.py:50
        "6380d115d8c885183dd7d0e81d2336c41b940e48",  # phase03_qa.py:215 <-> phase03_select.py:51
        "48c3946c824ce2919b633d3d533cdfd9071d6336",  # phase03_qa.py:216 <-> phase03_select.py:52
        "9512ef33c0bf5cfb3c870292fb02c55b23c8c5f2",  # phase03_qa.py:217 <-> phase03_select.py:53
    ),
    frozenset({"tests/release_smoke.py", "tests/test_smoke_evidence.py"}): (
        "103cdfb6c5718bb4af7330cfacfbe86d300cc8e0",  # release_smoke.py:77 <-> test_smoke_evidence.py:156
        "c56216736be3a74400aa2d142f999c21300a2a1e",  # release_smoke.py:78 <-> test_smoke_evidence.py:157
        "a6bbb9f7db29b1ef5a2b41ad63fa5e0066aaf466",  # release_smoke.py:79 <-> test_smoke_evidence.py:158
    ),
    frozenset({"tests/test_ai_match_smoke.py", "tests/test_match_smoke.py"}): (
        "64aeb1283b5d4669638413b092d9f6fb62ab3204",  # test_ai_match_smoke.py:67 <-> test_match_smoke.py:75
        "7fd063094c9eedbc386319b82e048ba95993738a",  # test_ai_match_smoke.py:68 <-> test_match_smoke.py:76
    ),
    frozenset({"tests/test_match_smoke.py", "tests/test_smoke_evidence.py"}): (
        "8200c1f327fcb9557d6bc30ecd3c5adb205c1ebe",  # test_match_smoke.py:149 <-> test_smoke_evidence.py:210
    ),
}

DEFERRED_PAIRS = {
    (pair, digest)
    for pair, digests in _DEFERRED_BY_PAIR.items()
    for digest in digests
}


def scan_files() -> list[Path]:
    files: list[Path] = []
    for dirname in SCAN_DIRS:
        files.extend(sorted((ROOT / dirname).rglob("*.py")))
    return [path for path in files if path.name != "duplication_check.py"]


def find_duplications(
    files: list[Path],
) -> list[tuple[tuple[frozenset, str], list[tuple[str, int]]]]:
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
    findings: list[tuple[tuple[frozenset, str], list[tuple[str, int]]]] = []
    for digest, locations in blocks.items():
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
        # Key by (pair, digest), not pair alone: overlapping 8-line windows of
        # one longer copy are distinct blocks, and a new block between a
        # deferred pair must not hide behind that pair's older exemption.
        # Locations are normalised to the first occurrence in each file.
        first_locations = [
            min(loc for loc in locations if loc[0] == name)
            for name in sorted(files_involved)
        ]
        findings.append(((pair, digest), first_locations))
    return sorted(findings, key=lambda item: (sorted(item[0][0]), item[0][1]))


def main() -> int:
    findings = find_duplications(scan_files())
    unexpected = [(key, locs) for key, locs in findings if key not in DEFERRED_PAIRS]
    deferred = [key for key, _ in findings if key in DEFERRED_PAIRS]
    stale = DEFERRED_PAIRS - {key for key, _ in findings}
    for (pair, digest), locations in unexpected:
        where = ", ".join(f"{name}:{line}" for name, line in sorted(locations)[:4])
        check(False, f"duplicated block shared by {' <-> '.join(sorted(pair))} [{digest[:12]}]", where)
    deferred_pair_count = len({pair for pair, _ in deferred})
    check(not unexpected, "no duplicated 8-line block outside the deferred list",
          f"{len(unexpected)} unexpected duplication finding(s); "
          f"{deferred_pair_count} deferred pair(s) still open")
    stale_detail = "; ".join(
        f"{digest[:12]} in {' <-> '.join(sorted(pair))}"
        for pair, digest in sorted(stale, key=lambda item: (sorted(item[0]), item[1]))
    )
    check(not stale, "no stale deferred duplication exemption",
          f"{len(stale)} stale deferred entr(ies) match no current block: {stale_detail}"
          if stale else "every deferred block still occurs")
    return finish("duplication", extra={
        "deferred_pairs": deferred_pair_count,
        "deferred_blocks": len(deferred),
        "stale_deferred": len(stale),
        "unexpected": len(unexpected),
    })


if __name__ == "__main__":
    raise SystemExit(main())
