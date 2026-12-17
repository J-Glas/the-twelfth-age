"""Deterministic audit of unit and structure animations across all twelve eras.

Verifies both asset completeness (valid RGBA PNGs, frame counts, non-empty pixels,
non-static cycles, consistent base damage canvases, 4-frame turret sheets for both
teams) and game-loop wiring in `game/scripts/art_library.gd` and
`game/scripts/battle.gd`. Uses Python stdlib only so it runs without Pillow or Godot.

Run:
    python3 tests/animation_audit_check.py
"""

from __future__ import annotations

import hashlib
import json
import re
import struct
import zlib
from pathlib import Path

from checklib import check, finish

ROOT = Path(__file__).resolve().parents[1]
GAME = ROOT / "game"
DATA = GAME / "data"
UNITS_DIR = GAME / "assets" / "units"
STRUCTURES_DIR = GAME / "assets" / "structures"
ART_LIBRARY = GAME / "scripts" / "art_library.gd"
BATTLE_SCRIPT = GAME / "scripts" / "battle.gd"

UNIT_CYCLES = ("idle", "walk", "attack", "hit", "death")
TEAMS = ("blue", "orange")
BASE_TAKES = (
    ("sound", ""),
    ("scored", "_damaged"),
    ("broken", "_severe"),
    ("destroyed", "_destroyed"),
)
TURRET_FRAME_COUNT = 4



def decode_png(path: Path) -> tuple[int, int, int, int, bytes]:
    raw_file = path.read_bytes()
    if raw_file[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"invalid PNG signature: {path}")
    pos = 8
    idat = bytearray()
    width = height = color_type = 0
    while pos < len(raw_file):
        length, chunk_type = struct.unpack(">I4s", raw_file[pos : pos + 8])
        chunk = raw_file[pos + 8 : pos + 8 + length]
        pos += 12 + length
        if chunk_type == b"IHDR":
            width, height, _depth, color_type, _comp, _filt, interlace = struct.unpack(
                ">IIBBBBB", chunk
            )
            if interlace != 0:
                raise ValueError(f"interlaced PNG unsupported: {path}")
        elif chunk_type == b"IDAT":
            idat.extend(chunk)
        elif chunk_type == b"IEND":
            break
    raw = zlib.decompress(bytes(idat))
    bpp = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[color_type]
    stride = width * bpp
    recon = bytearray(height * stride)
    in_pos = 0
    for y in range(height):
        filt = raw[in_pos]
        in_pos += 1
        row_start = y * stride
        for x in range(stride):
            val = raw[in_pos]
            in_pos += 1
            left = recon[row_start + x - bpp] if x >= bpp else 0
            up = recon[row_start - stride + x] if y > 0 else 0
            up_left = recon[row_start - stride + x - bpp] if (x >= bpp and y > 0) else 0
            if filt == 0:
                pixel = val
            elif filt == 1:
                pixel = (val + left) & 0xFF
            elif filt == 2:
                pixel = (val + up) & 0xFF
            elif filt == 3:
                pixel = (val + ((left + up) >> 1)) & 0xFF
            elif filt == 4:
                pred = left + up - up_left
                pa = abs(pred - left)
                pb = abs(pred - up)
                pc = abs(pred - up_left)
                best = left if (pa <= pb and pa <= pc) else (up if pb <= pc else up_left)
                pixel = (val + best) & 0xFF
            else:
                raise ValueError(f"unknown PNG filter {filt}: {path}")
            recon[row_start + x] = pixel
    return width, height, color_type, bpp, bytes(recon)


def has_drawn_pixels(
    width: int, height: int, color_type: int, bpp: int, buf: bytes, x0: int = 0, x1: int | None = None
) -> bool:
    if x1 is None:
        x1 = width
    for y in range(height):
        row = y * width * bpp
        for x in range(x0, x1):
            alpha = buf[row + x * bpp + (bpp - 1)] if color_type in (4, 6) else 255
            if alpha > 30:
                return True
    return False


def cell_hash(width: int, height: int, bpp: int, buf: bytes, x0: int, x1: int) -> str:
    sliced = bytearray()
    for y in range(height):
        row = y * width * bpp
        sliced.extend(buf[row + x0 * bpp : row + x1 * bpp])
    return hashlib.sha256(sliced).hexdigest()[:12]


def audit_units() -> None:
    units = json.loads((DATA / "units.json").read_text(encoding="utf-8")).get("units", [])
    manifest = json.loads((UNITS_DIR / "units_manifest.json").read_text(encoding="utf-8"))
    manifest_units = manifest.get("units", {})

    # Crunch 2026-12-16: four units per era; turret choices remain three.
    check(len(units) == 48, "units.json declares all 48 units across the twelve eras", str(len(units)))
    for row in units:
        unit_id = str(row["id"])
        art = str(row.get("art", unit_id))
        interval = float(row.get("attack_interval", 0.0))
        check(interval > 0.0, f"{unit_id} has positive attack_interval for attack cycle timing")
        entry = manifest_units.get(art, {})
        cycles = entry.get("cycles", {})
        for cycle in UNIT_CYCLES:
            declared = int(cycles.get(cycle, {}).get("frames", 0))
            check(
                declared >= 3,
                f"{unit_id}/{cycle} declares at least 3 frames",
                f"{declared} frames",
            )
            for team in TEAMS:
                hashes: list[str] = []
                all_valid = True
                detail = ""
                for idx in range(declared):
                    frame_path = UNITS_DIR / art / cycle / team / f"{cycle}_{idx:02d}.png"
                    if not frame_path.is_file():
                        all_valid = False
                        detail = f"missing {frame_path.name}"
                        break
                    width, height, color_type, bpp, buf = decode_png(frame_path)
                    if (width, height, color_type) != (64, 64, 6):
                        all_valid = False
                        detail = f"{frame_path.name} is {width}x{height} ct={color_type}"
                        break
                    if not has_drawn_pixels(width, height, color_type, bpp, buf):
                        all_valid = False
                        detail = f"{frame_path.name} is empty"
                        break
                    hashes.append(hashlib.sha256(buf).hexdigest()[:12])
                check(
                    all_valid and len(hashes) == declared,
                    f"{unit_id}/{cycle}/{team} frames exist and are non-empty 64x64 RGBA",
                    detail,
                )
                check(
                    len(set(hashes)) >= 2,
                    f"{unit_id}/{cycle}/{team} has at least 2 distinct animation frames",
                    f"{len(set(hashes))}/{len(hashes)} unique",
                )


def _era_art() -> dict[str, str]:
    """ERA_ART as shipped in art_library.gd: era id -> delivered age it borrows from."""
    src = ART_LIBRARY.read_text(encoding="utf-8")
    if "const ERA_ART" not in src:
        return {}
    block = src.split("const ERA_ART", 1)[1].split("}", 1)[0]
    return dict(re.findall(r'"(\w+)":\s*"(\w+)"', block))


def _art_names(era_id: str, era_art: dict[str, str]) -> list[str]:
    names = [era_id]
    borrowed = era_art.get(era_id, era_id)
    if borrowed != era_id:
        names.append(borrowed)
    return names


# Damage-state fallback chain, mirroring ArtLibrary.DAMAGE_TAKES: a state the delivery
# has no take for falls back to the richest take below it, finally the intact drawing.
DAMAGE_FALLBACK = {
    "sound": ("",),
    "scored": ("_damaged", ""),
    "broken": ("_severe", "_damaged", ""),
    "destroyed": ("_destroyed", "_severe", "_damaged", ""),
}


def _resolve_base(era_id: str, state: str, team_suffix: str, era_art: dict[str, str]):
    for name in _art_names(era_id, era_art):
        for take in DAMAGE_FALLBACK[state]:
            tails = (take + team_suffix, take) if team_suffix else (take,)
            for tail in tails:
                path = STRUCTURES_DIR / f"base_{name}{tail}.png"
                if path.is_file():
                    return path
    return None


def _resolve_turret_sheet(era_id: str, team_suffix: str, era_art: dict[str, str]):
    for name in _art_names(era_id, era_art):
        tails = (team_suffix, "") if team_suffix else ("",)
        for tail in tails:
            path = STRUCTURES_DIR / f"turret_{name}{tail}_sheet.png"
            if path.is_file():
                return path
    return None


def _resolve_turret_still(era_id: str, team_suffix: str, era_art: dict[str, str]):
    for name in _art_names(era_id, era_art):
        tails = (team_suffix, "") if team_suffix else ("",)
        for tail in tails:
            path = STRUCTURES_DIR / f"turret_{name}{tail}.png"
            if path.is_file():
                return path
    return None


def audit_structures() -> None:
    eras = json.loads((DATA / "ages.json").read_text(encoding="utf-8")).get("eras", [])
    check(len(eras) == 12, "ages.json declares the twelve eras", str(len(eras)))
    era_art = _era_art()
    for era in eras:
        era_id = str(era["id"])
        check(era_id in era_art, f"era {era_id} declares its borrowed art age in ERA_ART",
              str(era_art.get(era_id)))
        for team_label, team_suffix in (("blue", ""), ("orange", "_orange")):
            sizes: set[tuple[int, int]] = set()
            hashes: set[str] = set()
            resolved: dict[str, object] = {}
            for state_name, _suffix in BASE_TAKES:
                path = _resolve_base(era_id, state_name, team_suffix, era_art)
                resolved[state_name] = path
                check(path is not None,
                      f"base {era_id}/{team_label}/{state_name} resolves to a drawing",
                      path.name if path else "no take in the fallback chain")
                if path is None:
                    continue
                width, height, color_type, bpp, buf = decode_png(path)
                check(
                    color_type == 6 and has_drawn_pixels(width, height, color_type, bpp, buf),
                    f"base {era_id}/{team_label}/{state_name} is non-empty RGBA",
                    f"{width}x{height} ct={color_type}",
                )
                sizes.add((width, height))
                hashes.add(hashlib.sha256(buf).hexdigest()[:12])
            check(
                len(sizes) == 1,
                f"base {era_id}/{team_label} damage takes share one canvas size",
                str(sorted(sizes)),
            )
            # Distinct sprites only where the delivery ships distinct takes: an era with
            # its own four takes must show four; a borrowing era must at least show the
            # intact and the damaged drawing as different sprites, never one file for
            # every state.
            own_takes = sum(
                1 for _state, suffix in BASE_TAKES
                if (STRUCTURES_DIR / f"base_{era_id}{suffix}{team_suffix}.png").is_file()
            )
            expected_distinct = own_takes if own_takes == len(BASE_TAKES) else 2
            check(
                len(hashes) >= expected_distinct,
                f"base {era_id}/{team_label} has distinct damage-state sprites",
                f"{len(hashes)} distinct, own takes {own_takes}",
            )

            sheet_path = _resolve_turret_sheet(era_id, team_suffix, era_art)
            if sheet_path is None:
                # No sheet in the chain: battle.gd falls back to the still, so hold the
                # still to the same existence/RGBA bar instead of skipping the era.
                still = _resolve_turret_still(era_id, team_suffix, era_art)
                check(still is not None,
                      f"turret {era_id}/{team_label} resolves to a still (no sheet shipped)",
                      still.name if still else "no sheet and no still in the chain")
                if still is not None:
                    width, height, color_type, bpp, buf = decode_png(still)
                    check(
                        color_type == 6 and width > 0 and height > 0
                        and has_drawn_pixels(width, height, color_type, bpp, buf),
                        f"turret {era_id}/{team_label} still is non-empty RGBA",
                        f"{width}x{height} ct={color_type}",
                    )
                continue
            check(True, f"turret {era_id}/{team_label} 4-frame sheet resolves", sheet_path.name)
            width, height, color_type, bpp, buf = decode_png(sheet_path)
            check(
                color_type == 6 and width % TURRET_FRAME_COUNT == 0 and height > 0,
                f"turret {era_id}/{team_label} sheet divides evenly into 4 RGBA frames",
                f"{width}x{height} ct={color_type}",
            )
            cell_w = width // TURRET_FRAME_COUNT
            cell_hashes = []
            all_drawn = True
            for frame_idx in range(TURRET_FRAME_COUNT):
                x0 = frame_idx * cell_w
                x1 = (frame_idx + 1) * cell_w
                if not has_drawn_pixels(width, height, color_type, bpp, buf, x0, x1):
                    all_drawn = False
                cell_hashes.append(cell_hash(width, height, bpp, buf, x0, x1))
            check(
                all_drawn,
                f"turret {era_id}/{team_label} sheet has drawn pixels in all 4 cells",
            )
            check(
                len(set(cell_hashes)) >= 3 and cell_hashes[2] != cell_hashes[0],
                f"turret {era_id}/{team_label} sheet has distinct fire/recoil frames",
                f"{len(set(cell_hashes))}/4 unique",
            )

def audit_wiring() -> None:
    art_src = ART_LIBRARY.read_text(encoding="utf-8")
    battle_src = BATTLE_SCRIPT.read_text(encoding="utf-8")

    check(
        'turret_%s%s_sheet.png" % [name, tail]' in art_src
        and 'turret_%s_sheet%s.png' not in art_src,
        "ArtLibrary.turret_sheet resolves turret_<era>_orange_sheet.png for enemy team",
    )
    check(
        'elif f.anim != null and f.anim.animation == "attack" and f.anim.is_playing():'
        in battle_src,
        "Battle._sync_views keeps active unit attack cycle playing during cooldown hold",
    )
    check(
        '_play(f, "hit", true)' not in battle_src,
        "Battle._sync_views does not force-restart hit cycle every frame",
    )
    check(
        "f.anim.frame = 0" in battle_src and "f.anim.frame_progress = 0.0" in battle_src,
        "Battle._play resets frame index when force-replaying a cycle",
    )
    check(
        'elif f.anim.animation == "attack" and f.anim.is_playing():' in battle_src,
        "Battle._apply_unit_motion applies lunge across the full attack swing",
    )
    check(
        'state == "damaged"' not in battle_src and 'state == "scored"' in battle_src,
        "Battle structure damage soot checks declared 'scored' state",
    )
    check(
        "sprite.frame = clampi(sprite.frame, 0, maxi(sprite.hframes - 1, 0))" in battle_src
        and "_fit_structure_art(sprite, Vector2(width, height), fit)" in battle_src
        and "sprite.position = Vector2(-frame.x * scale_factor * 0.5, -drawn_height)" in battle_src,
        "Battle._redress_structures clamps turret frame index and re-seats sprite position",
    )


def main() -> int:
    audit_units()
    audit_structures()
    audit_wiring()
    return finish("animation_audit")


if __name__ == "__main__":
    raise SystemExit(main())
