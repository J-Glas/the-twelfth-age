"""Deterministic checks on what art actually reached the game (REQ-C01, C02, C05, D05, H04).

The pipeline has its own gates; this checks the integration boundary instead. Four things
matter and none of them is taste:

1. `game/assets/units/` is exactly what `scripts/sync_game_assets.py` would produce - no
   hand-copied PNG, no stale frame.
2. The review status in the manifest is derived from the human acceptance record, and
   nothing anywhere claims that provisional art is approved.
3. Any audio in the project has a recorded licence, or there is none.
4. The art bible and the Phase 03 checker cite the same gates and the same numbers
   (REQ-H04). The document is compared with the code that enforces it - the limits are
   imported from `tests/phase03_qa.py`, not copied - so a changed threshold in one place
   and not the other is a red suite instead of a stale sentence (D70).

Run:
    tools/venv/Scripts/python.exe tests/asset_integrity.py
"""

from __future__ import annotations

import ast
import importlib.util
import io
import json
import re
import subprocess
import sys
from pathlib import Path

from PIL import Image

from checklib import check, finish

ROOT = Path(__file__).resolve().parents[1]
GAME = ROOT / "game"
UNITS = GAME / "assets" / "units"
MANIFEST = UNITS / "units_manifest.json"
ACCEPTANCE = ROOT / "reports" / "human_acceptance_phase03.json"
LICENCES = ROOT / "docs" / "LICENSES.md"
SYNC = ROOT / "scripts" / "sync_game_assets.py"
CLEAN = ROOT / "pipelines" / "clean_unit_frames.py"
# The studio's frame guides (see pipelines/clean_unit_frames.py). Team disc and ground guide
# are the only pixels drawn in a saturated team hue; every art pixel is muted.
GUIDE_COLOURS = {(36, 96, 214), (238, 122, 14)}
ART_BIBLE = ROOT / "docs" / "ART_BIBLE.md"
DECISIONS = ROOT / "docs" / "DECISIONS.md"
QA_CHECKER = ROOT / "tests" / "phase03_qa.py"
# REQ-K05: the UI marks are drawn by a committed generator and enter the game through the
# sanctioned sync. Both facts are checkable, so neither is left as a claim in a report.
STAGE07 = ROOT / "assets" / "phase07"
PRESETS = GAME / "export_presets.cfg"
HUD = GAME / "scripts" / "hud.gd"

CYCLES = ("idle", "walk", "attack", "hit", "death")
TEAMS = ("blue", "orange")
AUDIO_SUFFIXES = {".wav", ".ogg", ".mp3", ".flac"}

GATES_HEADING = "### The gates in force"
SUPERSEDED_HEADING = "### The Phase 02.1 numbers these replaced"
GATE_KEY = re.compile(r"`([a-z][a-z0-9_]*)`")
CONSTANT = re.compile(r"`([A-Z][A-Z0-9_]+)`")
COMPARISON = re.compile(r"(<=|>=|<|>)\s*([0-9]+(?:\.[0-9]+)?)")
BAND = re.compile(r"([0-9]+(?:\.[0-9]+)?)\s*-\s*([0-9]+(?:\.[0-9]+)?)")
DECISION = re.compile(r"\bD([0-9]{1,3})\b")



def _section(text: str, heading: str) -> str:
    """One markdown section: from its heading to the next '### ' heading."""
    start = text.index(heading)
    end = text.find("\n### ", start + len(heading))
    return text[start:] if end < 0 else text[start:end]


def _tables(section: str) -> list[list[list[str]]]:
    """The markdown tables of a section, each a list of rows of stripped cells."""
    tables: list[list[list[str]]] = []
    rows: list[list[str]] = []
    for line in section.splitlines():
        if line.startswith("|"):
            cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
            if all(set(cell) <= set("-: ") for cell in cells):
                continue
            rows.append(cells)
        elif rows:
            tables.append(rows)
            rows = []
    if rows:
        tables.append(rows)
    return tables


def _qa_limits():
    """The Phase 03 checker as a module, so its limits are read, not copied."""
    spec = importlib.util.spec_from_file_location("phase03_qa_limits", QA_CHECKER)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _checker_gate_keys() -> set[str]:
    """Every gate name the checker can emit, read from its own source."""
    tree = ast.parse(QA_CHECKER.read_text(encoding="utf-8"))
    keys: set[str] = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Assign):
            continue
        for target in node.targets:
            if (isinstance(target, ast.Name) and target.id == "gates"
                    and isinstance(node.value, ast.Dict)):
                keys |= {key.value for key in node.value.keys
                         if isinstance(key, ast.Constant) and isinstance(key.value, str)}
            elif (isinstance(target, ast.Subscript) and isinstance(target.value, ast.Name)
                  and target.value.id == "gates" and isinstance(target.slice, ast.Constant)
                  and isinstance(target.slice.value, str)):
                keys.add(target.slice.value)
    return keys


def _numeric_literals() -> set[float]:
    """Numbers that appear inline in the checker, for the limits it does not name."""
    tree = ast.parse(QA_CHECKER.read_text(encoding="utf-8"))
    return {float(node.value) for node in ast.walk(tree)
            if isinstance(node, ast.Constant) and isinstance(node.value, (int, float))
            and not isinstance(node.value, bool)}


def _number(cell: str) -> float | None:
    cell = cell.strip().lower()
    return None if cell in {"n/a", "-", ""} else float(cell)


def _guide_pixels(path: Path) -> int:
    """Guide-coloured pixels in a shipped frame, read without decoding the whole image twice."""
    image = Image.open(path).convert("RGBA")
    data = image.tobytes()
    count = 0
    for index in range(0, len(data), 4):
        if data[index + 3] and (data[index], data[index + 1], data[index + 2]) in GUIDE_COLOURS:
            count += 1
    return count


def main() -> int:
    python = ROOT / "tools" / "venv" / "Scripts" / "python.exe"
    if not python.is_file():
        python = Path(sys.executable)

    probe = Image.new("RGBA", (4, 4), (10, 20, 30, 255))
    encoded = []
    for level in (0, 9):
        buffer = io.BytesIO()
        probe.save(buffer, format="PNG", compress_level=level)
        encoded.append(buffer.getvalue())
    check(encoded[0] != encoded[1]
          and _png_pixels(encoded[0]) == _png_pixels(encoded[1]),
          "the PNG comparator ignores compression bytes when the pixels agree")
    altered = probe.copy()
    altered.putpixel((0, 0), (30, 20, 10, 255))
    buffer = io.BytesIO()
    altered.save(buffer, format="PNG", compress_level=0)
    check(_png_pixels(encoded[0]) != _png_pixels(buffer.getvalue()),
          "the PNG comparator rejects a changed pixel")

    # 1. The tree on disk is exactly what a sync produces.
    result = subprocess.run(
        [str(python), str(SYNC), "--check"], capture_output=True, text=True, cwd=ROOT
    )
    check(result.returncode == 0, "the synced art tree matches its source",
          (result.stderr or "").strip()[:300])

    # 1b. The zero-slop rule at the pixel level: no delivered frame carries the studio's baked
    # team disc or ground guide into the game. This is measured on the PNGs the game loads, not
    # on the delivery, so a hand-copied frame or a stale clean fails here as well.
    cleaned = subprocess.run(
        [str(python), str(CLEAN), "--check"], capture_output=True, text=True, cwd=ROOT
    )
    check(cleaned.returncode == 0, "the cleaned frames are up to date with the delivery",
          (cleaned.stderr or "").strip()[:300])
    # The rule is the studio delivery's rule: its guide disc and ground guide were drawn in the
    # two saturated team hues, and the cleaning pass removes them. The pixel package stages its
    # team badge in those same two hues on purpose (ART_BIBLE section 8: blue disc, orange
    # diamond, colour never the only channel), so the rule follows the source a sheet came from
    # - `origin` in the manifest - instead of the palette alone. A frame that is not from the
    # delivery cannot carry a delivery guide, and a delivery frame still cannot hide one.
    origins = {unit_id: str(entry.get("origin", "")) for unit_id, entry in (
        json.loads(MANIFEST.read_text(encoding="utf-8")).get("units", {})
        if MANIFEST.is_file() else {}).items()}
    check(all(origin in {"phase03_clean", "phase11_pixel_units"} for origin in origins.values()),
          "every integrated art sheet records the staged source it was copied from",
          ", ".join(sorted({origin for origin in origins.values()
                            if origin not in {"phase03_clean", "phase11_pixel_units"}})))
    guides = 0
    frames = 0
    for path in sorted(UNITS.glob("*/*/*/*.png")):
        frames += 1
        if origins.get(path.parent.parent.parent.name, "") != "phase03_clean":
            continue
        guides += _guide_pixels(path)
    # The frame count is the sum the manifest declares, not a floor: a floor let a lost cycle
    # pass as long as another unit was generous.
    declared = sum(
        int(cycle.get("frames", 0)) * len(cycle.get("teams", []))
        for entry in json.loads(MANIFEST.read_text(encoding="utf-8")).get("units", {}).values()
        for cycle in entry.get("cycles", {}).values()
    ) if MANIFEST.is_file() else -1
    check(frames == declared, "the unit frames that ship are exactly the ones accounted for",
          "%d on disk vs %d declared" % (frames, declared))
    check(guides == 0, "no shipped unit frame carries a baked team disc or ground guide",
          f"{guides} guide pixel(s)")

    # 1c. The outside-art gate (Hybrid Option C). Nothing in assets/packs/ may reach game/
    # while it fails its contract: a wrong canvas, padding under the feet, a unit missing a
    # team, or a sheet that reads as facing left while it declares right-facing. The gate is
    # run as a process here for the same reason as the sync check - the suite has to see the
    # exit code a pipeline would see.
    gate = ROOT / "scripts" / "validate_asset_packs.py"
    check(gate.is_file(), "the assets/packs gate exists", str(gate))
    if gate.is_file():
        packs = subprocess.run(
            [str(python), str(gate)], capture_output=True, text=True, cwd=ROOT
        )
        detail = (packs.stdout or "").strip().splitlines()
        check(packs.returncode == 0, "every staged pack passes the intake gate",
              detail[-1][:300] if detail else "")
        # The gate is only worth having if it moves: mirroring a shipped sheet is a
        # right-facing frame turned into a left-facing one, and the rule has to catch it.
        proof = subprocess.run(
            [str(python), str(gate), "--self-test"], capture_output=True, text=True, cwd=ROOT
        )
        check(proof.returncode == 0, "the facing rule catches a mirrored sheet",
              (proof.stdout or "").strip()[:300])

    # 1d. The licence registry and the notices it generates. A notice that drifted from the
    # registry would be a claim about terms nobody checked, so the file is a rendering and the
    # suite holds it to its source.
    registry = ROOT / "assets" / "packs" / "LICENSES.json"
    notices = ROOT / "scripts" / "generate_third_party_notices.py"
    check(registry.is_file(), "the licence registry exists", str(registry.relative_to(ROOT)))
    check(notices.is_file(), "the notices generator exists", str(notices.relative_to(ROOT)))
    if registry.is_file() and notices.is_file():
        rendered = subprocess.run(
            [str(python), str(notices), "--check"], capture_output=True, text=True, cwd=ROOT
        )
        check(rendered.returncode == 0,
              "THIRD_PARTY_NOTICES.md is generated from the registry, not hand-written",
              (rendered.stderr or rendered.stdout).strip()[:300])
        terms = json.loads(registry.read_text(encoding="utf-8"))
        ceiling = float(terms.get("budget", {}).get("ceiling", -1))
        check(ceiling == 0.0, "the art budget is still zero", str(ceiling))
        unclear = [entry["id"] for entry in terms.get("entries", [])
                   if not entry.get("terms", {}).get("distribution_on_steam")
                   or entry.get("terms", {}).get("royalties_or_fees") != "none"]
        check(not unclear, "every recorded artefact allows Steam distribution with no royalties",
              ", ".join(unclear))

    # 2. The manifest exists and is well formed.
    check(MANIFEST.is_file(), "units_manifest.json exists")
    if not MANIFEST.is_file():
        return _report()
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    units = manifest.get("units", {})
    acceptance = json.loads(ACCEPTANCE.read_text(encoding="utf-8"))
    # The roster decides how many art sets exist, and a floor cannot catch a half-imported
    # roster: an art set missing from game/assets/units/ is a unit that draws nothing. The
    # expected number is derived from game/data/units.json, so adding a unit to the roster
    # without its art fails here instead of shipping a blank sprite.
    roster = json.loads((ROOT / "game" / "data" / "units.json").read_text(encoding="utf-8"))
    wanted = {str(row.get("art", "")) for row in roster.get("units", [])}
    check(len(units) == len(wanted),
          "every art set the roster names is integrated, and no other", 
          "%d integrated vs %d named" % (len(units), len(wanted)))
    check(set(units) == wanted, "the integrated art sets are exactly the ones the roster names",
          ", ".join(sorted(set(units) ^ wanted)))

    accepted_total = 0
    cycle_total = 0
    for unit_id, entry in units.items():
        statuses = entry.get("status", {})
        for cycle in CYCLES:
            check(cycle in statuses, f"{unit_id} records a status for {cycle}")
            status = statuses.get(cycle, "MISSING")
            check(status in {"ACCEPTED", "PROVISIONAL"},
                  f"{unit_id}/{cycle} has a legal status", status)
            # The record a human edits is the only source of ACCEPTED.
            reviewed = acceptance.get("units", {}).get(unit_id, {}).get(cycle)
            expected = "ACCEPTED" if reviewed == "ACCEPTED" else "PROVISIONAL"
            check(status == expected, f"{unit_id}/{cycle} status is derived, not authored",
                  f"{status} vs {expected}")
            cycle_total += 1
            if status == "ACCEPTED":
                accepted_total += 1
            for team in TEAMS:
                directory = UNITS / unit_id / cycle / team
                check(directory.is_dir(), f"{unit_id}/{cycle}/{team} frames are present")
                if directory.is_dir():
                    frames = sorted(directory.glob("*.png"))
                    expected_frames = int(entry.get("cycles", {}).get(cycle, {}).get("frames", -1))
                    check(len(frames) == expected_frames,
                          f"{unit_id}/{cycle}/{team} ships exactly the declared frame count",
                          "%d on disk vs %d declared" % (len(frames), expected_frames))

    accepted_record = sum(
        1
        for unit in acceptance.get("units", {}).values()
        for value in unit.values()
        if value == "ACCEPTED"
    )
    check(accepted_total == accepted_record,
          "the manifest agrees with the human acceptance record",
          f"{accepted_total} vs {accepted_record}")
    print(f"      {accepted_total} of {cycle_total} unit cycles are human-accepted; "
          f"the rest are provisional")

    # 3. Nothing claims approval that is not approval.
    text = MANIFEST.read_text(encoding="utf-8").lower()
    check('"approved"' not in text, "the manifest never uses the word approved as a status")
    check("provisional" in text,
          "the manifest states that provisional art exists and is not approved")
    for unit_id, entry in units.items():
        if entry.get("provisional"):
            check(any(s == "PROVISIONAL" for s in entry.get("status", {}).values()),
                  f"{unit_id} is marked provisional and says so")

    # 4. Audio, if any, is licensed.
    audio = [p for p in GAME.rglob("*") if p.suffix.lower() in AUDIO_SUFFIXES]
    if audio:
        licences = LICENCES.read_text(encoding="utf-8") if LICENCES.is_file() else ""
        for path in audio:
            check(path.name in licences,
                  f"audio {path.name} has a recorded licence entry")
    else:
        check(True, "no audio ships, which is an acceptable position (REQ-D05)")
    print("      audio position: " + ("present and checked" if audio else "absent by design"))

    # 5. The art bible and the Phase 03 checker cite the same gates and the same numbers.
    bible = ART_BIBLE.read_text(encoding="utf-8")
    limits = _qa_limits()
    gate_table, profile_table = _tables(_section(bible, GATES_HEADING))[:2]

    documented = {}
    for row in gate_table[1:]:
        keys = GATE_KEY.findall(row[0])
        documented[keys[0] if keys else row[0]] = row
    emitted = _checker_gate_keys()
    check(set(documented) == emitted,
          "the art bible documents exactly the gates the checker emits",
          "only in the bible: " + (", ".join(sorted(set(documented) - emitted)) or "none")
          + "; only in the checker: " + (", ".join(sorted(emitted - set(documented))) or "none"))

    inline = _numeric_literals()
    for gate, row in documented.items():
        limit_text, constant_cell = row[1], row[2]
        names = CONSTANT.findall(constant_cell)
        comparisons = COMPARISON.findall(limit_text)
        if names and comparisons and len(names) == len(comparisons):
            for name, (_op, value) in zip(names, comparisons):
                actual = getattr(limits, name, None)
                check(actual is not None and abs(float(actual) - float(value)) < 1e-9,
                      f"art bible and checker agree on {gate}: {name} = {value}",
                      f"the bible says {value}, {name} is {actual}")
        elif names:
            for name in names:
                check(hasattr(limits, name),
                      f"the art bible names a limit the checker holds: {name}")
        else:
            for _op, value in comparisons:
                check(float(value) in inline,
                      f"the art bible's inline limit for {gate} exists in the checker",
                      f"{value} does not appear in tests/phase03_qa.py")

    profiles = limits.PROFILES
    documented_profiles = {row[0]: row for row in profile_table[1:]}
    check(set(documented_profiles) == set(profiles),
          "the art bible documents exactly the cycle profiles the checker has",
          ", ".join(sorted(set(documented_profiles) ^ set(profiles))))
    for cycle, row in documented_profiles.items():
        if cycle not in profiles:
            continue
        entry = profiles[cycle]
        band = BAND.search(row[3])
        check(_number(row[1]) == entry["height"] and _number(row[2]) == entry["aspect"],
              f"art bible and checker agree on the {cycle} profile spreads",
              f"the bible says {row[1]} / {row[2]}, the checker has "
              f"{entry['height']} / {entry['aspect']}")
        check(band is not None
              and (float(band.group(1)), float(band.group(2))) == tuple(entry["mean_iou"]),
              f"art bible and checker agree on the {cycle} mean IoU band",
              f"the bible says {row[3]}, the checker has {entry['mean_iou']}")

    decisions = DECISIONS.read_text(encoding="utf-8")
    cited = sorted({int(n) for n in DECISION.findall(bible)})
    unknown = [f"D{n}" for n in cited if f"| D{n} |" not in decisions]
    check(not unknown, "every decision the art bible cites exists in docs/DECISIONS.md",
          ", ".join(unknown))
    check("D70" in _section(bible, SUPERSEDED_HEADING),
          "the Phase 02.1 numbers that are no longer gates are recorded with a decision")

    # 5. REQ-K05: the icon and the glyph set are the committed generator's own bytes, and
    #    they reached the pack unchanged. The expected bytes are recomputed here, so a
    #    hand-edited, borrowed or stale PNG is red even though the file exists - the gate
    #    this replaced asserted only that three files were present, which is why a build
    #    with `application/icon=""` and four missing glyphs reported PASS.
    icons = _ui_icons_module()
    if icons is None:
        check(False, "the UI icon generator is importable",
              "pipelines/phase07_ui_icons.py is missing")
    else:
        try:
            expected = icons.expected_assets()
        except SystemExit as exc:  # the generator cannot draw a mark the data names
            check(False, "the generator can draw every mark the data names", str(exc))
            expected = {}
        glyphs = sorted(name for name in expected if name != "ui/icon.png")
        check(len(glyphs) >= 7 and "ui/icon.png" in expected,
              "the set is the application icon plus a glyph per named mark",
              f"{len(glyphs)} glyph(s): {', '.join(Path(g).stem for g in glyphs)}")
        for relative in sorted(expected):
            payload = expected[relative]
            staged = STAGE07 / relative
            check(staged.is_file() and _same_png_pixels(staged, payload),
                  f"staged {relative} is the generator's own output",
                  "missing" if not staged.is_file() else "pixels differ from the drawing")
            synced = GAME / "assets" / relative
            check(synced.is_file() and _same_png_pixels(synced, payload),
                  f"packaged {relative} reached the game unchanged",
                  "missing from game/assets" if not synced.is_file() else "sync is stale")

        icon = _preset_icon_path()
        check(icon is not None,
              "the export preset names an application icon",
              'application/icon is empty: the build would ship the engine default')
        if icon:
            check((GAME / icon).is_file(),
                  "the icon the preset names exists in the project", icon)

        # T-005: the pixel 9-slice interface chrome is also a committed generator's own bytes,
        # and it reached the game unchanged. The plates are the drawing, so a plate that was
        # hand-edited after generation is red here instead of shipping as a half-drawn frame.
        chrome = _chrome_module()
        if chrome is None:
            check(False, "the interface chrome generator is importable",
                  "pipelines/phase10_hud_pixel.py is missing")
        else:
            plates = chrome.expected_assets()
            check(len(plates) >= 26,
                  "the chrome set is a plate per era plus the two shared plates",
                  f"{len(plates)} plate(s)")
            stale = []
            for relative, payload in sorted(plates.items()):
                staged = ROOT / "assets" / "phase10" / relative
                synced = GAME / "assets" / relative
                if not staged.is_file() or not _same_png_pixels(staged, payload):
                    stale.append(f"staged {relative}")
                elif not synced.is_file() or not _same_png_pixels(synced, payload):
                    stale.append(f"packaged {relative}")
            check(not stale,
                  "every interface plate is the generator's own pixels, staged and packaged",
                  ", ".join(stale[:4]) or f"{len(plates)} plate(s) match")

        portraits = _portraits_module()
        if portraits is None:
            check(False, "the unit portrait generator is importable",
                  "pipelines/phase12_unit_portraits.py is missing")
        else:
            try:
                faces = portraits.expected_assets()
            except SystemExit as exc:
                check(False, "the generator can derive every portrait from the shipped units",
                      str(exc))
                faces = {}
            declared_units = sum(len(era.get("units", [])) for era in json.loads(
                (GAME / "data" / "ages.json").read_text(encoding="utf-8")).get("eras", []))
            check(len(faces) == declared_units,
                  "the portrait set has one portrait per declared era-roster unit",
                  f"{len(faces)} portrait(s)")
            stale_faces = []
            for relative, payload in sorted(faces.items()):
                staged = ROOT / "assets" / "phase12" / relative
                synced = GAME / "assets" / relative
                if not staged.is_file() or not _same_png_pixels(staged, payload):
                    stale_faces.append(f"staged {relative}")
                elif not synced.is_file() or not _same_png_pixels(synced, payload):
                    stale_faces.append(f"packaged {relative}")
            check(not stale_faces,
                  "every unit portrait is the generator's own pixels, staged and packaged",
                  ", ".join(stale_faces[:4]) or f"{len(faces)} portrait(s) match")

        named = sorted(set(re.findall(r'"(icon_[a-z]+)"', HUD.read_text(encoding="utf-8"))))
        unrouted = [name for name in named
                    if not (GAME / "assets" / "ui" / "icons" / f"{name}.png").is_file()]
        check(not unrouted,
              "every glyph the HUD asks for by name is packaged",
              ", ".join(unrouted) or f"{len(named)} name(s) resolve")

    return _report()


def _ui_icons_module():
    """Load the icon generator so its expected bytes drive the check, not a stored hash."""
    path = ROOT / "pipelines" / "phase07_ui_icons.py"
    if not path.is_file():
        return None
    spec = importlib.util.spec_from_file_location("phase07_ui_icons", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _chrome_module():
    """Load the interface chrome generator so its expected bytes drive the check."""
    path = ROOT / "pipelines" / "phase10_hud_pixel.py"
    if not path.is_file():
        return None
    spec = importlib.util.spec_from_file_location("phase10_hud_pixel", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _portraits_module():
    """Load the portrait generator so its expected bytes drive the check."""
    path = ROOT / "pipelines" / "phase12_unit_portraits.py"
    if not path.is_file():
        return None
    spec = importlib.util.spec_from_file_location("phase12_unit_portraits", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _preset_icon_path() -> str | None:
    """The `application/icon` value as a project-relative path, or None when it is empty."""
    if not PRESETS.is_file():
        return None
    for line in PRESETS.read_text(encoding="utf-8").splitlines():
        key, _, value = line.partition("=")
        if key.strip() != "application/icon":
            continue
        value = value.strip().strip('"')
        return value.replace("res://", "") if value else None
    return None


def _png_pixels(source: Path | bytes) -> tuple[tuple[int, int], bytes] | None:
    try:
        stream = io.BytesIO(source) if isinstance(source, bytes) else source
        with Image.open(stream) as image:
            return image.size, image.convert("RGBA").tobytes()
    except (OSError, ValueError):
        return None


def _same_png_pixels(path: Path, payload: bytes) -> bool:
    if not path.is_file():
        return False
    actual = _png_pixels(path)
    return actual is not None and actual == _png_pixels(payload)


def _report() -> int:
    return finish("assets")


if __name__ == "__main__":
    raise SystemExit(main())
