# Base-defence balance candidate, evaluated inside the game — T-H09

Task T-H09 (milestone H), requirement REQ-H07: *a balance candidate is accepted only after the
game measures it*. Verification suites: `balance` and `duel`. The candidate is the independent
simulator's `defense_v7` package, read from the read-only research checkout
`C:/Users/jensg/agentic-coding/age-evolution-opencode` at commit `7544bea`
(`research/opencode/BALANCING_REPORT.md`, `simulator/age_sim/configs.py`,
`simulator/age_sim/data.py`). Nothing was written into that checkout.

This report does what the task asks and nothing more: the parts of the candidate the shipped
data model can carry were applied to `game/data/`, measured in the game, and the parts it
cannot carry are named with the reason. No check, floor or threshold was edited.

## 1. What `defense_v7` contains, and what the game can express

`defense_v7` is a scenario, not a diff: it combines a rules layer (`defense_v2`..`v6`) with a
two-row data pass. The game's data model decides which half of that is even expressible.

| Candidate parameter | Game-side home | Applied? |
|---|---|---|
| base guard range 100 px, damage 14, interval 1.2 s | `balance.json` → `match.base_retaliation_*` | **yes** |
| `classical_spearman` cost 45 → 52, damage 19 → 16 | `units.json` | **yes** |
| `prehistoric_melee.attack_type` cut → `impact`, armour counter table | none: the shipped model has no `attack_type` / `armor_class` fields and no counter multiplier | no |
| era base health ×0.6 (1500/2100/2800/3600/4600 → 900/1260/1680/2160/2760) | `ages.json` → `eras[].base_health` | **no, and this is a finding** (see §4) |
| regulation 480 s + 90 s overtime, base decay 1.5 %/s, kill tiebreak | `balance.json` has `match.time_limit_seconds` only; overtime and decay are code (`_check_end`) | no |
| build time 1.0 s + 0.015 s per cost, queue 5 | code (`train_unit`) and HUD | no |
| upkeep 0.0025 × cost/s, catch-up XP, abilities, repair, last stand | code | no |
| no full heal on era advance | code (`advance_era`) | no |
| siege unit, `classical_maceman` row | `units.json` is a 13th row against a roster the project pins at twelve (`balance_check.py`: "twelve units"), and both rows need art | no |

So the only half of `defense_v7` the game can hold as data is the base guard and the
spearman row. The rest is the integration work the candidate's own report calls out in §11
("do not assume the game matches"); it is not a data change and is not in this task.

## 2. The measurement problem, and the instrument it needed

Neither named suite can see a base guard:

- `duel` plays **unit against unit** and asserts in its own matrix that no duel touches a base
  (`runs_with_base_damage == 0`). Base defence is invisible to it by construction.
- `balance` judges the coherence of `game/data/` — eras, rosters, identity, affordability. It
  has no match in it at all.

Applying the candidate and running only those two would have produced the statement "the
balance data is still coherent and the duel matrix is still green", which is true and says
nothing about base defence. The game therefore needed one instrument for this lever, and it is
added in this package: `game/tests/base_defence.gd`, registered in `tests/run_suites.ps1` as
`-Suite base_defence` (by name; it is deliberately **not** added to `all`, so this task does not
silently widen the gate surface — gating it is the controller's call).

It measures one unit against one base, both AIs off, no defender between them, in the real
`Battle` and therefore in the real `step()`:

- **reach** — where the first guard volley lands, as a gap between body edges;
- **toll** — one rush body on the doorstep: how long it survives and how much of the base it
  takes with it;
- **wave** — the rush as it is played: four cheapest era-0 bodies arriving together.

Its checks assert only that the guard's reach and damage are what `balance.json` says (within
4 px), that the unit walks in rather than spawning inside the guard, and that the base fires.
It sets no balance threshold, so it cannot be a green light for a candidate — only a
measurement of one.

## 3. Before / after, as the game measured it

### 3.1 The base guard (`base_defence`)

| quantity | before | after | direction |
|---|---:|---:|---|
| guard range (gap) | 24 px | **100 px** | first contact moves from 134 px to 210 px from the base centre |
| guard damage / interval | 12 / 1.6 s | **14 / 1.2 s** | 7.5 → **11.7 damage per second** (+56 %) |
| first volley lands at a gap of | 22.3 px | **98.3 px** | the reach moved by the data's 76 px |
| one club warrior at the base: lifetime | 11.33 s | **7.22 s** | −36 % |
| guard volleys that club eats | 7 | **6** | it dies sooner because it is hit harder |
| base damage that club deals | 150 | **90** | **−40 %** |
| a four-club rush: base damage | 1455 | **885** | **−39 %** |
| a four-club rush: base health left of 1500 | 45 | **615** | from nearly dead to comfortable |
| a four-club rush: duration | 52.05 s | **34.33 s** | the base clears the wave 17.7 s sooner |
| rush survivors / base destroyed | 0 / no | 0 / no | unchanged: a naked rush still cannot finish alone |

The toll probe starts at `guard_range − 20` px inside the reach, so the "after" unit spends
1.45 s walking in before its first swing (0.02 s before). That walk is part of the candidate's
behaviour, but it is the reason the lifetime falls by more than the damage ratio does; the
wave figures, which start at the same relative offset, carry the same caveat.

Reading: the lever the simulator called decisive — "base guard + no era-up full heal + lower
base health is what stops the rush" — does move in the model's direction in the shipped rules,
and it moves the game's own numbers, not a model's. It does not by itself make the base kill a
rush; with no defender, four club warriors still walk up to a base and take 885 of its 1500.

### 3.2 The duel matrix (`duel`, regenerated)

`reports/duel_matrix.json` was regenerated by the suite from the changed `units.json`
(`units_sha256` `feb3fcba…` → `5b006989…`); the recorded-matrix and pin checks passed, so the
committed matrix is the new measurement, not a stale one beside changed data.

| property | before | after |
|---|---|---|
| pairings / runs | 144 / 432 | 144 / 432 |
| unresolved / unstable / lane-swap contradictions | 0 / 0 / 0 | 0 / 0 / 0 |
| mutual destruction | 4 | 4 |
| cheaper unit beats the dearer one | 12 pairs, 5 counter eras | **12 pairs, 5 counter eras** |
| units above the dominance ceiling | 0 | **0** |
| units nobody beats | `futuristic_heavy` (dearest) | `futuristic_heavy` (dearest) |
| highest dual-axis floor (`dominance.worst`) | 0.483 (`industrial_rifle`) | **0.498** |
| decisive outcome preserved | — | **no pairing changed its winner** |

Exactly 21 of the 144 ordered pairings moved, and every one of them has
`classical_spearman` on one side: the mirror (7 hp left → 12 hp left), the four opponents it
beats (slower wins: archer 8.97 → 10.32 s, crossbow 10.63 → 11.98 s), and the six that beat it
(more health left for the winner). No result flipped, no counter appeared or vanished.

Per-unit dominance, cost-weighted:

| unit | melee | ranged |
|---|---|---|
| `classical_spearman` | 0.111 → **0.096** | 0.463 → **0.440** |
| `futuristic_heavy` | 0.374 → 0.385 | 0.460 → 0.460 |
| `futuristic_scout` | 0.124 → 0.137 | 0.452 → 0.452 |
| `industrial_grenadier` | 0.110 → 0.122 | 0.254 → 0.254 |
| `industrial_rifle` | 0.483 → 0.498 | 0.646 → 0.646 |
| `medieval_armored` | 0.177 → 0.196 | 0.565 → 0.565 |
| `medieval_knight` | 0.467 → 0.490 | 0.629 → 0.629 |
| the other five | unchanged | unchanged |

### 3.3 The balance data (`balance`)

282 checks, PASS, unchanged count and unchanged result. Worth naming explicitly, because they
are the checks the two edited numbers could have tripped:

- era 1 still offers a real choice: roles `{melee, ranged}`, cost spread 52/20 = 2.60x;
- the spearman is still affordable inside a quarter of the match (52 / 6.2 = 8.4 s);
- every stat line is still distinct, both roles still exist, every era still names a defined
  turret, and no tuned number moved into a script.

## 4. Where the game disagrees with the model

Recorded, per the task's rule that the game wins and the disagreement is written down.

1. **The era base-health reduction was not applied.** `defense_v7` scales every base's health
   by 0.6, which would be `ages.json` `base_health` 1500/2100/2800/3600/4600 →
   900/1260/1680/2160/2760. It is data, so it is expressible — and it is refused here for a
   concrete reason: the delivered independent acceptance suite (`game/tests/opencode_acceptance.gd`,
   imported by T-H01) asserts `ERA-05 the base health pool rises` as `base.max_health > 1500.0`
   after the first era advance. 1260 is not above 1500, so the candidate as stated turns that
   check red, and the rule for this task is that a check is never edited to make a candidate
   pass. It also rewrites the committed golden-match record (`docs/GOLDEN_MATCH.json` carries
   `base_max_health` in its state), i.e. the determinism baseline would have to be re-recorded
   to absorb a candidate. **This needs an owner/controller decision** — either the acceptance
   threshold is re-derived from the data (a change to a delivered check, not mine to make), or
   the scale is expressed differently (for example a `base_health_scale` in `balance.json`
   applied once in `battle.gd`), which is a code change and a task of its own.
2. **The 480 s regulation limit was not applied.** In the model it is only half of a change:
   480 s regulation plus 90 s overtime with base decay and a kill tiebreak, so a finish is
   guaranteed. The shipped `_check_end` has no overtime; it ends at the limit on base-health
   fraction with a 2 % draw band. Applying 480 alone would cut 120 s from every match and
   leave the draw path exactly where it is — a different candidate, not this one.
3. **The rush win rate, the candidate's headline number, is not measurable in the game.** The
   simulator reports the aggressive rush falling from 100 % to 27 % of decided matches. Nothing
   in this project plays a rush: `duel` forbids base contact by design, `balance` plays nothing,
   and the `sim` suite replays one fixed scripted 60 s match. What was measured is the
   mechanism the model attributes the change to (§3.1) and the direction agrees. The 27 %
   itself remains a model claim and is not adopted as a game measurement.
4. **The spearman tuning buys nothing the game can see.** The model's reason for cost 52 /
   damage 16 is "strongest mono unit measured, mono spam 90 %". In the shipped roster the
   spearman is not a dominant unit at all: it loses 12 of its 22 duels, beaten by the knight,
   the man-at-arms and every unit above era 2, and its cost-weighted score *falls* (0.111/0.463 → 0.096/0.440)
   because it now costs more. Zero winners changed. The change is applied as part of the
   candidate package, and it is recorded as **unproven in the game**: if it stays unmeasurable
   after the armour system lands, there is no game-side evidence for keeping it.
5. **The club-to-`impact` row is not applied, and adding the field alone would be worse than
   not adding it.** The loader accepts an unknown key silently, so `"attack_type": "impact"` in
   `units.json` would look like the candidate had been adopted while nothing read it. The value
   only means something once the armour table exists (handoff step 1: data fields, then combat,
   then AI, then balance).

## 5. What was run

```
powershell -ExecutionPolicy Bypass -File tests/run_suites.ps1 -Suite balance
    -> PASS (282 checks)          both before and after

powershell -ExecutionPolicy Bypass -File tests/run_suites.ps1 -Suite duel
    -> PASS (40 checks)           before (matrix sha 88547a7c…, units feb3fcba…)
    -> PASS (40 checks)           after  (matrix regenerated, units 5b006989…)

powershell -ExecutionPolicy Bypass -File tests/run_suites.ps1 -Suite base_defence
    -> PASS (11 checks)           new instrument, before and after (§3.1)
```

Also run after the change, because it touches the data every suite reads though neither is this
task's suite — all three green:

```
powershell -ExecutionPolicy Bypass -File tests/run_suites.ps1 -Suite sim           -> PASS (72)
powershell -ExecutionPolicy Bypass -File tests/run_suites.ps1 -Suite smoke         -> PASS (229)
powershell -ExecutionPolicy Bypass -File tests/run_suites.ps1 -Suite acceptance    -> PASS (44)
```

`sim` matters most here, and it is also evidence rather than only a green tick: its golden-record
checks compare against `docs/GOLDEN_MATCH.json`, and they pass unchanged, which means the
fixed-seed trajectory of the shipped rules is bit-for-bit what it was before this package. The
golden match never damages a base and never fields a spearman, so the guard change and the
spearman row cannot reach it.

## 6. Not verified, and open

- **Pacing, draws and lead conversion** are the model's numbers and were not measured in the
  game. Nothing in the project plays two AI policies against each other over many seeds, so
  "rush 27 %, economist 66 %, draws 5–36 %" has no game-side counterpart.
- **Four club warriors still cannot kill a base, and one base still kills them all** (§3.1).
  With no defender in the lane, the guard is the only defence in the game, and the candidate's
  own report says the conversion lever is build time plus lower base health — neither applied.
- **The era health scale and the overtime** need a decision or a task (§4.1, §4.2).
- `perf` is still BLOCKED (its gate is T-G06) and `probe` is recorded as BLOCKED in
  `docs/DEV_STATE.json`; neither was touched here.
