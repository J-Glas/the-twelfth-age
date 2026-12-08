# DECISIONS — Age Evolution

| # | Decision | Rationale |
|---|---|---|
| D1 | Godot 4.7.2-stable, GDScript, Compatibility renderer | Mandatory stack; Compatibility exports to web and runs on the 8 GB / low-end targets |
| D2 | FLUX.2 Klein 4B fp8 (Apache-2.0) as the image model | Fits 8 GB VRAM (4.07 GB weights), commercially clean, purpose-supported by Sprite Forge's 8 GB tier |
| D3 | Sprite Forge (MIT) as generation front-end | Built-in cut-out (BiRefNet), defringe, crop, alignment, sprite sheets + atlases + GIF; CLI + MCP; Apache/MIT models only |
| D4 | Sprite-sheet frame animation (not skeletal) for Phase 01 | Best consistency + automation for 2D cartoon units; skeletal evaluated for later phases |
| D5 | Blue vs orange teams + shape markers | Colorblind-friendly differentiation per art direction |
| D6 | Project-local MCP config (.vibe/mcp.json) for Sprite Forge; CLI as fallback | Keeps all config inside the project; no global MCP registration |
| D7 | All tools under tools/, venvs inside tools/, models not committed | Strict isolation; reproducible via docs/DEPENDENCIES.md |
| D8 | Data-driven JSON for all game content | Fast iteration, testability, modding |
| D9 | assets/generated is git-ignored; only approved assets are committed | Keeps repo small; weights never committed |
| D10 | ComfyUI bound to 127.0.0.1 only | Strict system isolation requirement |
| D11 | ComfyUI runs on project-local CPython 3.12.16 + torch 2.9.1+cu128 (not system Python 3.15 / cu130) | torch 2.14.x+cu130 access-violation crash in FLUX text encoder on driver 621.47; 3.12+cu128 is stable and verified end-to-end |
| D12 | kornia installed (prebuilt wheels, cp312); spandrel/PyOpenGL/comfy-angle skipped | kornia needed for ComfyUI's ImageScaleToTotalPixels node used by Sprite Forge graphs; the others are unused optional extras whose native builds fail without Rust |
| D13 | Style is defined by versioned project presets in `spriteforge_styles/ae_*.json`, not by one string in `spriteforge.json` | Three concurrent directions must stay reproducible and reviewable; a project preset overrides Sprite Forge's own, and the JSON is the complete record of wording plus parameters |
| D14 | Side views are produced with the `turnaround` profile (`directions=4, mirror=true`), not by asking text-to-image for a side view | Three rounds of prompt-only attempts kept collapsing into three-quarter poses; an edit of the saved reference reliably rotates the character, at two edits per candidate |
| D15 | Frame normalisation uses one common scale plus a lower-body-centroid pivot | Per-frame scaling destroys the walk's vertical bob, and bbox centring lets a raised club drag the body off the pivot; the body centroid keeps feet and torso stable |
| D16 | Frame animation stays the primary technique; the Skeleton2D rig is kept for variants | Measured, not assumed: the rig shows thin contours, visible joints and detached silhouette pieces (11 % detached mass, 0.42 dark-boundary share vs 0.999 for frames), while frame animation passes both |
| D17 | Quality gates live in `tests/phase02_gates.py`; the highest verdict is CANDIDATE | Phase 01 "passed" validation while looking wrong. Gates measure pixels, facing consistency and cost, but the look is decided by a human in `reports/human_acceptance.json`; no script may approve |
| D18 | Team identity is colour (blue/orange) plus a shape badge (triangle/square), applied to leather only | Colour alone excludes colour-blind players; tinting the whole sprite destroys the cel shading, so only the cloth hue is replaced and the shading value is preserved |
| D19 | Generated body parts may be repaired programmatically, but only for props (stray face dots) | The model paints pupils on weapons and cloth; the repair is limited to small interior dark blobs on a prop, because on a face the same filter would erase legitimate eyes and brows |
