Kiro agent task — owner order 2026-12-18.

Base branch: `crunch/tta-20261216`. Work on the current crunch head only, never on `master`.

Task:
1. Independently run the FULL test suites on the current crunch head, after PRs #239, #245, #249, #251 and #258 are merged. Canonical gates per `AGENTS.md`: `tests/run_suites.ps1 -Suite all`, `python tests/controller_check.py`, `ruff`, `gdlint`, `jscpd`, `gitleaks`, `Godot --headless --check-only`, `python scripts/generate_third_party_notices.py --check`.
2. Fix integration breakage only. No new features. No art regeneration. Keep everything colourblind-safe (never encode information by hue alone).
3. Open ONE pull request against `crunch/tta-20261216` containing only the integration fixes, with PASS/FAIL counts per suite in the PR description.
4. Never merge to `master`. Never publish (no release, no itch.io upload, no distributed build).

Acceptance criteria: all suites green on the crunch head; if any suite fails, the PR must list exact PASS/FAIL counts per suite and the integration breakage that was fixed.
