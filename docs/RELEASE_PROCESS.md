# RELEASE_PROCESS - The Twelfth Age

What a release is, what it may contain, and what must never reach a player build.
Nothing in this document has been executed as a release yet: the project has no
shippable build, and this is the procedure that will be used when it does.

## 1. What ships, what does not

The Godot project lives in `game/`. Export only that directory. Never export from
the repository root, because the root contains production infrastructure.

| Never in a release package | Why |
|---|---|
| `tools/` | 26 GB of ComfyUI, Sprite Forge, Godot editor, uv, CPython and venvs - third-party code with its own licences |
| `tools/comfyui/models/*` | ~11 GB of model weights, never redistributed |
| `assets/generated/` | raw candidate output, not curated |
| `pipelines/`, `scripts/`, `tests/` | production infrastructure and prompts; part of the commercial asset pipeline |
| `reports/` | internal QA evidence, gate numbers, acceptance records |
| `docs/` | internal design and decision log |
| `.vibe/`, `.git/`, `*.godot` caches | local configuration and editor state |

The export preset must therefore point at the `game/` project only and use an
`exclude_filter` for anything development-only that lives inside it
(`game/.godot/`, `game/export/`, test scenes).

## 2. Versioning

- Semantic versioning on the game (`MAJOR.MINOR.PATCH`), tagged `vMAJOR.MINOR.PATCH`
  in Git, annotated, on `master`.
- `CHANGELOG.md` follows Keep a Changelog; one entry per release, written from the
  commit log at tag time, not per commit.
- Saves and data files carry a `format_version` (already the convention in
  `units/`, `pipelines/` and `game/data/`). A release that changes a data format
  bumps it and ships a migration.

## 3. Steps

1. `git status` clean; `master` equals the intended commit.
2. Full gate run: `tests/phase03_qa.py`, `tests/phase03_anatomy.py`,
   `tests/validate_assets.py` - all green or explicitly documented as not verified.
3. Human acceptance: every shipped asset is `ACCEPTED` in
   `reports/human_acceptance_phase03.json` / `human_acceptance.json`. A
   `REVISED_PENDING_REVIEW` or `PENDING` unit does not ship.
4. Godot import + headless smoke: `godot --path game --headless --import`, then the
   preview scene.
5. Export with the release preset into `game/export/` (git-ignored).
6. Inspect the package: no `tools/`, no weights, no `.env`, no credentials, no
   internal docs, no `.git`. List the archive and check the file count against the
   expected content.
7. Record the artefact's SHA256, the commit hash and the Godot version in the
   release notes.
8. Tag, push the tag deliberately (one ref, never all refs).

## 4. Licensing and disclosure at release time

- `docs/LICENSES.md` is the inventory: third-party code (Godot MIT, ComfyUI GPL-3.0,
  Sprite Forge MIT, Python libs BSD/HPND/Apache-2.0) and AI model weights
  (Apache-2.0 / MIT only). Godot's MIT notice and the licence texts of any
  redistributed third-party code belong in the package.
- The Twelfth Age's first-party source, design, data, and original assets are
  licensed under the MIT License; keep `LICENSE` and the third-party notices
  with source and binary distributions.
- **Generated assets:** all artwork is original output of locally run Apache-2.0 and
  MIT models plus human curation. Storefronts may require disclosure of
  AI-generated content; that is a store-policy obligation, not a licence
  restriction. Check the current policy of each storefront at submission time and
  record the date of that check - do not assume last year's wording.
- Do not state commercial rights that are not backed by a licence text in this
  repository. Open questions (e.g. whether a specific model build's terms changed)
  are escalated to the owner, not decided in this document.
- The current music and sound effects are original deterministic synthesis from
  oscillators and seeded noise. Any third-party audio added later must be
  cleared and recorded before it ships.

## 5. Do not

- Publish a release, enable GitHub Pages, or push a tag without the owner asking for
  it.
- Ship a build that contains production tooling or model weights.
- Ship an asset that a human has not accepted.
- Rewrite history or force-push to make a release tag fit.
