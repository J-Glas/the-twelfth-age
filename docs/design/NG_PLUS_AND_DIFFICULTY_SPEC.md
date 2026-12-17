# New Game Plus and Five Difficulty Grades Design Spec

A design specification for issue [#70](https://github.com/J-Glas/age-evolution/issues/70)
("New Game Plus + 5 Schwierigkeitsgrade"). It defines five player-facing difficulty grades
with measurable per-grade targets, a New Game Plus (NG+) unlock earned by winning on the
hardest grade, a persistent unlock store, three new CANDIDATE units, acceptance criteria,
a simulation-based test strategy, and a small-PR implementation plan.

## Status and scope

- **This is a design document only.** No game code, no scene, and no change to
  `game/data/*.json` ship in the pull request that adds this file. The only files it touches
  are this spec and the task-state JSON under `.agents/`.
- **Priority.** New Game Plus and the five grades are **low priority** behind release
  blockers. The Beta release on **2026-12-13 18:00 CET** has priority over any work here
  (issue [#70](https://github.com/J-Glas/age-evolution/issues/70)). Nothing in this spec
  should be scheduled before that release ships.
- **Owner-locked rules.** The rules this spec must respect or openly challenge live in
  [`docs/factory/BETA_DECISIONS.md`](../factory/BETA_DECISIONS.md). Where this spec would
  change a locked rule, it is called out under "Owner decisions" below and left for the
  owner to decide; it is not assumed.
- **Canonical numbers are not restated here as authority.** The design targets in the tables
  below are *targets for a future data edit*, not a second source of truth. The authoritative
  values live only in `game/data/*.json` and `assets/packs/LICENSES.json`
  (AGENTS.md: numbers are never duplicated in Markdown as authority). Each target points back
  to the file that would own it.

## Owner decisions

D1 and D2 are resolved by issue #167 and recorded here so the NG+ design does not reopen
them. The remaining items are choices the owner must make before NG+ implementation. They
are listed first because several of them gate the rest of the spec.

- **OWNER DECISION (D1, resolved by issue #167): the five grades are renamed in place.**
  The player-facing ladder is **Easy / Normal / Harder / Nightmare / Impossible**. It maps
  one-to-one onto the existing internal tier ids `initiate` / `soldier` / `veteran` /
  `tactician` / `grandmaster`; those ids stay stable so saved settings, scripts and the
  deterministic match data do not move. The rename touches the display names in
  `game/data/balance.json`, the ladder in `docs/GAME_DESIGN_SPEC.md` section 3, the locked
  line in `docs/factory/BETA_DECISIONS.md`, and the assertions in
  `game/tests/difficulty.gd`. No AI or balance value changes as part of that rename.

- **OWNER DECISION (D2, superseded by issue #240): Normal is the default grade.**
  Normal is rung 2 and maps to the stable internal id `soldier`. Easy inherits the former
  Normal values; Normal inherits the former Harder values. Nightmare and Impossible receive
  explicit resource advantages. `difficulty.gd` reads the locked tier out of
  `docs/factory/BETA_DECISIONS.md` and compares it with `game/data/balance.json`.

- **OWNER DECISION (D3): confirm the NG+ unlock file is consistent with the already-locked
  local-settings persistence.**
  NG+ needs a small persistent unlock file (a boolean plus the grade it was earned on). This is
  **not net-new persistence**: `game/` already ships two local `user://` JSON stores
  (`presentation_settings.json`, `guide_mastery.json`, see "Persistence"), and local settings
  persistence is itself an owner-locked decision
  ([`docs/factory/BETA_DECISIONS.md`](../factory/BETA_DECISIONS.md) line 26: "Settings ...
  saved locally"). The `Hard Cuts` list in the same file forbids **mid-match save/load** and
  **achievements**; a menu-level unlock flag written at a result screen and read at a menu is
  neither. So this is not a collision needing a Hard Cuts exception. **Recommended: the owner
  simply confirms that one more menu-level unlock file is consistent with the local persistence
  that already ships, before PR2 is written.** The only thing to watch is that the file stays
  menu/meta state and never enters the deterministic match simulation (see "Persistence" and
  REQ-NG09). `docs/ROADMAP.md` places broader persistence in Phase 07 ("later"), but that is
  about save systems, not this single flag.

- **OWNER DECISION (D4): The three new units are CANDIDATE only.**
  Ascended Champion, Void Reaper, and Eternal Colossus are **CANDIDATE** assets and data. No
  asset may be labelled approved until `reports/human_acceptance*.json` records it as
  `ACCEPTED` (AGENTS.md, and the existing acceptance ledger convention). **Recommended: ship
  the unit data and asset stubs as CANDIDATE, run the balance pass, and only move them to
  approved after the acceptance ledger records ACCEPTED.** Until then they must not appear in a
  shipped roster that claims approval.

- **OWNER DECISION (D5): Is Impossible a sixth rung, or the hardest existing rung renamed?**
  The issue asks for exactly five grades and does not ask for a sixth. The cleanest reading is
  **Impossible == the hardest existing rung (`grandmaster`) renamed**, keeping the ladder
  at five rungs and satisfying `difficulty.gd`'s "exactly five tiers" assertion. A separate,
  harder-than-Impossible profile is still needed for NG+; this spec puts that harder profile
  behind the NG+ unlock rather than as a sixth selectable grade (see "New Game Plus"). **The
  "distinctly harder AI" the issue asks for is therefore an NG+ modifier, not a sixth grade.**
  **Recommended: five grades, Impossible is the top rung; the harder-than-Impossible AI exists
  only inside an NG+ run.**

## Difficulty grades (5)

Five grades, ordered easiest to hardest. Each grade is **the same AI making different
decisions**, never a health or damage multiplier on its units. This is the design the ladder
already holds (`game/data/balance.json` difficulty `_about`: "a harder AI that simply hits
harder is a slider and not an opponent"), and this spec keeps it.

The grades map one-to-one onto the five existing tiers so saved choices keep their stable
internal ids. Issue #240 then restaggered their balance: Easy inherits the former Normal,
Normal inherits the former Harder and is the default, and the upper rungs receive explicit
resource advantages:

| Grade | Default | Maps to existing tier id | Role |
| --- | --- | --- | --- |
| Easy | | `initiate` | A patient floor a new player can beat |
| Normal | Standard (default) | `soldier` | The grade a new match starts on (D2) |
| Harder | | `veteran` | Tactics required; counters punish unit spam |
| Nightmare | | `tactician` | Reads composition, punishes overextension |
| Impossible | | `grandmaster` | Hard to the very end (see below) |

### Measurable per-grade targets

The targets below are expressed only in the knobs that already exist in
`game/data/balance.json` under `difficulty.tiers[]`; adopting any target that differs from
current data is a future balance edit, not part of the rename. **The canonical values live in
`game/data/balance.json`; this table is a design target, not a second source of truth**
(AGENTS.md). The columns are the three axes the issue asks for:

- **AI income** is `income_scale`, and **AI experience** is `experience_scale`; both move the
  **AI side only** (`difficulty.gd` asserts the player's income is untouched across grades).
- **Reaction time** is `think_interval_seconds` (how often the AI acts) and
  `hesitation_chance` (the seeded chance it holds off).
- **Unit / composition behaviour** is `min_army_before_era_up`, `max_era_lead`,
  `counter_aware`, `special_policy`, `max_turrets`, `turret_after_seconds`, and
  `defensive_turret_seconds`.
  There is deliberately **no literal unit stat multiplier**: the "unit multiplier" the issue
  asks for is expressed as *what the AI trains, when it advances, and whether it fires an
  ability*, not as a boost to each unit's health or damage. See the note on NG+ below for the
  one place a literal multiplier is even considered, and why it is flagged as new scope.

| Grade (tier id) | `think_interval_seconds` | `hesitation_chance` | `income_scale` | `experience_scale` | `min_army_before_era_up` | `max_era_lead` | `turret_after_seconds` | `defensive_turret_seconds` | `max_turrets` | `counter_aware` | `special_policy` |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Easy (`initiate`) | 0.95 | 0.20 | 0.90 | 1.00 | 4 | — | 150 | 9999 | 1 | false | ready |
| Normal (`soldier`, default) | 0.75 | 0.12 | 1.10 | 1.00 | 3 | — | 110 | 90 | 2 | true | clustered |
| Harder (`veteran`) | 0.60 | 0.05 | 1.50 | 1.00 | 3 | — | 110 | 90 | 2 | true | clustered |
| Nightmare (`tactician`) | 0.50 | 0.00 | 2.00 | 2.00 | 3 | — | 85 | 60 | 2 | true | clustered |
| Impossible (`grandmaster`) | 0.40 | 0.00 | 4.00 | 4.00 | 2 | 0 | 70 | 45 | 3 | true | clustered |

**Monotonicity.** Reading Easy to Impossible: `think_interval_seconds` never rises,
`hesitation_chance` never rises, `income_scale` never falls, `max_turrets` never falls,
`min_army_before_era_up` never rises, and the turret timers come earlier. This is exactly the
invariant [`game/tests/difficulty.gd`](../../game/tests/difficulty.gd) enforces rung by rung
(`row["hesitation"] > previous`, `row["think"] > previous`, `row["income"] < previous`,
`row["turrets"] < previous`, `row["army"] > previous` each fail the suite). Any retuning the
owner adopts must keep every column monotone in these directions. The two hardest grades must
also keep `counter_aware = true`, `special_policy != never`, and `max_turrets >= 2`, which the
suite checks as "Nightmare and Impossible read the player, defend and spend their special".

### Impossible must be hard to the end

The issue is explicit: "Impossible muss wirklich schwer bis zum Ende sein." In measurable
terms, Impossible (the `grandmaster` rung) means:

- `counter_aware = true`: it reads the player's composition and answers it through the combat
  matrix under `balance.json` `combat`, so single-unit spam is punished rather than ignored.
- `special_policy != never` (today `clustered`): it spends its era special, and only into a
  cluster worth it, so a late push does not go unanswered.
- `max_turrets` at the ceiling (3, the `battlefield.turret_max_slots` limit) and the earliest
  `turret_after_seconds` / `defensive_turret_seconds`, so its base is defended early and stays
  defended.
- `income_scale` at the top of the band and `hesitation_chance = 0`, so it never idles and
  never hesitates.

**Impossible must not rely on the clock.** The late-match rules already in
`game/data/balance.json` are symmetric and apply to both sides equally: `match.double_gold`
starts at 900 s and doubles passive income, and `match.attrition` starts at 600 s and decays
both bases. These exist so a stalemate resolves on a destroyed base inside the time limit
(see [`docs/decisions/2026-12-14-xp-only-era-advance-and-pacing.md`](../decisions/2026-12-14-xp-only-era-advance-and-pacing.md)),
not so that Impossible can win by waiting. The Impossible grade must beat the player through
its decisions before these rules matter; "hard to the end" means the AI keeps answering the
player in the closing minutes, not that it stalls until attrition decides. The test strategy
below measures this as a win rate against a *good* scripted player, not as a time-out.

## New Game Plus

**Unlock trigger.** A **victory on Impossible** unlocks New Game Plus. Nothing else unlocks it;
a win on any lower grade does not. The unlock is written once, to the persistent store (see
"Persistence"), on the frame the Impossible victory is reported.

**What NG+ grants.**

1. **Three new, stronger units** (CANDIDATE, named exactly as the issue gives them), available
   to the player in an NG+ run.
2. **A distinctly harder AI** ("deutlich schwerere KI"): a profile harder than Impossible,
   layered on the Impossible knobs (see "The NG+ harder AI" below). Per D5 this is an NG+
   modifier, not a sixth selectable grade.

### The three CANDIDATE units

Each unit maps to one role in the existing vocabulary (`melee` / `ranged` / `siege`, where
`siege` displays as "Heavy") and follows the exact schema of
[`game/data/units.json`](../../game/data/units.json). They sit at `era_index: 2` (Orbital), the
top era, and are proposed to be **stronger than** the current top-era units
(`orbital_blade` / `orbital_railgun` / `orbital_colossus`).

**These stat lines are proposals the balance pass will measure, not final numbers.** The
authoritative numbers, once adopted, live in `game/data/units.json`; the lines below are design
targets.

**Two separate things are CANDIDATE here. Keep them distinct so the `art` field is not a contradiction.**

1. **The unit DATA is a proposal.** The stat lines below are a design proposal the balance pass
   will tune; nothing is final until the owner adopts them into `game/data/units.json`.
2. **The NG+ ART is a CANDIDATE deliverable that has not been produced yet.** No era-specific
   NG+ art exists, and no asset may be labelled approved until `reports/human_acceptance*.json`
   records it as ACCEPTED (see D4). That art is a later, separate deliverable (PR4's follow-up).
3. **The `art` field in the lines below is a declared placeholder, not the NG+ art.** Each unit
   borrows an existing, already-delivered orbital sheet (`orbital_melee` / `orbital_ranged` /
   `orbital_siege`) purely so the unit renders rather than drawing a blank. This is exactly the
   mechanism the shipped roster already uses: [`game/data/units.json`](../../game/data/units.json)
   `_about` states that `art` "names the delivered sheet a unit borrows until era-specific art
   ships - a declared placeholder, so no unit renders as a blank or a polygon." Borrowing an
   existing sheet is the convention, not an approval of that sheet as the NG+ look. When the NG+
   art is produced and accepted, `art` repoints to the new sheet.

```jsonc
// PROPOSED, CANDIDATE. To be added to game/data/units.json after owner sign-off and balance pass.
{
  "id": "ngplus_ascended_champion",
  "name": "Ascended Champion",
  "era_index": 2,
  "role": "melee",
  "faces": "right",
  "art": "orbital_melee",          // borrows the existing orbital_melee sheet so the unit renders; NG+ art is a separate CANDIDATE not yet produced
  "cost": 140,
  "health": 320,                   // > orbital_blade 244
  "damage": 40,                    // > orbital_blade 31
  "attack_type": "energy",
  "armor_class": "shielded",
  "attack_range": 14,
  "attack_interval": 1.0,
  "move_speed": 68,
  "projectile": false,
  "projectile_speed": 0,
  "splash_radius": 0,
  "bounty": 44,
  "blurb": "A champion raised past the limit of its era. Closes faster and hits harder than any line it meets."
},
{
  "id": "ngplus_void_reaper",
  "name": "Void Reaper",
  "era_index": 2,
  "role": "ranged",
  "faces": "right",
  "art": "orbital_ranged",         // borrows the existing orbital_ranged sheet so the unit renders; NG+ art is a separate CANDIDATE not yet produced
  "cost": 172,
  "health": 190,                   // > orbital_railgun 148
  "damage": 46,                    // > orbital_railgun 37
  "attack_type": "energy",
  "armor_class": "shielded",
  "preferred_target": "shielded",
  "attack_range": 270,             // > orbital_railgun 250
  "attack_interval": 1.9,
  "move_speed": 46,
  "projectile": true,
  "projectile_speed": 960,
  "splash_radius": 0,
  "bounty": 54,
  "blurb": "Reaches further than anything that can answer it, and the shot does not stop at the first body."
},
{
  "id": "ngplus_eternal_colossus",
  "name": "Eternal Colossus",
  "era_index": 2,
  "role": "siege",
  "faces": "right",
  "art": "orbital_siege",          // borrows the existing orbital_siege sheet so the unit renders; NG+ art is a separate CANDIDATE not yet produced
  "cost": 250,
  "health": 560,                   // > orbital_colossus 430
  "damage": 60,                    // > orbital_colossus 48
  "attack_type": "energy",
  "armor_class": "plate",
  "attack_range": 20,
  "attack_interval": 1.7,
  "move_speed": 30,
  "projectile": false,
  "projectile_speed": 0,
  "splash_radius": 70,             // > orbital_colossus 62
  "bounty": 74,
  "blurb": "A siege engine that does not wear out. It answers a wall and the queue behind the wall."
}
```

Each proposed line is strictly above its counterpart in the stats that matter for an NG+ power
jump (health, damage, and reach or splash), while keeping the same `attack_type` and a credible
`armor_class`, so the combat matrix under `balance.json` still resolves them and the roster
checks (`REQ-G10`, the duel and balance suites) still apply. The costs and bounties are raised
to match, so they are not free power. The balance pass tunes these until the duel matrix stays
within its dominance ceiling and no single unit is strictly dominant.

### The NG+ harder AI

The "deutlich schwerere KI" is defined with the **same knobs** as the grades, so it stays
measurable and monotone with respect to Impossible. It is an NG+ profile layered on the
Impossible (`grandmaster`) tier, at or beyond every Impossible value:

| Knob | Impossible (`grandmaster`) | NG+ profile (proposed, >= Impossible) |
| --- | --- | --- |
| `think_interval_seconds` | 0.50 | 0.45 |
| `hesitation_chance` | 0.00 | 0.00 |
| `income_scale` | 1.60 | 1.75 |
| `min_army_before_era_up` | 2 | 2 |
| `turret_after_seconds` | 70 | 55 |
| `defensive_turret_seconds` | 45 | 35 |
| `max_turrets` | 3 | 3 (ceiling) |
| `counter_aware` | true | true |
| `special_policy` | clustered | clustered |

`max_turrets` is already at the field ceiling (`battlefield.turret_max_slots = 3`), so the NG+
profile cannot add turrets; it gets harder through faster thinking, a slightly larger AI
economy, and earlier defence. **If the owner wants the NG+ AI to also field stronger units**,
the intended design is that **NG+ enemies may field the three new CANDIDATE units** rather than
that their existing units get a hidden stat multiplier. A literal per-unit stat multiplier for
NG+ enemies is possible but would be a **new knob that today's design deliberately avoids**
(the `difficulty._about` note); if the owner wants it, it must be added as an explicit,
named knob in `balance.json` and flagged, not slipped in. This spec recommends against it and
prefers "NG+ enemies field the new units" as the power source.

NG+ remains deterministic: the harder profile is still a decision profile, so an NG+ match on a
given seed replays identically, exactly like the five base grades.

## Persistence

**Finding (verified): `game/` already ships two local `user://` JSON persistence stores, and
NG+ should follow that precedent rather than invent a new pattern.** Both use `user://` plus
`FileAccess` plus JSON (not `ConfigFile`; there is no `ConfigFile` usage anywhere in `game/`):

- [`game/scripts/presentation_settings.gd`](../../game/scripts/presentation_settings.gd):
  `const FILE_PATH := "user://presentation_settings.json"`. A menu-level store for local
  presentation preferences. It is versioned (`"schema": VERSION`), size-capped (rejects a file
  over 4096 bytes), and falls back to the current defaults on an unreadable or outdated file.
- [`game/scripts/guide/guide_mastery.gd`](../../game/scripts/guide/guide_mastery.gd):
  `const DEFAULT_PATH := "user://guide_mastery.json"`. A progression store that persists
  educational progress between runs. It carries a `persistence_enabled` flag and an overridable
  `storage_path` so tests never touch the real `user://` file, plus schema versioning, a
  v1->v2 migration, corruption recovery, and a clean reset.

`FileAccess` is also used for read-only data loading in several scripts (`audio_director.gd`,
`battlefield_props.gd`, `game_data.gd`, `selftest.gd`, `guide_text.gd`). So NG+ persistence is
**not** net-new infrastructure. The minimal unlock store is a small extension of an existing,
already-shipping local-store pattern.

**Proposed minimal design (follow the existing JSON-via-`FileAccess` precedent).**

- A single small JSON file under Godot's `user://`, for example `user://progress.json`, written
  and read with `FileAccess` and `JSON`, exactly like the two stores above. `ConfigFile` is not
  used; the repo's precedent is a versioned JSON file, so NG+ follows that precedent rather than
  introducing a second persistence idiom.
- Model it on [`game/scripts/guide/guide_mastery.gd`](../../game/scripts/guide/guide_mastery.gd),
  the closest precedent: a schema version, safe defaults on a missing or unreadable file, a
  `persistence_enabled` flag, and an overridable `storage_path` so the unit test writes to a
  temporary path and never the real `user://` file.
- Contents: a boolean `ng_plus_unlocked` and the grade id it was earned on
  (`unlocked_on = "grandmaster"`, or the renamed id after D1). Nothing else. No match state, no
  scores, no per-match history.
- **Write once** on an Impossible victory, at the end-screen / result step, never mid-match.
- **Read once** at main-menu load, to decide whether NG+ is offered.

**What must not leak into the simulation.** Persistence is menu / meta state. It must **never**
be read inside the fixed-timestep match simulation, exactly as `balance.json`'s presentation
and visuals blocks are kept out of the sim (`REQ-H01`, `REQ-L04`: visuals cannot move a roll
the simulation reads). The deterministic match (same seed plus same grade replays identically,
asserted by `difficulty.gd`) must not depend on the unlock file in any way; the unlock only
decides, before a match starts, whether the three new units and the NG+ AI profile are in
scope for that match.

**This is not mid-match save/load.** The Hard Cuts list forbids saving and reloading a match in
progress. This store holds one unlock flag written at a result screen and read at a menu; there
is no match to resume. It is the same category as the already-shipping local settings store, so
it does not expand the Hard Cuts scope; see D3 for the (now lighter) owner confirmation.

## Acceptance criteria

Written in the style of [`docs/PRODUCT_REQUIREMENTS.md`](../PRODUCT_REQUIREMENTS.md): each has a
stable id (proposed, to be assigned when the owner adopts the spec), an observable acceptance
criterion, and a verification method. **The REQ-NG ids below are proposed, not yet assigned.**

| ID (proposed) | Requirement | Acceptance criterion | Verification |
| --- | --- | --- | --- |
| REQ-NG01 | Five grades exist, named and ordered as decided | The ladder has exactly five grades in the decided order (D1), with the second as the default (D2) | `difficulty` suite: five tiers, names read from the spec, default is the locked rung |
| REQ-NG02 | The ladder is monotone rung by rung | Easy to Impossible: `think_interval_seconds` and `hesitation_chance` non-increasing, `income_scale` and `max_turrets` non-decreasing, `min_army_before_era_up` non-increasing | `difficulty` suite monotonicity check |
| REQ-NG03 | A grade is a decision, not a health multiplier | The same seed and grade replay to an identical fingerprint; a different grade is a different match; the player's income is identical across grades while the AI's differs | `difficulty` suite determinism and economy checks |
| REQ-NG04 | Impossible resists weak play to the end | A naive scripted player does not beat Impossible; single-unit spam does not beat Impossible; the match is decided on a base, not the clock | per-grade whole-match sims on seeds 11/23/37 |
| REQ-NG05 | An Impossible victory flips the persistent unlock | After a reported Impossible victory, `ng_plus_unlocked` is true and records the grade earned on | persistence unit test: simulate a victory report, read the store |
| REQ-NG06 | NG+ exposes the three CANDIDATE units and the harder AI | In an NG+ run the player roster includes Ascended Champion, Void Reaper, Eternal Colossus, and the AI runs the NG+ profile | NG+ sim asserts roster membership and the active AI profile knobs |
| REQ-NG07 | The unlock survives a restart | The store written in one process is read as unlocked in a second process | persistence test across two processes |
| REQ-NG08 | No NG+ asset is labelled approved | The three units' assets are recorded CANDIDATE; no record claims human approval until `reports/human_acceptance*.json` says ACCEPTED | asset ledger check, mirroring the existing CANDIDATE convention |
| REQ-NG09 | Persistence never touches the simulation | Turning the unlock file on or off changes no fixed-seed match fingerprint | `sim` golden-match unchanged with the store present and absent |

## Test strategy

Modelled directly on [`game/tests/difficulty.gd`](../../game/tests/difficulty.gd) and
[`tests/pacing_check.py`](../../tests/pacing_check.py). The mechanism stays the same:

- **Deterministic headless whole-match simulations** on the existing fixed seeds **11, 23, 37**
  (the convention `difficulty.gd` already uses), driven through the same public calls a human
  uses (`train_unit` / `advance_era` / `use_special`).
- **A GDScript suite prints one JSON summary line**, and **a Python wrapper parses that line**
  against the per-grade targets - exactly the `difficulty` suite plus `pacing_check.py` pattern.
  The new per-grade win-rate block is published in the suite's JSON line so a pull-request table
  is a reading of a committed run, not a number typed by hand.
- **Two scripted players:**
  - **basic**: the floor-of-human-play script already in `difficulty.gd` - train the dearest
    unit it can afford, advance era when allowed, fire the special when ready.
  - **good**: a stronger script to add - counter-composition (train the unit the matrix favours
    against what the AI fields), queue timing (keep the queue full without overspending),
    defensive turret and special play (place a turret when the base is pushed, hold the special
    for a cluster), and era advance on threshold. This is still a script, not an optimal agent;
    it is the ceiling of reasonable human play.

### Target win rates per grade

**These targets are the bar the balance pass tunes toward. The exact percentages are an
owner / design decision (OWNER DECISION: adopt or adjust these win-rate targets).** They are
expressed as the fraction of the three seeds (and, where a finer rate is wanted, more seeds in
the same family) each scripted player wins.

| Grade | basic player wins | good player wins |
| --- | --- | --- |
| Easy | ~100% | ~100% |
| Normal | majority (most seeds) | ~100% |
| Normal (default) | hard but winnable | tactics improve the baseline |
| Harder | loses (near 0%) | spam loses |
| Nightmare | loses (0%) | a minority |
| Impossible | ~0% | a low rate |
| NG+ AI | ~0% | below the good player's Impossible rate |

The hard anchors that must hold regardless of exact tuning (and that `difficulty.gd` already
encodes for the top of the ladder): **basic does not beat Impossible**, **single-unit spam does
not beat Impossible or Nightmare**, and **Easy is beatable by basic play**. The NG+ row is the
new claim: the good player's win rate against the NG+ AI is strictly below its win rate against
Impossible, which is how "deutlich schwerer" becomes a checkable statement instead of an
opinion. Every grade's sim must also end on a destroyed base rather than the time limit, so a
win rate is a measure of play and not of the clock (reusing the `decided_by_the_time_limit`
flag the suite already emits).

## Proposed small-PR breakdown

Cut to match AGENTS.md "Schrittweise PRs" and "keine Scope-Explosion". Every PR targets
`master`; the agent merges none of them. Each lists scope, non-goals, and the verification that
gates it.

- **PR0 - this spec (done).**
  Scope: `docs/design/NG_PLUS_AND_DIFFICULTY_SPEC.md`. Non-goals: any code or data change.
  Gate: valid Markdown; the diff against `master` is docs-only.

- **PR1 - five-grade names and data, plus the difficulty-suite update.**
  Scope: resolve D1/D2, rename the five tiers across `balance.json`, `GAME_DESIGN_SPEC.md`
  section 3 (keeping the `**Name:**` bold-span shape under the "Difficulty Ladder" heading the
  suite parses, with the one hinted tier as `**Name (Hint):**`), `BETA_DECISIONS.md`, and
  `EXPECTED_TIERS` in `difficulty.gd`; keep the default on rung 3. Non-goals: NG+, persistence,
  new units. Gate: the `difficulty` suite passes with the new names and the monotonicity and
  default-tier checks green; `pacing_check.py` still parses.

- **PR2 - persistence layer (unlock store) with its own test.**
  Scope: a JSON `user://progress.json` store written and read with `FileAccess` plus `JSON`
  (the existing `presentation_settings.gd` / `guide_mastery.gd` precedent, not `ConfigFile`),
  holding `ng_plus_unlocked` and `unlocked_on`, read at menu load, with a `persistence_enabled`
  flag and an overridable `storage_path` so the test writes to a temporary path. Plus a unit
  test (write in one process, read in a second). Non-goals: wiring it to a victory yet; any sim
  dependency. Gate: persistence test across two processes; `sim` golden match unchanged
  (REQ-NG09). Requires D3 confirmation.

- **PR3 - NG+ unlock trigger on an Impossible victory, wired to the store.**
  Scope: on a reported Impossible victory, write the unlock once at the result step. Non-goals:
  granting the new units or AI yet. Gate: a sim that reports an Impossible victory flips the
  store (REQ-NG05); a non-Impossible victory does not.

- **PR4 - the three CANDIDATE unit data and asset stubs.**
  Scope: add Ascended Champion, Void Reaper, Eternal Colossus to `game/data/units.json` as
  CANDIDATE data, each `art` borrowing an existing orbital sheet exactly as the current roster
  borrows delivered sheets (`units.json` `_about`), so the unit renders. Non-goals: NG+ art,
  which is a separate deliverable produced and accepted later and stays CANDIDATE until
  `reports/human_acceptance*.json` records ACCEPTED; NG+ AI. Gate: `balance` and `duel` suites
  pass with the new units; the ledger shows CANDIDATE, nothing claims ACCEPTED (REQ-NG08).

- **PR5 - NG+ harder-AI profile and per-grade win-rate sims.**
  Scope: add the NG+ AI profile (the table above), add the `good` scripted player and the
  per-grade win-rate block to the difficulty suite plus its Python wrapper. Non-goals: UI
  surfacing. Gate: the win-rate table meets the adopted targets, NG+ AI below the good player's
  Impossible rate (REQ-NG06), every sim decided on a base not the clock.

- **PR6 - end-screen and main-menu surfacing of NG+.**
  Scope: the end screen announces the unlock on an Impossible victory; the main menu offers an
  NG+ start when `ng_plus_unlocked` is true. Non-goals: any change to the deterministic sim.
  Gate: a smoke test asserts the menu offers NG+ only when the store says so, and the sim
  fingerprint is unchanged by the menu state (REQ-NG09).

## References

Canonical data and the documents this spec is grounded in (relative repo paths):

- [`game/data/balance.json`](../../game/data/balance.json) - the `difficulty` ladder knobs,
  `match.double_gold`, `match.attrition`, the combat matrix.
- [`game/data/units.json`](../../game/data/units.json) - the unit stat schema the three new
  CANDIDATE units follow, and the top-era units they must exceed.
- [`game/data/ages.json`](../../game/data/ages.json) - the three eras.
- [`game/data/specials.json`](../../game/data/specials.json) - the per-era era specials.
- [`game/scripts/presentation_settings.gd`](../../game/scripts/presentation_settings.gd) - an
  existing menu-level `user://` JSON store (versioned, size-capped, safe defaults) the unlock
  store follows.
- [`game/scripts/guide/guide_mastery.gd`](../../game/scripts/guide/guide_mastery.gd) - the
  closest persistence precedent (schema version, `persistence_enabled`, overridable
  `storage_path` for tests) the unlock store is modelled on.
- [`game/tests/difficulty.gd`](../../game/tests/difficulty.gd) - the ladder suite the test
  strategy mirrors (five names, monotonicity, determinism, naive-versus-spam win rates), and
  whose `_spec_tier_names()` parses the tier names out of `GAME_DESIGN_SPEC.md`.
- [`tests/pacing_check.py`](../../tests/pacing_check.py) - the Python wrapper that parses the
  difficulty suite's JSON line.
- [`docs/factory/BETA_DECISIONS.md`](../factory/BETA_DECISIONS.md) - the owner-locked ladder
  names, default, Hard Cuts, and pacing.
- [`docs/GAME_DESIGN_SPEC.md`](../GAME_DESIGN_SPEC.md) - section 3, the five-tier ladder the
  difficulty suite reads.
- [`docs/PRODUCT_REQUIREMENTS.md`](../PRODUCT_REQUIREMENTS.md) - the REQ id / acceptance /
  verification convention the acceptance criteria follow.
- [`docs/ROADMAP.md`](../ROADMAP.md) - persistence placed in Phase 07 ("later").
- [`docs/decisions/2026-12-14-xp-only-era-advance-and-pacing.md`](../decisions/2026-12-14-xp-only-era-advance-and-pacing.md)
  - pacing target and the late-match double-gold / attrition rules.
- `reports/human_acceptance*.json` - the asset acceptance ledger (ACCEPTED versus CANDIDATE).
