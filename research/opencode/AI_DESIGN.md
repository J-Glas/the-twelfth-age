# Enemy AI Design — Age Evolution

Status: candidate design + executable reference implementation in
`simulator/age_sim/ai.py`. The simulator runs the policies through the same purchase,
era, turret, repair and ability API the player uses; there is no resource multiplier and
no hidden unit. Measured results are in `BALANCING_REPORT.md` and
`simulator/results/personality_matrix_*.json`.

The shipped AI is one policy (`battle.gd::_ai_decide`): advance if affordable and the army
is large enough, otherwise buy a turret after 120 s, otherwise train the most expensive
unit it can afford above an era reserve, with a seeded hesitation. It is a good baseline
and it is honest. It is also easy to beat with a rush and it cannot adapt. This document
keeps the honesty and adds variety.

---

## 1. Goals and non-goals

**Goals**

1. **Legible.** A player should be able to say "this one is rushing me" within 30 seconds.
2. **Fair.** Same economy, same costs, same era gates, same population cap. Difficulty is
   decision quality, never income.
3. **Varied.** Six personalities should produce six recognisable match shapes, not six
   names for the same opening.
4. **Beatable.** A competent player should beat Veteran with the right answer; Commander
   should require adaptation, not a mirror build.
5. **Deterministic.** Same seed + same inputs = same decisions. The AI uses its own seeded
   RNG; visual jitter must not share it.

**Non-goals**

- Perfect play. The AI is an opponent, not a solver.
- Reading hidden information. There is none: the lane is fully visible.
- Micro. The AI does not dodge projectiles or kite; it chooses what to build and when to
  push.
- Cheating. No extra supplies, no free units, no discounted era, no fog-of-war vision.

---

## 2. Architecture for Godot

The current `battle.gd` is a single director. The AI should be a set of small objects the
director owns, not a second copy of the match rules.

```
Battle (Node2D)
 ├── AIController (one per AI side)
 │    ├── Personality (Resource: weights + description)
 │    ├── Blackboard (read-only view of Battle)
 │    ├── UtilityScorer (pure functions over Blackboard)
 │    ├── DecisionTimer (seeded jitter, think interval)
 │    └── ActionQueue (at most one action per think; never a batch)
 ├── AIController (other side, optional)
 └── AIController (other side, optional)
```

### 2.1 `Personality` as data

Do not write six `if personality == ...` branches. One `Policy` loop reads weights.

```gdscript
# game/scripts/ai/personality.gd
class_name AIPersonality
extends Resource

@export var id: StringName
@export var display_name: String
@export_range(0, 1) var aggression: float = 0.5
@export_range(0, 1) var economy: float = 0.5
@export_range(0, 1) var tech: float = 0.5
@export_range(0, 1) var adaptation: float = 0.5
@export_range(0, 1) var siege: float = 0.4
@export_range(0, 1) var ability: float = 0.5
@export_range(0, 1) var diversity: float = 0.5
@export var reserve_ratio: float = 1.0
@export var min_army: int = 3
@export var max_turrets: int = 2
@export_range(0, 1) var repair_threshold: float = 0.5
@export var think_interval_multiplier: float = 1.0
@export_range(0, 1) var mistake_chance: float = 0.0
@export_range(0, 1) var prefer_cheap: float = 0.0
```

Personalities live in `game/data/ai.json` (or `.tres` resources). A `.tres` is easier to
edit in the Godot inspector; a JSON row is easier to diff and to test outside the engine.
The project already prefers JSON for content (D8), so JSON is the default and a small
loader creates the resources.

### 2.2 `Blackboard`

A snapshot, not a reference to mutable state. The controller reads only what a player can
see:

```gdscript
class Blackboard:
    var time: float
    var side: int
    var era: int
    var supplies: float
    var experience: float
    var next_era_cost: float
    var next_era_xp: float
    var own_units: Array[UnitView]
    var enemy_units: Array[UnitView]
    var own_turrets: int
    var enemy_turrets: int
    var own_base_fraction: float
    var enemy_base_fraction: float
    var own_composition: Dictionary        # unit_id -> count
    var enemy_composition: Dictionary
    var enemy_armor_mix: Dictionary        # armour class -> share
    var enemy_attack_mix: Dictionary
    var lane_position: float               # -1 own base, 0 centre, +1 enemy base
    var in_contact: bool
```

`Battle` fills it. The controller never calls `battle.entities` directly; this keeps the
policy testable and makes the "same information as the player" claim checkable.

### 2.3 Actions

Every action is a small object that calls the **same public function** the HUD calls:

| Action | Calls | Legal check |
|---|---|---|
| `TrainAction(unit_id)` | `battle.train_unit(side, id)` | `battle.can_train` |
| `AdvanceEraAction` | `battle.advance_era(side)` | `battle.can_advance_era` |
| `BuyTurretAction` | `battle.buy_turret(side)` | `battle.can_buy_turret` |
| `UpgradeBaseAction` | `battle.upgrade_base(side)` | `battle.can_upgrade_base` |
| `RepairBaseAction` | `battle.repair_base(side)` | `battle.can_repair_base` |
| `AbilityAction(name)` | `battle.use_ability(side, name)` | `battle.can_use_ability` |

The controller must not write `economy.supplies` or `entities.append`. A test can assert
that by instrumenting the public functions and checking every AI mutation went through
one of them.

### 2.4 Decision loop

```gdscript
func _process(delta: float) -> void:
    if battle.ended or battle.paused:
        return
    timer -= delta
    if timer > 0.0:
        return
    timer = base_interval * personality.think_interval_multiplier
    timer += rng.randf_range(-0.1, 0.1)          # seeded, per side
    if rng.randf() < personality.mistake_chance:
        return                                   # a deliberate human-like pause
    var board := battle.blackboard(side)
    var action := choose(board)
    if action != null and action.is_legal(battle, side):
        action.execute(battle, side)
```

One action per think. A policy that buys five things in one tick is not a policy, it is a
script, and it hides which decision mattered.

---

## 3. Decision policy

The policy is a priority list with utility scoring inside each priority. The order matters:
a base at 20 % health must repair before it saves for an era.

```
choose(board):
  1. Emergency repair        if base < repair_threshold and affordable
  2. Ability                 if it can change the current fight
  3. Era advance             if gates met and army >= min_army (or tech is high)
  4. Defensive economy       turret / base upgrade, if the lane is not lost
  5. Train                   best utility affordable, with a save-for-power rule
  6. Hold                    bank for the next decision
```

### 3.1 Reserve and threat response

```
reserve = 0
if next_era exists and xp >= next_era_xp:
    reserve = reserve_ratio * next_era_cost
    if tech > 0.75: reserve *= 1.15
    if aggression > 0.75: reserve *= 0.55

if enemy_army >= own_army + 2 or own_base_fraction < 0.75:
    reserve *= 0.25          # defend first; the era can wait
if own_army == 0 and enemy within 420 px of the base:
    reserve = 0              # one emergency unit
```

The shipped AI has the same reserve idea but no threat response. Measured consequence: a
builder policy can save for an age it never reaches while the lane is lost. The threat
response is the single most important AI fix in the simulation.

### 3.2 Unit utility

For each legal unit, score against the **observed** enemy mix:

```
outgoing = Σ_armour  multiplier(unit.attack_type, armour) × enemy_armour_share[armour]
incoming = Σ_attack  multiplier(attack, unit.armor_class) × enemy_attack_share[attack]
dps      = unit.damage / unit.attack_interval × outgoing
tank     = unit.health / max(0.35, incoming)
value    = sqrt(dps × tank) / cost^0.40
```

The `cost^0.40` exponent is deliberate. A pure `1/cost` score always picks the cheapest
unit; a pure absolute-power score ignores the economy. The exponent keeps cheap units
viable without making them the only answer. When the population is at 80 % of the cap, add
`1 + 0.15 × tier`: a slot is scarcer than a supply.

Role shaping (preferences, not rules):

- siege: add `structure_dps / cost^0.40 × (0.6 + 1.4 × siege)`, where
  `structure_dps = damage / interval × structure_multiplier × multiplier(type, structure)`;
  a melee ram gets a 0.85 penalty because it must walk into the line;
- ranged: `× (1 + 0.20 × aggression)`;
- heavy/shield: `× (1 + 0.20 × (1 − aggression))`;
- cheap preference: `× (1 + prefer_cheap × (1 − min(1, cost / 160)))`;
- diversity: if this unit is already >55 % of the own army, `× (1 − 0.35 × diversity)`.

### 3.3 Adaptive counter selection

`adaptation` blends the observed enemy mix with a uniform prior:

```
mix = adaptation
armour_share = mix × observed_armour + (1 − mix) × uniform
```

At `adaptation = 0` the AI uses a generic score and can be punished by a one-dimensional
build. At `1.0` it reads the mix and buys the answer. A rolling window (last 30 s or last
10 trained units) prevents oscillation: the AI should not flip its whole army because one
enemy unit appeared.

**Measured caveat:** the counter table is weaker than the tier gap. A tier-1 impact unit
does not beat a tier-5 heavy even with a 1.3 multiplier. Adaptation is a within-tier tool;
the AI must also keep its era up, or it will buy the right counter to the wrong tier.

### 3.4 Siege behaviour

- Buy siege when the enemy has a turret, or when the lane has been static for >45 s and the
  own army is at least `min_army`.
- Escort: keep at least two non-siege units per siege unit. A lone trebuchet is a gift.
- Siege units advance until a structure is in range, ignoring units in range. That is what
  breaks a stall and what makes them vulnerable.

### 3.5 Abilities

- Rally: own units ≥ 3 and in contact.
- Volley: enemy units ≥ 2 in the forward zone.
- Fortify: base < 85 % and an enemy is within 420 px.
- Repair: base < repair threshold and no enemy burst is imminent (the AI cannot know the
  future; use "no enemy siege unit in range" as a proxy).

The AI spends supplies on abilities; it does not get them free.

---

## 4. The six personalities

| Personality | Aggression | Economy | Tech | Adaptation | Siege | Signature behaviour | Counter-answer |
|---|---:|---:|---:|---:|---:|---|---|
| Aggressive Rush | 0.95 | 0.10 | 0.20 | 0.35 | 0.10 | cheap units, early contact, no reserve | turret + base guard + AoE |
| Defensive Economy | 0.35 | 0.95 | 0.55 | 0.45 | 0.25 | turrets, upgrades, repair, late push | siege + catch-up |
| Balanced Progression | 0.55 | 0.55 | 0.55 | 0.55 | 0.45 | proportional army/economy/era | any clean counter |
| Technology Rush | 0.40 | 0.30 | 0.98 | 0.50 | 0.35 | banks for era, small army | early pressure |
| Counter-Unit Adaptation | 0.55 | 0.45 | 0.55 | 1.00 | 0.40 | reads armour mix, buys the answer | mixed composition |
| Siege-Focused | 0.45 | 0.35 | 0.55 | 0.40 | 1.00 | trebuchets/field guns, structure damage | fast flank, dive |

Personality is not a difficulty. A Cadet rusher and a Commander rusher are the same
opening with different reaction quality.

### Difficulty

| Level | Think interval | Mistake | Adaptation | Reserve discipline | Ability use |
|---|---|---|---|---|---|
| Cadet | ×1.5 | 0.20 | 0.3 | loose | rare |
| Veteran | ×1.0 | 0.02 | 0.7 | normal | normal |
| Commander | ×0.75 | 0.005 | 1.0 | tight | opportunistic |

No level changes income, cost, health or era gates. An explicit assist (+10 % player
income) may exist, labelled "Assist", never folded into a difficulty name.

---

## 5. Godot reference algorithm

```gdscript
# game/scripts/ai/ai_controller.gd
class_name AIController
extends Node

var battle: Battle
var side: int
var personality: AIPersonality
var rng := RandomNumberGenerator.new()
var think_timer := 0.0

func _ready() -> void:
    rng.seed = hash([battle.seed, side, personality.id])

func _process(delta: float) -> void:
    if battle.ended or battle.paused:
        return
    think_timer -= delta
    if think_timer > 0.0:
        return
    think_timer = maxf(0.15, battle.ai_think_interval * personality.think_interval_multiplier)
    if rng.randf() < personality.mistake_chance:
        return
    var board := battle.blackboard(side)
    var action := choose(board)
    if action != null:
        action.execute(battle, side)

func choose(b: Blackboard) -> AIAction:
    # 1. emergency repair
    if b.own_base_fraction < personality.repair_threshold:
        var cost := battle.repair_cost(side)
        if battle.supplies(side) >= cost + minf(reserve(b), b.next_era_cost * 0.4):
            return RepairBaseAction.new()
    # 2. ability
    var ability := choose_ability(b)
    if ability != null:
        return ability
    # 3. era
    if b.next_era_cost > 0.0 and battle.can_advance_era(side)["ok"]:
        if b.own_units.size() >= personality.min_army \
                or personality.tech > 0.75 \
                or battle.supplies(side) >= b.next_era_cost * 1.5:
            return AdvanceEraAction.new()
    # 4. defensive economy
    var defence := choose_defence(b)
    if defence != null:
        return defence
    # 5. train
    return choose_train(b)
```

The full reference implementation is `simulator/age_sim/ai.py`. It is deliberately
readable and has no engine dependency, so it can be unit-tested and then ported.

---

## 6. Anti-cheat and fairness invariants

These are testable, not aspirational:

1. **No direct state writes.** An instrumented `Battle` records every mutation of
   `supplies`, `era_index`, `entities` and `base.health`; every AI mutation must have a
   matching public call. (`ACCEPTANCE_TESTS.md`, AI-01.)
2. **Same costs.** A test sets the AI's supplies to exactly `cost − 0.01` and asserts the
   purchase is refused; then to `cost` and asserts it succeeds. (AI-02.)
3. **Same era gate.** A test removes the XP and asserts the AI cannot advance; the player
   cannot either. (AI-03.)
4. **Same population cap.** A test fills the cap and asserts the AI stops training. (AI-04.)
5. **Determinism.** Same seed, same personality, same match → same action log. (AI-05.)
6. **No hidden vision.** The Blackboard contains only state a player can see; a test can
   compare it to the HUD snapshot. (AI-06.)
7. **Difficulty does not change resources.** A test runs Cadet and Commander with the same
   seed and asserts the income/cost tables are identical. (AI-07.)

The shipped code already satisfies 2–4 by construction (`D52`); the new risk is a future
"smart" AI that bypasses `can_train`. The tests keep that honest.

---

## 7. Failure modes and mitigations

| Failure | Cause | Mitigation |
|---|---|---|
| Era-saving deadlock | reserve + min_army + constant losses | threat response, emergency unit, no zero-reserve on every loss |
| Rush dominance | cheap units are cost-efficient and defence is slow | base guard, no era-up full heal, siege, threat response |
| Stalemate | defender's reinforcements arrive faster | siege, sudden death, lower effective base health |
| Adaptation oscillation | one enemy unit flips the whole score | rolling window, diversity penalty, 30 s smoothing |
| Siege dominance | long range + high structure DPS | fragile health, high cost, tunnel vision, fast counters |
| Personality sameness | all weights near 0.5 | measured matrix; require distinct opening and composition |
| AI masks a game flaw | threat response makes defence look strong | report mechanics-only and mechanics+AI separately |

---

## 8. Simulation evidence

The simulator runs the six personalities in a mirrored round robin (each pair plays both
sides, so a left-side advantage cannot explain the result). Results:

- `simulator/results/personality_matrix_baseline.json` — shipped rules, candidate utility
  AI without threat response/save-for-power. The rush dominates; see
  `BALANCING_REPORT.md`.
- `simulator/results/personality_matrix_defense_v2.json` — the first package (base guard,
  no era-up full heal, lower base health, siege, threat response). The rush no longer wins
  by default, but every rush matchup becomes a 600 s draw and siege rises to 74 %.
- `simulator/results/personality_matrix_defense_v7.json` — the current candidate (adds
  build time, siege population cost, overtime, club→impact, spearman 52/16). The measured
  spread is 27–66 % decided, mono spam is 0 of 16 (100 seeds), lead conversion is 63–83 %,
  and 96–100 % of matches end by base destruction.
- `simulator/results/mono_*.json` — one-unit spam against balanced. The check is whether
  any single unit exceeds 60 %. The candidate passes; the baseline has seven units at
  100 %.

The exact win rates, confidence intervals and match durations are in the balancing report.
This document only claims what those files show; it does not claim a human playtest.

---

## 9. Implementation order

1. **Refactor the AI into a policy object** with the current behaviour as `LegacyPolicy`.
   No change in outcomes; a regression test proves it.
2. **Add the Blackboard** and route all reads through it. This is the seam that makes the
   rest testable.
3. **Add threat response** (one rule). Measure.
4. **Add save-for-power** (one rule). Measure.
5. **Add the six personality resources** and a personality selector in the menu or a
   debug panel. Measure the matrix.
6. **Add adaptation and siege** after the counter web and siege units exist.
7. **Add difficulty levels** last; they are a multiplier on the same policy, not a new AI.

Each step has a simulator run and a Godot regression run. A personality that cannot be
distinguished from Balanced in the matrix is not shipped as a separate choice.
