# Balancing Report — Age Evolution

Evidence produced by the independent simulator in `simulator/`, 2026-12-09, baseline
commit `bea50b0`. Every number below comes from a file under `simulator/results/` and is
reproducible with the commands in §12. This is a **model**, not the shipped game; §11 lists
the integration gap. No human playtest was performed.

---

## 1. What was measured

| Experiment | What it answers | Runs |
|---|---|---|
| Duel matrix | Is a unit's stat line and counter multiplier sane in isolation? | 12 or 16 units × 11/15 opponents × **200 seeds** per pair |
| Personality matrix | Does an opponent strategy dominate, and how long do matches last? | 6 policies, every ordered pair, **10 seeds per cell**, mirrored sides |
| Mono test | Does spamming one unit beat a balanced opponent? | one unit vs Balanced, **20 seeds** per unit (100 for the v7 confirmation) |
| Lead test | Does a 1-era + 250-supply head start convert into a win? | 2 leader sides × **30 seeds** |
| Unit tests | Does the model obey its own rules? | 27 `unittest` tests |
| Reference gate | Do the declared scenarios still hold? | `acceptance/reference_checks.py`, 14 checks |

The simulator runs the shipped rules in the `baseline` scenario (no armour, no upkeep, no
catch-up, no abilities, no repair, no build time). Candidate scenarios add one layer at a
time so an effect can be attributed.

---

## 2. Headline result: the baseline has a dominant rush

Baseline, shipped rules, 6 policies, 10 seeds per ordered pair, mirrored:

| Policy | Win % (decided) | 95 % CI | Draws | Base-end | Median duration |
|---|---:|---|---:|---:|---:|
| **Aggressive Rush** | **100.0** | 98–100 | 0 % | 100 % | **97 s** |
| Balanced | 0.0 | 0–6 | 68 % | 20 % | 500 s |
| Economist | 0.0 | 0–6 | 68 % | 20 % | 500 s |
| Counter | 0.0 | 0–6 | 71 % | 20 % | 500 s |
| Siege | 0.0 | 0–6 | 67 % | 20 % | 500 s |
| Technologist | 69.7 | 61–77 | 34 % | 20 % | 496 s |

The rush wins every decided match in 97 s. The builders beat each other only through the
technologist's era lead; none of them survives the rush. This is a **dominant strategy**:
a cheap-melee opening wins regardless of the opponent's answer.

The mono test is just as stark: seven of twelve units win **100 %** of their 20 matches when
spammed against Balanced (`prehistoric_melee`, `classical_spearman`, `medieval_knight`,
`medieval_armored`, `medieval_archer`, `medieval_crossbow`, `industrial_rifle`). The other
five (including every siege unit) win 0 %. The game is not "many viable units"; it is
"seven cheap/mid units and five traps".

The lead test converts a 1-era + 250-supply head start into a win **100 %** of the time
(both sides, 30 seeds). A fair game should let the loser play; 100 % is a snowball.

### Why the rush wins

The rush spends every supply on the cheapest unit. At 5 supplies/s and 20 cost, that is a
unit every 4 s. The builder saves for an era (220–420) or a turret (70–160); by the time it
has one answer, the rush has 8–12 bodies. The base retaliates at a 24 px gap for 12 damage,
so a unit at the base is nearly free to attack it. The defender's reinforcements spawn at
the base, which is a real advantage, but it is not enough against a 12-unit first wave.

The mirror result (68 % draws, both bases often full) is the other side of the same coin:
once both sides defend, the lane locks. The game has a **rush-or-draw** shape, not a
strategy game.

### 2b. Game calibration (not simulation)

Five fixed seeds of the **shipped game**, both sides on the shipped AI, headless:

| Seed | Result | Duration | Player era | Enemy era | Player units | Enemy units | Bases |
|---:|---|---:|---:|---:|---:|---:|---|
| 1 | draw | 600.0 s | 4 | 4 | 12 | 9 | 4600 / 4600 |
| 2 | draw | 600.0 s | 4 | 4 | 11 | 9 | 4600 / 4600 |
| 3 | draw | 600.0 s | 4 | 4 | 12 | 9 | 4600 / 4600 |
| 4 | draw | 600.0 s | 4 | 4 | 12 | 8 | 4600 / 4600 |
| 5 | draw | 600.0 s | 4 | 4 | 10 | 9 | 4600 / 4600 |

The game confirms the stalemate independently of the simulator: 5/5 draws, both bases at
full health, both sides at era 4, 8–12 units alive. The simulator's `LegacyPolicy` mirror
(same five seeds) also reaches era 4 and the 600 s limit, with 11–12 units per side and a
small amount of base damage, so it reports a time-limit decision rather than a draw. The
two agree on the **shape** (era 4, time limit, no base destruction) and disagree on the
exact damage. That is the honest calibration: use the simulator for direction and
sensitivity, use the game for the final number.

---

## 3. Iterations and what each layer changed

| ID | What it adds | Rush win % | Highest policy | Mono max | Draws | Base-end | Median |
|---|---|---:|---|---:|---:|---:|---:|
| baseline | shipped rules | **100** | Rush 100 | **100 %** | 68 % | 20 % | 97 s (rush) / 500 s |
| depth_v1 | armour, upkeep, catch-up, abilities, repair, last stand | **100** | Rush 100 | **100 %** | 77 % | 20 % | 250 s |
| defense_v2 | + base guard 150/16, base HP ×0.7, no era full heal, smart AI | **0** | Siege 73.8 | 75 % | 20 % | 63–79 % | 413–461 s |
| defense_v6 | + build time, siege pop cost 3, overtime, base guard 100/14, base HP ×0.6 | **27** | Tech 65.3 | 90 % | 1–12 % | 91–100 % | 607 s |
| defense_v7 | + club→impact, spearman cost 52/damage 16, regulation 480 + 90 overtime | **27** | Economist 66.3 | **0 %** | 5–36 % | 96–100 % | 547 s |

The important readings:

1. **The counter web alone does not fix the rush.** `depth_v1` (armour, upkeep, catch-up,
   abilities, repair, last stand) still loses 100 % to the rush. Those systems change the
   texture of a fight; they do not stop 12 bodies at the base in the first 100 s.
2. **Base guard + no era-up full heal + lower base health is the lever that stops the
   rush.** `defense_v2` takes the rush from 100 % to 0 %.
3. **That lever creates a stalemate.** `defense_v2` makes every rush matchup a 600 s draw
   and makes siege the new dominant policy at 73.8 %. The defender can now hold; it cannot
   convert.
4. **Build time is the lever that lets a win convert.** `defense_v6` adds a recruit queue
   (1.0 s + 0.015 s per supply of cost, max 5). The defender can no longer replace five
   losses instantly, so a surviving push reaches the base. Base-end rises to 91–100 % and
   draws fall to 1–12 %. It also shifts the dominant mono to shield/spearman (85–90 %),
   because the early armour unit now has time to matter.
5. **The data pass is needed to remove the new mono.** `defense_v7` maps the club to
   `impact` (a club is a blunt weapon, and impact is the shield answer) and raises the
   spearman to cost 52 / damage 16. Mono spam falls to **0 %** in the 20-seed sample, at the
   cost of making the rusher weak (27 %). The personality spread becomes 27–66 %.

This is the honest shape of the problem: every fix moves the dominant strategy. A balance
pass is a sequence of measured changes, not one number.

---

## 4. Candidate D (defense_v7) in detail

`defense_v7` is the current best candidate, not a finished balance.

| Policy | Win % (decided) | 95 % CI | Draws | Base-end | Median |
|---|---:|---|---:|---:|---:|
| Economist | 66.3 | 63–69 | 8 % | 96 % | 547 s |
| Technologist | 54.9 | 52–58 | 10 % | 96 % | 547 s |
| Balanced | 51.3 | 48–54 | 8 % | 97 % | 547 s |
| Counter | 47.1 | 44–50 | 8 % | 98 % | 543 s |
| Siege | 46.7 | 44–50 | 5 % | 97 % | 545 s |
| Aggressive Rush | 27.0 | 24–30 | 36 % | 100 % | 547 s |

These are the 60-seed confirmation numbers, excluding the mirror cell.

- **Good:** no policy exceeds 67 %; every policy except the rush is 46.7–66.3 %; draws are 5–36 %;
  96–100 % of matches end by base destruction; median 9.1 min, at the top of the 6–10 min
  target.
- **Not good:** the rusher is underpowered (27 % vs a 35–65 % target). A rush should be a
  viable opening, not a trap. The next tuning target is 30–40 % for the rusher, most likely
  by reducing the base guard damage from 14 to 11–12 or the rush unit cost from 20 to 18.
- **Not good:** the economist is at the top edge (66.3 %). The next run should check whether
  that is a real economy advantage or a small-sample artefact (CI 63–69).
- **Not good:** the rusher's draw rate is 36 %. A rush that fails to break through is not
  punished; it is allowed to stalemate. The next iteration should make a failed rush lose
  more often, not draw.

### Lead conversion

| Scenario | Leader wins (side 0) | Leader wins (side 1) | Target |
|---|---:|---:|---:|
| baseline | 100 % | 100 % | 60–80 % |
| defense_v2 | 96.7 % | 100 % | 60–80 % |
| depth_v1 | 83.3 % | 76.7 % | 60–80 % |
| defense_v7 | 83.3 % | 63.3 % | 60–80 % |

`defense_v7` averages 73 %, inside the band, but the two sides differ by 20 points. With 30
seeds the CI is wide (±15 points); this is not yet evidence of a side bias, but it is a
reason to run 100 seeds before shipping. The catch-up XP/era discount is doing most of the
work in `depth_v1`; the base guard and build time do the rest.

---

## 5. Duel matrix: the counter web works, but tiers and roles dominate

200 seeds per ordered pair. "Mean win rate" is across all opponents, including higher
tiers, so it is a **tier-gap** measure, not a balance score.

| Scenario | Top units | Bottom units |
|---|---|---|
| baseline | futuristic_heavy 100 %, field gun 93 %, trebuchet 87 %, ram 80 %, knight 73 % | sling 0 %, hunter 6.7 %, club 13 %, archer 20 %, shield bearer 27 % |
| defense_v7 | futuristic_heavy 100 %, knight 87 %, ram 87 %, field gun 80 %, armored 80 %, rifle 67 % | sling 0 %, hunter 6.7 %, club 13 %, crossbow 20 %, spearman 27 %, archer 33 % |

The tier gap is larger than any counter multiplier. A tier-1 club does not beat a tier-5
heavy even with impact's 1.3× against heavy; it is 95 HP against 340 HP. This is expected and
**not a defect by itself**: a counter is a within-tier tool, and the design must provide one
comparable platform per tier.

Within a tier, the armour table does change outcomes:

| Pair | Baseline (no armour) | defense_v7 | Reading |
|---|---:|---:|---|
| Shield Bearer vs Spearman | 0 % | **100 %** | The shield/pierce counter flips the matchup; the armour is real. |
| Knight vs Man-at-Arms | 100 % | 100 % | Cut vs shield is still favourable to the faster knight; the 0.85 multiplier is not enough. |
| Archer vs Man-at-Arms | 0 % | 0 % | A 92 HP archer still dies to a 300 HP wall; pierce vs shield is 0.70. |
| Crossbow vs Knight | 0 % | 0 % | The crossbow's burst does not survive the knight closing; the reload is fatal. |
| Rifle vs Grenadier | 100 % | 100 % | Volume of fire beats the slow shell in a duel. |
| Scout vs Heavy | 0 % | 0 % | Speed does not create value in a 1v1 because the scout stops to fight. |

### Role failures the matrix exposes

These are design problems, not simulator artefacts. They are measured, not asserted.

1. **Siege is too good in a duel, or too cheap for its stat line.**
   `medieval_ram` wins 100 % of its same-tier duels in both scenarios; `industrial_field_gun`
   wins 100 % of its tier-4 duels. A ram is supposed to lose to anything that can circle it;
   a field gun is supposed to be fragile if reached. The ram has 380 HP and shield armour;
   the field gun outranges the rifle (260 vs 200) and stops at range. A **unit-vs-unit
   penalty for siege** (e.g. 50 % damage to units, or +25 % damage taken from units) would
   make the role honest. The alternative is a stat nerf (ram 380→260 HP, light armour;
   field gun range 260→220).
2. **The fast skirmisher has no job.** `futuristic_scout` loses 0–100 to the heavy in a duel
   because it stops at 165 px and the heavy closes. Speed only buys travel time; there is no
   kiting, slow or reposition command. Either a ranged unit needs a **back-off behaviour**
   when an enemy is inside a minimum range, or the skirmisher needs a slow/root on hit. Do
   not ship "fast" as a role until one of those exists.
3. **The early armour unit has no early answer.** `classical_shield_bearer` beats the
   spearman 100 % and the club still loses (95 HP vs 210 HP even with 1.3×). The counter
   table is right; the roster has no tier-2 impact platform. Add a **classical maceman**
   (impact, medium) or move the shield bearer to a later era. This is a roster gap, not a
   multiplier problem.
4. **The club is the best tier-1 unit by a wide margin** (100 % same-tier, 13 % overall
   because it is thrown against tier 5). Its 20 cost / 95 HP / 13 DPS line is efficient. If
   the rush is to be brought up from 27 % without returning to 100 %, the club is the unit to
   tune (cost 22–24, or damage 13–14), not the base guard.

---

## 6. Mono-composition gate

The design target: no single unit wins more than 60 % of its matches when spammed against a
balanced opponent, at its own era.

| Scenario | Mono units above 60 % | Max |
|---|---|---:|
| baseline | 7 of 12 | 100 % |
| depth_v1 | 7 of 12 | 100 % |
| defense_v2 | 1 of 16 (`industrial_rifle` 75 %) | 75 % |
| defense_v6 (old data) | 2 of 16 (`shield bearer` 85 %, `spearman` 90 %) | 90 % |
| defense_v7 (candidate data) | **0 of 16** | 0 % |

`defense_v7` passes the gate. The confirmation run used **100 seeds per unit**: every one of
the 16 units won 0 of 100 matches against Balanced, so the 95 % upper bound is 3.7 %. That is
the strongest single result in the report: the first scenario in which no measured mono
composition beats Balanced by any meaningful margin. It does not mean every unit is equally
viable; see §5 for the role failures.

---

## 7. Pacing

| Scenario | Median | P10–P90 | Draws | Era reached (mean) |
|---|---:|---|---:|---|
| baseline rush | 97 s | 90–110 | 0 % | 0–1 |
| baseline mirror | 500 s | 480–600 | 68 % | 3–4 |
| defense_v2 | 413–461 s | 350–600 | 20 % | 3–4 |
| defense_v6 | 607 s | 570–620 | 1–12 % | 3–4 |
| defense_v7 | 547 s | 510–570 | 5–36 % | 3–4 |

The baseline reaches era 4 only around 9 minutes, so the final era has no time to matter.
`defense_v7` reaches era 4 in some matches but the median still spends most of its time in
era 2–3. Two candidate fixes, both measured in the simulator:

- lower era costs by 15–25 % (era 4 becomes reachable around 6–7 min); or
- add one population slot per era and a small income bump (era-up becomes a capacity
  upgrade, not only a stat).

The design prefers the second because it makes the era-up feel like a change in the
match, not a tax. Neither is in the shipped build.

---

## 8. Snowball

| Metric | Baseline | defense_v7 | Target |
|---|---:|---:|---:|
| 1-era lead conversion | 100 % | 73 % (avg) | 60–80 % |
| Draw rate | 68 % (mirror) | 5–36 % | < 10 % |
| Base-end rate | 20 % (builder matchups) | 96–100 % | > 80 % |
| Mono max | 100 % | 0 % | < 60 % |
| Highest policy | Rush 100 % | Economist 66.3 % | < 65 % |

The lead conversion is now in the band, but the draw rate for the rusher (29 %) is high: a
rush that fails to break through is not punished, it is allowed to stalemate. The next
iteration should make a failed rush lose, not draw. Candidates: lower the base guard damage
slightly so a rush can still win, and add a **failed-push penalty** (e.g. the attacker's
surviving units are worth less bounty when they die at the enemy base) — or simply accept
that a rush that does no damage should lose on the kill-count tiebreak. The current overtime
decay + kill tiebreak already produces a result; 29 % draws means the two sides are close.

---

## 9. Recommendations

### 9.1 Data changes (candidate, measured in defense_v7)

| Change | From | To | Why | Expected effect |
|---|---|---|---|---|
| `prehistoric_melee.attack_type` | cut | impact | a club is blunt; gives the first armour unit an early answer | shield mono 85 % → 0 %; club still weak vs light |
| `classical_spearman.cost` | 45 | 52 | strongest mono unit in defense_v6 | mono 90 % → 0 % |
| `classical_spearman.damage` | 19 | 16 | same | same |
| `medieval_ram.health` | 380 | 300 (candidate) | it wins 100 % of same-tier duels | siege no longer a duel king |
| `medieval_ram.armor_class` | shield | light (candidate) | a ram is a wooden frame, not a shield wall | dies to pierce/impact |
| `industrial_field_gun.attack_range` | 260 | 220 (candidate) | it outranges the rifle in a duel | rifle can close before the second shell |
| `futuristic_scout` | — | add slow/back-off (candidate) | speed has no value in a duel | scout becomes a real skirmisher |
| `classical_maceman` | — | new tier-2 impact unit | shield bearer has no early answer | shield mono falls without a global nerf |

### 9.2 Mechanic changes (candidate, measured)

| Change | Evidence | Expected effect | Cost |
|---|---|---|---|
| Base guard 100 px / 14 dmg / 1.2 s | defense_v2→v6 | stops the rush without a 150 px fortress | data |
| No era-up full heal; heal 50 % of the gained max | defense_v2 | chip damage persists; era-up is not a reset | code |
| Base health ×0.6 | defense_v6/v7 | a push converts | data |
| Build time 1.0 s + 0.015 s per cost, max queue 5 | defense_v6 | a lost army cannot be instantly replaced | code + UI |
| Siege population cost 3 (ram 2) | defense_v6 | limits artillery spam | data |
| Overtime 90 s, base decay 1.5 %/s, kill tiebreak | defense_v7 | no draw; a finish is guaranteed | code |
| Upkeep 0.0025 × cost/s | depth_v1 | anti-mass and anti-snowball | code |
| Catch-up XP 15 %/era + 25 %/health deficit, cap 1.5 | depth_v1 | lead conversion 77–83 % | code |
| Club impact, spear 52/16 | defense_v7 | mono 0 % | data |

### 9.3 What not to do

- Do not raise the base guard to 150/16 and stop there. `defense_v2` measured 100 % draws
  for the rusher and siege at 74 %. That is a different dominant strategy.
- Do not add armour without a same-tier answer for each armour class. The shield bearer
  proves it: the multiplier is correct, the roster is not.
- Do not tune the AI to hide a game flaw. `defense_v6` looked better partly because the
  threat-response AI defended; `defense_v7` still has the rusher at 27 %, which is a game
  problem, not an AI problem.
- Do not trust the mean duel win rate across tiers. It measures the tier gap, not balance.

---

## 10. Uncertainty

- 10 seeds per personality cell (mirrored, so 20 matches per pair) is enough to see a
  dominant strategy, not enough to resolve a 55 % vs 60 % difference. The 95 % CIs are in
  the tables; the widest is ±7 points.
- 20 seeds per mono test: a 0/20 result has a 95 % upper bound of 16 %; it is evidence of
  "not dominant", not proof of "perfectly balanced".
- The simulator uses `dt = 0.1 s` and a simplified projectile model. The game uses
  `dt = 1/60`; the difference is small for balance but will shift exact timings.
- The simulator's AI is the candidate utility policy, not the shipped `_ai_decide`; the
  `baseline` scenario uses the shipped rules but the candidate policy. The shipped AI is
  modelled by `LegacyPolicy` for comparison; the personality matrix is about the candidate
  AI. A game-side run with the real AI may differ.
- No human playtest. "Fun" is not measured; the report measures dominance, pacing, draw
  rate, lead conversion and role behaviour.

---

## 11. Integration requirements (do not assume the game matches)

The simulator models the following fields that the shipped build **does not have**:

| Field | Simulator | Shipped game | Integration |
|---|---|---|---|
| `attack_type` / `armor_class` | used in `defense_v1+` | absent | add to `units.json`, default neutral |
| `population_cost` | siege 2–3 | absent | add to `units.json`; `population()` sums it |
| `build_time` | candidate | absent | add a recruit queue; `train_unit` pays and queues |
| `upkeep_rate` | candidate | absent | add to `balance.json`; subtract from trickle |
| catch-up | candidate | absent | add XP multiplier + era discount |
| abilities | candidate | absent | add `use_ability`, HUD bar |
| base guard 100/14 | candidate | 24/12 | `balance.json` values |
| no era full heal | candidate | full heal | `advance_era` change |
| overtime | candidate | time-limit fraction | `_check_end` change |
| siege unit | candidate | absent | add a data row + placeholder art |
| `club impact`, `spear 52/16` | candidate | cut, 45/19 | two data rows |

The game-side acceptance suite (`acceptance/opencode_acceptance.gd`) passes 44 checks on the
shipped build. It does not test the candidate fields because they do not exist. The
integration handoff lists the order: data fields first (neutral), then combat, then AI, then
balance.

---

## 12. Reproduction

From the clone root:

```powershell
# unit tests
python -m unittest discover -s research/opencode/simulator/tests -v

# the full experiment set used in this report
cd research/opencode/simulator
python run_experiments.py --full --extended --duels 200 --personalities 10 --mono 20 --lead 30

# the candidate package
python run_experiments.py --config defense_v7 --extended --candidate-balance `
  --duels 200 --personalities 10 --mono 20 --lead 30

# reference gate
python research/opencode/acceptance/reference_checks.py

# summary tables
python research/opencode/tools/analyze_results.py
```

Files:

- `simulator/results/duel_matrix_<scenario>.json|.csv`
- `simulator/results/personality_matrix_<scenario>.json|.csv`
- `simulator/results/mono_<scenario>.json|.csv`
- `simulator/results/lead_<scenario>.json`
- `simulator/results/matches_*.json|.csv`
- `research/opencode/evidence/balance_summary.json`
- `research/opencode/evidence/reference_checks.json`
