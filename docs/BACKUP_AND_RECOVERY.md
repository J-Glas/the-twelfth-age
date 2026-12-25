# BACKUP AND RECOVERY — The Twelfth Age

Three copies exist, on three different failure domains. None of them is on the same
disk as the working checkout, and only one of them is off the machine.

| Copy | Where | What it holds | Verified |
|---|---|---|---|
| Git remote | `github.com/J-Glas/the-twelfth-age` (private) | full history, 1877 files, 70 MB of content | clone from the remote, HEAD matches local, Godot headless boot, 2026-12-09 |
| Git bundle | newest file in the legacy `D:\AgeEvolution-Backups\bundles\` directory — new bundles are named `the-twelfth-age-<timestamp>-<commit>.bundle` | full history in one file, independent of GitHub | `git bundle verify` + restore clone identical to source, 2026-12-09 |
| Working checkout | `C:\Users\jensg\agentic-coding\the-twelfth-age` | everything, including what Git excludes | n/a |

`D:` is a second local volume, not a second machine. **The bundle is not off-site
disaster recovery** — a fire or a stolen PC takes it with the checkout. GitHub is the
only copy that leaves the building.

## What is not in any of those copies, and what that costs

| Data | Size | Recoverable? |
|---|---|---|
| `assets/generated/` — raw generation output | 468 MB | yes, by re-running the pipeline from committed declarations (seeds, prompts, parameters, keep clauses). Same process, not guaranteed identical pixels on different hardware |
| `tools/` — ComfyUI, Sprite Forge, Godot, uv, CPython, venvs | 26 GB | yes, `scripts/bootstrap.ps1 -Step all` from the pins in `docs/DEPENDENCIES.md` |
| model weights | 17.3 GB | yes, `forge.py setup`; fingerprints in `docs/MODEL_MANIFEST.md` |
| CLIP ViT-B/32 | — | yes, re-downloaded on demand into the user HuggingFace cache |
| `.vibe/mcp.json` | < 1 KB | recreate from the snippet in `docs/REPRODUCIBILITY.md` |

So the only data that is *not* recoverable is data that is *reconstructible*. The
combination that would actually hurt is: a lost checkout **and** an unchanged pipeline
that no longer reproduces the reviewed frames because a model or a library changed.
The committed refined assets in `assets/phase0x/` are the record of what was
reviewed, which is why they are in Git.

If you want the raw candidates preserved as-is (e.g. as training data or for a
before/after audit), they need a backup outside `C:` — see the Kopia section.

## Kopia — status and what the owner still has to do

Found on this machine: **KopiaUI 0.23.1** (`%LOCALAPPDATA%\Programs\KopiaUI`) with an
existing repository under `D:\Kopia-Backups`, plus the Kopia CLI at
`%LOCALAPPDATA%\Programs\KopiaUI\resources\server\kopia.exe`.

This run did **not** create a Kopia snapshot:

```
kopia repository status  ->  open repository: repository is not connected
```

The KopiaUI-managed repository password lives in the KopiaUI keyring, and connecting
the CLI would mean handling that credential. The correct move was to stop rather than
touch the owner's existing repository configuration.

To add the project (owner action, KopiaUI):

1. KopiaUI → **Snapshot** → **New Snapshot Source**.
2. Path `C:\Users\jensg\agentic-coding\the-twelfth-age`.
3. Exclusions — the toolchain is 26 GB and rebuildable, the raw output is 468 MB and
   reconstructible:
   - `tools` (ComfyUI, Sprite Forge, Godot, uv, CPython, venvs, model weights)
   - `assets/generated` (keep if you want the raw candidates; drop if not)
   - `.git/objects` is not excludable per subdirectory reliably — snapshotting the
     whole repository including `.git` is fine at 112 MB
4. Schedule: daily, with a weekly retention policy that matches the rest of the repo.
5. Verify once with **Snapshot → Verify**.

The Kopia repository is on `D:` — the same machine. For a genuine off-site copy, point
a second Kopia repository at an external disk or an off-site target. Any paid storage
target is an owner decision, not an agent decision.

## Recovery procedures

### A. Restore from GitHub (normal case)

```bash
git clone https://github.com/J-Glas/the-twelfth-age.git
cd the-twelfth-age
powershell -ExecutionPolicy Bypass -File scripts/bootstrap.ps1 -Step all   # toolchain + weights
bash scripts/start_comfyui.sh
tools/venv/Scripts/python.exe tools/sprite-forge/forge.py doctor
tools/venv/Scripts/python.exe tests/smoke_gpu.py
```

You then have the game, the pipeline, every refined asset, the docs and the gates.
Raw candidates and model weights are rebuilt by the bootstrap.

### B. Restore from the local bundle (GitHub unavailable or account lost)

```bash
BUNDLE=$(ls -t /d/AgeEvolution-Backups/bundles/*.bundle | head -1)   # newest snapshot
git clone "$BUNDLE" the-twelfth-age
cd the-twelfth-age
git remote set-url origin https://github.com/J-Glas/the-twelfth-age.git   # if it still exists
powershell -ExecutionPolicy Bypass -File scripts/bootstrap.ps1 -Step all
```

The bundle is a complete repository: all commits, the branch, and the full tree at
the commit named in its filename.

### C. Restore only the game

`game/` plus `assets/approved/` is the shippable content. Both are in Git, so
`git archive` or a sparse checkout is enough — no toolchain needed to run the game.

### D. Rebuild the toolchain only

`powershell -ExecutionPolicy Bypass -File scripts/bootstrap.ps1 -Step tools` and
`-Step models`. Idempotent: whatever is already installed is skipped.

## Verification record

| Check | Result |
|---|---|
| remote clone equals local HEAD | `6439870` on both, 1877 tracked files, 13 commits |
| cloned project boots | `Godot 4.7.2 --headless --path game --quit-after 60 res://scenes/main.tscn` → exit 0 |
| bundle verifies | `git bundle verify` ok |
| bundle restores identically | restored HEAD `6439870`, tree = source tree, 1877 files |
| no excluded data on the remote | `tools/`, `assets/generated/`, `.vibe/` → HTTP 404 |
| repository visibility | PRIVATE, owner `J-Glas`, not a fork, Pages off |

Re-run the bundle check any time with:

```bash
bash scripts/backup_git_bundle.sh /d/AgeEvolution-Backups/bundles
```
