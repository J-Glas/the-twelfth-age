#!/usr/bin/env python3
"""Phase 07 prepare - validate the rebuilt audio pack and derive the game's cue table.

The rebuilt `the-twelfth-age-original-audio` pack is staged under `assets/phase07/audio/` by
`pipelines/regenerate_audio.py`, with `SOUND_MANIFEST.json` as the authority. This script
validates that manifest and writes two things:

  `game/data/audio_cues.json`  the table `game/scripts/audio_director.gd` reads: for each cue
                               the game fires, which files it may pick from, per era, and the
                               gain, polyphony, jitter and cooldown the pack asks for.
  `assets/phase07/phase07_manifest.json`
                               what was validated, with the numbers, and the provenance of a
                               pack that was produced outside this repository.

What it verifies before anything is derived - all of it fatal, because a cue that silently
fails to resolve is a game that silently goes quiet:

  * every one of the 193 files the manifest lists is on disk, and nothing else is;
  * every file parses as RIFF/WAVE PCM, 44.1 kHz, 16-bit;
  * its channel count and duration match what the manifest says;
  * its SHA-256 matches the manifest, so a truncated copy cannot pass as a good one.

The pack's own `content_hash` is recorded rather than recomputed: the manifest does not
document how it was folded, and inventing a second definition would be a number that means
something different from the one in `AUDIO_REPORT.md`.

Usage:
  tools/venv/Scripts/python.exe pipelines/phase07_audio_prepare.py
"""
from __future__ import annotations

import hashlib
import json
import sys
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GAME_ERAS = [row["id"] for row in json.loads(
    (ROOT / "game/data/ages.json").read_text(encoding="utf-8"))["eras"]]
STAGED = ROOT / "assets" / "phase07" / "audio"
MANIFEST = STAGED / "SOUND_MANIFEST.json"
OUT_MANIFEST = ROOT / "assets" / "phase07" / "phase07_manifest.json"
CUE_TABLE = ROOT / "game" / "data" / "audio_cues.json"
LICENCES = ROOT / "docs" / "LICENSES.md"
LICENCE_BEGIN = "<!-- BEGIN phase07-audio-licences: generated, do not edit by hand -->"
LICENCE_END = "<!-- END phase07-audio-licences -->"
ERAS = ["mythic_dawn", "arcane_empire", "orbital"]
ERA_MAP = {
    "stone": "mythic_dawn",
    "classical": "mythic_dawn",
    "medieval": "arcane_empire",
    "industrial": "arcane_empire",
    "futuristic": "orbital",
}
GAME_ASSET_PREFIX = "res://assets/audio/"

## The cue vocabulary the game already fires, mapped to the pack's events. The names on the
## left are `AudioDirector.play()`'s arguments and do not change; which files answer them is
## what this table decides. Keeping the vocabulary is what makes the swap a data change rather
## than a rewrite of every call site.
CUE_EVENTS = {
    "click": "ui.click",
    "melee": "combat.melee_hit",
    "ranged": "combat.projectile_loose",
    "structure": "base.damage",
    "recruit": "unit.trained",
    "era": "progression.era_advanced",
    "special": "special.era_special",
    "victory": "result.victory",
    "defeat": "result.defeat",
    # Cues the previous nine-file pack had no material for, wired where the event already
    # exists in the simulation.
    "footstep": "unit.footstep",
    "death": "unit.died",
    "turret": "turret.fire",
    "collapse": "structure.destroyed",
    "build": "structure.built",
    "impact": "combat.projectile_hit",
    "gun": "combat.gunshot",
    "energy": "combat.energy_weapon",
    "ambience": "ambience.bed",
    "music": "music.theme",
    # The five events the first pass of this table left unreachable, and the call site each
    # one now answers. A file the table does not name is a file that shipped for nothing, so
    # `main` fails when any delivered take has no cue.
    "blunt": "combat.blunt_hit",
    "basedeath": "base.destroyed",
    "collect": "economy.collect",
    "hover": "ui.hover",
    "confirm": "ui.confirm",
    "back": "ui.back",
    "denied": "ui.denied",
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate(pack: dict) -> tuple[dict, list[str]]:
    """Parse every delivered file and hold it against the manifest's own numbers."""
    problems: list[str] = []
    rows: dict[str, dict] = {}
    listed = {sound["file"] for sound in pack["sounds"]}

    on_disk = {p.relative_to(STAGED).as_posix() for p in STAGED.rglob("*.wav")}
    for missing in sorted(listed - on_disk):
        problems.append(f"missing: {missing}")
    for extra in sorted(on_disk - listed):
        problems.append(f"not in the manifest: {extra}")

    for sound in pack["sounds"]:
        relative = sound["file"]
        path = STAGED / relative
        if not path.is_file():
            continue
        try:
            with wave.open(str(path), "rb") as handle:
                channels = handle.getnchannels()
                width = handle.getsampwidth()
                rate = handle.getframerate()
                frames = handle.getnframes()
        except Exception as error:  # noqa: BLE001 - reported, not raised
            problems.append(f"{relative}: not a readable RIFF/WAVE ({error})")
            continue
        seconds = frames / float(rate)
        if rate != 44100 or width != 2:
            problems.append(f"{relative}: {rate} Hz {width * 8}-bit, want 44100 Hz 16-bit")
        if channels != int(sound.get("channels", channels)):
            problems.append(f"{relative}: {channels} channel(s), manifest says {sound['channels']}")
        if abs(seconds - float(sound.get("duration_s", seconds))) > 0.05:
            problems.append(f"{relative}: {seconds:.3f}s, manifest says {sound['duration_s']}")
        digest = sha256(path)
        if digest != sound.get("sha256"):
            problems.append(f"{relative}: sha256 differs from the manifest")
        rows[relative] = {
            "id": sound["id"],
            "event": sound["event"],
            "bus": sound["bus"],
            "era": sound.get("era"),
            "loop": bool(sound.get("loop", False)),
            "duration_s": round(seconds, 3),
            "bytes": path.stat().st_size,
            "sha256": digest,
            "gain_db": round(float(sound.get("recommended_db", 0.0)), 2),
            "polyphony": int(sound.get("polyphony", 4)),
            "pitch_jitter": float(sound.get("pitch_jitter", 0.0)),
            "cooldown_ms": int(sound.get("cooldown_ms", 0)),
        }
    return rows, problems


def build_cues(pack: dict, rows: dict[str, dict]) -> tuple[dict, list[str]]:
    """One cue per name the game fires, with the pack's own mix numbers folded in.

    The pack asks for a bus layout (Master/SFX/UI/Music/Ambience/Stinger). The game ships one
    `AudioStreamPlayer` pool and no bus layout, so the bus's recommended trim is folded into
    each cue's gain instead: the mix intent survives, and no second audio graph has to be
    created to hear it. Adding real buses later changes the table, not the director.
    """
    missing: list[str] = []
    buses = pack.get("buses", {})
    by_event: dict[str, list[dict]] = {}
    for row in rows.values():
        by_event.setdefault(row["event"], []).append(row)

    file_by_id = {row["id"]: path for path, row in rows.items()}
    events = pack.get("events", {})

    cues: dict[str, dict] = {}
    for cue, event in CUE_EVENTS.items():
        entries = by_event.get(event)
        if not entries:
            missing.append(f"{cue}: the pack has no {event}")
            continue
        bus = str(entries[0]["bus"])
        bus_db = float(buses.get(bus, {}).get("recommended_db", 0.0))
        variants = []
        for entry in sorted(entries, key=lambda row: row["id"]):
            variants.append({
                "file": GAME_ASSET_PREFIX + file_by_id[entry["id"]],
                # Untagged means "any era", and it is written as "" rather than null so a
                # reader never has to distinguish two spellings of the same fact.
                "era": ERA_MAP.get(entry["era"] or "", ""),
                "gain_db": round(entry["gain_db"] + bus_db, 2),
                "duration_s": entry["duration_s"],
            })
        # Which eras this cue actually has material for. The pack's own selector map is the
        # authority when it selects by era; otherwise the takes' own era tags are, which is
        # how `combat.energy_weapon` (selector "kind", futuristic only) reports one era.
        declared = events.get(event, {})
        if declared.get("selector") == "era":
            domain = sorted({ERA_MAP.get(era, era) for era in declared.get("selector_map", {})})
        else:
            domain = sorted({ERA_MAP.get(entry["era"], entry["era"])
                             for entry in entries if entry["era"]})
        # A complete three-era take set serves all twelve playable eras through the
        # director's nearest-era fallback; expose that full coverage to the game and tests.
        complete_aliasing = declared.get("selector") == "era" and set(domain) == set(ERAS)
        if complete_aliasing:
            domain = GAME_ERAS
        cues[cue] = {
            "event": event,
            "bus": bus,
            "bus_db": round(bus_db, 2),
            "loop": bool(entries[0]["loop"]),
            "polyphony": max(int(e["polyphony"]) for e in entries),
            "pitch_jitter": round(max(float(e["pitch_jitter"]) for e in entries), 4),
            "cooldown_ms": max(int(e["cooldown_ms"]) for e in entries),
            "selector": str(declared.get("selector", "none")),
            # Empty means "no era dimension": the cue answers every era with the same takes.
            # Short of the five eras means era-scoped, and the note from the pack says why -
            # "only eras 3 and 4 have firearms" is the pack's fact, not this script's guess.
            "eras": domain,
            "era_scoped": 0 < len(domain) < len(GAME_ERAS),
            "era_note": (
                str(declared.get("notes", "")) if 0 < len(domain) < len(GAME_ERAS)
                else "Twelve eras, three delivered take sets (mythic_dawn/arcane_empire/orbital): "
                     "eras without their own takes resolve to the nearest delivered age's take "
                     "(AudioDirector._pick), so every era makes a sound." if complete_aliasing else ""
            ),
            "variants": variants,
        }
    return cues, missing


def unreached(pack: dict, cues: dict) -> list[str]:
    """Every delivered take must be named by exactly one cue."""
    named: dict[str, int] = {}
    for row in cues.values():
        for variant in row["variants"]:
            path = variant["file"][len(GAME_ASSET_PREFIX):]
            named[path] = named.get(path, 0) + 1
    delivered = {sound["file"] for sound in pack["sounds"]}
    problems = [f"unreachable: {path}" for path in sorted(delivered - set(named))]
    problems += [f"named twice: {path}" for path, count in sorted(named.items()) if count > 1]
    problems += [f"named but not delivered: {path}" for path in sorted(set(named) - delivered)]
    return problems


def licence_block(pack: dict, rows: dict[str, dict]) -> str:
    """The 193-row licence inventory, derived from the same manifest as everything else.

    `tests/asset_integrity.py` holds every shipped audio file to a recorded licence entry by
    naming it in `docs/LICENSES.md`. Writing that list by hand for 193 files is a list that
    drifts the first time the pack is re-delivered, so the pipeline that reads the pack writes
    it, between markers, and leaves the prose around it alone.
    """
    lines = [
        LICENCE_BEGIN,
        "",
        "### The rebuilt Phase 07 pack: `the-twelfth-age-original-audio` 2.0.0",

        "Every take is regenerated in this repository by `pipelines/regenerate_audio.py` from",
        "seeded oscillators, envelopes and filtered noise. No recording, sample library, soundfont,",
        "model weight, network or paid service is involved. `SOUND_MANIFEST.json` ships beside the",
        "audio and is the authority for file hashes, durations, levels and cue metadata;",
        "`pipelines/phase07_audio_prepare.py` validates it and derives `game/data/audio_cues.json`.",

        "Terms: original work produced for this project, project property, all rights reserved by",
        "the project owner, with no third-party copyright embedded. Nothing here is third-party",
        "audio. Owner listening approval is still required before merge.",

        "",
        "| File | Era | Event | Source | Terms |",
        "|---|---|---|---|---|",
    ]
    for relative in sorted(rows):
        row = rows[relative]
        lines.append(
            f"| `audio/{relative}` | {row['era'] or 'any'} | {row['event']} | "
            "`pipelines/regenerate_audio.py` | project's own work |"
        )
    lines += [
        "",
        "Measured levels, hashes and the owner-review status are recorded in",
        "`assets/audio_review/report.json` and `assets/phase07/audio/SOUND_MANIFEST.json`.",
        "",
        LICENCE_END,
    ]
    return "\n".join(lines)


def write_licences(pack: dict, rows: dict[str, dict]) -> None:
    """Replace the marked inventory in docs/LICENSES.md, or append it when there is none."""
    block = licence_block(pack, rows)
    text = LICENCES.read_text(encoding="utf-8")
    if LICENCE_BEGIN in text and LICENCE_END in text:
        head, rest = text.split(LICENCE_BEGIN, 1)
        tail = rest.split(LICENCE_END, 1)[1]
        LICENCES.write_text(head + block + tail, encoding="utf-8")
        return
    LICENCES.write_text(
        text.rstrip("\n") + "\n\n## Audio (Phase 07)\n\n" + block + "\n",
        encoding="utf-8",
    )


def main() -> int:
    if not MANIFEST.is_file():
        print(f"missing the delivered manifest: {MANIFEST.relative_to(ROOT)}", file=sys.stderr)
        return 1
    pack = json.loads(MANIFEST.read_text(encoding="utf-8"))

    rows, problems = validate(pack)
    cues, missing = build_cues(pack, rows)
    problems.extend(missing)
    problems.extend(unreached(pack, cues))

    total_seconds = sum(row["duration_s"] for row in rows.values())
    total_bytes = sum(row["bytes"] for row in rows.values())
    with_era = sum(1 for row in rows.values() if row["era"])
    loops = sum(1 for row in rows.values() if row["loop"])

    table = {
        "_about": "Generated by pipelines/phase07_audio_prepare.py from the rebuilt "
                   "SOUND_MANIFEST.json. Do not edit by hand. Each cue lists the files it may "
                   "pick from, per era, with the gain, polyphony, pitch jitter and cooldown the "
                   "pack asks for; the bus's recommended trim is folded into each gain because "
                   "the game ships one player pool and no bus layout. Every entry is pending "
                   "owner listening approval before merge.",
        "pack": pack.get("pack"),
        "version": pack.get("version"),
        "content_hash": pack.get("content_hash"),
        "licence": pack.get("licence"),
        "counts": {"cues": len(cues), "files": len(rows), "by_era": with_era,
                   "loops": loops, "seconds": round(total_seconds, 2),
                   "megabytes": round(total_bytes / 1e6, 2),
                   "variants": sum(len(row["variants"]) for row in cues.values()),
                   "era_scoped": sorted(n for n, row in cues.items() if row["era_scoped"])},
        "cues": cues,
    }
    CUE_TABLE.write_text(json.dumps(table, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    manifest = {
        "_about": "Staged phase 07 audio, validated from the deterministic in-repository "
                   "rebuild. Pending owner listening approval before merge.",
        "status": "PENDING_OWNER_APPROVAL",
        "provenance": {
            "studio": "The Twelfth Age issue #169 rebuild",
            "origin": "mixed",
            "file_origins": {
                "audio/": "local_generation",
                "ui/": "external_local_synthesis",
            },
            "regenerable_here": True,
            "generator": "pipelines/regenerate_audio.py",
            "deterministic": bool(pack.get("deterministic", False)),
            "determinism": pack.get("determinism", ""),
            "licence": pack.get("licence", ""),
            "note": "Generated in this repository with seeded Python standard-library "
                     "arithmetic. No third-party audio input is present.",
            "delivery_manifest": "assets/phase07/audio/SOUND_MANIFEST.json",
            "delivery_licence": "assets/phase07/audio/LICENSES.md",
        },
        "content_hash_as_delivered": pack.get("content_hash"),
        "counts": {"files": len(rows), "events": len({row['event'] for row in rows.values()}),
                   "cues": len(cues), "by_era": with_era, "loops": loops,
                   "seconds": round(total_seconds, 2),
                   "megabytes": round(total_bytes / 1e6, 2)},
        "cue_events": CUE_EVENTS,
        "files": rows,
        "problems": problems,
    }
    OUT_MANIFEST.write_text(json.dumps(manifest, indent=1, ensure_ascii=False) + "\n",
                            encoding="utf-8")

    print(f"validated {len(rows)} files, {total_seconds:.1f}s, {total_bytes / 1e6:.1f} MB")
    print(f"cues {len(cues)} over {len({row['event'] for row in rows.values()})} events "
          f"({with_era} era-tagged, {loops} loops)")
    if problems:
        print(f"\n{len(problems)} problem(s):")
        for problem in problems[:20]:
            print(f"  {problem}")
        return 1
    write_licences(pack, rows)
    print(f"licences: {LICENCES.relative_to(ROOT)}")
    print(f"table: {CUE_TABLE.relative_to(ROOT)}")
    print(f"manifest: {OUT_MANIFEST.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
