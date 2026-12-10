#!/usr/bin/env python3
"""Generate INTEGRATION_TASKS.json and INTEGRATION_HANDOFF.md from one task table."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "research" / "opencode"

TASKS = [
    {
        "id": "T-001", "priority": "P0", "area": "correctness",
        "title": "Make pause block purchases",
        "rationale": "Battle.step() returns on paused, but train_unit/advance_era/buy_turret/upgrade_base do not check paused and the HUD keeps handling input. A paused player can fill the population cap, buy a turret, upgrade and era-up with the simulation frozen.",
        "benefit": "Removes a gameplay/accessibility exploit and makes pause mean one thing.",
        "dependencies": [], "effort": "0.5 h", "effort_hours": 0.5,
        "files": ["game/scripts/battle.gd", "game/scripts/hud.gd"],
        "acceptance": [
            "While paused, train/era/turret/upgrade all return false and change no state.",
            "HUD keys and buttons do not call the battle while paused.",
            "research/opencode/acceptance/opencode_probe.gd PAUSE-01..04 pass."
        ],
        "verify": ["opencode_probe.gd", "opencode_acceptance.gd"],
        "obsolescence": "high — battle.gd/hud.gd are being edited by the main agent",
    },
    {
        "id": "T-002", "priority": "P0", "area": "correctness",
        "title": "Reuse the lowest free turret slot",
        "rationale": "buy_turret uses the count of living turrets as the slot index. If a middle turret dies, the next turret is placed on top of a living one (measured: x positions 184, 252, 252).",
        "benefit": "No stacked turrets, no doubled fire in one spot, predictable defence.",
        "dependencies": [], "effort": "0.5 h", "effort_hours": 0.5,
        "files": ["game/scripts/battle.gd"],
        "acceptance": [
            "Three turrets occupy three distinct x positions.",
            "Kill the middle, buy a fourth: the lowest free slot is reused and no x duplicates.",
            "opencode_probe.gd TURRET-01..04 pass."
        ],
        "verify": ["opencode_probe.gd"],
        "obsolescence": "high",
    },
    {
        "id": "T-003", "priority": "P0", "area": "correctness",
        "title": "Remove dead turrets from the entity list",
        "rationale": "_kill frees the turret node but leaves the Fighter in entities forever; only dead units are removed after the death timer. The list grows with every turret death.",
        "benefit": "Bounded entity list and target scans in long matches.",
        "dependencies": [], "effort": "0.5 h", "effort_hours": 0.5,
        "files": ["game/scripts/battle.gd"],
        "acceptance": [
            "After _kill(turret), entities.has(turret) is false.",
            "A 10-minute match with repeated turret purchases keeps entities bounded.",
            "opencode_probe.gd TURRET-05 passes; opencode_acceptance.gd INV-03/PERF-02 stay green."
        ],
        "verify": ["opencode_probe.gd", "opencode_acceptance.gd"],
        "obsolescence": "high",
    },
    {
        "id": "T-004", "priority": "P0", "area": "correctness",
        "title": "Count splash XP on actual damage",
        "rationale": "_apply_damage uses min(secondary, secondary), a no-op, so a splash that overkills a 10 HP unit awards XP for the full splash. Measured: 82.9 XP where 63.4 is the correct upper bound.",
        "benefit": "Era timing is not accelerated by overkill; the XP economy is honest.",
        "dependencies": [], "effort": "0.25 h", "effort_hours": 0.25,
        "files": ["game/scripts/battle.gd"],
        "acceptance": [
            "Secondary XP <= actual secondary damage x xp_per_point + kill bounties.",
            "opencode_probe.gd XP-01 passes.",
            "A regression test with a 10 HP secondary and a 60 splash asserts the exact bound."
        ],
        "verify": ["opencode_probe.gd"],
        "obsolescence": "high",
    },
    {
        "id": "T-005", "priority": "P0", "area": "determinism",
        "title": "Separate visual jitter from the AI RNG",
        "rationale": "_spawn_damage_number uses the same RandomNumberGenerator as _ai_decide. Turning damage numbers off, or changing their count, changes AI decisions and the match result.",
        "benefit": "Visual settings cannot change balance; replays are reproducible.",
        "dependencies": [], "effort": "1 h", "effort_hours": 1.0,
        "files": ["game/scripts/battle.gd"],
        "acceptance": [
            "A dedicated _fx_rng drives damage-number jitter; _rng is simulation-only.",
            "Same seed with and without damage numbers produces the same result and AI action sequence.",
            "opencode_acceptance.gd DET-01 remains green."
        ],
        "verify": ["opencode_acceptance.gd"],
        "obsolescence": "high",
    },
    {
        "id": "T-006", "priority": "P0", "area": "legal/release",
        "title": "Ship the Godot MIT notice and a credits/licences surface",
        "rationale": "The Windows build embeds Godot under the MIT licence. The game has no credits/licence screen, no root LICENSE/NOTICE, and docs/LICENSES.md is outside game/ so it does not ship. The MIT notice must accompany copies.",
        "benefit": "A release blocker is removed without guessing at legal advice.",
        "dependencies": [], "effort": "0.5–1 d", "effort_hours": 6.0,
        "files": ["game/", "game/export_presets.cfg", "docs/LICENSES.md", "LICENSE", "THIRD_PARTY_NOTICES.txt"],
        "acceptance": [
            "A Credits/Licences screen (or a shipped THIRD_PARTY_NOTICES.txt) contains the Godot copyright and MIT text and the project copyright line.",
            "The notice is inside game/ and therefore inside the export.",
            "docs/LICENSES.md records the decision; the owner has reviewed the wording."
        ],
        "verify": ["manual review", "export file listing"],
        "obsolescence": "low",
    },
    {
        "id": "T-007", "priority": "P0", "area": "evidence/process",
        "title": "Make TEST_VERIFIED traceable for the controller and the asset gates",
        "rationale": "DEV_STATE marks REQ-F01..F06 TEST_VERIFIED but no committed suite references them. The Phase 03 report claims zero gate failures while the art bible declares stricter limits than tests/phase03_qa.py implements.",
        "benefit": "The evidence ladder means what it says; a green status is reproducible.",
        "dependencies": ["T-006"], "effort": "1–2 d", "effort_hours": 12.0,
        "files": ["tests/", "docs/DEV_STATE.json", "docs/ART_BIBLE.md", "tests/phase03_qa.py", "DECISIONS.md"],
        "acceptance": [
            "A controller smoke suite covers lock/second-run, stop flag, status output, state persistence and --max-price 0; one check per REQ-F.",
            "A traceability file maps every TEST_VERIFIED requirement to a suite and an assertion label.",
            "The art bible and phase03_qa.py agree on min/mean IoU and detached-area limits, or the decision is recorded."
        ],
        "verify": ["controller smoke suite", "traceability checker"],
        "obsolescence": "medium",
    },
    {
        "id": "T-008", "priority": "P0", "area": "robustness",
        "title": "Fail closed on missing or malformed game data",
        "rationale": "GameData.load_all() collects errors, but shared() ignores the return value. A missing ages.json leaves eras empty and the game continues into a null/zero path.",
        "benefit": "A data error is a named failure, not a mysterious battle crash.",
        "dependencies": [], "effort": "0.5 d", "effort_hours": 4.0,
        "files": ["game/scripts/game_data.gd", "game/scenes/main_menu.gd", "game/tests/scene_smoke.gd"],
        "acceptance": [
            "A missing balance/ages/units file produces a visible fatal data screen and no battle starts.",
            "A test asserts the failure is named and reproducible.",
            "A valid data set still boots and the smoke suite stays green."
        ],
        "verify": ["scene_smoke.gd", "new data-failure test"],
        "obsolescence": "high",
    },
    {
        "id": "T-009", "priority": "P0", "area": "release",
        "title": "Complete the release metadata",
        "rationale": "The export preset has an empty icon, copyright and company, a misleading 'Mobile' feature string, and unencrypted PCK. These are release decisions, not defaults.",
        "benefit": "A build that looks and identifies itself as a product.",
        "dependencies": ["T-006"], "effort": "0.5 d", "effort_hours": 4.0,
        "files": ["game/export_presets.cfg", "game/project.godot", "game/assets/icon.png"],
        "acceptance": [
            "Icon, copyright, company and product version are set.",
            "The feature string matches the Windows target.",
            "The PCK encryption decision is recorded in docs/RELEASE_PROCESS.md."
        ],
        "verify": ["export preset review", "exported file properties"],
        "obsolescence": "low",
    },
    {
        "id": "T-010", "priority": "P1", "area": "balance",
        "title": "Apply the measured base-defence package",
        "rationale": "The baseline rush wins 100 % of decided matches in 97 s. Base guard 100 px / 14 dmg / 1.2 s, base health x0.6, and no era-up full heal (heal 50 % of the gained max) take the rush to 0 % in the simulator and make a push convert.",
        "benefit": "The first dominant strategy is removed without a 150 px fortress.",
        "dependencies": ["T-001"], "effort": "1 d", "effort_hours": 8.0,
        "files": ["game/data/balance.json", "game/scripts/battle.gd"],
        "acceptance": [
            "Base guard values load from balance.json; advance_era does not full-heal.",
            "The simulator scenario defense_v7 reproduces the measured band.",
            "A full game match no longer ends at 100 s to a cheap rush in the headless reference."
        ],
        "verify": ["simulator defense_v7", "opencode_acceptance.gd"],
        "obsolescence": "high — coordinate with the main agent's balance work",
    },
    {
        "id": "T-011", "priority": "P1", "area": "balance/architecture",
        "title": "Add a recruit queue with build time",
        "rationale": "Instant spawning lets a defender replace five losses immediately, which is why equal armies stall. A queue of 1.0 s + 0.015 s per supply of cost, max 5, gives a surviving push a window to convert.",
        "benefit": "A local win converts; a lost army is a real loss; composition planning matters.",
        "dependencies": ["T-010"], "effort": "2–3 d", "effort_hours": 20.0,
        "files": ["game/scripts/battle.gd", "game/scripts/hud.gd", "game/data/units.json"],
        "acceptance": [
            "train_unit deducts cost and queues; the unit spawns after its build time.",
            "Population includes queued units; the cap cannot be exceeded.",
            "The queue is visible in the HUD with a text label.",
            "The simulator defense_v6/v7 build-time results are reproduced in the game."
        ],
        "verify": ["opencode_acceptance.gd", "simulator defense_v7"],
        "obsolescence": "high",
    },
    {
        "id": "T-012", "priority": "P1", "area": "content",
        "title": "Add one siege unit (data + placeholder art)",
        "rationale": "The roster has no structure-damage specialist. A lane with equal production and a defender's spawn advantage can lock permanently. A long-range, fragile, tunnel-visioned siege unit is the pressure valve.",
        "benefit": "A locked lane can be broken; the siege role exists for WP1.",
        "dependencies": ["T-010"], "effort": "0.5 d data + art", "effort_hours": 6.0,
        "files": ["game/data/units.json", "game/data/balance.json", "assets/placeholder/"],
        "acceptance": [
            "A trebuchet/field-gun row with attack_type blast, structure_multiplier, prefer_structure and population_cost 3 exists.",
            "The unit advances to a structure, ignores units in range, and dies to a fast dive.",
            "A placeholder sprite is used; the match does not depend on new art.",
            "The AI can buy it and the HUD shows it."
        ],
        "verify": ["opencode_acceptance.gd", "simulator defense_v7"],
        "obsolescence": "medium",
    },
    {
        "id": "T-013", "priority": "P1", "area": "balance/data",
        "title": "Apply the club/spearman data pass",
        "rationale": "The club is a blunt weapon but is typed cut; the spearman is the strongest mono unit (90-100 % when spammed). Club->impact and spearman cost 52/damage 16 remove the measured mono dominance in the simulator.",
        "benefit": "The first armour unit has an early answer; no single-unit spam beats Balanced.",
        "dependencies": ["T-010"], "effort": "0.5 h", "effort_hours": 0.5,
        "files": ["game/data/units.json", "game/data/balance.json", "tests/balance_check.py"],
        "acceptance": [
            "prehistoric_melee.attack_type = impact; classical_spearman cost 52, damage 16.",
            "balance_check still passes; no test hardcodes the old values.",
            "The simulator mono gate stays at 0 of 16 above 60 %."
        ],
        "verify": ["balance_check.py", "simulator mono defense_v7"],
        "obsolescence": "high",
    },
    {
        "id": "T-014", "priority": "P1", "area": "AI",
        "title": "Add threat response and save-for-power to the AI",
        "rationale": "The shipped AI saves for an era while the lane is lost and never repairs/upgrades. A visible army deficit or base below 75 % must override the reserve; a nearly-full army should wait for the better unit instead of buying filler.",
        "benefit": "The builder AI actually defends; measured rush dominance falls without changing the game rules.",
        "dependencies": [], "effort": "2 d", "effort_hours": 16.0,
        "files": ["game/scripts/battle.gd", "game/data/balance.json"],
        "acceptance": [
            "With enemy army >= own + 2, the reserve is reduced and a defender is bought.",
            "With the population near the cap, a cheap filler is not bought when a better unit is close.",
            "The AI never writes state directly; it uses the public purchase API.",
            "The simulator threat-response scenario reproduces the measured effect."
        ],
        "verify": ["opencode_acceptance.gd AI-01..04", "simulator defense_v7"],
        "obsolescence": "high",
    },
    {
        "id": "T-015", "priority": "P1", "area": "balance/verification",
        "title": "Run and record the candidate balance package in the game",
        "rationale": "The simulator candidate (defense_v7) is the best measured package but the game has not run it. The gap between model and game must be measured, not assumed.",
        "benefit": "A balance decision backed by both a model and the real build.",
        "dependencies": ["T-010", "T-011", "T-012", "T-013", "T-014"],
        "effort": "1 d", "effort_hours": 8.0,
        "files": ["game/data/", "reports/"],
        "acceptance": [
            "20 headless game matches per policy pair with a fixed seed.",
            "The game's median duration, draw rate and base-end rate are recorded.",
            "The game and simulator differ by less than the stated tolerance, or the difference is documented.",
            "No policy exceeds 65 % decided wins in the game sample."
        ],
        "verify": ["game headless matrix", "simulator defense_v7"],
        "obsolescence": "high",
    },
    {
        "id": "T-016", "priority": "P1", "area": "accessibility",
        "title": "Add settings, UI scale, pause menu and full keyboard coverage",
        "rationale": "The baseline has no settings, no UI scale, no pause menu, Esc discards the match, and keys 1-6 cover only 6 of 8 roster slots at era 3.",
        "benefit": "The game is playable without a mouse and readable at a distance; accessibility is a default, not a retrofit.",
        "dependencies": ["T-001"], "effort": "2–3 d", "effort_hours": 20.0,
        "files": ["game/scripts/hud.gd", "game/scenes/main_menu.gd", "game/data/"],
        "acceptance": [
            "Settings screen with UI scale 100/125/150 %, reduced motion, high contrast and game speed.",
            "Pause menu offers resume/restart/settings; Esc asks before leaving a match.",
            "Keyboard reaches every roster slot (paging or 1-9/0).",
            "A11Y-05 warning is gone; all text labels remain."
        ],
        "verify": ["opencode_acceptance.gd A11Y-01..05", "manual"],
        "obsolescence": "medium",
    },
    {
        "id": "T-017", "priority": "P1", "area": "balance/data",
        "title": "Add attack_type/armor_class fields with neutral defaults",
        "rationale": "The counter web is the core depth layer. Adding the fields with neutral defaults changes no behaviour and makes the data contract explicit; the combat formula can land separately.",
        "benefit": "A safe, reviewable foundation for counters; no balance change until the formula is enabled.",
        "dependencies": ["T-013"], "effort": "0.5 d", "effort_hours": 4.0,
        "files": ["game/data/units.json", "game/data/structures.json", "game/scripts/game_data.gd", "tests/balance_check.py"],
        "acceptance": [
            "Every unit/structure has attack_type and armor_class; defaults are neutral.",
            "balance_check validates the enum values.",
            "The game's behaviour is unchanged until the multiplier is enabled."
        ],
        "verify": ["balance_check.py", "opencode_acceptance.gd"],
        "obsolescence": "low",
    },
    {
        "id": "T-018", "priority": "P1", "area": "balance/mechanics",
        "title": "Add upkeep and catch-up",
        "rationale": "Upkeep makes army size a continuing cost and gives the side that lost an army a recovery; catch-up XP/era discount lowers lead conversion from 100 % to 77-83 % in the simulator.",
        "benefit": "Anti-mass and anti-snowball in two small terms, both visible in the HUD.",
        "dependencies": ["T-017"], "effort": "1 d", "effort_hours": 8.0,
        "files": ["game/data/balance.json", "game/scripts/battle.gd", "game/scripts/hud.gd"],
        "acceptance": [
            "Net income = max(gross - upkeep, gross x floor); upkeep is visible in the HUD.",
            "Catch-up XP/discount applies symmetrically and is labelled in the HUD.",
            "The simulator depth_v1 lead conversion is reproduced within 10 points."
        ],
        "verify": ["simulator lead_depth_v1", "opencode_acceptance.gd"],
        "obsolescence": "medium",
    },
    {
        "id": "T-026", "priority": "P1", "area": "balance/pacing",
        "title": "Add a no-draw overtime",
        "rationale": "The shipped time limit decides by base-health fraction and draws when the fractions are within 2 %. The game calibration produced 5/5 draws at 600 s with both bases full. A 90 s overtime with base decay 1.5 %/s and a kill-count tiebreak guarantees a result and gives the last push a window.",
        "benefit": "No draw in a normal match; the final minutes have a win condition.",
        "dependencies": ["T-010"], "effort": "0.5 d", "effort_hours": 4.0,
        "files": ["game/scripts/battle.gd", "game/data/balance.json", "game/scripts/hud.gd"],
        "acceptance": [
            "At regulation with equal fractions, the match enters overtime and the HUD says so.",
            "Both bases lose 1.5 % max health/s; the first base to fall ends the match.",
            "At the hard cap, a kill-count difference decides; only an exact kill tie is a draw.",
            "The game calibration no longer reports 5/5 draws."
        ],
        "verify": ["opencode_calibration.gd", "opencode_acceptance.gd END-03"],
        "obsolescence": "high",
    },
    {
        "id": "T-019", "priority": "P2", "area": "content",
        "title": "Add the first active ability (Rally)",
        "rationale": "A single active decision breaks the pure auto-battler feel and tests the ability architecture without committing to three abilities.",
        "benefit": "Player agency without a new resource bar; the ability API is proven.",
        "dependencies": ["T-014"], "effort": "1–2 d", "effort_hours": 12.0,
        "files": ["game/data/balance.json", "game/scripts/battle.gd", "game/scripts/hud.gd"],
        "acceptance": [
            "Rally costs supplies, has a cooldown, and applies +25 % damage / +10 % speed for 8 s.",
            "The HUD shows cost, cooldown and a text label; colour is not the only cue.",
            "The AI can use it through the same function.",
            "A test asserts the cost, cooldown and effect."
        ],
        "verify": ["opencode_acceptance.gd", "new ability test"],
        "obsolescence": "medium",
    },
    {
        "id": "T-020", "priority": "P2", "area": "AI",
        "title": "Ship the six personality resources",
        "rationale": "Six opponent strategies are the replayability layer; one utility loop with weights is cheaper than six code paths.",
        "benefit": "Distinct openings, compositions and era timings without cheating.",
        "dependencies": ["T-014", "T-018"], "effort": "2–3 d", "effort_hours": 20.0,
        "files": ["game/scripts/ai/", "game/data/ai.json", "game/scripts/battle.gd"],
        "acceptance": [
            "All six personalities are selectable and distinguishable in a 20-seed matrix.",
            "No personality exceeds 65 % decided wins.",
            "Every AI action goes through the public API; no income multiplier.",
            "Cadet/Veteran/Commander change only reaction, mistakes and adaptation."
        ],
        "verify": ["simulator personality matrix", "game headless matrix"],
        "obsolescence": "medium",
    },
    {
        "id": "T-021", "priority": "P2", "area": "content/migration",
        "title": "Plan the canonical 10-era migration (do not apply during prototype acceptance)",
        "rationale": "The full game is ten eras; the prototype is five. Inserting Gunpowder and shrinking Futuristic requires a coordinated era_index migration and test update.",
        "benefit": "The content ladder is ready when the prototype is stable.",
        "dependencies": ["T-015"], "effort": "2–3 d planning + content", "effort_hours": 24.0,
        "files": ["docs/", "game/data/ages.json", "game/data/units.json", "tests/balance_check.py"],
        "acceptance": [
            "ROSTER_SPECIFICATIONS.json is the source; a migration script updates every era_index.",
            "balance_check is updated from 5/12 to 10/32 in the same commit.",
            "The simulator canonical roster is run before any number ships.",
            "No save compatibility is broken (there are no saves in the prototype)."
        ],
        "verify": ["migration script", "simulator canonical"],
        "obsolescence": "low — future milestone",
    },
    {
        "id": "T-022", "priority": "P2", "area": "engineering",
        "title": "Add CI, a Python lock and a clean-machine release check",
        "rationale": "There is no CI; verification is local and tools/ is untracked. Python checker dependencies are not fully pinned.",
        "benefit": "A green suite means something on a machine that is not the author's.",
        "dependencies": [], "effort": "1–2 d", "effort_hours": 12.0,
        "files": [".github/workflows/", "requirements.lock", "docs/REPRODUCIBILITY.md"],
        "acceptance": [
            "CI runs balance_check, asset_integrity, opencode_acceptance, opencode_probe, match_sim, scene_smoke.",
            "A Python lock with hashes reproduces the checker environment.",
            "A clean-machine run of the export suite is recorded (once EX-1 is resolved)."
        ],
        "verify": ["CI run", "clean-machine log"],
        "obsolescence": "low",
    },
    {
        "id": "T-023", "priority": "P2", "area": "performance",
        "title": "Add a performance and soak benchmark",
        "rationale": "The O(n^2) separation is fine at 24 bodies, but there is no measured frame-time or soak test; the dead-turret leak is the known growth.",
        "benefit": "A regression in frame time or entity growth is caught before release.",
        "dependencies": ["T-003"], "effort": "1 d", "effort_hours": 8.0,
        "files": ["game/tests/", "reports/"],
        "acceptance": [
            "24 units at 60 Hz for 10 minutes: frame time p95 and entity/label/projectile counts recorded.",
            "A 10-minute soak with 30 turret deaths shows a bounded entity list.",
            "Thresholds are recorded and enforced in CI."
        ],
        "verify": ["benchmark suite"],
        "obsolescence": "medium",
    },
    {
        "id": "T-024", "priority": "P2", "area": "asset quality",
        "title": "Harden the asset gates to the art bible",
        "rationale": "Independent audit: min IoU 0.3638 vs a documented 0.40; a 3.94 % detached club head passes because the gate allows 10 % dominant; outline quality only checks 0.8 % ink.",
        "benefit": "The gate catches the defects a human saw, not only within-cycle noise.",
        "dependencies": [], "effort": "1–2 d", "effort_hours": 12.0,
        "files": ["tests/phase03_qa.py", "docs/ART_BIBLE.md", "pipelines/phase021_refine.py"],
        "acceptance": [
            "A min-IoU gate with a per-cycle threshold exists and is documented.",
            "A detached-area gate at 2 % and a component-count gate exist.",
            "A boundary-band contour share is measured.",
            "prehistoric_melee attack frame 02 is re-rolled or explicitly excepted."
        ],
        "verify": ["phase03_qa.py", "png_probe.py"],
        "obsolescence": "low",
    },
    {
        "id": "T-025", "priority": "P2", "area": "security",
        "title": "Constrain the autonomous controller",
        "rationale": "The controller runs a model with full repo/tool access and pushes every 5 commits. The lock, deadline and --max-price 0 are good; the sandbox, network restriction and pre-push CI gate are missing.",
        "benefit": "A prompt-injection or runaway session cannot publish or exfiltrate.",
        "dependencies": ["T-022"], "effort": "2–3 d", "effort_hours": 20.0,
        "files": ["scripts/develop.py", "develop.ps1", "docs/BACKUP_AND_RECOVERY.md"],
        "acceptance": [
            "The session runs with network denied by default and a read-only toolchain.",
            "A pre-push suite must be green; push requires an explicit token.",
            "The secret scan covers the session transcript and run directory."
        ],
        "verify": ["controller security test"],
        "obsolescence": "low",
    },
]


def main() -> int:
    payload = {
        "schema": 1,
        "kind": "age_evolution_integration_tasks",
        "baseline": "bea50b0",
        "generated_by": "research/opencode/tools/build_handoff.py",
        "about": "Prioritised, machine-consumable tasks for the main implementation agent. P0 blocks release/quality; P1 is the measured prototype-quality package; P2 is post-prototype. Every task has a verification method and an obsolescence note.",
        "order": ["P0", "P1", "P2"],
        "tasks": TASKS,
    }
    (OUT / "INTEGRATION_TASKS.json").write_text(
        json.dumps(payload, indent=2) + "\n", encoding="utf-8"
    )
    lines = [
        "# Integration Handoff — Age Evolution",
        "",
        "Baseline: `bea50b0`. This handoff is written for the main implementation agent",
        "(Mistral Vibe). It is prioritised, testable and safe to consume as data:",
        "`INTEGRATION_TASKS.json` has the same tasks in machine-readable form.",
        "",
        "The main branch advanced to `d144b0f` while this track ran. The export blocker is",
        "closed there; the P0 pause/turret/splash/RNG defects and the missing licence/credits",
        "remain in the diff. Re-run the probe and static audit after the merge; task",
        "obsolescence is noted per card.",
        "",
        "## How to use it",
        "",
        "1. Run the independent suites first (`ACCEPTANCE_TESTS.md`): core acceptance should be",
        "   green; the defect probe is expected red on the baseline.",
        "2. Do the P0 tasks in order. They are small, local and remove measured defects.",
        "3. Do the P1 package only with a simulator run and a game-side acceptance run. The",
        "   balance report gives the measured bands; do not ship a number without both.",
        "4. Do not start the canonical 10-era migration (T-021) while the prototype acceptance",
        "   suite is still being used. It changes every `era_index` and every test that assumes",
        "   five eras.",
        "",
        "## Priority summary",
        "",
        "| ID | Priority | Area | Task | Effort |",
        "|---|---|---|---|---|",
    ]
    for task in TASKS:
        lines.append(
            f"| {task['id']} | {task['priority']} | {task['area']} | "
            f"{task['title']} | {task['effort']} |"
        )
    lines += ["", "## Task cards", ""]
    for task in TASKS:
        lines += [
            f"### {task['id']} — {task['title']} ({task['priority']}, {task['effort']})",
            "",
            f"**Rationale.** {task['rationale']}",
            "",
            f"**Benefit.** {task['benefit']}",
            "",
            f"**Dependencies.** {', '.join(task['dependencies']) or 'none'}",
            "",
            f"**Files.** {', '.join('`' + f + '`' for f in task['files'])}",
            "",
            "**Acceptance criteria.**",
        ]
        for item in task["acceptance"]:
            lines.append(f"- {item}")
        lines += [
            "",
            f"**Verification.** {', '.join('`' + v + '`' for v in task['verify'])}",
            "",
            f"**Obsolescence risk.** {task['obsolescence']}",
            "",
        ]
    lines += [
        "## Do not break",
        "",
        "- Keep `step(delta)` as the simulation; `_process` only calls it. The headless suites",
        "  depend on it.",
        "- Keep the HUD, AI and tests on the same public purchase/era/turret API.",
        "- Keep art entering `game/` only through `sync_game_assets.py`.",
        "- Keep provisional art labelled PROVISIONAL; never call it approved.",
        "- Never push, merge or publish from the independent track.",
        "",
        "## Definition of done for this handoff",
        "",
        "A task is done when its verification ran in the main checkout and its result is",
        "recorded. A green simulator run is not a game run; a green game suite is not a human",
        "playtest. The status vocabulary is PASS / FAIL / BLOCKED / NOT VERIFIED.",
        "",
    ]
    (OUT / "INTEGRATION_HANDOFF.md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({
        "json": str(OUT / "INTEGRATION_TASKS.json"),
        "markdown": str(OUT / "INTEGRATION_HANDOFF.md"),
        "tasks": len(TASKS),
        "p0": sum(1 for t in TASKS if t["priority"] == "P0"),
        "p1": sum(1 for t in TASKS if t["priority"] == "P1"),
        "p2": sum(1 for t in TASKS if t["priority"] == "P2"),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
