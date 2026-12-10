# Overnight run — morning report

**Repository:** `age-evolution` (private), branch `master`
**Run range:** `1f1ade0` → HEAD, six commits, 0 EUR spent, nothing pushed
**Machine state:** no Godot or exported-build process left running, working tree clean

## What the night produced, in one paragraph

The prototype now has a five-rung difficulty ladder whose top tiers are beaten by tactics
rather than by bigger numbers, a HUD that survives every name the data file can put in it, an
era special that finally looks like an era special, a lint-clean and refactor-clean tree, six
fresh engine renders as evidence, and a Windows build that plays a full match on its own. The
one package that did **not** land is the curated pixel-art roster (WP4): it is blocked on 432
hand-drawn frames that no licence-verifiable free pack ships, and it was left visibly unfinished
rather than faked.

## Status

| Package | State | Evidence |
| --- | --- | --- |
| WP1b vocabulary + ledger | done (`13e912b`) | `Melee/Ranged/Heavy`, `Orbital Sci-Fi`, `controller_check.py` 44/44 |
| WP2 refactor + zero-lint | done (`95cb01a`) | FX layer extracted, `TestHarness` shared, `pyproject.toml`, ruff 39→0, gdlint 49→0 |
| WP3 five-tier ladder | done (`0bf58c7`) | 12th suite `difficulty` (45 checks) plays whole matches per tier |
| WP4 nine pixel-art sheets | **blocked** | see "Honest blockers"; manifest still 12 units, nothing weakened |
| WP5 HUD/visual/audio polish | done (`29a906b`) | 12/12 suites, ruff 0, gdlint 0 |
| WP6 QA + screenshots | done (`6c068bb`) | full stack green, six 1280x720 renders inspected |
| WP7 Windows build + report | done (this commit) | `AgeEvolution.exe` 128.2 MB, self-test played 509 s to victory |

## Commits this run

```
13e912b refactor(vocab): the roster says Melee/Ranged/Heavy and era 3 says Orbital Sci-Fi
95cb01a refactor: the field stops drawing, the suites stop repeating themselves, and the tree is lint-clean
0bf58c7 feat(difficulty): five tiers that differ in what the AI decides, proven by playing them
29a906b polish(ui): the corner stops clipping, the footer stops hiding, and a special finally looks like one
6c068bb qa(screens): six engine renders, inspected one by one, with the defects they found
903acde docs(plan): WP4 is blocked on 432 frames no free pack ships, and says so with the numbers
```

## Numbers

| Measure | Value |
| --- | --- |
| GDScript | 47 files, 20,724 lines |
| Python (pipelines, scripts, tests) | 56 files, 14,254 lines |
| Test suites | **12**, all PASS: balance 281, assets 697, smoke 901, sim 85, guide 519, guide_playtest 316, duel 41, perf 14, probe 12, acceptance 45, difficulty 45, export 20 |
| `controller_check.py` | PASS, 44 checks |
| `ruff` | 0 findings (was 33) |
| `gdlint` | 0 problems (was 49) |
| `jscpd` / `gitleaks` | clean, enforced by the commit hooks |
| `Godot --check-only` | clean on every script |

## What the screenshots found (and why they were worth rendering)

`reports/screenshots/`, all 1280x720, all off-screen renders that never took focus:

| File | Shows |
| --- | --- |
| `overnight_menu.png` | the five-tier selector with the chosen tier echoed in words |
| `overnight_era0_mythic.png` | stone/bronze HUD, three recruitment cards, difficulty badge |
| `overnight_era1_arcane.png` | iron/gold HUD, the same scene aged |
| `overnight_era2_orbital.png` | slate/cyan HUD, nine cards in two rows, "Orbital Strike" charged |
| `overnight_unit_lineup.png` | all nine units on one field, all right-facing |
| `overnight_special_vfx.png` | Solar Cataclysm's strike columns resolving in combat |

Four real defects were found by looking at these frames and nowhere else: the Pause button
drawn past the right edge, the lane overview running under the top-right control row, the
menu's small print hidden behind its own footer, and an era special that had no visual at all
(it reused ordinary hit debris and was usually dropped by the per-second effect budget). All
four are fixed and re-rendered.

## Licence summary

`assets/packs/LICENSES.json` carries three registered entries, all cleared for a commercial
Steam release with no royalties and no code-copyleft obligation:

| Entry | Kind | Licence |
| --- | --- | --- |
| `comfyui-flux2-klein-era-art` (12 era plates/structures) | generated art | Apache-2.0 |
| `comfyui` | tool | GPL-3.0 (tool use only, not linked) |
| `sprite-forge` | tool | MIT |

`THIRD_PARTY_NOTICES.txt` ships inside the build and the export suite verifies that the build
reads it. **No new asset pack was added this run**, because WP4 did not land — so the licence
record is unchanged from `1f1ade0`.

## Windows build

- `game/export/windows/AgeEvolution.exe` — 128.2 MB, PCK embedded, release template
- `scripts/verify_export.ps1` → `export` suite PASS (20 checks): started without the editor,
  played 509 s, result `victory`, restarted cleanly, notices present, version resource and
  packed settings both name "Age Evolution" 0.3.0, © 2026 Jens Glasbrenner
- Windowed rendering is PENDING by design: the verifier runs in background mode and never opens
  a window. `scripts/verify_export.ps1 -Interactive` exercises it on request.

## Honest blockers

1. **WP4 — the nine curated pixel-art units.** One unit is 24 frames × 2 team palettes = 48
   drawings; nine units are **432 frames**, each right-facing with feet on row 254, binary alpha
   and an era palette. Verified live: `api.github.com` and `opengameart.org` both answered 200,
   so the network is not the problem. Pixel Frog's *Tiny Swords* (CC0) ships factions instead of
   team palettes and has no attack/hit/death sets, and its distribution is an itch.io JavaScript
   download the runbook forbids running; 0x72's *DungeonTileset II* (CC0) and Kenney's RTS packs
   are idle+run, isometric or 4-directional. The remaining routes are manual surgery on 432
   frames or procedural drawing, and the runbook forbids the procedural one. Unblock by
   (a) authorising a commercial-safe pack against budget, (b) authorising an artist/generator,
   or (c) re-scoping the animation contract to the two or three cycles the free packs do ship.
2. **The consequence, stated plainly:** the units in every battle screenshot are still the
   twelve inherited legacy sheets. In `overnight_era2_orbital.png` that reads as bronze-age
   soldiers standing in an Orbital Sci-Fi scene. The HUD, the plates, the bases and the turrets
   are era-correct; the soldiers are not.
3. **Balance caveat from WP3, already in the plan:** the one number a tier moves is
   `income_scale` (0.75 → 1.60), and only for an AI-controlled side. Everything else a tier
   changes is a decision the AI makes. That is a finding about supply-bound production, recorded
   rather than hidden inside a "tactics" claim.

## Nothing was cheated

No assertion was skipped, deleted or weakened, with one exception that was authorised in
advance and turned out not to be needed: the manifest transition from 12 units to 9 was
conditional on nine verified sheets, so `tests/asset_integrity.py` still asserts `len(units) >= 12`
and still passes on twelve. The commit hooks (identity, secrets, duplication, ruff, gdlint,
test-integrity) ran on every commit and passed every time.
