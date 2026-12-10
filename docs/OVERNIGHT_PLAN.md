# Overnight plan — Age Evolution polished prototype (WP0 → WP7)

Persistent state for the unattended run. **Re-read this after every context compaction.**
The conversation is not the record; this file is.

- Repository: `C:\Users\jensg\agentic-coding\age-evolution` (`master`)
- Safety tag: `backup/pre-phase3-20261210` → `18e662f` (the commit before this run's changes)
- Budget: 0 EUR. Private repos only. No paid APIs. `netcup-vps` is out of bounds.
- Gate for every WP: **all 11 suites green** (`balance, assets, smoke, sim, guide,
  guide_playtest, duel, perf, probe, acceptance, export`), plus `ruff`, `gdlint`, `jscpd`,
  `gitleaks`, `Godot --check-only`.

## Status at the end of the Phase-3 session

| WP | State | Commit(s) |
| --- | --- | --- |
| WP0 safety tag + this runbook | `[x]` | tag `backup/pre-phase3-20261210` |
| WP1 spec/doc alignment + dead-code purge | `[x]` (with documented exceptions) | `edc0b87`, `597a04b` |
| WP2 error channel + decoupling + gates | `[~]` partial — error channel and gate config done, god-file splitting **not** done | `0a74a10` |
| WP3 5-tier difficulty ladder | `[ ]` not started | — |
| WP4 T-N08 pixel-art units + portraits | `[ ]` not started | — |
| WP5 visual/HUD/audio polish | `[ ]` not started | — |
| WP6 end-to-end verification + QA screenshots | `[ ]` not started | — |
| WP7 Windows build + morning report | `[ ]` not started | — |

Deliberately **not** attempted in this session: WP3's difficulty ladder, because the Phase-3
brief for this session said explicitly "do NOT … implement the 5-tier difficulty ladder in
this commit", and WP4–WP7, which need art acquisition, screenshot QA and a build that were
not part of that brief.

## Baseline (before any change)

All 11 suites PASS on `18e662f`: balance 281 checks, assets 697, smoke 899, guide 519,
guide_playtest, sim, duel, perf, probe 12, acceptance 45, export 20 (windowed render PENDING
in background mode, by design).

## BLOCKERS

Items the plan asked for that the tree does not allow as written. Each is a decision for the
owner, not something to be forced.

1. **Purging "7 orphan unit directories" conflicts with a live assertion.**
   `game/assets/units/units_manifest.json` lists exactly **12** units and
   `tests/asset_integrity.py` asserts `len(units) >= 12` ("every produced unit is
   integrated"). Removing any single manifest unit fails that check by construction, and
   lowering the threshold to 8 would be weakening an assertion to get green — forbidden.
   Of the 7 directories, only 3 (`mythic_archer`, `mythic_guard`, `mythic_minotaur`) are
   absent from the manifest, and those are **untracked** (288 files), so deleting them would
   destroy local data git cannot restore. The threshold itself encodes the retired
   "12 unit archetypes" premise and should be re-scoped as part of WP4, when the 9 new
   sheets replace the 12 inherited ones.

2. **The audio purge premise does not hold.** Measured, not assumed: `audio_cues.json`
   references **190** distinct WAV names; **199** are on disk; only **9** are unreferenced —
   and all 9 (`ambience`, `defeat`, `era_advance`, `melee_impact`, `ranged_shot`, `recruit`,
   `structure_impact`, `ui_click`, `victory`) are named in `audio_director.gd`'s
   `LEGACY_CUES` fallback table. The "65 unreachable stone/industrial WAVs" are all 65
   reachable. Deleting any of them removes working audio, so none were touched.

3. **`assets/phase02/` is still read by `tests/phase02_gates.py`.** Removing the asset root
   while keeping the checker would break it, and deleting the checker is an owner decision.
   Kept for now; it pairs with the WP4 decision in blocker 1.

4. **`tests/controller_check.py` fails on a pre-existing ledger invariant**:
   `REQ-L02` belongs to a done task but reads `NOT_STARTED` in `docs/DEV_STATE.json`. Not one
   of the 11 suites, so no gate is red, and `AGENTS.md` reserves `DEV_STATE.json` edits to
   the controller. Left untouched.

5. **Repo-wide lint is not at zero.** `gdlint` reports **49** problems across `game/` and
   `ruff` reports **33** errors (`E4/E7/E9/F`) across `pipelines/`, `scripts/`, `tests/`.
   Most are `E702` (semicolon statements) and line-length in older pipeline scripts, plus
   gdlint style findings. Every file touched in this session is clean; the backlog is in
   files this work did not open. Driving the whole tree to zero is a separate remediation
   pass, not a cleanup that can ride along with a behaviour-free commit.

## Remaining work, in order

1. **WP2 remainder** — extract the FX/animation/view layer out of `battle.gd` (2,668 lines),
   split the oversized `scene_smoke.gd` helpers, and consolidate the duplicated
   `check()`/`_ready`/`_report` boilerplate into a shared `TestHarness`. Each of these is a
   multi-hour refactor against a suite that takes minutes per run; they were not started
   rather than half-finished.
2. **WP2 remainder** — `pyproject.toml` with a `ruff` rule set, and driving the 33 + 49
   findings to zero.
3. **WP3** — the five difficulty tiers (`Initiate`, `Adept`, `Commander`, `Warlord`,
   `Grandmaster`) with genuine tactical AI at tiers 4–5 and win-rate progression tests.
4. **WP4** — 9 curated CC0 pixel-art sheets + portraits, licence registration, then
   re-scope `asset_integrity`'s `>= 12` (blocker 1) as part of replacing the 12 inherited
   units, and retire `assets/phase03*` / `assets/phase02`.
5. **WP5–WP7** — polish, QA screenshots, `AgeEvolution.exe`, morning report.
