# Issue #247 — turret counterplay evidence

Baseline: `origin/crunch/tta-20261216`. Current: working tree. Measured with `python3 scripts/turret_balance_sim.py`.

The simulator now applies the shipped range multiplier and base-gap cap, and treats turrets as indestructible. Army attacks spend the same gold as the mounted turrets; composition is balanced by role within the population cap. Each wave starts 30% across the lane and runs for at most 90 seconds. The equivalent-cost table disables base retaliation to isolate mounted turrets; the full-army tables enable it unless stated otherwise.

## Per-era damage

| Era | Turret | Variant | Damage before → after | DPS before → after | DPS cut |
| --- | --- | --- | ---: | ---: | ---: |
| Stone Age | stone_watch | balanced | 8 → 1 | 5.80 → 0.72 | 87.5% |
| Stone Age | flint_post | rapid | 6 → 1 | 6.00 → 1.00 | 83.3% |
| Stone Age | boulder_drop | heavy | 16 → 1 | 7.80 → 0.49 | 93.8% |
| Mythic Dawn | olympus_ballista | balanced | 12 → 1 | 8.28 → 0.69 | 91.7% |
| Mythic Dawn | bronze_spear_tower | rapid | 9 → 1 | 8.18 → 0.91 | 88.9% |
| Mythic Dawn | olympus_catapult | heavy | 20 → 2 | 9.52 → 0.95 | 90.0% |
| Iron Empire | iron_ballista | balanced | 16 → 2 | 10.53 → 1.32 | 87.5% |
| Iron Empire | scorpion_tower | rapid | 12 → 1 | 10.00 → 0.83 | 91.7% |
| Iron Empire | onager | heavy | 24 → 2 | 11.16 → 0.93 | 91.7% |
| Arcane Empire | sunfire_obelisk | balanced | 20 → 2 | 12.50 → 1.25 | 90.0% |
| Arcane Empire | arcane_mortar | rapid | 15 → 1 | 11.54 → 0.77 | 93.3% |
| Arcane Empire | rune_bastion | heavy | 27 → 2 | 12.27 → 0.91 | 92.6% |
| Gunpowder Age | culverin_tower | balanced | 22 → 2 | 14.29 → 1.30 | 90.9% |
| Gunpowder Age | musket_redoubt | rapid | 16 → 1 | 12.80 → 0.80 | 93.8% |
| Gunpowder Age | bombard_bastion | heavy | 30 → 2 | 13.82 → 0.92 | 93.3% |
| Industrial Age | gatling_tower | balanced | 23 → 2 | 15.44 → 1.34 | 91.3% |
| Industrial Age | rifle_bunker | rapid | 18 → 2 | 15.00 → 1.67 | 88.9% |
| Industrial Age | howitzer_battery | heavy | 32 → 2 | 14.95 → 0.93 | 93.8% |
| World War | mg_nest | balanced | 25 → 2 | 17.48 → 1.40 | 92.0% |
| World War | mortar_pit | rapid | 19 → 2 | 16.52 → 1.74 | 89.5% |
| World War | anti_tank_gun | heavy | 35 → 2 | 16.59 → 0.95 | 94.3% |
| Modern Age | autocannon_turret | balanced | 26 → 2 | 18.98 → 1.46 | 92.3% |
| Modern Age | missile_battery | rapid | 20 → 2 | 18.18 → 1.82 | 90.0% |
| Modern Age | fortress_gun | heavy | 38 → 3 | 18.18 → 1.44 | 92.1% |
| Near Future | sentry_array | balanced | 28 → 3 | 21.37 → 2.29 | 89.3% |
| Near Future | drone_hive | rapid | 21 → 2 | 20.00 → 1.90 | 90.5% |
| Near Future | coilgun_tower | heavy | 41 → 3 | 19.90 → 1.46 | 92.7% |
| Cyberpunk Age | smartgun_turret | balanced | 29 → 3 | 23.02 → 2.38 | 89.7% |
| Cyberpunk Age | hack_spire | rapid | 23 → 2 | 23.00 → 2.00 | 91.3% |
| Cyberpunk Age | plasma_bastion | heavy | 43 → 3 | 21.18 → 1.48 | 93.0% |
| Orbital Sci-Fi | ion_pod | balanced | 31 → 3 | 25.83 → 2.50 | 90.3% |
| Orbital Sci-Fi | plasma_lance_pylon | rapid | 24 → 2 | 25.26 → 2.11 | 91.7% |
| Orbital Sci-Fi | orbital_rail_turret | heavy | 46 → 3 | 23.00 → 1.50 | 93.5% |
| Cosmic Age | void_lance | balanced | 32 → 3 | 27.59 → 2.59 | 90.6% |
| Cosmic Age | starfall_battery | rapid | 25 → 2 | 27.47 → 2.20 | 92.0% |
| Cosmic Age | singularity_spire | heavy | 48 → 4 | 24.24 → 2.02 | 91.7% |

Range remains data-driven at the already-merged x4 multiplier in `balance.json`; this pass does not change range again. The issue's x8 observation predates that merged reduction.

## Heavy-choice army counterplay

| Era | Turrets | Army cost / turret cost | Army | Base damage before → after | Survivors before → after |
| --- | ---: | ---: | --- | ---: | ---: |
| Stone Age | 1 | 66 / 68 | 2 ({'siege': 1, 'ranged': 1}) | 0 → 0 | 0 → 2 |
| Stone Age | 2 | 134 / 136 | 6 ({'siege': 1, 'ranged': 2, 'skirmisher': 1, 'melee': 2}) | 0 → 936 | 0 → 5 |
| Stone Age | 3 | 196 / 204 | 8 ({'siege': 2, 'ranged': 2, 'skirmisher': 2, 'melee': 2}) | 0 → 1520 | 0 → 8 |
| Arcane Empire | 1 | 178 / 178 | 2 ({'siege': 1, 'melee': 1}) | 0 → 0 | 0 → 2 |
| Arcane Empire | 2 | 321 / 356 | 4 ({'siege': 1, 'ranged': 1, 'skirmisher': 1, 'melee': 1}) | 0 → 1407 | 0 → 4 |
| Arcane Empire | 3 | 517 / 534 | 6 ({'siege': 2, 'ranged': 2, 'skirmisher': 1, 'melee': 1}) | 0 → 1992 | 0 → 5 |
| Orbital Sci-Fi | 1 | 196 / 288 | 1 ({'siege': 1}) | 0 → 0 | 0 → 1 |
| Orbital Sci-Fi | 2 | 562 / 576 | 4 ({'siege': 1, 'ranged': 1, 'skirmisher': 1, 'melee': 1}) | 0 → 2242 | 0 → 4 |
| Orbital Sci-Fi | 3 | 758 / 864 | 5 ({'siege': 2, 'ranged': 1, 'skirmisher': 1, 'melee': 1}) | 0 → 2306 | 0 → 4 |
| Cosmic Age | 1 | 204 / 299 | 1 ({'siege': 1}) | 0 → 0 | 0 → 1 |
| Cosmic Age | 2 | 587 / 598 | 4 ({'siege': 1, 'ranged': 1, 'skirmisher': 1, 'melee': 1}) | 0 → 1014 | 0 → 3 |
| Cosmic Age | 3 | 791 / 897 | 5 ({'siege': 2, 'ranged': 1, 'skirmisher': 1, 'melee': 1}) | 0 → 2414 | 0 → 4 |

A one-turret budget can field only a small early army, which cannot destroy an indestructible turret to open a path to the base. With base retaliation disabled to isolate the turrets, two- and three-turret equivalent-cost waves deal base damage and leave survivors in every representative era.

## Full army versus heavy turrets, with base retaliation

| Era | Turrets | Base damage before → after | Survivors before → after |
| --- | ---: | ---: | ---: |
| Stone Age | 1 | 340 → 644 | 0 → 1 |
| Stone Age | 2 | 80 → 652 | 0 → 1 |
| Stone Age | 3 | 0 → 888 | 0 → 0 |
| Arcane Empire | 1 | 2118 → 3276 | 4 → 7 |
| Arcane Empire | 2 | 1419 → 3247 | 0 → 7 |
| Arcane Empire | 3 | 264 → 2606 | 0 → 6 |
| Orbital Sci-Fi | 1 | 2448 → 3831 | 0 → 7 |
| Orbital Sci-Fi | 2 | 768 → 4044 | 0 → 7 |
| Orbital Sci-Fi | 3 | 0 → 4790 | 0 → 7 |
| Cosmic Age | 1 | 2500 → 4002 | 0 → 7 |
| Cosmic Age | 2 | 750 → 4175 | 0 → 7 |
| Cosmic Age | 3 | 0 → 5134 | 0 → 7 |

## Three heavy turrets versus a full army, no base retaliation

This isolates the issue requirement that three indestructible turrets alone must not delete a full army. The army fields the population cap with a balanced role mix; this is deliberately not gold-limited.

| Era | Base damage before → after | Survivors before → after |
| --- | ---: | ---: |
| Stone Age | 40 → 1704 | 0 → 11 |
| Arcane Empire | 891 → 2652 | 0 → 11 |
| Orbital Sci-Fi | 0 → 1998 | 0 → 11 |
| Cosmic Age | 0 → 2172 | 0 → 9 |

## Coordination

- #240: difficulty tiers, unit stats and mega-unit stats are unchanged. The late-era rows include the age 10–12 heavy/mega turret choices and the same equivalent-cost army method can be reused for mega duels.
- #241: mount anchors, shot origins and turret visuals are unchanged. Gameplay reach remains owned by `balance.json`, not mount geometry.
- Turret cost, health, projectile speed, slots and indestructibility are unchanged. Only turret damage is tuned in `structures.json`.
