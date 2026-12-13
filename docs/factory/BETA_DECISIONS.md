# Beta Decisions (Owner Locked — Overrides Prior Specs)

Where any detail is unspecified, match **Age of War 1**.

## Visual Parity (Top Priority)
- **Pixel Art Everywhere**: Crisp 32x32+ / 48x48+ CC0 or free commercial pixel-art sprite sheets (Hammerwatch / Kingdom Two Crowns craft). Use `NEAREST` filtering on all sprites, backgrounds, and UI.
- **Units**: 9 distinct silhouettes (`Melee`, `Ranged`, `Heavy` x 3 eras). `Heavy` units are visibly larger than `Melee`/`Ranged`. Strong Blue vs. Orange team contrast.
- **Ground Line**: Remove the full-width horizontal line (`_art_line` in `game/scripts/battlefield_background.gd`). Keep clean ground alignment.
- **Backgrounds**: Convert or regenerate all 3 era backgrounds into crisp pixel art matching unit density and palette.
- **Bases & Turrets**: Mount turrets directly onto stacked slots on the home base tower, not in front of the base. Distinct base visuals and damage states per era.
- **Era Special VFX**: Replace `Polygon2D` shards with crisp pixel-art sprite/particle effects (meteor/volley style).
- **Pixel HUD & Cards**: Rebuild HUD with pixel-art 9-slice frames and per-era pixel themes. Unit cards show clickable icon + gold price only (optional concise hover tooltip; no long text names).

## Gameplay, Controls & Difficulty
- **Match Pace**: 10–15 minutes on default difficulty. Fast Age of War 1 era pace across `Mythic Dawn`, `Arcane Empire`, `Orbital Sci-Fi`.
- **Era Advance**: XP only for Era Advance; Gold only for units and turrets. Clear previous-era units on Era Advance so only current-era units train and exist.
- **Counters & Power**: 20–30% soft role counters inside an era; large cross-era power jumps.
- **Queue & Turrets**: Max 5 queued units with 100% gold refund on cancel. Turrets are central to gameplay. Each era offers exactly 3 turret choices (issue #170); built turrets stay standing across an era advance, only the purchasable selection is replaced. Queued old-era orders refund in full on advance.
- **Era Specials**: Randomized hit zones across the lane, devastating to enemy units only (no base damage), weak against the next era.
- **Anti-Stalemate**: Automatically double gold production past 15 minutes (900 s).
- **Combat Juice**: Hit flash, floating gold/XP popups, base hit shake, death animation, projectile trails, enemy Era Special telegraph.
- **Controls**: 100% mouse-playable (edge-pan/drag + clicks) plus `A/D`/Arrows camera pan, `1/2/3` units, `Q/E` turret actions, `Space` Era Special, `R` Era Advance, `Esc` Pause.
- **Difficulty**: 5 tiers (`Initiate` to `Grandmaster`), default Tier 3 (`Veteran`). Tiers 4–5 punish single-unit spam.

## Release Scope & Canonical Pointers
- **Settings**: Master volume slider, Mute toggle, Fullscreen toggle, saved locally.
- **End Screen**: Time played, Era reached, Difficulty, Units killed + `Restart` and `Main Menu`.
- **Distribution**: Windows `.zip` on itch.io (`The Twelfth Age - Open Beta v0.1`). No in-game survey (Google Form link on itch.io page).
- **Hard Cuts**: No Endless Mode, no 4th era, no mid-match save/load, no achievements, no Steam build, no extra languages.
- **Canonical Data**: `game/data/balance.json`, `game/data/units.json`, `game/data/ages.json`, `game/data/specials.json`, `game/data/structures.json`, `assets/packs/LICENSES.json`.
