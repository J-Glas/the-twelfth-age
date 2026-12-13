#!/usr/bin/env python3
"""Guard against a GDScript class-name collision that stops the project from parsing.

Why this exists. On 2026-12-13 master stopped compiling. The reason was a name, not a
logic error: `game/scripts/team_badge.gd` declares `class_name TeamBadge`, and
`game/scripts/hud.gd` declares an inner `class TeamBadge`. Godot refuses a parse in
which an inner class hides a global script class:

    SCRIPT ERROR: Parse Error: Class "TeamBadge" hides a global script class.
       at: GDScript::reload (res://scripts/hud.gd:142)

`hud.gd` is loaded by `battle.gd`, which is loaded by `selftest.gd` and `main_menu.gd`,
so one colliding name took the whole game down: the main menu never came up and no
scene could be loaded. The build scripts and the art gates still passed, because none
of them parse the GDScript. The failure was visible only to a player.

What this gate checks. It reads every `.gd` file in the tree and finds:

  * every global class name (`class_name Foo` at the start of a line), and
  * every inner class name (`class Foo:` with leading indentation),

then it fails when an inner class name equals a global class name. It also fails when
two files declare the same global class name, which is the other way Godot rejects a
project. The gate is a pure text scan: no Godot binary, no import, no window, and it
runs in well under a second.

It is a backstop, not the primary check. The primary check is that the project
compiles: `godot --headless --path game --quit` must print no `SCRIPT ERROR`. The
gate here exists because the compile check needs an engine and a machine that can run
one, while this gate runs everywhere and pins the invariant that made the collision
an error in the first place.

    python tests/class_name_collision_check.py

Prints `ok`/`FAIL` lines and a final JSON summary via tests/checklib.py.
Exit code 0: all checks passed. Exit code 1: at least one check failed.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GAME = ROOT / "game"

sys.path.insert(0, str(ROOT / "tests"))

from checklib import check, finish  # noqa: E402

# A global class: the declaration is the first thing in the file, in column 0.
GLOBAL_RE = re.compile(r"^class_name\s+([A-Za-z_]\w*)", re.M)
# An inner class: `class Foo:` at any indentation. Godot accepts an inner class in
# column 0, so the indentation cannot be used to tell the two apart. The syntax does:
# `class Foo:` never matches `class_name Foo`, because the word "class" is followed
# by a space in one and by an underscore in the other.
INNER_RE = re.compile(r"^\s*class\s+([A-Za-z_]\w*)\s*:", re.M)


def gdscript_files() -> list[Path]:
    """Every GDScript in the game tree, skipping the engine's own import cache."""
    return sorted(
        path
        for path in GAME.rglob("*.gd")
        if ".godot" not in path.parts and "export" not in path.parts
    )


def main() -> int:
    files = gdscript_files()
    check(bool(files), "the game tree holds GDScript files", f"found {len(files)}")

    globals_by_name: dict[str, list[str]] = {}
    inner_by_name: dict[str, list[str]] = {}

    for path in files:
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:  # pragma: no cover - only on a permissions problem
            check(False, f"read {path.name}", str(exc))
            continue
        rel = path.relative_to(ROOT).as_posix()
        for name in GLOBAL_RE.findall(text):
            globals_by_name.setdefault(name, []).append(rel)
        for name in INNER_RE.findall(text):
            inner_by_name.setdefault(name, []).append(rel)

    check(bool(globals_by_name), "the game tree declares global script classes",
          f"found {len(globals_by_name)}")
    check(bool(inner_by_name), "the game tree declares inner script classes",
          f"found {len(inner_by_name)}")

    # The collision that broke master: an inner class must not hide a global one.
    collisions = sorted(set(globals_by_name) & set(inner_by_name))
    check(
        not collisions,
        "no inner class hides a global script class",
        ", ".join(
            f"{name}: global in {globals_by_name[name][0]}, inner in {inner_by_name[name][0]}"
            for name in collisions
        ),
    )

    # The other way Godot rejects a project: two files claim the same global name.
    duplicates = sorted(name for name, paths in globals_by_name.items() if len(paths) > 1)
    check(
        not duplicates,
        "no global script class name is declared twice",
        ", ".join(
            f"{name}: {', '.join(sorted(globals_by_name[name]))}" for name in duplicates
        ),
    )

    # A name Godot reserves for itself. Declaring one of these is a parse error.
    reserved = {"GDScript", "Node", "Object", "RefCounted", "Resource", "SceneTree"}
    used = sorted(set(globals_by_name) & reserved)
    check(
        not used,
        "no global script class shadows an engine type",
        ", ".join(used),
    )

    return finish("class_name_collision", extra={"globals": len(globals_by_name),
                                                 "inners": len(inner_by_name)})


if __name__ == "__main__":
    raise SystemExit(main())
