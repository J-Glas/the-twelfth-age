# ART_BIBLE — Age Evolution

## Aesthetic
Original nostalgic early-2000s browser-game look:
- Hand-drawn 2D cartoon graphics, side view
- Strong, clean outlines (dark contour on every shape)
- Expressive silhouettes readable at small sizes
- Stylized proportions (slightly exaggerated heads/hands for readability)
- Simplified cel shading (1-2 shade steps per colour)
- Bright, saturated, readable palette
- Transparent sprite backgrounds
- NOT pixel art, NOT photorealism
- No imitation of any specific copyrighted character designs

## Team colours
- Player: blue, Enemy: orange (colorblind-friendly pair)
- Reinforced by shape/symbol markers so colour is never the only channel

## Characters
- Consistent proportions across all units of an age
- Feet on a shared ground line; side-view facing right by default
- Animations: sprite-sheet frame animation (idle / walk / attack / death),
  4-6 frames per cycle, assembled into sheets + JSON atlas + GIF preview

## Generation pipeline
All art is generated locally on the RTX 4060 Ti:
FLUX.2 Klein 4B (fp8, Apache-2.0) via ComfyUI + Sprite Forge (MIT),
cut out with BiRefNet (MIT), then post-processed (defringe, crop, align,
scale, sheet assembly) by pipelines/postprocess.py.

## Consistency rules
- One style prompt fragment for the whole project (see spriteforge.json `style`)
- Characters are created once as references; animations are reference edits
  ranked by CLIP likeness, so a character stays itself across frames
- Every asset approved by a human (or explicit check) before entering assets/approved
