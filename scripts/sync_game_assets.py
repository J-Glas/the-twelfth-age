"""Copy the refined unit cycles into the Godot project, recording their review status.

This is the only sanctioned path from `assets/` into `game/assets/units/` (see D50). It is
idempotent: running it twice produces the same tree and the same manifest.

What it copies: the committed team-tinted frames of each cycle, per team, from the staged unit
sources in `SOURCES` - the cleaned delivery, and the pixel-art frames cut from the package's
sheets. It does not copy the GIFs, the review sheets or the atlases - those are evidence for a
human reviewer, not game content.

What it records: `game/assets/units/units_manifest.json`, with one entry per unit and cycle
carrying the review status taken from `reports/human_acceptance_phase03.json`. The status is
derived, never authored: a script may not approve art (D17). A cycle whose review value is
`ACCEPTED` is `ACCEPTED`; anything else is `PROVISIONAL`.

Usage:
    tools/venv/Scripts/python.exe scripts/sync_game_assets.py [--check]

`--check` copies nothing and exits non-zero if the tree on disk differs from what a sync
would produce. That is the mode CI and the verification suite use.
"""

from __future__ import annotations

import argparse
import filecmp
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# The cleaned delivery, not the raw one. pipelines/clean_unit_frames.py strips the studio's
# baked frame guides - the solid team disc beside each head and the ground guide under the
# feet - and writes the same layout here. The raw assets/phase03 stays as evidence, and this
# is the only thing the game is ever synced from.
SOURCE = ROOT / "assets" / "phase03_clean"
# The pixel-art unit frames, cut from the package's 64x64 sheets by
# pipelines/phase11_pixel_assets.py and staged in the same layout as the cleaned delivery, so
# one loader reads both. A sheet staged here wins over the delivered one, whole: a rule that
# mixed two deliveries in one animation would be a worse frame than either.
PIXEL_UNITS = ROOT / "assets" / "phase11_units"
## The unit sources in the order they win, with the name each one is recorded under in the
## manifest. `origin` is what `tests/asset_integrity.py` reads to apply the delivery-specific
## rules to the frames they were written for.
SOURCES = ((SOURCE, "phase03_clean"), (PIXEL_UNITS, "phase11_pixel_units"))
ACCEPTANCE = ROOT / "reports" / "human_acceptance_phase03.json"
TARGET = ROOT / "game" / "assets" / "units"
MANIFEST = TARGET / "units_manifest.json"

# Phase 05 art: the battlefield plates, ground bands, structures and menu plate prepared by
# pipelines/phase05_prepare.py. It enters game/ through this script like every other asset.
PHASE05 = ROOT / "assets" / "phase05"
PHASE06 = ROOT / "assets" / "phase06"
PHASE07 = ROOT / "assets" / "phase07"
# Art delivered by the independent studio as READY manifests, staged by
# pipelines/phase08_import_ready_batches.py only after its hashes and box fill verify.
PHASE08 = ROOT / "assets" / "phase08"
PHASE09 = ROOT / "assets" / "phase09"
# The pixel-art 9-slice interface chrome, drawn by pipelines/phase10_hud_pixel.py. It lands in
# `ui/chrome/` beside the delivered batch06c chrome and does not replace it: the battle HUD
# wears an era plate from here, the menus and the guide keep the neutral delivered set.
PHASE10 = ROOT / "assets" / "phase10"
# The pixel-art bases (four damage states, both teams) and turret sheets, staged from the
# package by pipelines/phase11_pixel_assets.py. It wins over the delivered structures by
# phase order, exactly like every phase before it.
PHASE11 = ROOT / "assets" / "phase11"
PHASE12 = ROOT / "assets" / "phase12"
ART_TARGET = ROOT / "game" / "assets"
ART_MANIFEST = ART_TARGET / "art_manifest.json"
# Outside art (Hybrid Option C): ComfyUI plates and structures, and curated CC0 unit sheets.
# Nothing in `assets/packs/` is copied by this script yet - the gate runs first and refuses the
# whole import while a pack is blocked, so art that fails its contract cannot reach game/
# through a later phase by accident. See assets/packs/README.md.
PACKS = ROOT / "assets" / "packs"
PACK_GATE = ROOT / "scripts" / "validate_asset_packs.py"
GODOT = ROOT / "tools" / "godot" / "Godot_v4.7.2-stable_win64_console.exe"
GAME_DIR = ROOT / "game"

## The staged art phases, in the order they win. A later phase may stage a file at the same
## relative path as an earlier one - phase 06 replaced phase 05's battlefield plates and
## ground bands with the delivered batch, and added midground layers - and the later phase is
## what the game gets. Order is the whole rule, so it is written down rather than inferred
## from a directory listing.
PHASES = ((PHASE05, "phase05"), (PHASE06, "phase06"), (PHASE07, "phase07"),
          (PHASE08, "phase08"))
POST_PACK_PHASES = ((PHASE09, "phase09"), (PHASE10, "phase10"), (PHASE11, "phase11"),
                    (PHASE12, "phase12"))

CYCLES = ("idle", "walk", "attack", "hit", "death")
TEAMS = ("blue", "orange")


def load_acceptance() -> dict:
    if not ACCEPTANCE.is_file():
        raise SystemExit(f"missing acceptance record: {ACCEPTANCE}")
    return json.loads(ACCEPTANCE.read_text(encoding="utf-8"))


def review_status(acceptance: dict, unit_id: str, cycle: str) -> str:
    units = acceptance.get("units", {})
    value = units.get(unit_id, {}).get(cycle, "PENDING")
    return "ACCEPTED" if value == "ACCEPTED" else "PROVISIONAL"


def frames_for(unit_dir: Path, cycle: str, team: str) -> list[Path]:
    team_dir = unit_dir / cycle / "teams" / team
    if not team_dir.is_dir():
        return []
    # The cycle's review sheet is evidence for a human, not a game frame: it is a strip of
    # every frame, so shipping it would triple the asset size and confuse the loader.
    return sorted(
        frame for frame in team_dir.glob(f"{cycle}_*.png")
        if not frame.stem.endswith("_sheet")
    )


def plan(acceptance: dict) -> tuple[list[dict], dict]:
    """Return the copy operations and the manifest a sync would produce."""
    operations: list[dict] = []
    manifest_units: dict[str, dict] = {}

    # Which staged source draws each art sheet. The last source that carries a sheet wins it
    # whole - every cycle, every team - so a later phase that ships only part of a sheet leaves
    # the delivered animation in place instead of splicing two deliveries into one.
    winners: dict[str, tuple[Path, str]] = {}
    for source_dir, origin in SOURCES:
        if not source_dir.is_dir():
            continue
        for unit_dir in sorted(p for p in source_dir.iterdir() if p.is_dir()):
            winners[unit_dir.name] = (unit_dir, origin)

    for unit_id in sorted(winners):
        unit_dir, origin = winners[unit_id]
        entry = {
            "status": {},
            "cycles": {},
            "origin": origin,
            "role": None,
            "era": None,
            "provisional": False,
        }
        for cycle in CYCLES:
            frames_by_team: dict[str, list[Path]] = {}
            for team in TEAMS:
                frames = frames_for(unit_dir, cycle, team)
                if frames:
                    frames_by_team[team] = frames
            if not frames_by_team:
                continue
            status = review_status(acceptance, unit_id, cycle)
            entry["status"][cycle] = status
            entry["cycles"][cycle] = {
                "frames": len(next(iter(frames_by_team.values()))),
                "teams": sorted(frames_by_team),
                "status": status,
            }
            for team, frames in frames_by_team.items():
                for frame in frames:
                    operations.append(
                        {
                            "source": frame,
                            "target": TARGET / unit_id / cycle / team / frame.name,
                        }
                    )
        if not entry["cycles"]:
            continue
        entry["provisional"] = any(s != "ACCEPTED" for s in entry["status"].values())
        manifest_units[unit_id] = entry

    manifest = {
        "_about": (
            "Generated by scripts/sync_game_assets.py. Do not edit by hand: the review status "
            "is derived from reports/human_acceptance_phase03.json. ACCEPTED means a human "
            "accepted that cycle; PROVISIONAL means the prototype uses it while the human "
            "verdict is still pending. PROVISIONAL is not approval. `origin` names the staged "
            "source a unit's frames were copied from."
        ),
        "source": " + ".join(f"assets/{origin}" for _, origin in SOURCES),
        "sources": [f"assets/{origin}" for _, origin in SOURCES],
        "acceptance_record": "reports/human_acceptance_phase03.json",
        "frames_per_second": 10,
        "units": manifest_units,
    }
    return operations, manifest


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    digest.update(path.read_bytes())
    return digest.hexdigest()


def apply(operations: list[dict], manifest: dict) -> dict:
    copied = 0
    unchanged = 0
    for op in operations:
        target: Path = op["target"]
        source: Path = op["source"]
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.is_file() and filecmp.cmp(source, target, shallow=False):
            unchanged += 1
            continue
        shutil.copy2(source, target)
        copied += 1

    # Prune anything a previous sync left behind and this one would not produce.
    wanted = {op["target"] for op in operations}
    pruned = 0
    if TARGET.is_dir():
        for existing in sorted(TARGET.rglob("*.png")):
            if existing not in wanted:
                existing.unlink()
                pruned += 1

    manifest["frame_sha256_sample"] = {
        op["target"].relative_to(TARGET).as_posix(): sha256(op["target"])[:16]
        for op in operations[:8]
    }
    MANIFEST.write_text(json.dumps(manifest, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return {"copied": copied, "unchanged": unchanged, "pruned": pruned, "frames": len(operations)}


def check(operations: list[dict], manifest: dict) -> list[str]:
    problems: list[str] = []
    for op in operations:
        target: Path = op["target"]
        if not target.is_file():
            problems.append(f"missing: {target.relative_to(ROOT).as_posix()}")
        elif not filecmp.cmp(op["source"], target, shallow=False):
            problems.append(f"stale: {target.relative_to(ROOT).as_posix()}")
    if not MANIFEST.is_file():
        problems.append(f"missing: {MANIFEST.relative_to(ROOT).as_posix()}")
    else:
        on_disk = json.loads(MANIFEST.read_text(encoding="utf-8"))
        if on_disk.get("units") != manifest.get("units"):
            problems.append("stale: units_manifest.json unit table differs from the sync")
    return problems


PACK_ROUTES = {
    # pack file prefix -> where it lands inside game/assets. The era id in the filename is what
    # art_library.gd looks for first, before it falls back to the delivered age alias.
    "plates/field_": "battlefield",
    "plates/ground_": "battlefield",
    "plates/mid_": "battlefield",
    "structures/base_": "structures",
    "structures/turret_": "structures",
}


def plan_packs() -> dict[str, dict]:
    """The outside art, routed into the same game paths the phases fill.

    Packs are validated before they get here (the gate runs first in main), so this only maps
    a file to its home. A pack file keeps its own name - `field_mythic_dawn.png` - which is how
    the game finds era art before it falls back to the age it used to borrow.
    """
    operations: dict[Path, dict] = {}
    if not PACKS.is_dir():
        return operations
    for pack in sorted(p for p in PACKS.iterdir() if p.is_dir()):
        manifest = pack / "pack.json"
        if not manifest.is_file():
            continue
        for source in sorted(pack.rglob("*.png")):
            relative = source.relative_to(pack).as_posix()
            folder = None
            for prefix, home in PACK_ROUTES.items():
                if relative.startswith(prefix):
                    folder = home
                    break
            if folder is None:
                continue
            target = ART_TARGET / folder / source.name
            operations[target] = {"source": source, "target": target, "phase": pack.name}
    return operations


def _collect_phases(
    phase_list: tuple[tuple[Path, str], ...],
) -> tuple[list[dict], dict[str, dict], dict[str, dict]]:
    """Collect staged art operations, manifest entries, and phase metadata."""
    operations: dict[Path, dict] = {}
    art: dict[str, dict] = {}
    phases: dict[str, dict] = {}
    for phase_dir, phase_name in phase_list:
        if not phase_dir.is_dir():
            continue
        prepared = phase_dir / f"{phase_name}_manifest.json"
        staged = {}
        provenance = {}
        if prepared.is_file():
            staged = json.loads(prepared.read_text(encoding="utf-8"))
            provenance = staged.get("provenance", {})
        phases[phase_name] = {
            "prepared_from": prepared.relative_to(ROOT).as_posix() if prepared.is_file() else None,
            "provenance": provenance,
        }
        origin = provenance.get("origin", "local_generation")
        file_origins = provenance.get("file_origins", {})
        if not isinstance(file_origins, dict):
            file_origins = {}
        # Pictures and the staged sound cues travel the same sanctioned path, so a cue is
        # covered by the same manifest and the same PROVISIONAL rule as a plate.
        staged_files = sorted(list(phase_dir.rglob("*.png")) + list(phase_dir.rglob("*.wav")))
        for source in staged_files:
            relative = source.relative_to(phase_dir)
            target = ART_TARGET / relative
            # A later phase overwrites the operation, not the disk: one file, one copy, and
            # the check has exactly one source to hold the target against.
            operations[target] = {"source": source, "target": target, "phase": phase_name}
            file_origin = origin
            for prefix, mapped_origin in file_origins.items():
                if relative.as_posix().startswith(str(prefix)):
                    file_origin = str(mapped_origin)
                    break
            art[relative.as_posix()] = {
                "bytes": source.stat().st_size,
                "sha256": sha256(source),
                "status": "PROVISIONAL",
                "phase": phase_name,
                "origin": file_origin,
            }
    return list(operations.values()), art, phases


def _art_counts(art: dict[str, dict]) -> dict[str, int]:
    """Count synced art entries by asset group."""
    return {
        "backdrops": sum(1 for name in art if name.startswith("battlefield/field_")),
        "ground": sum(1 for name in art if name.startswith("battlefield/ground_")),
        "midground": sum(1 for name in art if name.startswith("battlefield/mid_")),
        "structures": sum(1 for name in art if name.startswith("structures/")),
        "props": sum(1 for name in art if name.startswith("props/")),
        "ui": sum(1 for name in art if name.startswith("ui/")),
        "audio": sum(1 for name in art if name.startswith("audio/")),
        "total": len(art),
    }


def plan_post_pack_art() -> tuple[list[dict], dict[str, dict], dict[str, dict]]:
    """Collect post-pack pixel-regrid art layers that override raw packs."""
    return _collect_phases(POST_PACK_PHASES)


def plan_art() -> tuple[list[dict], dict]:
    """The staged environment, structure, menu and midground art, and the manifest it makes.

    Same rule as the units: the tree on disk is derived, never authored. Everything here is
    `PROVISIONAL` because no human has accepted it; a script may not approve art (D17).

    A file staged by two phases is copied once, from the later phase, and the entry records
    which phase won. Provenance travels with the art: who made it, with what, and whether it
    could be made here again - which for the delivered batch it cannot.
    """
    operations, art, phases = _collect_phases(PHASES)
    manifest = {
        "_about": "Art synced from the staged phases into the Godot project. Every entry is "
                  "PROVISIONAL: the game uses it, and nothing here claims a human accepted "
                  "it. Approval would be a human edit in reports/human_acceptance_phase03.json.",
        "phases": phases,
        "counts": _art_counts(art),
        "art": art,
    }
    return operations, manifest


def apply_art(operations: list[dict], manifest: dict) -> dict:
    copied = unchanged = pruned = 0
    wanted = {op["target"] for op in operations}
    for op in operations:
        target: Path = op["target"]
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.is_file() and filecmp.cmp(op["source"], target, shallow=False):
            unchanged += 1
            continue
        shutil.copy2(op["source"], target)
        copied += 1
    for directory in sorted({op["target"].parent for op in operations}):
        for existing in sorted(list(directory.glob("*.png")) + list(directory.glob("*.wav"))):
            if existing not in wanted:
                existing.unlink()
                pruned += 1
    ART_MANIFEST.write_text(json.dumps(manifest, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return {"copied": copied, "unchanged": unchanged, "pruned": pruned, "total": len(operations)}


def check_art(operations: list[dict], manifest: dict) -> list[str]:
    problems: list[str] = []
    for op in operations:
        target: Path = op["target"]
        if not target.is_file():
            problems.append(f"missing: {target.relative_to(ROOT).as_posix()}")
        elif not filecmp.cmp(op["source"], target, shallow=False):
            problems.append(f"stale: {target.relative_to(ROOT).as_posix()}")
    if not ART_MANIFEST.is_file():
        problems.append(f"missing: {ART_MANIFEST.relative_to(ROOT).as_posix()}")
    else:
        on_disk = json.loads(ART_MANIFEST.read_text(encoding="utf-8"))
        if on_disk.get("art") != manifest.get("art"):
            problems.append("stale: art_manifest.json art table differs from the sync")
    return problems


def pack_gate() -> int:
    """Run the outside-art gate before anything is imported, and report what it found.

    The gate is the only thing standing between a pack and `game/assets/`, so it runs on
    every sync rather than on request: a pack staged with the wrong canvas or a left-facing
    sheet stops the import here, with the file named, instead of arriving in the build.
    """
    import importlib.util

    spec = importlib.util.spec_from_file_location("validate_asset_packs", PACK_GATE)
    if spec is None or spec.loader is None:
        print(f"cannot load the pack gate at {PACK_GATE}", file=sys.stderr)
        return 1
    gate = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = gate
    spec.loader.exec_module(gate)
    report = gate.validate(PACKS)
    for message in report.warnings:
        print(f"pack warning: {message}", file=sys.stderr)
    for message in report.blocking:
        print(f"pack BLOCKED: {message}", file=sys.stderr)
    if report.packs:
        print(f"packs: {len(report.packs)} staged, {report.frames} frame(s) checked, "
              f"{len(report.blocking)} blocking")
    return 0 if not report.blocking else 1


def refresh_godot_import() -> int:
    """Refresh Godot's .godot/imported cache after PNG assets change."""
    if not GODOT.is_file():
        print(f"missing Godot console binary: {GODOT}", file=sys.stderr)
        return 1
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    proc = subprocess.run(
        [str(GODOT), "--headless", "--path", str(GAME_DIR), "--import"],
        cwd=str(ROOT),
        creationflags=flags,
        check=False,
    )
    return proc.returncode


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="verify only; copy nothing")
    parser.add_argument("--skip-packs", action="store_true",
                        help="do not run the assets/packs gate (only for pipeline work "
                             "inside this repository)")
    parser.add_argument("--no-import", action="store_true",
                        help="skip Godot --import cache refresh after copying assets")
    args = parser.parse_args(argv)

    # Before the import, not after: a blocked pack must not reach game/ even once.
    if not args.skip_packs and pack_gate() != 0:
        print("the pack gate blocked this sync; nothing was imported", file=sys.stderr)
        return 1

    acceptance = load_acceptance()
    operations, manifest = plan(acceptance)
    if not operations:
        print("no unit cycles found in any staged source", file=sys.stderr)
        return 1

    art_operations, art_manifest = plan_art()
    merged_art: dict[Path, dict] = {op["target"]: op for op in art_operations}
    # Outside art joins the same operation set, so one `--check` holds the whole tree - phases
    # and packs - against its sources.
    pack_operations = plan_packs()
    for target, operation in pack_operations.items():
        relative = target.relative_to(ART_TARGET).as_posix()
        art_manifest["art"][relative] = {
            "bytes": operation["source"].stat().st_size,
            "sha256": sha256(operation["source"]),
            "status": "PROVISIONAL",
            "phase": operation["phase"],
            "origin": "outside_pack",
        }
        merged_art[target] = operation
    # Post-pack pixel regrid overrides earlier phases and raw packs for matching paths.
    post_operations, post_art, post_phases = plan_post_pack_art()
    art_manifest["phases"].update(post_phases)
    art_manifest["art"].update(post_art)
    for operation in post_operations:
        merged_art[operation["target"]] = operation
    art_manifest["counts"] = _art_counts(art_manifest["art"])
    art_operations = list(merged_art.values())
    if args.check:
        problems = check(operations, manifest) + check_art(art_operations, art_manifest)
        for problem in problems[:20]:
            print(problem, file=sys.stderr)
        if problems:
            print(f"{len(problems)} problem(s)", file=sys.stderr)
            return 1
        print(f"asset sync is up to date: {len(operations)} frames, "
              f"{len(manifest['units'])} units, {len(art_operations)} art files")
        return 0

    result = apply(operations, manifest)
    accepted = sum(
        1
        for unit in manifest["units"].values()
        for status in unit["status"].values()
        if status == "ACCEPTED"
    )
    total = sum(len(unit["status"]) for unit in manifest["units"].values())
    print(
        f"synced {result['frames']} frames across {len(manifest['units'])} units "
        f"({result['copied']} copied, {result['unchanged']} unchanged, "
        f"{result['pruned']} pruned); {accepted}/{total} cycles ACCEPTED, "
        f"the rest PROVISIONAL"
    )
    changed = result["copied"] > 0 or result["pruned"] > 0
    if art_operations:
        art = apply_art(art_operations, art_manifest)
        changed = changed or art["copied"] > 0 or art["pruned"] > 0
        print(
            f"synced {art['total']} staged art files into game/assets "
            f"({art['copied']} copied, {art['unchanged']} unchanged, "
            f"{art['pruned']} pruned); all PROVISIONAL"
        )
    if changed and not args.no_import:
        import_code = refresh_godot_import()
        if import_code != 0:
            print(f"Godot --import failed with exit code {import_code}", file=sys.stderr)
            return import_code
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
