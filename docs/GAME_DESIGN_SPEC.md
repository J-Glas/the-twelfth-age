# The Twelfth Age — Prototype Game Design & Technical Spec (v1.0)

## 1. Architecture & Consolidation Rules
- **Repository:** `C:\Users\jensg\agentic-coding\age-evolution` (`master`).
- **Execution Model:** **Mistral Vibe is the sole code integrator.** OpenCode, Codex, Devin, and background multi-agent loops are stopped/retired for this repo.
- **Art Pipeline:** Detailed Pixel Art produced in `age-evolution-art` (or Pixel-Art pipeline), verified via frame/alpha/facing checks before import.
- **Visual Definition of Done:** No task is `DONE` without a real rendered Windows screenshot/frame check verifying layout, sprite facing, and zero HUD-over-lane overlap.

## 2. Era & Roster Matrix (Prototype: 3 Eras × 3 Roles)

| Era | Theme | Melee (Frontline) | Ranged (Support) | Heavy (Tank/Breaker) | Turret | Era Special (Cooldown) |
| --- | --- | --- | --- | --- | --- | --- |
| **1. Mythic Dawn** | Ancient Gods & Beasts | Hoplite / Temple Guard | Sun Archer / Slinger | Minotaur / Stone Golem | Olympus Ballista | **Wrath of the Sky** (Lightning/Meteor barrage) |
| **2. Arcane Empire** | Mythic Alchemy & Siege | Aegis Paladin | Arcane Alchemist | War Automaton / Chimera | Sunfire Obelisk | **Solar Cataclysm** (Focused beam/firestorm) |
| **3. Orbital Sci-Fi** | Cyberpunk / Starfleet | Plasma Blade Trooper | Railgun Marksman | Cyber-Colossus Mech | Ion Defense Pod | **Orbital Strike** (Satellite laser + EMP) |

## 3. Core Systems & Formulas
- **Battlefield:** Scrolling 2D lane (width ~2400–3200 px), camera pan via mouse edge / A-D / Left-Right arrows + mini-overview click. Friendly units queue behind allies without stacking; ranged units fire over frontline allies.
- **Economy:** Passive income + kill bounty (Gold + XP). Era advance requires an XP threshold and no Gold (owner decision in `docs/factory/BETA_DECISIONS.md`: "XP only for Era Advance; Gold only for units and turrets"); advancing upgrades base visuals, raises the base HP pool, and unlocks next-era units/turrets/special.
- **Training Queue:** Up to 5 queued units; clicking a queued icon cancels and refunds 100% Gold.
- **Difficulty Ladder (5 Tiers):**
  1. **Initiate:** Passive AI, slow economy, forgiving timings.
  2. **Soldier:** Balanced unit mix, occasional turret.
  3. **Veteran:** Builds counters, uses turrets and era specials.
  4. **Tactician (Hard):** Optimizes Gold/XP curve, saves for counter-waves, times era advances and specials to punish overextension.
  5. **Grandmaster (Unforgiving):** Full economy/counter/special mastery; requires deliberate counter-composition, queue timing, and defensive turret/special play to beat.

## 4. Minimalist AoW1-Style HUD Layout
- **Top Left:** Gold & XP counters + Era progress bar.
- **Top Right:** Era-Special button (with cooldown fill), Speed (1x/2x), Pause/Settings icon buttons.
- **Bottom Bar (Compact):** Unit recruit icons (3), Turret build/sell icons, Era Advance button, Training Queue slots (5), and a fixed 1-line hover tooltip inside the HUD frame (never over the battlefield).
- **Unit Overhead:** Sleek compact HP bar only when damaged (<100% HP). Ground contact shadow strictly beneath feet.