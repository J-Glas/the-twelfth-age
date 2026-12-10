# `assets/packs/` — outside art, and the rules it has to meet

This directory is the intake for art this repository does not draw. It has two sources, and
that is the whole of "Hybrid Option C":

| Source | Supplies | Produced where |
|---|---|---|
| **ComfyUI plates and structures** | battlefield plates (`field_*`), mid layers (`mid_*`), ground tiles (`ground_*`), scenery props, base and turret sprites | local ComfyUI (FLUX.2 Klein 4B fp8), owner-generated |
| **Curated CC0 unit sheets** | unit animation cycles per era, plus portraits and role icons | external packs under a licence this repository may use |

Nothing here is read by the game directly. A pack is validated
(`scripts/validate_asset_packs.py`), then synced into `game/assets/` by
`scripts/sync_game_assets.py`, which is the only path from outside art into the build. If a
pack fails the gate it does not reach the game, and the gate names the file and the reason.

```bash
tools/venv/Scripts/python.exe scripts/validate_asset_packs.py       # the gate
tools/venv/Scripts/python.exe scripts/validate_asset_packs.py --self-test   # proof the gate moves
```

---

## 1. Layout of a pack

One directory per pack, named for its source and content. Everything the gate reads lives
below it:

```
assets/packs/<pack-id>/
  pack.json                       # required; the contract, validated below
  plates/
    field_<era>.png               # 2560x720 whole-lane plate, or 1280x720 one-window plate
    mid_<era>.png                 # 1280x224  mid layer, crop starting at row 340 of the frame
    ground_<era>.png              # 512x140   ground tile, repeated along the lane
    scenery_<era>_prop.png        # 192x192   scatter prop
  structures/
    base_<era>.png                # declared canvas, standing on its bottom row
    turret_<era>.png              # declared canvas, standing on its bottom row
    base_<era>_damaged.png        # optional worn variant, same canvas
  units/
    <unit_id>/<cycle>/<team>/<cycle>_NN.png     # 256x256, cycles: idle walk attack hit death
  ui/
    portraits/<unit_id>.png       # 64x64
    icons/icon_<role>.png         # 32x32   (role: melee, ranged, siege)
```

`<era>` is the era id from `game/data/ages.json`: `mythic_dawn`, `arcane_empire`,
`orbital`. `<team>` is `blue` or `orange`. Both teams ship; the game does not recolour for
you.

### `pack.json`

```json
{
  "id": "comfy-plates-mythic-dawn",
  "kind": "plates",
  "source": "ComfyUI FLUX.2 Klein 4B fp8, local, 2026-12",
  "licence": "Apache-2.0",
  "facing": "not-applicable",
  "canvas": [2560, 720],
  "anchor": { "x": "centre", "y": "bottom" },
  "notes": "three candidate plates; the third is the one kept"
}
```

* `kind` — `plates` | `structures` | `units`. It decides which rules below apply.
* `source` — where the art came from. It may not be empty: art without a provenance is art
  nobody can licence or replace.
* `licence` — one of `CC0-1.0`, `CC-BY-4.0`, `Apache-2.0`, `MIT`, `public-domain`. Anything
  else blocks. A licence that is not in this list has to be added here deliberately, with a
  reading of it, not typed into a manifest.
* `facing` — `right` for structures and units, `right` or `not-applicable` for plates.
  `left` blocks. See §3.
* `canvas` / `anchor` — see §2. The anchor is `{ "x": "centre", "y": "bottom" }` for
  everything that stands on the ground, which is everything except plates.

---

## 2. Canvas dimensions and anchor points — exact numbers

These are not preferences. They are what the renderer, the collision radii and the UI slots
already assume, and the gate compares against them as integers.

| Art | Canvas (px) | Anchor | Where the number comes from |
|---|---|---|---|
| Battlefield plate, whole lane | **2560 × 720** | full bleed, no anchor | lane width in `balance.json` → `battlefield.width` |
| Battlefield plate, one window | **1280 × 720** | full bleed | `project.godot` viewport |
| Mid layer | **1280 × 224** | **top edge = row 340 of the field frame** | `battlefield_background.gd` → `MID_CROP_TOP`, `MID_BAND_HEIGHT` |
| Ground tile | **512 × 140** | repeated, tile origin on the ground line | `ground_y = 580` in `balance.json` |
| Scenery prop | **192 × 192** | bottom-centre on the ground line | delivered `scenery_*_prop.png` |
| Base structure | as declared in `pack.json` (delivered art: 160 × 224 draw box) | **bottom row, horizontally centred** | `game/data/visuals.json` → `eras.<era>.base` |
| Turret structure | as declared in `pack.json` (delivered art: 72 × 112) | **bottom row, horizontally centred**, muzzle at `(0.0, -0.66)` of the box | `game/data/visuals.json` → `eras.<era>.turret` |
| Unit frame | **256 × 256** | **feet on the last painted row (row 254 of the canvas)**; body centred on column 128 ± 48 px; drawn height 80–232 px | measured over all 576 delivered frames |
| Unit portrait | **64 × 64** | full bleed, face in the upper centre | `assets/ui/portraits/` |
| Role icon | **32 × 32** | full bleed, 2 px ink margin | `assets/ui/icons/` |

Rules that follow from the table:

1. **A canvas is exact.** A frame at 512 × 512 is the same sprite at another scale, and it is
   blocked rather than resized. Nothing in this pipeline resamples art; the game draws it
   nearest-neighbour at integer sizes.
2. **Padding under the feet is a defect.** The unit's feet are the anchor: the last painted
   row of the canvas. One row of difference is tolerated, two rows or more block, because a
   figure with padding under it floats above the ground line the collision radius measures
   from.
3. **The body is centred, the weapon is not.** A spear held forward drags the silhouette's
   bounding box off-centre; the delivered roster ranges from column 100.5 to 169.5. That is
   inside tolerance. A sheet centred on column 40 or 200 is a crop, not a drawing.
4. **Structures stand on their bottom row.** The renderer places a structure by its bottom
   edge; a structure exported with a transparent margin under it sinks into the ground.

---

## 3. Facing: right-facing, every time

The game has one convention and no exceptions: **every unit sheet is drawn facing RIGHT.** The
player's side is then drawn as-is and the enemy's side is mirrored at runtime
(`Battle.flip_for`). A sheet drawn facing left is a moonwalking army on the enemy side, which
this repository has already shipped once (`ART_BIBLE` §1: "`walk_right` that walks left").

So a pack declares `"facing": "right"` and the gate corroborates the declaration against the
pixels with the same measurement the game's own suite uses
(`scene_smoke.gd::_face_bias`, ported as `validate_asset_packs.py::face_bias`): the bright
region of the head — eye and lit side of the face — sits on the side the drawing looks
towards. A silhouette-centroid rule is **not** used; it was measured wrong eight times out of
twelve, because a club behind a hip and a spear held forward drag a centroid in opposite
directions.

What the gate does with it:

* the whole pack's mean bias is **≤ −0.05** → the pack reads as facing left while it declares
  right → **blocked**, with the mean printed.
* the mean is within ±0.05 → the measurement could not read this sheet → **reported**, the
  declaration stands, and a person looks at the sheet. Not silently passed.

**Stated limitation, because it is real:** the delivered roster's twelve idle sheets average
**+0.283** and their mirror images average **−0.283**, so the rule catches mirrored art at the
pack level — `--self-test` prints exactly how much of the roster it covers (11 of 12; the
rifle-carrying unit reads the wrong way because the weapon dominates its head band). A pack
whose art is mirrored *and* whose own face reads the other way cannot be distinguished from a
right-facing one by any pixel rule this project has. That case is why the declaration is
required and why the visual check is still a human step (`ART_BIBLE` §5: "facing direction is
a human check").

---

## 4. Team palette: Blue versus Orange

Two sides, two colours, fixed for the life of the project. They are never swapped, never
re-tinted by an era theme, and never the only channel that carries the information.

| Channel | Player (Blue) | Enemy (Orange) |
|---|---|---|
| Sprite team tint (leather and straps only) | **`#2e6cd6`** | **`#e27422`** |
| UI accent (bars, badges, focus) | **`#6BA3FF`** | **`#FFA852`** |
| Shape badge beside the name | **square / shield** | **triangle / chevron** |

Rules a pack has to respect:

1. **Ship both teams.** `units/<unit>/<cycle>/blue/` and `.../orange/` both exist, with the
   same frame count and the same canvas. The gate blocks a unit that has one and not the
   other, because the game would otherwise fall back to another source mid-animation.
2. **Tint only the leather, keep the value.** The team hue replaces the material's hue and
   preserves its brightness, so the two-step cel shading survives the recolour. Painting a
   whole figure in team blue destroys the contour and the shading both.
3. **Nothing gameplay-critical is carried by hue.** Team identity is also a shape and a word
   (`YOU` / `ENEMY`, square / triangle), so a player who cannot separate the two hues still
   reads the field.
4. **Era themes do not touch team colours.** The three era themes (`mythic_dawn` stone and
   bronze, `arcane_empire` iron and arcane gold, `orbital` slate and cyan) re-dress panels,
   borders and accents. Blue and orange stay exactly as they are.

---

## 5. Drawing rules the gate cannot check and a person must

Carried over from `docs/ART_BIBLE.md`, restated here because external art does not read that
file:

* **Side view, facing right, one shared ground line.** No front-on or three-quarter poses.
* **One ink contour, near-black brown `#2a2018`, constant width.** No coloured outlines, no
  double lines, no grey fringe from a smooth resize.
* **Flat two-step cel shading.** No gradients, no airbrush, no specular highlights, no
  photographic texture.
* **Pixel art or hard-edged art only.** Nearest-neighbour, integer scale, no anti-aliasing
  on edges. A blurred edge is a different art style next to a 32 px sprite.
* **No text in art.** No watermarks, no labels, no numbers baked into a plate.
* **No frame guides in the pixels.** The delivered sheets arrived with a team disc and a
  ground guide drawn in; `pipelines/clean_unit_frames.py` had to strip them. A pack that
  ships guides is rejected in review even when every dimension above is right.
* **Nothing copyrighted.** CC0 / public domain / the licences listed in §1, recorded in
  `docs/LICENSES.md` before the art is committed.

---

## 6. What the gate blocks, in one list

| Blocked | Why |
|---|---|
| no `pack.json`, no `source`, no `licence`, unknown `kind` | art nobody can license or place |
| `licence` outside the allowed list | a licence this repository has not read |
| `facing` other than `right` (`left`, missing, misspelled) | the mirror convention in §3 |
| a unit frame not 256 × 256 | the same sprite at another scale |
| feet not on row 254 (±1) | padding under the feet floats the figure |
| body centre more than 48 px off column 128 | a crop, not a drawing |
| drawn height outside 80–232 px | a sprite at another scale |
| a structure not standing on its bottom row, or off-centre by more than 2 px | it would sink into the ground |
| a plate, mid layer or ground tile at the wrong canvas | a stretched plate |
| a unit missing a cycle or a team | half an animation |
| a portrait not 64 × 64, a role icon not 32 × 32 | the card slot crops it |
| a pack whose art reads as facing left against a `right` declaration | §3 |

Warnings never stop an import: they are the facing measurement saying it could not read a
sheet, and they are there to be read by a person rather than resolved by a threshold.

---

## 7. How the era packs in this directory are made

The six packs `era_<era>_plates` and `era_<era>_structures` are generated locally, not
downloaded, and the chain is three files and three commands:

| Step | What it does | File |
|---|---|---|
| draw | ComfyUI runs the pinned workflow with the job's prompt, seed and size | `pipelines/comfyui/era_art_workflow.json`, `pipelines/comfyui/jobs_era_art.json`, `scripts/generate_era_art.py` |
| conform | regrid, lock the era palette, exact canvas and anchor, integer scaling, binary alpha, ground line | `assets/packs/palettes.json`, `scripts/compose_era_packs.py` |
| admit | the gate below, then the sync that copies into `game/assets/` | `scripts/validate_asset_packs.py`, `scripts/sync_game_assets.py` |

```bash
tools/venv/Scripts/python.exe scripts/generate_era_art.py       # 12 jobs, ~4 minutes on a 4060 Ti
tools/venv/Scripts/python.exe scripts/compose_era_packs.py
tools/venv/Scripts/python.exe scripts/validate_asset_packs.py
tools/venv/Scripts/python.exe scripts/sync_game_assets.py
```

Two consequences worth knowing before adding a pack by hand:

* **A plate is not regridded.** It is drawn at 1280x720 and only its palette is locked, because
  the window and the plate are the same size: a 320 px grid behind a 1280 px interface read as
  a different game, and the engine's drawn midground made the mismatch obvious. An era whose
  plate comes from a pack draws no mid layer at all (`ArtLibrary.mid_layer`), because the plate
  carries its own horizon.
* **A structure fills its declared box.** The box is per era (`game/data/visuals.json`:
  160x224 / 168x236 / 172x244 for bases, 72x112 / 66x118 / 92x122 for turrets), the art is
  regridded to that box's height, and any width overhang is cropped symmetrically. A pack that
  ships a landscape-shaped fort would otherwise draw 30 % short of its own declared height,
  which the smoke suite measures.

`assets/packs/LICENSES.json` is the licence registry for everything in here, and
`THIRD_PARTY_NOTICES.md` at the repository root is generated from it by
`scripts/generate_third_party_notices.py` - never edited by hand.
