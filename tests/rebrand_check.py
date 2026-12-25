#!/usr/bin/env python3
"""Enforce the explicit former-name allowance list for the rebrand."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATTERN = r"Age Evolution|AgeEvolution|age_evolution|age-evolution"
ALLOWED_PREFIXES = (
    "assets/",
    "reports/",
    "docs/archive/",
    "docs/decisions/",
)
ALLOWED_FILES = {
    "AUDIT.md",
    "AUTONOMOUS_RUN_REPORT.md",
    "REPOSITORY_SETUP_REPORT.md",
    "docs/BACKLOG.json",
    "docs/DEV_STATE.json",
    "docs/CONTEXT_HANDOVER.md",
    "docs/STATE.md",
    "docs/TASKS.md",
    "docs/DECISIONS.md",
    "docs/REPOSITORY_REGISTRATION_PLAN.md",
    "docs/release/RELEASE_BLOCKERS.md",
    "docs/REBRANDING.md",
    "game/assets/art_manifest.json",
    "game/tests/scene_smoke.gd",
    "tests/fixtures/soak_default_match.txt",
    "tests/player_docs_check.py",
    "tests/rebrand_check.py",
}
ALLOWED_TOKENS = (
    "age-evolution-art",
    "age-evolution-opencode",
    "age-evolution-codex",
    "age-evolution-devin",
    "age-evolution-169/",
    "Godot/app_userdata/Age Evolution",
    "AgeEvolution-Backups",
)


def main() -> int:
    result = subprocess.run(
        ["git", "grep", "-n", "-I", "-E", PATTERN, "--", "."],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )
    if result.returncode not in (0, 1):
        print(result.stderr, file=sys.stderr)
        return 2

    failures: list[str] = []
    allowed = 0
    for line in result.stdout.splitlines():
        path, _number, _text = line.split(":", 2)
        if path.startswith(ALLOWED_PREFIXES) or path in ALLOWED_FILES or any(
            token in line for token in ALLOWED_TOKENS
        ):
            allowed += 1
            continue
        failures.append(line)

    report = {
        "suite": "rebrand",
        "status": "PASS" if not failures else "FAIL",
        "allowed_hits": allowed,
        "failed": failures,
    }
    print(json.dumps(report, ensure_ascii=False))
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
