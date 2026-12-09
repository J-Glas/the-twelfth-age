# Independent Engineering Review — Age Evolution Baseline

Baseline: clone of `J-Glas/age-evolution` at commit **`bea50b0`**
(`feat(polish): Combat feedback: damage numbers, hit flash, live health bars`), taken
2026-12-09. The original working tree had uncommitted changes in `battle.gd`,
`scene_smoke.gd`, `BACKLOG.json` and `DEV_STATE.json`; those are **not** reviewed here and
may already fix some findings. Every finding states whether it is likely to become
obsolete as the main branch moves.

Evidence:

- `research/opencode/evidence/static_audit.json` — file metrics, risk-pattern scan,
  requirement references, release metadata, data consistency, pause guards.
- `research/opencode/evidence/opencode_probe_run.txt` — an independent Godot headless probe
  that asserts the correct behaviour; 12 checks, **7 reproduced defects**.
- `research/opencode/evidence/asset_probe.json` / `ASSET_AUDIT.md` — independent visual
  measurements.
- `research/opencode/simulator/` — the balance simulator and its results.

This is a review of the committed baseline, not of a running release. Nothing in the
original checkout was modified. The probe was copied into this clone's `game/tests/` for
the duration of the run and removed afterwards.

---

## 1. Executive summary

The baseline is a disciplined, data-driven prototype with unusually good process
documentation. The core loop runs, the headless suites exist, the asset pipeline has a real
approval boundary, and the controller has a lock, a deadline and a `--max-price 0` cap.
Those are real strengths.

The highest-value problems are not architectural. They are **small correctness defects in
the combat director and HUD**, plus **release/evidence gaps** that the current suites do
not catch:

1. Pause does not stop purchases (4 actions), which is both an exploit and an accessibility
   inconsistency.
2. A turret bought after a loss can be placed on top of a living turret, and a dead turret
   is never removed from the entity list.
3. Splash XP is overcounted because of a `min(secondary, secondary)` no-op.
4. The shipped build has no Godot MIT notice/credits and no root licence/notice; this is a
   release blocker for an MIT engine.
5. `REQ-F01`–`REQ-F06` are marked `TEST_VERIFIED` but no committed suite references them;
   the controller's test evidence is not reproducible from the repository.
6. The balance baseline has a dominant rush (100 % decided wins, 97 s median), and mirror
   matches mostly draw at the time limit. This is a design problem, not a code bug, and it
   is measured in `BALANCING_REPORT.md`.

The good news: 1–3 are hours, not days; 4 is a credits screen plus a notice file; 5 is a
traceability gate; 6 is the design work this track exists for.

---

## 2. Findings ranked by severity and effort

Severity uses the project's own language: **High** = a release blocker, a security issue or
a rule violation that a player can exploit; **Medium** = a real defect with a workaround or
limited blast radius; **Low** = polish or future risk. Effort is a rough implementation
estimate, not a calendar estimate.

| ID | Severity | Finding | Effort | Obsolete risk |
|---|---|---|---|---|
| E-01 | High | Pause allows training, era-up, turret and base upgrade | 0.5 h | High — `battle.gd`/`hud.gd` are being edited |
| E-02 | High | Turret slot reuse can place two turrets at one x | 0.5 h | High |
| E-03 | Medium | Dead turrets stay in `entities` forever | 0.5 h | High |
| E-04 | Medium | Splash XP counts more damage than was dealt | 0.25 h | High |
| E-05 | Medium | Damage-number jitter shares the AI RNG | 1 h | High |
| E-06 | High (release) | No Godot MIT notice/credits in the shipped build; no root licence/notice | 0.5–1 d | Low — process/release |
| E-07 | High (process) | `REQ-F01`–`F06` claimed `TEST_VERIFIED` with no committed suite; asset gates weaker than the art bible | 1–2 d | Medium — depends on the controller |
| E-08 | Medium | Tuned balance numbers still hard-coded (`cost * 0.4`, `era * 0.5`, slot spacing) | 0.5 d | High |
| E-09 | Medium | `ages.json` unit lists and `units.json` `era_index` are two sources of truth | 0.5 d | High |
| E-10 | Medium | `GameData.shared()` ignores load errors and runs with empty data | 0.5 d | High |
| E-11 | High (release) | No CI; verification is local and depends on untracked `tools/`; Python deps not fully pinned | 1–2 d | Low |
| E-12 | Medium | Release metadata empty (icon, copyright, company, `Mobile` feature, PCK unencrypted) | 0.5 d | Low |
| E-13 | Medium | Accessibility: no UI scale/settings, no pause menu, Esc leaves the match, keys 1–6 only | 2–3 d | Medium |
| E-14 | High (gameplay) | AI has no threat response, repair, upgrade or adaptation; its reserve can deadlock | 2–3 d | High — main agent may rewrite |
| E-15 | High (gameplay) | Dominant rush; mirror draws; era 4 unreachable before ~9 min | 3–5 d | High — design work |
| E-16 | Low | O(n²) separation is fine at 24 bodies; damage-number Label churn; no perf suite in CI | 1 d | Medium |
| E-17 | Medium (security) | Autonomous controller runs a model with full repo/tool access; prompt-injection surface; pushes every 5 commits | 2–3 d | Low |
| E-18 | Known | Windows export templates absent (`EX-1`), so no cold-start build validation | external | Low |
| E-19 | Medium | Test floor is a check count, not per-requirement coverage; `balance_check` hardcodes 5 eras/12 units | 1 d | High |
| E-20 | Medium | No save/persistence (by design) and no settings; future release needs a decision, not code | product | Low |
| E-21 | Low | `restart()` reuses the same seed; identical AI hesitation pattern | 0.25 h | High |
| E-22 | Low | Root has no `LICENSE`/`THIRD_PARTY_NOTICES`; `docs/LICENSES.md` does not ship inside `game/` | 0.5 d | Low |

---

## 3. Detailed findings

### E-01 — Pause does not stop purchases (High, 0.5 h)

Evidence (independent probe, `PAUSE-01`–`PAUSE-04`):

```
DEFECT PAUSE-01 pause blocks training       train_unit succeeded while paused
DEFECT PAUSE-02 pause blocks era advance    advance_era succeeded while paused
DEFECT PAUSE-03 pause blocks turret purchase buy_turret succeeded while paused
DEFECT PAUSE-04 pause blocks base upgrade   upgrade_base succeeded while paused
```

`Battle.step()` returns when `paused`, but `can_train`, `can_advance_era`, `can_buy_turret`
and `can_upgrade_base` do not check `paused`. `HUD._process` keeps handling keys and
buttons while paused. The player can fill the population cap, buy a turret, upgrade the
base and advance an era with the simulation frozen, then unpause into a burst of units.
It is also an accessibility inconsistency: a player who pauses to think gets an advantage
over one who does not.

**Fix:** add `if paused: return false, "paused"` to the four public guards (or a single
`_can_act()` helper), and gate `HUD._handle_keys`/buttons on `not battle.paused`. Add the
probe as a regression test.

**Obsolescence:** high. `battle.gd` and `hud.gd` are in the main agent's active set.

### E-02 — Turret slot reuse can overlap (High, 0.5 h)

Evidence (`TURRET-04`):

```
DEFECT TURRET-04 no two turrets share a position  [184, 252, 252]
```

`buy_turret` / `_spawn_turret` use `slot = turrets_of(side).size()`. If a middle turret
dies, the count drops and the next purchase reuses a slot that is still occupied. The
probe bought three turrets, killed the middle one, bought a fourth, and measured two at
x=252. Two turrets at one x stack their fire and their target boxes.

**Fix:** choose the lowest free slot index from the living turrets' slots, as the simulator
already does (`Match.buy_turret`). Add a slot field or compute from `turret_slots`.

**Obsolescence:** high.

### E-03 — Dead turrets leak into `entities` (Medium, 0.5 h)

Evidence (`TURRET-05`): "entities still contains the dead turret".

`_kill` sets `alive = false`, frees the node and returns, but only dead **units** are
removed after the death timer. A dead turret stays in `entities` forever. `turrets_of`
filters by `alive`, so gameplay is mostly correct, but every target scan, base retaliation
and snapshot iterates the growing list. In a long match with repeated turret purchases this
is unbounded growth.

**Fix:** remove non-unit dead entities from `entities` immediately in `_kill` (or in the
next `_tick_fighters` pass). Keep the node free for the visual.

**Obsolescence:** high.

### E-04 — Splash XP overcounts (Medium, 0.25 h)

Evidence (`XP-01`): `gained 82.9, correct upper bound 63.4 (secondary health was 10)`.

`_apply_damage` computes the direct `dealt = min(amount, target.health)` but the splash
branch adds `min(secondary, secondary) * xp_per_point`, which is a no-op: it always counts
the full splash amount, even when the secondary target had 10 HP and took 10 damage. The
probe measured 82.9 XP where a correct implementation cannot exceed 63.4 (including both
kill bounties).

**Fix:** `secondary_dealt = min(secondary, e.health)` and award XP on that. Also set
`hurt_timer` and a damage number for secondary targets if the combat-feedback requirement
is meant to cover splash.

**Obsolescence:** high.

### E-05 — Visual jitter shares the AI RNG (Medium, 1 h)

`_spawn_damage_number` calls `_rng.randf_range` for the label jitter. `_ai_decide` calls
`_rng.randf` for hesitation. The same `RandomNumberGenerator` drives both. A change to the
visual feedback (disable damage numbers for accessibility/performance, change the jitter
count) changes the AI's decision sequence. That makes a replay non-reproducible across
visual settings and turns a cosmetic change into a balance change.

**Fix:** a dedicated `_fx_rng` for visual jitter; keep `_rng` for simulation decisions.
Add a determinism test that runs the same seed with and without damage numbers and compares
the AI action log and the match result.

**Obsolescence:** high.

### E-06 — No Godot MIT notice/credits in the shipped build (High, release)

Evidence: `game/scenes/main_menu.gd` has Play/Quit and an art-status note; there is no
credits/licence screen. Root has no `LICENSE`, `NOTICE` or `THIRD_PARTY_NOTICES`. The
export preset has `application/copyright=""`; `docs/LICENSES.md` is outside `game/` and is
not part of the exported PCK. Godot is MIT-licensed; the MIT licence requires the copyright
notice and permission notice to be included in copies/substantial portions. Shipping the
engine in a Windows executable without that notice is a release risk. `docs/LICENSES.md`
already says the project is proprietary and that third-party tools are not redistributed;
that reasoning is correct for ComfyUI, but Godot itself **is** distributed inside the
build.

**Fix:** a Credits/Licences screen (or a `THIRD_PARTY_NOTICES.txt` in the export) with the
Godot copyright and MIT text, plus the project's own copyright line. Add the file to the
export filter. Record the decision in `docs/LICENSES.md`. This is not legal advice; a
qualified review is still the owner's call.

**Obsolescence:** low. This is a process/release item.

### E-07 — Evidence claims that the repository cannot reproduce (High, process)

Two instances:

1. `docs/DEV_STATE.json` marks `REQ-F01`–`REQ-F06` `TEST_VERIFIED`, but the static scan of
   `tests/` and `game/tests/` finds **no reference** to `REQ-F` and there is no controller
   smoke-test file. `scripts/develop.py` has no `selftest` command. The controller may have
   been exercised manually; "TEST_VERIFIED" is a stronger claim than the repository
   supports. The project's own `DEFINITION_OF_DONE.md` says a requirement is complete only
   when the named verification actually ran and its result is recorded.
2. `reports/PHASE_03_REPORT.md` reports "zero FAIL" for the asset gates, while
   `docs/ART_BIBLE.md` declares **min** IoU ≥ 0.40 and ≤ 2 % detached area, and
   `tests/phase03_qa.py` implements **mean** IoU ≥ 0.40 and a dominant-component limit of
   0.9 (10 % detached). The independent audit measured a 3.94 % detached club head in
   `prehistoric_melee attack` frame 02 that passes the implemented gate and fails the
   documented target. The report is true for the code, not for the document.

**Fix:** add a controller smoke suite with one check per F requirement (lock, second-run
refusal, stop flag, status output, state persistence, `--max-price 0` argument). Either
change the art bible to the implemented thresholds or tighten the gate; record the decision
in `DECISIONS.md`. A traceability check that maps every `TEST_VERIFIED` requirement to a
suite assertion would catch this class permanently.

**Obsolescence:** medium. The asset gate part is stable; the controller part depends on the
main agent.

### E-08 — Tuned numbers still hard-coded (Medium, 0.5 d)

`REQ-B09` says every tuned number lives in `game/data/*.json`. The scan found:

- `battle.gd` `_spawn_turret`: `f.bounty = float(row.get("cost", 70)) * 0.4` — the 0.4
  turret bounty fraction is not in `balance.json`.
- `battle.gd` `base_upgrade_cost`: `era_index(side) * base_cost * 0.5` — the 0.5 era factor
  is not in `balance.json`.
- `battle.gd` `_spawn_turret`: `slot * 34.0` — slot spacing is not in `balance.json`.
- `upgrade_base` uses `gained * 2.0` while `balance.json` has `upgrade_repair_fraction:
  2.0`; the data field is ignored. The two values agree today, which is exactly the drift
  risk the requirement exists to prevent.
- `balance_check.py` only looks for `field = number`; it does not catch a multiplier such as
  `* 0.4`.

**Fix:** add `turret_bounty_fraction`, `upgrade_era_cost_fraction`, `turret_slot_spacing`
and read `upgrade_repair_fraction`; extend `balance_check` to flag numeric multipliers on
data-owned fields. Effort: half a day including the test.

**Obsolescence:** high.

### E-09 — Two sources of truth for the era roster (Medium, 0.5 d)

`ages.json` has a `units` list per era; `game_data.gd::roster()` ignores it and filters
`units.json` by `era_index`. The two agree today in the shipped data, but the list is dead
data that can drift. `balance_check.py` checks that a listed unit exists and is not listed
before its era, but not that every unit is listed or that the two sets are equal.

**Fix:** either remove the `units` arrays and make `era_index` the only source, or assert
set equality in `balance_check.py`. The canonical 10-era migration will otherwise update
one and forget the other.

**Obsolescence:** high.

### E-10 — Data load errors are collected and ignored (Medium, 0.5 d)

`GameData.load_all()` returns `errors.is_empty()`, but `shared()` ignores the return value.
A missing or malformed `ages.json` leaves `eras` empty and the game continues into a later
null/zero path. `_read_json` appends an error and returns `{}`. There is no boot failure and
no user-facing diagnostic.

**Fix:** `shared()` should push an error and either show a fatal data screen or refuse to
start the battle; a test should assert that a missing file is a hard, named failure.

**Obsolescence:** high.

### E-11 — No CI and an untracked toolchain (High, release)

`static_audit.json` reports `ci_workflows: []`. Verification is `tests/run_suites.ps1`
locally. `tools/` (about 26 GB, including Godot and the export templates) is git-ignored and
rebuilt by `scripts/bootstrap.ps1`; `assets/generated/` is reproducible only with a GPU.
`docs/DEPENDENCIES.md` pins Godot, ComfyUI, Sprite Forge and torch, but lists
`scipy / numpy / requests` without versions; the reinstall command installs
`pillow==13.0.0 scipy numpy requests` with no pins. A clean-machine build is therefore not
byte-reproducible.

**Fix:** a minimal CI job that runs `balance_check.py`, `asset_integrity.py`,
`match_sim.gd` and `scene_smoke.gd` on a pinned Godot; a `requirements.lock` with hashes
for the Python checkers; a release checklist that requires the export suite to run on a
clean machine. This is the difference between "reproducible by the author" and
"reproducible".

**Obsolescence:** low.

### E-12 — Release metadata incomplete (Medium, 0.5 d)

`game/export_presets.cfg`:

- `application/icon=""` — default Godot icon.
- `application/copyright=""`, `application/company_name=""`.
- `encrypt_pck=false` — the PCK is readable/extractable. For a single-player prototype that
  is a modding choice, not a security bug; for a commercial release it is a decision to
  make explicitly.
- `config/features=PackedStringArray("4.7", "Mobile")` while the only preset is Windows
  Desktop; the feature string is misleading.
- `exclude_filter="tests/*"` is correct for the game tests, but `docs/`, `reports/` and
  `research/` are outside `game/` and not exported; the credits/notices must be inside
  `game/`.

**Fix:** icon, copyright, company, feature string, and a credits/notice resource. Record the
PCK decision.

**Obsolescence:** low.

### E-13 — Accessibility gaps (Medium, 2–3 d)

The baseline does real work here: the HUD legend names the teams in words, every status has
a text label, the team badge is a disc/diamond shape, and the pause exists. The gaps:

- No UI scale; labels are 11–16 px at 1280×720. A 150 % scale or a larger font option is
  missing.
- No settings screen: no reduced motion, no high contrast, no colour-vision report, no
  game speed. The main menu has Play/Quit only.
- `Esc` in battle goes straight to the menu with no confirmation; an accidental press loses
  the match.
- Keyboard recruitment is `1`–`6`, but at era 2 the roster has 8 unlocked units (3 stone +
  1 classical + 4 medieval). Slots 7–8 are mouse-only. This is a real keyboard-access gap.
- There is no pause menu; pause is a single toggle with no "resume/restart/settings".
- The pause purchase exploit (E-01) is also an accessibility inconsistency.

**Fix:** a settings panel, UI scale, pause menu, confirm-on-exit, and keyboard slots for the
full roster (or a pageable roster). The acceptance suite already checks text labels and
contrast; add a keybind coverage check.

**Obsolescence:** medium.

### E-14 — The AI is honest but narrow (High gameplay, 2–3 d)

`_ai_decide` is one policy: era if affordable and army ≥ 3, turret after 120 s, otherwise
the most expensive affordable unit above a reserve, with a seeded hesitation. It never
repairs, upgrades the base, adapts to composition, uses an ability (none exist) or reacts to
a visible army deficit. Its reserve can deadlock: it saves for an era while the lane is
lost, and the requirement `min_army_before_era_up` can prevent the era-up that the reserve
is protecting.

The simulator measures the consequence: in the shipped rules, the rusher wins **100 %** of
decided matches (97 s median); every builder loses or draws. This is not an AI bug alone; it
is also a game-balance result. `AI_DESIGN.md` gives the reference architecture and a
measured candidate (threat response + save-for-power + build time + base guard).

**Fix:** refactor to a `Policy` object with the shipped behaviour as `LegacyPolicy`, add the
blackboard and threat response, then the six personalities. Each step has a simulator run
and a headless match regression.

**Obsolescence:** high. The main agent may rewrite the AI; re-run the simulator after merge.

### E-15 — Balance and pacing (High gameplay, 3–5 d)

Measured in `BALANCING_REPORT.md`:

- Baseline rush: 100 % decided wins, 97 s median; builders 0 %.
- Baseline mirror: ~68 % draws at 600 s; both bases often full.
- Era 4 is reached around 9 minutes, leaving no time to use it.
- The first defense package removes the rush but turns every rusher match into a 600 s
  draw and makes siege 74 % (a new dominant policy).
- The tuned package (base guard 100/14, base health 0.6, no full heal, build time, siege
  population cost 3, overtime, club→impact, spearman cost 52/damage 16) brings the
  personality spread to ~28–65 %, lead conversion to 67–77 %, and mono spam to 0 % in the
  measured sample, at ~10 minutes.

This is the core design work of the independent track. It cannot be fixed by a single
number; the report gives the levers and the next experiments. Do not ship the baseline
rush or the first defense package as "balanced".

**Obsolescence:** high. Re-run the simulator after any `units.json`/`balance.json` change.

### E-16 — Performance is probably fine, but unmeasured (Low, 1 d)

`_separate` is O(n²) over at most 12 units per side (66 pairs), which is negligible at the
design's population cap. `_apply_damage` splash loops all entities, also negligible. The
real costs are:

- dead turret entities (E-03) growing the scan list;
- a `Label` per damage number, created and freed per hit; at a high fire rate this is UI
  churn, not a frame killer, but it is unbounded by design (0.9 s lifetime);
- `frames_for` loads textures on first use; the cache is per unit/side, so it is bounded.

There is no performance suite. `REQ-D` and `D49` mention a stable frame time with a full
population, but no benchmark asserts it.

**Fix:** a headless benchmark that spawns 12+12 units, runs 10 minutes and records frame
time, entity count, projectile count and Label count. The simulator already has a
`phase03_perf`-style pattern to copy.

**Obsolescence:** medium.

### E-17 — Controller security (Medium, 2–3 d)

`scripts/develop.py` runs a Vibe session with `--max-price 0`, `--time-limit`,
`--max-tokens`, a lock and a secret scan. Those are good controls. The residual risks:

- The model session has the repository and `tools/` available; a prompt-injection payload
  in a committed file, a task brief or a model output can ask it to run commands. The
  controller does not sandbox the process or restrict network/filesystem access.
- The secret scan runs on staged content at commit time, not on the model's tool calls; a
  secret can be read and echoed into a report before the commit scan sees it.
- `push_if_due` pushes every 5 commits without a CI gate. The remote is private and the
  project profile may authorise it, but a push is still a publication boundary.
- `--max-price 0` protects against a paid model; it does not protect against a local model
  with tool access.

**Fix:** run the session in a container/VM or a restricted user with no network and a
read-only toolchain; deny network by default; require an explicit push token per release;
extend the secret scan to the session transcript and the run directory. This is a
process/security decision for the owner, not a code-only fix.

**Obsolescence:** low.

### E-18 — Export blocker (Known, external)

`EX-1`: Godot 4.7.2 Windows export templates are not installed. `scripts/export_windows.ps1`
correctly exits 3 (BLOCKED) instead of pretending. `REQ-E01`/`E02` are `BLOCKED`; no
cold-start build exists. This is an external capability blocker, not a code defect. The
independent track cannot install templates (no system changes), so it is `NOT VERIFIED`
here too.

### E-19 — Test traceability (Medium, 1 d)

`match_sim.gd` has a floor of 30 checks; `scene_smoke.gd` likely has a similar floor. A
refactor can delete one requirement's assertions and add three trivial checks; the floor
still passes. `balance_check.py` hardcodes `len(eras) == 5` and `len(unit_rows) == 12`;
that is correct for the prototype, but it will fail the canonical 10-era migration and it
does not prove the requirement, only the count.

**Fix:** a small `tests/traceability.json` mapping requirement → suite → assertion label,
and a checker that fails when a `TEST_VERIFIED` requirement has no matching assertion. This
also fixes E-07. It is a half-day of work plus the discipline to update it.

**Obsolescence:** high.

### E-20 — Persistence and settings are absent by design (product, not a bug)

The GDD explicitly excludes saves, meta progression and a campaign. That is a valid scope
decision. The release checklist should state that the shipped prototype has no persistence
and no settings; a player who expects either will read the absence as a defect. If the
prototype becomes a release, a settings file and a "reset" path are the minimum.

### E-21 — Restart reuses the same seed (Low, 0.25 h)

`restart()` calls `setup({"seed": _rng.seed, ...})`. The initial seed is reused, so the AI's
hesitation sequence on restart is the same. For a test this is desirable; for a player it
makes the second match feel scripted. Use a new seed for a player restart, keep the fixed
seed for the headless suite.

**Obsolescence:** high.

### E-22 — Root licence/notice (Low, 0.5 d)

Same family as E-06. `docs/LICENSES.md` is honest and detailed, but it is not a root
`LICENSE`/`NOTICE` and it does not ship. The project is proprietary; a root notice that
states "all rights reserved" plus the third-party notices is the release artefact.

---

## 4. What is genuinely good

These are not filler; they are the parts a reviewer should not "fix" by accident.

- **Data-driven boot.** No autoload; `GameData.shared()` works from a bare `MainLoop`, which
  is why the headless suites can test the real code path. Keep it.
- **`step(delta)` is the simulation.** `_process` only calls it. This is the single best
  architectural decision in the project; preserve it when adding AI, abilities and build
  queues.
- **The public purchase API is shared by HUD, AI and tests.** `can_train`, `advance_era`,
  `buy_turret`, `upgrade_base` are one rule surface. Keep the AI on it.
- **Asset pipeline boundary.** `sync_game_assets.py` is the only path into `game/assets/`;
  the manifest derives ACCEPTED/PROVISIONAL from the human record. The independent audit
  found no hand-copied bypass.
- **No network.** The game makes no HTTP/TCP call; the local-only isolation is real.
- **Controller safety.** Lock with stale-PID recovery, wall-clock deadline, token cap,
  `--max-price 0`, staged secret scan, atomic state writes. The residual risk is the
  sandbox, not the intent.
- **Documentation discipline.** `DEFINITION_OF_DONE.md`, `DECISIONS.md` and the phase
  reports are unusually specific. The few claims that outrun the evidence (E-07) are
  fixable without rewriting the process.
- **Asset quality.** The palette lock, ground line, idle synthesis and team badge are
  strong; `ASSET_AUDIT.md` verifies the badge shape and CVD separation independently.

---

## 5. Recommended order

**Before any release candidate**

1. E-01, E-02, E-03, E-04, E-05 — the five runtime defects. One day including regression
   tests.
2. E-06, E-22 — credits/notices and root licence. Half a day.
3. E-10, E-12 — hard-fail data load and release metadata. Half a day.
4. E-11 — a minimal CI job and a Python lock. One to two days.
5. E-07/E-19 — traceability and controller smoke suite. One to two days.

**Before calling the prototype balanced**

6. E-14/E-15 — AI threat response + the balance package. Design work, measured in
   `BALANCING_REPORT.md`; three to five days including re-runs.
7. E-08/E-09 — finish the data-driven contract. One day.

**After the prototype**

8. E-13 — settings, UI scale, pause menu, keyboard coverage. Two to three days.
9. E-16 — performance benchmark. One day.
10. E-17 — controller sandbox. Two to three days; an owner decision.

---

## 6. Obsolescence update after the main branch moved

While this track was running, the original checkout advanced from `bea50b0` to `d144b0f`
(`feat(alpha): deterministic match fingerprint and a committed golden match`). A read-only
check of that diff changes the status of two findings:

| Finding | Status at `d144b0f` |
|---|---|
| E-18 export blocker | **Obsolete.** A standalone Windows release build, an export-template fetch script and a shipped self-test landed. Re-run the export suite on the new build. |
| E-05 visual/AI RNG coupling | **Still open.** The new deterministic fingerprint deliberately excludes "the RNG's internal word" and view state; the shared `_rng` in `_spawn_damage_number` remains. |
| E-01 pause purchases | **Still open.** `can_train` and the other guards still do not check `paused`. |
| E-02 turret slot | **Still open.** `_spawn_turret` still uses `turrets_of(side).size()` as the slot. |
| E-03 dead turret leak | **Still open.** No entity removal for turrets. |
| E-04 splash XP | **Still open.** `min(secondary, secondary)` is unchanged. |
| E-06 licensing/credits | **Still open.** No root LICENSE/NOTICE or credits screen in the diff. |
| E-07 evidence integrity | **Partially addressed.** The export self-test and the deterministic fingerprint are real evidence; the F-requirement traceability and the asset-gate/document mismatch are not addressed in the diff. |

Conclusion: the P0 handoff is still valid. Re-run `opencode_probe.gd` and the static audit
on `d144b0f` after the next merge; do not assume a moved branch fixed a defect.

## 7. What this review did not verify

- No Windows export exists (`EX-1`), so no cold-start, packaging or installed-build check.
- No human playtest; the balance findings are simulation and code reading, not player
  experience.
- No GPU/art generation; the asset audit only inspects committed frames.
- No security penetration test; the controller risks are design review, not exploitation.
- The original working tree's uncommitted changes were not reviewed. Re-run
  `opencode_probe.gd` and the static audit after the main agent's next merge; E-01–E-05 may
  already be fixed.
