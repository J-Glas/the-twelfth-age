# PRODUCT REQUIREMENTS — The Twelfth Age (prototype)

Machine-readable backlog: `docs/BACKLOG.json` (tasks, each mapped to requirements).
Evidence and current values: `docs/DEV_STATE.json`.
Completion rules: `docs/DEFINITION_OF_DONE.md`.

Every requirement has a stable ID, an observable acceptance criterion and a verification
method. A requirement is only `COMPLETE` when the verification method actually ran and its
result is recorded. Statuses are `NOT_STARTED`, `IN_PROGRESS`, `IMPLEMENTED`,
`BUILD_VERIFIED`, `TEST_VERIFIED`, `RUNTIME_VERIFIED`, `COMPLETE`, plus `PARTIAL` and
`BLOCKED`. Build success is not runtime success; a mocked check is not a live check.

## Scope of the prototype

A single-player side-view battle with a working economy, five eras, an enemy AI, victory and
defeat, restart, and a Windows executable. Content beyond the twelve existing unit
archetypes is out of scope.

## A — Core gameplay

| ID | Requirement | Acceptance criterion | Verification |
|---|---|---|---|
| REQ-A01 | The game boots to a main menu | `main_menu.tscn` loads, shows a title and a Play button, and starting a match changes the scene | `tests/game_smoke.gd`: instantiate menu, assert nodes and signal |
| REQ-A02 | A battle scene renders a side-view battlefield with two bases | Battle scene instantiates with a ground line, a player base at the left and an enemy base at the right, both with health | `tests/game_smoke.gd` asserts node presence and positions |
| REQ-A03 | The player can spawn units | Triggering a train action with sufficient supplies adds a player unit at the player base and debits the cost | `tests/match_sim.gd` asserts unit count and supply delta |
| REQ-A04 | Units move toward the enemy | A spawned unit's x increases over simulated time until it engages | `tests/match_sim.gd` measures displacement |
| REQ-A05 | Melee combat works | Two opposing melee units in range reduce each other's health over time | `tests/match_sim.gd` asserts monotone health decrease |
| REQ-A06 | Ranged combat works | A ranged unit damages a distant target without closing to contact | `tests/match_sim.gd` asserts target damage with distance kept |
| REQ-A07 | Health and damage are applied, and units die | A unit whose health reaches zero enters the dead state and is removed | `tests/match_sim.gd` asserts removal |
| REQ-A08 | Attack, hurt and death animations play | Each unit has idle, walk, attack, hit and death animations built from its art frames, and the state machine selects them | `tests/game_smoke.gd` asserts the animation names exist for every unit |
| REQ-A09 | An enemy AI opposes the player | The AI trains units and attacks without player input, and damages the player base | `tests/match_sim.gd` AI-vs-passive run |
| REQ-A10 | Victory and defeat are decided and reported | Reducing the enemy base to zero reports victory; losing the player base reports defeat | `tests/match_sim.gd` both directions |
| REQ-A11 | A match can be restarted | Restart restores both bases to full health, clears all units and resets the economy | `tests/match_sim.gd` restart assertion |
| REQ-A12 | The match pauses | Pause stops simulation time advancing | `tests/game_smoke.gd` asserts a paused step does not advance state |

## B — Economy and progression

| ID | Requirement | Acceptance criterion | Verification |
|---|---|---|---|
| REQ-B01 | Supplies trickle over time | Supplies increase monotonically with simulated time, up to the cap | `tests/match_sim.gd` |
| REQ-B02 | Units cost supplies and are refused when unaffordable | Training without enough supplies changes nothing and emits a refusal | `tests/match_sim.gd` |
| REQ-B03 | Recruitment is available through UI controls | Each era's units appear as buttons with their cost, and clicking trains them | `tests/game_smoke.gd` asserts button count and cost labels |
| REQ-B04 | Experience accrues from combat | Damage dealt and kills increase the side's experience | `tests/match_sim.gd` |
| REQ-B05 | Era advancement works and is gated | Advancing requires experience and no supplies (owner decision: XP only for Era Advance, Gold only for units and turrets), raises the era index, and unlocks the era's units | `tests/match_sim.gd`, `tests/balance_check.py` |
| REQ-B06 | Era-specific units exist | At least one distinct unit per era, each with a per-era stat identity | `tests/balance_check.py` |
| REQ-B07 | Bases can be upgraded | Base health and defence increase with era advancement and with an explicit upgrade | `tests/match_sim.gd` |
| REQ-B08 | Defensive turrets exist and fight | A purchased turret occupies a slot in front of the base and damages approaching enemies | `tests/match_sim.gd` |
| REQ-B09 | Balance is data-driven and configurable | All costs, rates and stats load from `game/data/*.json`; no tuned number is hard-coded in a script | `tests/balance_check.py` |
| REQ-B10 | A population cap is enforced | Training beyond the cap is refused | `tests/match_sim.gd` |

## C — Visual integration

| ID | Requirement | Acceptance criterion | Verification |
|---|---|---|---|
| REQ-C01 | Accepted art is integrated into the game | The five human-accepted cycles load from `game/assets/units/` and render in a match | `tests/asset_integrity.py` + screenshot |
| REQ-C02 | Provisional art is marked, not approved | The seven unreviewed cycles are used and recorded as `PROVISIONAL` in `game/assets/units/units_manifest.json`; no record claims human approval | `tests/asset_integrity.py` |
| REQ-C03 | Missing art degrades gracefully | A unit whose frames are absent still plays, with a placeholder body | `tests/game_smoke.gd` |
| REQ-C04 | Team identity is accessible | Player and enemy units differ by hue, by a shape marker and by direction; the HUD legend states it in text | screenshot + `tests/game_smoke.gd` |
| REQ-C05 | The art pipeline stays the only source of art | `scripts/sync_game_assets.py` is the only path from `assets/` into `game/assets/` | `tests/asset_integrity.py` |

## D — Content and polish

| ID | Requirement | Acceptance criterion | Verification |
|---|---|---|---|
| REQ-D01 | Units are strategically distinct | Melee/ranged roles, reach, speed, health and cost differ per unit; no two units have identical stats | `tests/balance_check.py` |
| REQ-D02 | Combat gives feedback | Damage numbers or hit flashes and a health bar exist and update | screenshot |
| REQ-D03 | The UI is readable | Supplies, era, experience, population and both base healths are visible with text labels | screenshot |
| REQ-D04 | The AI is not trivially defeated | The AI wins against a passive player within the match time limit | `tests/match_sim.gd` |
| REQ-D05 | Audio is legally usable or absent | Any committed audio has a recorded licence; absent audio is acceptable | `tests/asset_integrity.py` |

## E — Playable build

| ID | Requirement | Acceptance criterion | Verification |
|---|---|---|---|
| REQ-E01 | A Windows executable is exported | `game/export/` contains a runnable Windows build produced by a committed preset | export log + file listing |
| REQ-E02 | The exported build starts and completes a match | The exported executable launches, a match runs to victory or defeat, restart works | manual run + `reports/` note |
| REQ-E03 | Headless match simulation exists | A headless command plays a full match with a fixed seed and prints a JSON result | `tests/match_sim.gd` |
| REQ-E04 | The export process is repeatable | One command reproduces the build from a clean checkout | `scripts/export_windows.ps1` |

## F — Engineering and operations

| ID | Requirement | Acceptance criterion | Verification |
|---|---|---|---|
| REQ-F01 | An autonomous controller runs bounded sessions | `develop.ps1 -Hours N` runs unattended, enforcing a wall-clock deadline | smoke test of the controller |
| REQ-F02 | The controller does not overlap | Two concurrent controllers are impossible | lock file test |
| REQ-F03 | Interruption is safe | `-Stop` ends the run without leaving a partially written state file | controller test |
| REQ-F04 | Progress is observable | `-Status` prints milestone, task, requirements completed, elapsed/remaining, tokens, tests, commits, blockers, build path, with blue/orange labelled indicators | controller run |
| REQ-F05 | Progress is persisted | Backlog and state survive a restart and a fresh session resumes from them | controller run |
| REQ-F06 | No paid API usage is enabled | The controller never passes a paid model and refuses to run without a valid local subscription session | code review + `--max-price 0` |

---

# Alpha 0.1 — prototype to alpha

The prototype answers "does the game work". Alpha 0.1 answers "is there a game in it".
Scope is bounded to depth and quality on the systems that already exist; no new era, no new
mode, no campaign, no audio.

Every requirement below is verified by a deterministic suite. Where a quality judgement is
genuinely subjective (does the combat feel good) it is *not* turned into a number: the
requirement measures the observable property and the subjective part stays a human item.

| ID | Requirement | Acceptance criterion | Verification |
|---|---|---|---|
| REQ-G01 | A match is deterministic | The same seed and the same input script produce an identical state fingerprint, twice in one process and once in a second process | `sim` suite replay fingerprint, compared across two processes |
| REQ-G02 | Every unit pairing resolves | Each of the 144 unit-vs-unit duels produces a winner or a stalemate inside 90 simulated seconds, and the winner is stable across three seeds | new `duel` suite emits a JSON matrix |
| REQ-G03 | No unit is strictly dominant | For no unit does the cost-normalised win rate exceed the dominance ceiling for both melee and ranged opponents | `duel` matrix + `balance` check |
| REQ-G04 | Counters are structural, not accidental | At least four unit pairs exist where the cheaper unit beats the more expensive one, and the matrix is recorded in `reports/` | `duel` suite + committed matrix |
| REQ-G05 | Attack animation matches the attack rate | Each unit's attack cycle duration is within 25 % of its attack interval, and every cycle has at least three frames | `smoke` suite reads manifest + units.json |
| REQ-G06 | Combat reads back-to-front | Units are depth-ordered by lane position; projectiles and floating damage text draw above units | `smoke` suite asserts z-index ordering |
| REQ-G07 | Performance is bounded | At the population cap, the mean simulation step stays under 2 ms and p95 under 4 ms over 1200 steps | `tests/perf.gd` judges the recorded baseline in `reports/perf_baseline.json` |
| REQ-G08 | Regressions are caught | A committed golden fingerprint of a fixed-seed match fails the suite if the outcome changes | `sim` suite compares against `docs/GOLDEN_MATCH.json` |
| REQ-G09 | External deliverables are validated before adoption | Any external work (for example the OpenCode deliverables) is reviewed against the current implementation and must pass every suite before it is integrated; rejection is recorded with the reason | integration checklist in `docs/DECISIONS.md` + suites |
| REQ-G10 | Every era offers a real choice | Each era whose roster has two or more units offers at least two distinct roles or a cost spread of 2x or more | `balance` check |
| REQ-H01 | The reproduced defects are repaired | Pause blocks every purchase; three turrets occupy three distinct positions and a dead turret leaves the entity list; splash experience never exceeds the damage actually dealt; visual effects cannot change the AI action sequence | `probe_pause`, `probe_turret`, `probe_xp`, `sim`, `acceptance` |
| REQ-H02 | The independent suite runs here | The committed acceptance and probe scripts from the OpenCode track run from this repository, and the probe's reproduced defects are recorded with the run text | `acceptance` suite plus reports/opencode_p0_reproduction.md |
| REQ-H03 | The build carries the third-party notice it must | The Godot MIT notice and the project's copyright line ship inside the export and are reachable from the menu | `export` suite reads the packaged file list; docs/LICENSES.md records the wording |
| REQ-H04 | Asset gates agree with the art bible | The art bible and the checker cite the same limits, or the difference is a recorded decision | `assets` suite + docs/DECISIONS.md |
| REQ-H05 | Bad data fails closed | A missing or malformed data file produces a visible fatal screen and never starts a battle | `smoke` suite with a deliberately broken data file |
| REQ-H07 | A balance candidate is accepted only after the game measures it | The candidate is applied to game/data and judged by this project's duel matrix and balance checks, with before/after numbers recorded | `duel` + `balance` suites, reports/ |
| REQ-H08 | The build carries release metadata | Name, version and copyright are read from the built executable, not from the source tree | `export` suite via scripts/verify_export.ps1 |
| REQ-I01 | The battlefield reads as a place | A layered background driven by a per-era palette, with gameplay geometry unchanged | `smoke` suite |
| REQ-I02 | Contact is legible | Impact dust, death debris and a launch flash, each self-freeing, depth-ordered, bounded and unable to change the simulation | `smoke` suite |
| REQ-I03 | The recruitment UI explains itself | Every roster entry states cost, role, shortcut and why it is unavailable | `smoke` suite |
| REQ-I04 | Results and era advances are presented | The end panel states outcome, era, units and time with both actions; an era banner names the era and hides itself | `smoke` suite |
| REQ-K01 | Every era's turret is a distinct silhouette | Five eras, five drawn turret styles from game/data/structures.json and the palette, muzzle matching the projectile origin | `smoke` suite |
| REQ-K02 | Every era's base reads as that era | The base escalates with era and shows its damage state, same code path for both sides | `smoke` suite |
| REQ-K03 | A projectile looks like what fired it | Per-unit projectile visual, streak length monotonic in projectile_speed, frees itself on impact | `smoke` suite |
| REQ-K04 | The battlefield gains depth | Two parallax bands behind the play line, gameplay geometry unchanged | `smoke` suite |
| REQ-K05 | The build carries an original icon and glyphs | Icon and glyph set packaged, original, inside the pack | `assets` + `export` suites |

## L — Presentation and sound (Alpha 0.1, the look of the game)

The L series is what the prototype's "does it work" does not cover: whether the field, the
interface and the soundscape read as one game. Each requirement measures an observable
property; whether it *looks good* stays a human judgement and is never turned into a number
here (see `docs/DEFINITION_OF_DONE.md` and the pending items in `docs/DEV_STATE.json`).

| ID | Requirement | Acceptance criterion | Verification |
|---|---|---|---|
| REQ-L01 | The field is a painted place, not shapes | Every era reaches the build with its own backdrop plate, seam-free ground band and midground props placed behind the lane from data; props are never hit boxes | `smoke` + `assets` suites |
| REQ-L04 | Combat feedback reads, and can be turned down | Damage numbers, hit flashes, shake, trails, dust and debris each state whether they are on, and turning them off changes no simulated state | `smoke` + `sim` suites (golden match unchanged) |
| REQ-L05 | One visual language, with words first | Menu, status strip, recruitment bar and sheets share one theme; every action carries a text label, and an icon is never the only label | `smoke` suite measures the built scene |
| REQ-L06 | A soundscape that exists in the repository | Every cue the game fires resolves to a file that ships, in every era; the volumes are settings; audio cannot move a roll the simulation reads | `smoke` suite via the director's own resolution table; `assets` suite for the licence record |

| REQ-M01 | A delivered artwork batch is screened before any of it enters the game | Every asset is measured against this game's own structure contract — file, sha256, dimensions, RGBA, transparent background, bottom-flush silhouette, one component, and the share of its era's declared footprint height the drawing actually fills — and the measured table is written to `reports/` | `tests/structure_import_check.py --manifest` / `--shipped`, report in `reports/structure_import_*.json` |
| REQ-M02 | Every repository in the family has a profile, an owner and an integration destination | The four checkouts and every worktree are registered in the shared lifecycle registry, `elc status` reports the intended profile and commit/push verdict per repository, and no repository is left unregistered while receiving commits | `elc policies --json`, `elc status`, `elc hooks status`, plan in `docs/REPOSITORY_REGISTRATION_PLAN.md` |
| REQ-M03 | An independent checkout's committed work is either integrated or explicitly declined | Every branch and worktree of the research checkouts is accounted for in this backlog, with a decision per deliverable and a suite result for anything that was integrated | `docs/BACKLOG.json`, the integration commits, and the suite results they name |
| REQ-M04 | The Development Factory is used only when it is available and verified | Activation is recorded with the version and a verification result; an empty or unverified installation is reported as unavailable and no global engineering configuration is modified by this project | `~/.devfactory` inventory recorded in `docs/DEV_STATE.json`; no local activation path |

Numbering note: REQ-L02 and REQ-L03 were recorded in `docs/DEV_STATE.json` on 2026-12-09 with
no definition here and no task in `docs/BACKLOG.json`. They were removed from the ledger on
2026-12-09 rather than retro-fitted with a definition after the fact; the gap in the numbering
is deliberate and is the record of that. Nothing was ever verified under those two ids.

One reference to REQ-L02 survived that removal: task T-N02 in `docs/BACKLOG.json` still listed
it among its requirements, which made `tests/controller_check.py` report a done task whose
requirement reads `NOT_STARTED` ("the real ledger agrees with the real backlog"). The stale id
was removed from T-N02 on 2026-12-10 rather than given a definition after the fact, and the
task's note records the repair. The ledger is derived from the backlog, so the two now agree;
if either id is wanted later it needs a definition here first.
