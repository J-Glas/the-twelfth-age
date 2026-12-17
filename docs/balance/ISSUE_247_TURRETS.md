# Issue #247 — turret counterplay evidence

Baseline: `HEAD`. Current: working tree. Measured with `python3 scripts/turret_balance_sim.py`.

The simulator now applies the shipped range multiplier and base-gap cap, and treats turrets as indestructible. Army attacks spend the same gold as the mounted turrets; composition is balanced by role within the population cap. Each wave starts 30% across the lane and runs for at most 90 seconds. Base retaliation is enabled unless stated otherwise.

## Per-era damage

| Era | Turret | Variant | Damage before → after | DPS before → after | DPS cut |
| --- | --- | --- | ---: | ---: | ---: |
| Stone Age | stone_watch | balanced | 8 → 3 | 5.80 → 2.17 | 62.5% |
| Stone Age | flint_post | rapid | 6 → 2 | 6.00 → 2.00 | 66.7% |
| Stone Age | boulder_drop | heavy | 16 → 4 | 7.80 → 1.95 | 75.0% |
| Mythic Dawn | olympus_ballista | balanced | 12 → 4 | 8.28 → 2.76 | 66.7% |
| Mythic Dawn | bronze_spear_tower | rapid | 9 → 3 | 8.18 → 2.73 | 66.7% |
| Mythic Dawn | olympus_catapult | heavy | 20 → 6 | 9.52 → 2.86 | 70.0% |
| Iron Empire | iron_ballista | balanced | 16 → 6 | 10.53 → 3.95 | 62.5% |
| Iron Empire | scorpion_tower | rapid | 12 → 4 | 10.00 → 3.33 | 66.7% |
| Iron Empire | onager | heavy | 24 → 7 | 11.16 → 3.26 | 70.8% |
| Arcane Empire | sunfire_obelisk | balanced | 20 → 8 | 12.50 → 5.00 | 60.0% |
| Arcane Empire | arcane_mortar | rapid | 15 → 5 | 11.54 → 3.85 | 66.7% |
| Arcane Empire | rune_bastion | heavy | 27 → 8 | 12.27 → 3.64 | 70.4% |
| Gunpowder Age | culverin_tower | balanced | 22 → 8 | 14.29 → 5.19 | 63.6% |
| Gunpowder Age | musket_redoubt | rapid | 16 → 5 | 12.80 → 4.00 | 68.8% |
| Gunpowder Age | bombard_bastion | heavy | 30 → 9 | 13.82 → 4.15 | 70.0% |
| Industrial Age | gatling_tower | balanced | 23 → 9 | 15.44 → 6.04 | 60.9% |
| Industrial Age | rifle_bunker | rapid | 18 → 6 | 15.00 → 5.00 | 66.7% |
| Industrial Age | howitzer_battery | heavy | 32 → 9 | 14.95 → 4.21 | 71.9% |
| World War | mg_nest | balanced | 25 → 10 | 17.48 → 6.99 | 60.0% |
| World War | mortar_pit | rapid | 19 → 6 | 16.52 → 5.22 | 68.4% |
| World War | anti_tank_gun | heavy | 35 → 10 | 16.59 → 4.74 | 71.4% |
| Modern Age | autocannon_turret | balanced | 26 → 10 | 18.98 → 7.30 | 61.5% |
| Modern Age | missile_battery | rapid | 20 → 7 | 18.18 → 6.36 | 65.0% |
| Modern Age | fortress_gun | heavy | 38 → 11 | 18.18 → 5.26 | 71.1% |
| Near Future | sentry_array | balanced | 28 → 11 | 21.37 → 8.40 | 60.7% |
| Near Future | drone_hive | rapid | 21 → 7 | 20.00 → 6.67 | 66.7% |
| Near Future | coilgun_tower | heavy | 41 → 12 | 19.90 → 5.83 | 70.7% |
| Cyberpunk Age | smartgun_turret | balanced | 29 → 11 | 23.02 → 8.73 | 62.1% |
| Cyberpunk Age | hack_spire | rapid | 23 → 8 | 23.00 → 8.00 | 65.2% |
| Cyberpunk Age | plasma_bastion | heavy | 43 → 12 | 21.18 → 5.91 | 72.1% |
| Orbital Sci-Fi | ion_pod | balanced | 31 → 12 | 25.83 → 10.00 | 61.3% |
| Orbital Sci-Fi | plasma_lance_pylon | rapid | 24 → 8 | 25.26 → 8.42 | 66.7% |
| Orbital Sci-Fi | orbital_rail_turret | heavy | 46 → 13 | 23.00 → 6.50 | 71.7% |
| Cosmic Age | void_lance | balanced | 32 → 12 | 27.59 → 10.34 | 62.5% |
| Cosmic Age | starfall_battery | rapid | 25 → 8 | 27.47 → 8.79 | 68.0% |
| Cosmic Age | singularity_spire | heavy | 48 → 14 | 24.24 → 7.07 | 70.8% |

Range remains data-driven at the already-merged x4 multiplier in `balance.json`; this pass does not change range again. The issue's x8 observation predates that merged reduction.

## Heavy-choice army counterplay

| Era | Turrets | Army cost / turret cost | Army | Base damage before → after | Survivors before → after |
| --- | ---: | ---: | --- | ---: | ---: |
| Stone Age | 1 | 64 / 68 | 4 ({'melee': 3, 'ranged': 1}) | 0 → 0 | 0 → 0 |
| Stone Age | 2 | 130 / 136 | 6 ({'melee': 3, 'ranged': 2, 'siege': 1}) | 0 → 8 | 0 → 0 |
| Stone Age | 3 | 196 / 204 | 8 ({'melee': 3, 'ranged': 3, 'siege': 2}) | 0 → 200 | 0 → 0 |
| Arcane Empire | 1 | 134 / 178 | 2 ({'melee': 1, 'ranged': 1}) | 0 → 0 | 0 → 0 |
| Arcane Empire | 2 | 312 / 356 | 4 ({'melee': 2, 'ranged': 1, 'siege': 1}) | 0 → 525 | 0 → 0 |
| Arcane Empire | 3 | 508 / 534 | 6 ({'melee': 2, 'ranged': 2, 'siege': 2}) | 0 → 1391 | 0 → 0 |
| Orbital Sci-Fi | 1 | 244 / 288 | 2 ({'melee': 1, 'ranged': 1}) | 0 → 0 | 0 → 0 |
| Orbital Sci-Fi | 2 | 548 / 576 | 4 ({'melee': 2, 'ranged': 1, 'siege': 1}) | 0 → 111 | 0 → 0 |
| Orbital Sci-Fi | 3 | 792 / 864 | 6 ({'melee': 3, 'ranged': 2, 'siege': 1}) | 0 → 192 | 0 → 0 |
| Cosmic Age | 1 | 255 / 299 | 2 ({'melee': 1, 'ranged': 1}) | 0 → 0 | 0 → 0 |
| Cosmic Age | 2 | 572 / 598 | 4 ({'melee': 2, 'ranged': 1, 'siege': 1}) | 0 → 117 | 0 → 0 |
| Cosmic Age | 3 | 827 / 897 | 6 ({'melee': 3, 'ranged': 2, 'siege': 1}) | 0 → 192 | 0 → 0 |

A one-turret budget can field only a small early army, which may still be destroyed by turret plus base retaliation. Two- and three-turret equivalent-cost waves now deal base damage in every representative era.

## Full army versus heavy turrets, with base retaliation

| Era | Turrets | Base damage before → after | Survivors before → after |
| --- | ---: | ---: | ---: |
| Stone Age | 1 | 552 → 1360 | 0 → 2 |
| Stone Age | 2 | 92 → 1076 | 0 → 1 |
| Stone Age | 3 | 0 → 836 | 0 → 0 |
| Arcane Empire | 1 | 2973 → 2966 | 5 → 8 |
| Arcane Empire | 2 | 1952 → 2853 | 0 → 6 |
| Arcane Empire | 3 | 224 → 2804 | 0 → 4 |
| Orbital Sci-Fi | 1 | 3801 → 4547 | 1 → 7 |
| Orbital Sci-Fi | 2 | 48 → 5350 | 0 → 4 |
| Orbital Sci-Fi | 3 | 0 → 3470 | 0 → 2 |
| Cosmic Age | 1 | 3835 → 4809 | 0 → 8 |
| Cosmic Age | 2 | 50 → 5787 | 0 → 5 |
| Cosmic Age | 3 | 0 → 3416 | 0 → 2 |

## Three heavy turrets versus a full army, no base retaliation

This isolates the issue requirement that three indestructible turrets alone must not delete a full army. The army fields the population cap with a balanced role mix; this is deliberately not gold-limited.

| Era | Base damage before → after | Survivors before → after |
| --- | ---: | ---: |
| Stone Age | 52 → 1608 | 0 → 7 |
| Arcane Empire | 1342 → 3334 | 0 → 10 |
| Orbital Sci-Fi | 0 → 3976 | 0 → 4 |
| Cosmic Age | 0 → 4119 | 0 → 4 |

## Coordination

- #240: difficulty tiers, unit stats and mega-unit stats are unchanged. The late-era rows include the age 10–12 heavy/mega turret choices and the same equivalent-cost army method can be reused for mega duels.
- #241: mount anchors, shot origins and turret visuals are unchanged. Gameplay reach remains owned by `balance.json`, not mount geometry.
- Turret cost, health, projectile speed, slots and indestructibility are unchanged. Only turret damage is tuned in `structures.json`.
