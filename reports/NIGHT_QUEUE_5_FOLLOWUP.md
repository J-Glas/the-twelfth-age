# Night Queue 5 follow-up — current-master verification

Date: 2026-12-25. Base: `master` at `d8bd998`. Branch: `fix/issue-21-smoke-followup`.

| Finding | State on current master | Action in this branch |
|---|---|---|
| S-1 `add_child()` timing error | Reproduced by code inspection: `main_menu.gd::_ready()` called `SelfTest.run()` synchronously, and `SelfTest.run()` inserts `Battle` under `tree.root`. | Defer `--selftest` through `_run_selftest()`; add a static smoke assertion and make the existing log scanner reject `Parent node is busy setting up children`. |
| S-2 default difficulty | Resolved on master: `game/data/balance.json` declares `veteran`; `game/tests/difficulty.gd` reads the locked default from `BETA_DECISIONS.md`. | No change. |
| S-3 old-era units/queue | Resolved in master code by the era-clear implementation in `battle.gd::advance_era()` (`_clear_previous_era_units()` / `_clear_previous_era_queue()`). Issue #170 remains the tracking reference. | No change; S-3 was explicitly out of scope for #21. |
| S-4 `630x500` cover | Missing on master; checklist still named an old placeholder. | Add deterministic `scripts/crop_itch_cover.py`, commit `reports/screenshots/itch_cover.png`, and update the checklist. |
| S-5 release controls | Resolved on master: `tests/player_docs_check.py` compares release/player controls with HUD, battle, balance, and canonical data. | No document rewrite needed. |

## Validation

```text
python3 tests/player_docs_check.py
PASS, 926 checks

/tmp/tta-oss-venv/bin/python -m pytest -s tests/test_smoke_boot.py tests/player_docs_check.py
PASS, 10 tests

/tmp/tta-oss-venv/bin/python scripts/crop_itch_cover.py --check
PASS, 630x500 centre crop matches m4a_mythic_action.png

/tmp/tta-oss-venv/bin/ruff check --select E4,E7,E9,F scripts/crop_itch_cover.py tests/smoke_boot.py tests/test_smoke_boot.py
PASS
```

The full no-engine pytest selection and controller/package checks are recorded in the
pull request. A live Godot import, built-binary `--selftest`, and Windows rendering
were **NOT VERIFIED** on this CachyOS host because Godot 4.7.2-stable and a Windows
release host are unavailable. The PR does not claim those checks passed.
