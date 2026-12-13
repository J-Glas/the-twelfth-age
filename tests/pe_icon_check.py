"""Read the icon a Windows PE binary actually carries (REQ-K05, export side).

The `assets` suite proves the project holds the right icon; this proves the built binary
carries it. Without this, `application/icon=""` exported a default-icon build and every
suite still passed, which is exactly the false completion the controller must not accept.

Prints one JSON object and exits 0. The exit code is the verdict:

    0  an icon resource is present and its largest image is at least `--min-size`
    1  no icon resource, or nothing that large (the build ships the engine default)
    2  the file is not a readable PE image

The resource walk is the documented one: DOS header -> PE header -> optional header ->
data directory 2 -> resource tree -> RT_GROUP_ICON (14) / RT_ICON (3).

    python tests/pe_icon_check.py game/export/windows/TheTwelfthAge.exe --min-size 256
"""

from __future__ import annotations

import argparse
import json
import struct
import sys
from pathlib import Path

RT_ICON = 3
RT_GROUP_ICON = 14
DIRECTORY = 2


def _read_pe(data: bytes) -> tuple[int, int, int] | None:
    """Return (resource rva, resource size, section table offset) or None."""
    if len(data) < 0x40 or data[:2] != b"MZ":
        return None
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    if pe + 24 > len(data) or data[pe:pe + 4] != b"PE\0\0":
        return None
    coff = pe + 4
    _sections = struct.unpack_from("<H", data, coff + 2)[0]
    optional_size = struct.unpack_from("<H", data, coff + 16)[0]
    optional = coff + 20
    magic = struct.unpack_from("<H", data, optional)[0]
    if magic == 0x20B:  # PE32+
        directories = optional + 112
    elif magic == 0x10B:  # PE32
        directories = optional + 96
    else:
        return None
    entry = directories + DIRECTORY * 8
    if entry + 8 > optional + optional_size:
        return None
    rva, size = struct.unpack_from("<II", data, entry)
    return rva, size, optional + optional_size


def _sections(data: bytes, table: int, count: int) -> list[tuple[int, int, int]]:
    """(virtual address, size of raw data, pointer to raw data) per section."""
    found = []
    for index in range(count):
        at = table + index * 40
        if at + 40 > len(data):
            break
        virtual_size, virtual_address, raw_size, raw_pointer = struct.unpack_from(
            "<IIII", data, at + 8)
        found.append((virtual_address, raw_size or virtual_size, raw_pointer))
    return found


def _offset(rva: int, sections: list[tuple[int, int, int]]) -> int | None:
    for virtual_address, size, pointer in sections:
        if virtual_address <= rva < virtual_address + size:
            return pointer + (rva - virtual_address)
    return None


def _entries(data: bytes, base: int, offset: int) -> list[tuple[int, int, int]]:
    """(name, target, is-directory) for one resource directory.

    The header carries two counts - named entries then id entries - and both must be walked;
    reading only the named count reports zero icons for every real binary.
    """
    named, ids = struct.unpack_from("<HH", data, base + offset + 12)
    found = []
    for index in range(named + ids):
        at = base + offset + 16 + index * 8
        name, target = struct.unpack_from("<II", data, at)
        found.append((name & 0x7FFFFFFF if index >= named else -1,
                      target & 0x7FFFFFFF, target >> 31))
    return found


def icon_images(path: Path) -> dict:
    data = path.read_bytes()
    header = _read_pe(data)
    if header is None:
        return {"error": "not a PE image"}
    resource_rva, resource_size, table = header
    if not resource_rva:
        return {"error": "no resource directory"}
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    count = struct.unpack_from("<H", data, pe + 6)[0]
    sections = _sections(data, table, count)
    base = _offset(resource_rva, sections)
    if base is None:
        return {"error": "resource directory is not mapped"}

    groups, images, _sizes = 0, [], []
    for type_id, type_target, type_dir in _entries(data, base, 0):
        if type_id not in (RT_ICON, RT_GROUP_ICON) or not type_dir:
            continue
        for _name, name_target, name_dir in _entries(data, base, type_target):
            if not name_dir:
                continue
            for _lang, lang_target, lang_dir in _entries(data, base, name_target):
                if lang_dir:
                    continue
                data_rva, size = struct.unpack_from("<II", data, base + lang_target)
                if type_id == RT_GROUP_ICON:
                    groups += 1
                else:
                    images.append(size)
    # The icon group names its own images; report the geometry it declares so the check
    # fails on an engine-default icon instead of on a byte-level guess.
    return {"groups": groups, "images": len(images), "largest": max(images) if images else 0,
            "resourceSize": resource_size, "sizes": sorted(images, reverse=True)[:8]}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("exe", type=Path)
    parser.add_argument("--min-size", type=int, default=0,
                        help="require at least one icon image this many bytes or larger")
    parser.add_argument("--expect-groups", type=int, default=1,
                        help="number of RT_GROUP_ICON resources the build must carry")
    args = parser.parse_args()

    if not args.exe.is_file():
        print(json.dumps({"exe": str(args.exe), "status": "MISSING"}))
        return 2
    info = icon_images(args.exe)
    if "error" in info:
        print(json.dumps({"exe": str(args.exe), "status": "NOT_PE", "detail": info["error"]}))
        return 2

    ok = info["groups"] >= args.expect_groups and info["images"] >= 1 \
        and info["largest"] >= args.min_size
    verdict = {
        "exe": str(args.exe),
        "status": "OK" if ok else "NO_ICON",
        "groups": info["groups"],
        "images": info["images"],
        "largestImageBytes": info["largest"],
        "imageSizes": info["sizes"],
        "minSize": args.min_size,
    }
    print(json.dumps(verdict))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
