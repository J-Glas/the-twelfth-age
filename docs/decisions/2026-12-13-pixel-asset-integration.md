# Decision: the pixel package enters the game through the sanctioned sync

- **Date:** 2026-12-13
- **Decided by:** engineering (agent, issue #3), within the art direction the owner
  locked on 2026-12-12 (`docs/decisions/2026-12-12-pixel-art.md`)
- **Status:** Implemented. Nothing here approves art: every staged cycle and structure
  is `PROVISIONAL`, and approval stays a human edit in
  `reports/human_acceptance_phase03.json`.

## Context

Pixel art is the binding art direction, but the only pixel-asset production lives in
`J-Glas/age-evolution-art` (`pixel/`): three generators, two manifests, no PNG. The
game still drew the delivered 256 px cartoon sheets. Issue #3 asks for the package in
the game, and the package's roster (14 units over five age names) is not the game's
(9 art sheets over three eras).

## Decisions

### 1. A staging phase, not a hand copy

`pipelines/phase11_pixel_assets.py` reads the generated package, slices the sheets into
the frame layout the loader already uses and stages two trees:

- `assets/phase11_units/<art sheet>/<cycle>/teams/<team>/<cycle>_NN.png`
- `assets/phase11/structures/…` plus `phase11_manifest.json`

`scripts/sync_game_assets.py` copies them, and remains the only path into `game/`
(D50). No PNG is copied by hand, and nothing from the art repository is executed here.

### 2. The roster borrow is declared, not guessed

The package's unit ids are mapped onto the nine art sheets in one table in the staging
script (`ROSTER`), recorded in `assets/phase11_units/phase11_units_manifest.json` and
reported in the pull request:

| art sheet | package unit | why |
| --- | --- | --- |
| `mythic_melee` | `prehistoric_melee` | Stone Age body for the Mythic Dawn front line |
| `mythic_ranged` | `prehistoric_ranged` | Stone Age ranged body |
| `mythic_siege` | `classical_shieldbearer` | the package has no Stone Age heavy; `mythic_dawn` already borrows Classical environment art (`ArtLibrary.ERA_ART`) |
| `arcane_melee` | `medieval_armored` | Medieval body |
| `arcane_ranged` | `medieval_archer` | Medieval body |
| `arcane_siege` | `medieval_knight` | the bulky Medieval body |
| `orbital_melee` | `futuristic_scout` | Futuristic body with a blade |
| `orbital_ranged` | `industrial_rifle` | **borrowed across ages**: the package ships no futuristic ranged unit |
| `orbital_siege` | `futuristic_heavy` | the bulky Futuristic body |

Two package units stay unused (`classical_slinger`, `medieval_crossbow`). Which borrow
is right is an art decision; the table is one edit and one restage away from a change.

### 3. Structures are trimmed to their ink, then filed under era ids

The package draws bases on a 128x128 canvas with the feet on row 121 and turrets on a
64x96 canvas with the foot on row 89. `battle.gd` pins a structure's last canvas row to
the ground line, and `pipelines/ae_structure_contract.py` requires the visible drawing
to fill at least 90 % of the footprint `visuals.json` declares. A padded canvas is a
building sunk into the field, so the staging pass trims each kind to one top row and one
ground row for every take, crops each take to its ink and centres it, and keeps a turret
sheet at its 64 px frame pitch. The footprint each era now needs is measured by the same
pass and written into `game/data/visuals.json` as the era's `base` and `turret` width and
height, at twice the trimmed canvas so every art pixel is drawn as two window pixels
(integer upscale only).

The package's `battlefield/` plates are **not** staged: the plates the game draws are the
1280 px pixel-gridded era plates from `pipelines/phase09_pixel.py` (task T-003), and
swapping the composition is an art decision, not a mechanical one.

### 4. Four base damage states, both teams

`visuals.json` gains a fourth threshold (`<= 0.15` → `destroyed`), and `ArtLibrary`
maps each state to the richest take a delivery ships:

| state | take | falls back to |
| --- | --- | --- |
| `sound` | intact | – |
| `scored` | `_damaged` | intact |
| `broken` | `_severe` | `_damaged`, intact |
| `destroyed` | `_destroyed` | `_severe`, `_damaged`, intact |

The enemy side asks for the `_orange` take first, because the package draws the diamond
badge into the art (ART_BIBLE section 8). A delivery with two takes keeps working.

### 5. Turrets are drawn from their four-frame sheet

A turret delivered as a sheet is drawn with `hframes = 4` and the frame follows the
weapon: `idle` with no target, `aim` while one is held, `fire` on the shot, `recoil`
while the weapon comes back up. The frame is presentation only - `_fire` still decides
what happens - and the sheet is trimmed by rows so the four frames keep their pitch.

### 6. The unit cell decides the scale

`battle.gd` scaled every unit by `_unit_height / 256`, which is the delivered cell size.
The pixel cells are 64 px, so the pixel art drew a quarter of its size. The sprite now
measures its cell and its feet row once per sheet (`battle.cell_geometry`) and scales by
the cell, so a 256 px delivery behaves exactly as before. `unit_display_height` moves
from 108 to 128 px (two whole pixels per art pixel) for the same reason.

### 7. Import settings are explicit

`game/project.godot` gains an `[importer_defaults]` texture block: lossless, no mipmaps,
no 3D detection, no alpha-border fix. `game/.godot/` is not committed, so a clean
checkout imports every PNG for the first time - this is where "Nearest, no mipmaps" has
to be stated, not in a per-file `.import` file nobody can read in a diff.

## Known gaps recorded by this decision

- The package's unit manifest (`pixel/manifest.json`) does **not** reproduce with the
  pinned toolchain: all 48 files disagree, while `environment_manifest.json` agrees file
  for file. The frames were therefore staged against their measured structure, the
  disagreement is recorded in `assets/phase11_units/phase11_units_manifest.json`, and
  `--require-package-hashes` turns it into a refusal once the package is regenerated.
- `REQ-C04`'s face-brightness rule cannot read the pixel frames (no lit face region in
  the head band). The smoke suite now scopes that rule to the delivery it was written
  for and asserts the package's declared facing instead; the gap is printed as
  `NOT VERIFIED` in the run output.
- Turret slot placement is unchanged rule data. The new base is wider and lower than the
  delivered tower, so the mounted slots read differently; re-tuning the mount is
  follow-up work on the art, not on the import.
