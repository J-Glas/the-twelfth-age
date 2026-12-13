# Balance simulation — 2026-12-13

## Verdict

| Question | Measured result | Status |
| --- | --- | --- |
| Does the default proxy match last 10–15 minutes? | 12/12 matches, 841.65–856.08 s, median 851.63 s (14:11.6) | PASS |
| Is the default match decided by attrition rather than the clock? | 12/12 ended through base attrition; 0/12 on the 1080 s clock | PASS |
| Is the default matchup even? | Scripted player won 6/12 (50.0%) against Veteran | PASS for a first-pass beta reading |
| Do all three eras appear in a default match? | Both sides reached Arcane in 12/12; neither side reached Orbital in 0/12 | FAIL |
| Can a strictly increasing split ladder reach all three eras? | 45/90 and 60/90 both reached Orbital on 6/6 players and 6/6 enemies, with all matches in 600–900 s | PASS as a variant |
| Does the Railgun intermediate avoid the 1.90 spam overshoot? | 2.00 s produced 3/6 Veteran wins; Tactician and Grandmaster each won 12/12 | PASS as a variant |
| Are direct unit matchups stable? | 81/81 ordered pairings resolved; 0 unstable, 0 unresolved, 0 lane-swap contradictions across 243 runs | PASS |

The pacing target is met by the current data in this simulation, but the era ladder is not: Orbital is effectively unreachable in a normal default match. The former `orbital_xp_90` variant was invalid because experience is cumulative: leaving Arcane at 90 while setting Orbital to 90 let a side climb both gates on the same decision. It is replaced by strictly increasing 45/90 and 60/90 split ladders. The largest unit-risk signal remains the Temple Guard's 6/6 record in era-locked spam drafts despite its 1/8 direct-duel record; Railgun 1.90 and 1.95 also overshoot, while 2.00 is the measured intermediate.

No `game/data/*.json` values were changed. All tuning below is a proposal for the owner.

## Reproduce

From the repository root:

```bash
python3 scripts/balance_sim.py
```

The command writes `reports/balance_sim_2026-12-13.json` and exits non-zero if the generated matrix is incomplete, unstable, unresolved, lane-asymmetric, internally incoherent, has a non-increasing era ladder, or reached Era 2 without recording its arrival. The regenerated run reported `validation: PASS`.

The simulator is a deterministic Python port of the simulation rules in `game/scripts/battle.gd`: 60 Hz steps, cumulative unlocked rosters, queue/build time, population cap, income and bounties, XP thresholds, base retaliation, armour multipliers, projectiles, splash, kiting, turrets, specials, AI policy, attrition, and the time limit. It reads the canonical JSON files directly, records their SHA-256 hashes in the artifact, and timestamps each side's first Arcane and Orbital arrival. A match that starts in a later era records that arrival at 0 s.

### Measured inputs

| File | SHA-256 |
| --- | --- |
| `game/data/ages.json` | `a6e3902cd22a415f230b8ff70abab55a48c06cfb6e7c540ae9ce805ce1ca682b` |
| `game/data/balance.json` | `e640e439707f290b053ec555ea81b3735667f557968ca95adf4b7b90f3f3aea8` |
| `game/data/specials.json` | `b52092804e2bf8816cf102ab63f6ead12fb59f93868ac952323c6f928b27d38f` |
| `game/data/structures.json` | `6112bf8df2842d8826eac31c56cfd9cd12bc7a4ccb48a2a3c385d99ca3389681` |
| `game/data/units.json` | `cd607d5afcce50156215d637f0bc5543618627daabef845bd4cfaee2c47fd3e5` |

### Scenarios and seeds

| Scenario | Policy | Seeds | Matches |
| --- | --- | --- | --- |
| Default | Player buys the dearest affordable unlocked unit, advances when able, fires when ready; enemy is Veteran AI | 1000–1011 | 12 |
| Veteran mirror | Veteran AI on both sides | 1000–1011 | 12 |
| Mixed era lock | Dearest-unit player against Veteran, starting in each named era | 2000–2005 per era | 18 |
| Unit draft | Player spams one named era unit against Veteran, starting in that unit's era | 2000–2005 per unit | 54 |
| Direct duel | One unit per side, both AIs off, 150 px approach offset, 90 s window | 1000–1002 per ordered pairing | 243 |
| Global variants | Default policy with one temporary in-memory override | 1000–1005 | 6 per variant |
| Unit variants | Relevant unit draft with one temporary in-memory override | 2000–2005 | 6 per unit |

Direct duels are deterministic, so their three seed repeats agree; their win rates are matchup outcomes, not statistical estimates. Unit drafts are spam proxies, not optimal compositions.

## Default match distribution

| Metric | Seconds | Clock time |
| --- | ---: | ---: |
| Minimum | 841.65 | 14:01.7 |
| 25th percentile | 842.98 | 14:03.0 |
| Median | 851.63 | 14:11.6 |
| 75th percentile | 856.08 | 14:16.1 |
| Maximum | 856.08 | 14:16.1 |
| Mean | 849.83 | 14:09.8 |

All 12 matches ended through `match.attrition`; none ended by a unit destroying a base before attrition and none reached the time limit. Attrition begins at 720 s in the current data, so the measured finish band is tightly clustered 121.65–136.08 s after onset.

| Scenario | Player wins | Player win rate | Median s | Mean s | In 600–900 s | Attrition finishes | Clock finishes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Default dearest proxy | 6/12 | 50.0% | 851.63 | 849.83 | 12/12 | 12/12 | 0/12 |
| Veteran AI mirror | 4/12 | 33.3% | 855.30 | 850.77 | 12/12 | 12/12 | 0/12 |

The mirror's 4/12 player-side win rate is a lane/order asymmetry signal, not evidence that Veteran is intentionally easier on one side; the direct-duel lane-swap check itself is clean.

## Era coverage

| Side | Reached Arcane | Reached Orbital | First Arcane time | Era 1 dwell to match end | Final XP range |
| --- | ---: | ---: | ---: | ---: | ---: |
| Scripted player | 12/12 | 0/12 | 611.25–724.50 s, median 674.62 s | 117.15–244.83 s, median 177.06 s | 104.97–122.17 |
| Veteran enemy | 12/12 | 0/12 | 589.52–621.77 s, median 608.64 s | 224.96–266.56 s, median 238.11 s | 130.81–138.98 |

Orbital's current `advance_experience` is 320. Every sampled side finished below 139 XP, so the gate is more than 2.3 times the highest observed total rather than a late-match stretch goal.

`*_era_1_dwell_seconds` measures Arcane arrival to Orbital arrival, or to match end when Orbital is never reached. `*_era_2_arrival_seconds` contains only actual Orbital arrivals; `matches: 0` with null min/median/max means never reached. The artifact's per-match `player_era_two_seconds` and `enemy_era_two_seconds` use −1 for the same purpose.

## Era-locked mixed matches

These matches start both sides in the named era and use the normal cumulative roster. They isolate era-level pressure from the journey through earlier eras.

| Starting era | Player wins | Median s | Mean s | Range s | In 600–900 s | Attrition finishes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Mythic Dawn | 3/6 (50.0%) | 855.98 | 853.25 | 846.47–856.08 | 6/6 | 5/6 |
| Arcane Empire | 0/6 (0.0%) | 864.82 | 869.67 | 846.20–890.37 | 6/6 | 6/6 |
| Orbital | 0/6 (0.0%) | 738.44 | 747.51 | 697.03–796.12 | 6/6 | 4/6 |

Arcane and Orbital starts favour the Veteran proxy in this sample. That is a difficulty/policy finding as much as a stat finding: the scripted player always buys the dearest affordable unit, while Veteran scores counters and buys turrets.

## Direct unit matchups

Win rate excludes mirror duels and is measured over the other eight units.

| Unit | Wins | Losses | Win rate |
| --- | ---: | ---: | ---: |
| Plasma Blade Trooper (`orbital_blade`) | 7 | 1 | 87.5% |
| Cyber-Colossus (`orbital_colossus`) | 7 | 1 | 87.5% |
| War Automaton (`arcane_automaton`) | 5 | 3 | 62.5% |
| Sun Archer (`mythic_sun_archer`) | 5 | 3 | 62.5% |
| Railgun Marksman (`orbital_railgun`) | 5 | 3 | 62.5% |
| Aegis Paladin (`arcane_paladin`) | 3 | 5 | 37.5% |
| Minotaur (`mythic_minotaur`) | 2 | 6 | 25.0% |
| Arcane Alchemist (`arcane_alchemist`) | 1 | 7 | 12.5% |
| Temple Guard (`mythic_hoplite`) | 1 | 7 | 12.5% |

Within-era outcomes form clean counter chains:

| Era | Measured non-mirror results |
| --- | --- |
| Mythic Dawn | Sun Archer beats Temple Guard and Minotaur; Minotaur beats Temple Guard |
| Arcane Empire | War Automaton beats Aegis Paladin and Arcane Alchemist; Aegis Paladin beats Arcane Alchemist |
| Orbital | Cyber-Colossus beats Plasma Blade and Railgun; Plasma Blade beats Railgun |

The two 87.5% units are not universal sweepers: Plasma Blade's only loss is to Cyber-Colossus, while Cyber-Colossus's only loss is to the earlier-era Sun Archer. Preserve those hard answers when tuning the Orbital pair.

## Unit draft results

| Unit | Era | Player wins | Median s | Range s | In 600–900 s |
| --- | --- | ---: | ---: | ---: | ---: |
| Temple Guard (`mythic_hoplite`) | Mythic Dawn | 6/6 | 833.15 | 817.50–852.27 | 6/6 |
| Sun Archer (`mythic_sun_archer`) | Mythic Dawn | 0/6 | 278.06 | 211.78–391.40 | 0/6 |
| Minotaur (`mythic_minotaur`) | Mythic Dawn | 0/6 | 736.43 | 434.90–786.73 | 4/6 |
| Aegis Paladin (`arcane_paladin`) | Arcane Empire | 0/6 | 838.99 | 745.48–897.32 | 6/6 |
| Arcane Alchemist (`arcane_alchemist`) | Arcane Empire | 0/6 | 375.03 | 321.33–454.42 | 0/6 |
| War Automaton (`arcane_automaton`) | Arcane Empire | 0/6 | 917.80 | 829.03–920.02 | 2/6 |
| Plasma Blade Trooper (`orbital_blade`) | Orbital | 2/6 | 906.11 | 874.57–911.82 | 2/6 |
| Railgun Marksman (`orbital_railgun`) | Orbital | 0/6 | 397.11 | 373.12–458.20 | 0/6 |
| Cyber-Colossus (`orbital_colossus`) | Orbital | 0/6 | 478.40 | 451.98–687.95 | 1/6 |

### Dominant and weak signals

- **Temple Guard is the clearest full-match spam outlier:** 6/6 wins, 1,833 enemy losses versus 1,265 player losses across the six drafts. Its direct-duel record is only 1/8, so the problem is economy, wave timing, or Veteran's counter response rather than raw duel damage. Do not blindly buff its counters or nerf its damage from this evidence alone.
- **Sun Archer, Arcane Alchemist, Railgun, and Cyber-Colossus all lost 0/6 spam drafts with medians below eight minutes.** These are the first units to inspect for affordability, survivability, or anti-spam answerability.
- **War Automaton is strong in direct duels (5/8) but slow and expensive in drafts.** Its 917.80 s median is a pacing problem, not evidence that its damage is low.
- **Plasma Blade is the only Orbital unit with a non-zero draft win rate (2/6).** It is also the fastest Orbital unit, so its value is mobility as much as damage.

## Measured tuning variants

Variants are temporary in-memory overrides. They do not alter the canonical data or the baseline artifact.

### Global/default variants

| Variant | Player wins | Median s | Mean s | In 600–900 s | Player Orbital | Enemy Orbital |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Baseline | 4/6 | 856.08 | 852.41 | 6/6 | 0/6 | 0/6 |
| Unit damage −15% | 4/6 | 856.08 | 854.02 | 6/6 | 0/6 | 0/6 |
| Unit health +20% | 0/6 | 849.05 | 845.64 | 6/6 | 0/6 | 0/6 |
| Base health +50% | 4/6 | 858.33 | 855.89 | 6/6 | 0/6 | 0/6 |
| Income −25% | 6/6 | 856.08 | 856.08 | 6/6 | 0/6 | 0/6 |
| Split XP 45 / 90 | 0/6 | 805.17 | 804.46 | 6/6 | 6/6 | 6/6 |
| Split XP 60 / 90 | 1/6 | 814.31 | 814.26 | 6/6 | 6/6 | 6/6 |

Global damage, health, base-health, and income changes did not move the median out of the target band. They are rejected as pacing instruments for this beta. The split ladders are the only tested global changes that produce full era coverage while preserving the pacing band, but neither is ready to ship unchanged: Veteran won 6/6 and 5/6 respectively.

| Ladder | Side | Arcane arrival median (range) | Era 1 dwell median (range) | Orbital arrival median (range) | Approx. Orbital time at median |
| --- | --- | ---: | ---: | ---: | ---: |
| 45 / 90 | Player | 328.88 s (315.75–346.50) | 369.75 s (351.00–394.50) | 698.62 s (674.25–726.75) | 106.55 s |
| 45 / 90 | Enemy | 321.02 s (314.27–325.52) | 254.62 s (245.25–259.50) | 577.14 s (559.52–580.52) | 228.03 s |
| 60 / 90 | Player | 448.12 s (428.25–477.00) | 257.62 s (220.50–264.75) | 707.25 s (665.25–713.25) | 107.06 s |
| 60 / 90 | Enemy | 414.77 s (408.77–425.27) | 181.12 s (158.25–198.75) | 599.27 s (575.27–612.02) | 215.04 s |

Approximate Orbital time is median match duration minus median Orbital arrival, not a median of per-match dwell. Both ladders give every sampled side more than 1.8 minutes in Orbital and a median Arcane dwell above three minutes; neither reproduces the invalid equal-threshold 0.75–1.50 s double advance.

`tests/test_pacing.py` still passes on the unchanged canonical 0/90/320 data: Arcane at 716 s, base down at 810 s. Applying the split ladders in memory moves its Arcane arrival to 388 s (45/90) and 508 s (60/90), with finishes at 812 s and 800 s. Both would fail that test's current `600 <= first` assertion even though the full simulator remains inside 600–900 s. The test was not weakened: if the owner adopts a split ladder, its Era 1 timing assertion must be explicitly revised and paired with an Era 2 arrival/dwell assertion.

### Unit variants

| Unit change | Baseline wins | Variant wins | Baseline median s | Variant median s | Variant in 600–900 s |
| --- | ---: | ---: | ---: | ---: | ---: |
| Sun Archer damage 11 → 12 | 0/6 | 0/6 | 278.06 | 382.02 | 0/6 |
| Arcane Alchemist damage 21 → 24 | 0/6 | 0/6 | 375.03 | 505.06 | 0/6 |
| Railgun attack interval 2.05 → 2.00 | 0/6 | 3/6 | 397.11 | 604.60 | 3/6 |

### Railgun spam overshoot and duel-gate impact

The 1.90 and 1.95 intervals were measured as rejection evidence, not retained as the committed variant:

| Railgun interval | Veteran wins | Median s | Tactician wins | Grandmaster wins | Cheaper-beats-dearer pairs |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1.90 | 6/6 | 804.24 | 0/12 | 0/12 | 10 |
| 1.95 | 5/6 | 812.00 | 0/12 | 0/12 | 10 |
| 2.00 | 3/6 | 604.60 | 0/12 | 0/12 | 11 |

Veteran rows use draft seeds 2000–2005. Tactician/Grandmaster rows are separate in-memory checks over seeds 2000–2011 with the same spam policy; all 24 high-tier matches per interval were losses, so tiers 4–5 still punish Railgun spam as `docs/factory/BETA_DECISIONS.md` requires.

The duel gate explains why 1.90 is not a free buff. At both 1.90 and 1.95 the cheaper War Automaton (120) stops beating the dearer Railgun (136), reducing REQ-G04's cheaper-beats-dearer count from 11 to 10. The count remains above the required four and still spans all three eras, but the margin is eroded. The Python port found no REQ-G03 dual-class dominance or cheap-sweep violations at 2.05, 1.90, or 1.95; Railgun's cost-normalized melee/ranged scores stayed 0.196/0.404. At 2.00 all 81 ordered duel outcomes are identical to baseline, preserving both the 11 counter pairs and the REQ-G03 readings. The residual risk is policy-specific: 3/6 is still a strong Veteran spam result, and the Python AI is not an engine replay.

## Concrete proposals for owner review

1. **Replace the invalid Orbital-only 90 XP proposal with a split ladder; do not ship either split unchanged yet.** Baseline reached Orbital on 0/24 sampled sides and final XP never exceeded 138.98. Setting Orbital to 90 while Arcane stays 90 is a cumulative-XP bug, not a pacing fix. The valid 45/90 and 60/90 variants reached Orbital on every sampled side, kept all six matches inside 600–900 s, and preserved multi-minute Arcane and Orbital windows. Veteran won 6/6 and 5/6, so owner review must include difficulty and the `test_pacing.py` Era 1 assertion before adoption.
2. **Railgun `attack_interval`: 2.05 → 2.00, not 1.90.** This is a 2.4% attack-frequency increase. It moved the unit from 0/6 draft wins and a 397.11 s median to 3/6 wins and a 604.60 s median without changing cost, health, or any direct-duel outcome. The 1.90 and 1.95 proposals overshoot to 6/6 and 5/6 Veteran wins and each remove one cheaper-beats-dearer pair by flipping War Automaton. Tactician and Grandmaster still punish all three intervals, but that does not make the Veteran overshoot safe.
3. **Arcane Alchemist `damage`: 21 → 24.** The measured variant raised the draft median from 375.03 s to 505.06 s (+34.7%) but did not flip a win. Treat this as a partial anti-weakness buffer, not a complete fix; test cost or splash separately before approval.
4. **Sun Archer `damage`: 11 → 12.** The measured variant raised the draft median from 278.06 s to 382.02 s (+37.4%) but remained 0/6. This buys time for the kiting/support identity; keep its bronze resistance and cloth preference intact.
5. **Do not ship a global pacing change.** The current default distribution already satisfies 10–15 minutes, and the four measured global levers did not improve it. Spend the remaining tuning budget on era reachability and the unit outliers above.
6. **Do not stat-tune Temple Guard from the spam result alone.** Its 6/6 draft record conflicts with its 1/8 duel record. Open a focused AI/counter-policy investigation before changing its cost, health, or damage; a large numeric nerf would risk the Mythic counter chain without addressing the cause.

## Verification and limitations

Passed on this checkout:

- `python3 scripts/balance_sim.py` — `validation: PASS`.
- `python3 tests/test_balance_sim.py` — 10 tests passed.
- `python3 tests/test_pacing.py` — 1 test passed.
- `python3 tests/balance_check.py` — 295 checks passed.
- `PYTHONDONTWRITEBYTECODE=1 python3 tests/controller_check.py` — 44 checks passed. The first attempt hit `ENOSPC`; removing generated bytecode and disabling new bytecode allowed the unchanged suite to complete.
- `python3 scripts/generate_third_party_notices.py --check` — passed.

The split-ladder pacing readings and Railgun high-tier/duel comparisons above are separate in-memory simulator checks; only the configured global and unit variants are embedded in the regenerated artifact.

Not run because the binaries are absent on this Linux worker: the Godot headless suites, `gdlint`, `ruff`, `jscpd`, `gitleaks`, and the Windows `run_suites.ps1 -Suite all` wrapper. No Godot executable was found at the pinned path or on `PATH`. Therefore this report is simulator evidence, not an engine replay; the Python RNG also does not reproduce Godot's exact hesitation stream. The committed duel matrix was not reused because its `units_sha256` does not match the current `units.json`.
