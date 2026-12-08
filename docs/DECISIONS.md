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
