#!/usr/bin/env python3
"""Check that player-facing documentation tracks the shipped controls and data.

The game does not use a remappable project input map: battle shortcuts are explicit key
handling in ``game/scripts/hud.gd``, while camera panning is explicit in
``game/scripts/battle.gd``. This checker reads those implementations instead of trusting a
secondhand control list. It also checks the documented era and unit names against the canonical
JSON data and rejects copied tuning numbers: player docs may explain rules, but balance values
must continue to live only in ``game/data``. It also guards active release and QA documentation
against silently retaining the pre-rename executable or release title. Verified build evidence
inside ``docs/release/RELEASE_BLOCKERS.md`` section 2 is deliberately excluded because
``README.md`` preserves historical build records under the names they had when produced.

Usage:
    python3 tests/player_docs_check.py

Prints one JSON line and exits nonzero when a check fails.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GUIDE_PATH = ROOT / "docs" / "PLAYER_GUIDE.md"
README_PATH = ROOT / "README.md"
PLAYER_README_PATH = ROOT / "docs" / "release" / "PLAYER_README.txt"
ITCH_BETA_KIT_PATH = ROOT / "docs" / "release" / "ITCH_BETA_KIT.md"
ANNOUNCEMENT_PATH = ROOT / "docs" / "release" / "BETA_ANNOUNCEMENT.md"
GUIDE_STRINGS_PATH = ROOT / "game" / "data" / "guide" / "guide_strings.json"

STALE_RELEASE_IDENTITY_TOKENS = (
    "AgeEvolution.exe",
    "AgeEvolution-OpenBeta",
    "age-evolution-beta-",
    "age-evolution:windows",
    "Age Evolution - Open Beta v0.1",
    "Age Evolution Open Beta v0.1",
    "Age Evolution — Open Beta v0.1",
    "Age Evolution – Open Beta v0.1",
)
RELEASE_BLOCKERS_RELATIVE = "docs/release/RELEASE_BLOCKERS.md"
RELEASE_IDENTITY_EXPECTATIONS = {
    "docs/RELEASE_CHECKLIST.md": (
        "The Twelfth Age - Open Beta v0.1",
        "TheTwelfthAge.exe",
        "TheTwelfthAge-OpenBeta-v0.1-win64.zip",
    ),
    "docs/release-checklist.md": (
        "The Twelfth Age - Open Beta v0.1",
        "TheTwelfthAge.exe",
        "TheTwelfthAge-OpenBeta-v0.1-win64.zip",
    ),
    "docs/windows-verification.md": (
        "The Twelfth Age - Open Beta v0.1",
        "TheTwelfthAge.exe",
        "TheTwelfthAge-OpenBeta-v0.1-win64.zip",
    ),
    "docs/STATE.md": ("The Twelfth Age - Open Beta v0.1",),
    "docs/TASKS.md": ("The Twelfth Age - Open Beta v0.1",),
    "docs/qa/HUMAN_PLAYTEST_SCRIPT.md": ("TheTwelfthAge.exe",),
    "docs/qa/SOAK_TEST.md": ("TheTwelfthAge.exe",),
    "docs/stages/03_qa_and_export/CONTEXT.md": ("The Twelfth Age - Open Beta v0.1",),
    "docs/RELEASE_PROCESS.md": ("The Twelfth Age",),
    "docs/release/ITCH_IO_RELEASE_CHECKLIST.md": (
        "The Twelfth Age - Open Beta v0.1",
        "TheTwelfthAge.exe",
        "TheTwelfthAge-OpenBeta-v0.1-win64.zip",
    ),
    "docs/release/PACKAGING.md": (
        "The Twelfth Age",
        "TheTwelfthAge.exe",
        "TheTwelfthAge-OpenBeta-v0.1-win64.zip",
    ),
}

CHECKS = 0
FAILED: list[str] = []


def expect(condition: object, message: str) -> None:
    global CHECKS
    CHECKS += 1
    if not condition:
        FAILED.append(message)


def read(path: Path) -> str:
    expect(path.is_file(), f"missing file: {path.relative_to(ROOT)}")
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def key_handler_block(hud: str) -> str:
    start = hud.find("func handle_key_code")
    end = hud.find("\nvar _key_state", start)
    return hud[start:end] if start >= 0 and end > start else ""


def number_pattern(value: float) -> str:
    if float(value).is_integer():
        token = str(int(value))
    else:
        token = ("%f" % float(value)).rstrip("0").rstrip(".")
    return rf"(?<![\w.]){re.escape(token)}(?![\w.])"


def collapse_ws(text: str) -> str:
    return re.sub(r"\s+", " ", text)


def release_identity_scan_text(relative: str, text: str) -> tuple[str, bool]:
    """Remove only the explicitly labelled historical build-evidence section."""
    if relative != RELEASE_BLOCKERS_RELATIVE:
        return text, True
    match = re.search(
        r"^## 2\. Verification Results \(Executed in This Branch\)\n.*?(?=^## 3\.)",
        text,
        flags=re.MULTILINE | re.DOTALL,
    )
    if match is None:
        return text, False
    return text[:match.start()] + text[match.end():], True


def active_release_qa_doc_paths() -> list[Path]:
    explicit = [
        ROOT / "docs" / "RELEASE_CHECKLIST.md",
        ROOT / "docs" / "release-checklist.md",
        ROOT / "docs" / "windows-verification.md",
        ROOT / "docs" / "RELEASE_PROCESS.md",
        ROOT / "docs" / "STATE.md",
        ROOT / "docs" / "TASKS.md",
        ROOT / "docs" / "PLAYER_GUIDE.md",
        ROOT / "docs" / "KNOWN_ISSUES.md",
        ROOT / "docs" / "release-readiness-18-00.md",
        ROOT / "docs" / "beta-triage.md",
        ROOT / "docs" / "stages" / "03_qa_and_export" / "CONTEXT.md",
    ]
    discovered = sorted((ROOT / "docs" / "release").glob("*.md"))
    discovered += sorted((ROOT / "docs" / "release").glob("*.txt"))
    discovered += sorted((ROOT / "docs" / "qa").glob("*.md"))
    return list(dict.fromkeys(explicit + discovered))


def canonical_tuning_numbers() -> list[float]:
    sensitive_keys = {
        "advance_experience",
        "base_health",
        "supply_per_second",
        "cost",
        "health",
        "damage",
        "attack_range",
        "attack_interval",
        "move_speed",
        "projectile_speed",
        "splash_radius",
        "bounty",
        "cooldown",
        "radius",
        "starting_supplies",
        "supply_cap",
        "time_limit_seconds",
    }
    values: set[float] = set()
    for data_path in sorted((ROOT / "game" / "data").glob("*.json")):
        try:
            payload = json.loads(data_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            continue

        def walk(node: object) -> None:
            if isinstance(node, dict):
                for key, child in node.items():
                    if key in sensitive_keys and isinstance(child, (int, float)):
                        # Small integers are legitimately used in player prose for era counts,
                        # card keys and ordinal instructions. Tuning values above that range
                        # have no reason to be copied into docs.
                        if float(child) > 12.0:
                            values.add(float(child))
                    walk(child)
            elif isinstance(node, list):
                for child in node:
                    walk(child)

        walk(payload)
    return sorted(values)


def main() -> int:
    guide = read(GUIDE_PATH)
    readme = read(README_PATH)
    player_readme = read(PLAYER_README_PATH)
    itch_beta_kit = read(ITCH_BETA_KIT_PATH)
    announcement = read(ANNOUNCEMENT_PATH)
    guide_strings = json.loads(read(GUIDE_STRINGS_PATH))
    hud = (ROOT / "game" / "scripts" / "hud.gd").read_text(encoding="utf-8")
    battle = (ROOT / "game" / "scripts" / "battle.gd").read_text(encoding="utf-8")
    balance = json.loads((ROOT / "game" / "data" / "balance.json").read_text(encoding="utf-8"))
    ages = json.loads((ROOT / "game" / "data" / "ages.json").read_text(encoding="utf-8"))
    units = json.loads((ROOT / "game" / "data" / "units.json").read_text(encoding="utf-8"))
    specials = json.loads((ROOT / "game" / "data" / "specials.json").read_text(encoding="utf-8"))

    handler = key_handler_block(hud)
    expect(handler, "hud.gd handle_key_code block could not be isolated")

    bindings = [
        ("R", "KEY_R", "_advance_era"),
        ("Q", "KEY_Q", "_buy_turret"),
        ("E", "KEY_E", "_sell_turret"),
        ("B", "KEY_B", "_upgrade_base"),
        ("V", "KEY_V", "_toggle_effects"),
        ("Space", "KEY_SPACE", "_use_special"),
        ("Esc", "KEY_ESCAPE", "toggle_pause"),
        ("F11", "KEY_F11", "_toggle_fullscreen"),
    ]
    for documented, godot_key, method in bindings:
        expect(f"`{documented}`" in guide,
               f"PLAYER_GUIDE does not document `{documented}`")
        position = handler.find(f"if code == {godot_key}:")
        expect(position >= 0, f"hud.gd no longer handles {godot_key}")
        if position >= 0:
            dispatch = handler[position:position + 180]
            expect(method in dispatch,
                   f"{godot_key} no longer dispatches to {method}; check the documented key")

    shortcut_keys = balance.get("recruitment", {}).get("shortcut_keys", [])
    expect(shortcut_keys[:3] == ["1", "2", "3"],
           "the first recruitment shortcuts are no longer 1/2/3")
    expect("RosterCard.keycode_for" in hud and "shortcut" in hud,
           "hud.gd no longer trains through card-declared shortcuts")
    for key in shortcut_keys[:3]:
        expect(f"`{key}`" in guide, f"PLAYER_GUIDE does not document unit shortcut `{key}`")
    expect("print their own shortcut" not in guide.lower(),
           "PLAYER_GUIDE still claims later cards print their own shortcuts (issue #170)")
    expect("current era's three units" in guide.lower(),
           "PLAYER_GUIDE keys 1-3 must name the current era's three units")

    for source_token in ("KEY_D", "KEY_A", "ui_right", "ui_left"):
        expect(source_token in battle, f"battle.gd camera input is missing {source_token}")
    for documented in ("`A` / `D`", "Left / Right arrows", "window edge",
                       "Drag the battlefield", "overview strip"):
        expect(documented in guide, f"PLAYER_GUIDE camera docs are missing: {documented}")
    expect("cancel_queued" in hud, "hud.gd no longer exposes queue cancellation")
    expect("full refund" in guide.lower(),
           "PLAYER_GUIDE does not document full-refund queue cancellation")
    advance_start = battle.find("func can_advance_era")
    advance_end = battle.find("\nfunc base_upgrade_cost", advance_start)
    advance_block = (battle[advance_start:advance_end]
                     if advance_start >= 0 and advance_end > advance_start else "")
    expect(bool(advance_block), "battle.gd era-advance block could not be isolated")
    expect(re.search(r"(?:experience\([^)]*\)\s*-|\[\"experience\"\]\s*-=)", advance_block) is None,
           "battle.gd now deducts experience on era advance; update the documented rule")
    expect(re.search(r"(?:supplies\([^)]*\)\s*-|\[\"supplies\"\]\s*-=)", advance_block) is None,
           "battle.gd now spends supplies on era advance; update the documented rule")

    match_cfg = balance.get("match", {})
    attrition = match_cfg.get("attrition", {})
    decay_rate = float(attrition.get("base_decay_fraction_per_second", 0.0))
    decay_start = float(attrition.get("starts_after_seconds", 0.0))
    time_limit = float(match_cfg.get("time_limit_seconds", 0.0))
    expect(decay_rate > 0.0, "long-match attrition is disabled; update the documented end rule")
    expect(decay_start < time_limit,
           "attrition no longer starts before the hard time limit; update the documented end rule")
    double_gold = match_cfg.get("double_gold", {})
    expect(float(double_gold.get("multiplier", 1.0)) > 1.0
           and float(double_gold.get("starts_after_seconds", time_limit)) < time_limit,
           "the documented late economy increase is no longer in the match data")

    guide_flat = collapse_ws(guide)
    announcement_flat = collapse_ws(announcement)
    era_rows = ages.get("eras", [])
    expect([row.get("id") for row in era_rows] == ["mythic_dawn", "arcane_empire", "orbital"],
           "the beta era ladder is no longer the documented three eras")
    for row in era_rows:
        name = str(row.get("name", ""))
        expect(name in guide_flat, f"PLAYER_GUIDE omits era {name}")
        expect(name in announcement_flat, f"BETA_ANNOUNCEMENT omits era {name}")
    for row in units.get("units", []):
        name = str(row.get("name", ""))
        expect(name in guide_flat, f"PLAYER_GUIDE omits unit {name}")
    for row in specials.get("specials", []):
        name = str(row.get("name", ""))
        expect(name in guide_flat, f"PLAYER_GUIDE omits era special {name}")
    for role in ("Melee", "Ranged", "Heavy"):
        expect(role in guide_flat, f"PLAYER_GUIDE omits role {role}")

    guide_lower = guide_flat.lower()
    for phrase in (
        "experience (xp in the hud) is separate from supplies",
        "experience total is not deducted",
        "supply resource is not spent on era advancement",
        "destroyed",
        "hard time limit",
        "larger share of its health",
        "nearly equal shares draw",
        "windows smartscreen",
        "feedback or bug-report link",
    ):
        expect(phrase in guide_lower, f"PLAYER_GUIDE is missing required guidance: {phrase}")

    mechanic_docs = {
        "PLAYER_GUIDE.md": guide_lower,
        "PLAYER_README.txt": collapse_ws(player_readme).lower(),
        "ITCH_BETA_KIT.md": collapse_ws(itch_beta_kit).lower(),
    }
    for name, content in mechanic_docs.items():
        for phrase in (
            "without repairing damage already taken",
            "base destruction",
            "reinforcement can delay",
            "hard time limit",
            "larger share of its health",
            "nearly equal shares draw",
        ):
            expect(phrase in content, f"{name} is missing corrected mechanic guidance: {phrase}")
        expect("restores part of the missing health" not in content,
               f"{name} still claims era advance restores missing health")
        expect("attrition is tuned to destroy one base before the hard time limit" not in content,
               f"{name} still claims attrition makes the time limit unreachable")

    strings = guide_strings.get("strings", {})
    en = strings.get("en", {})
    de = strings.get("de", {})
    expect(en.get("advance.cost", "").startswith("Requirement:"),
           "English advance.cost must describe an experience requirement")
    expect(de.get("advance.cost", "").startswith("Anforderung:"),
           "German advance.cost must describe an experience requirement")
    expect("free" not in en.get("era.progress.first", "").lower(),
           "English era.progress.first must not frame the starting era as free")
    expect("kostenlos" not in de.get("era.progress.first", "").lower(),
           "German era.progress.first must not frame the starting era as free")
    expect("requires" in en.get("era.progress.next", "").lower(),
           "English era.progress.next must describe a requirement")
    expect("benötigt" in de.get("era.progress.next", "").lower(),
           "German era.progress.next must describe a requirement")
    expect("only currency" not in en.get("glossary.supplies.body", "").lower()
           and "paid with experience" not in en.get("glossary.supplies.body", "").lower(),
           "English supplies glossary must not call supplies the only currency or price an advance")
    expect("einzige währung" not in de.get("glossary.supplies.body", "").lower()
           and "mit erfahrung bezahlt" not in de.get("glossary.supplies.body", "").lower(),
           "German supplies glossary must not call supplies the only currency or price an advance")
    expect("non-deducted threshold" in en.get("glossary.experience.body", "").lower()
           and "only price" not in en.get("glossary.experience.body", "").lower(),
           "English experience glossary must describe a non-deducted requirement")
    expect("nicht abgezogen" in de.get("glossary.experience.body", "").lower()
           and "einzige preis" not in de.get("glossary.experience.body", "").lower(),
           "German experience glossary must describe a non-deducted requirement")
    for code, table in (("en", en), ("de", de)):
        for key in ("era.progress.base", "lesson.mistakes.body", "glossary.era_advance.body", "ob.eras.more"):
            expect("{era_heal_pct}" not in table.get(key, ""),
                   f"{code}:{key} still claims era advance restores missing health")
        for key in ("lesson.mistakes.body", "glossary.time_limit.body", "ob.victory.more"):
            text = table.get(key, "").lower()
            expect("limit" in text, f"{code}:{key} must retain the hard-limit resolution")
            expect(("nearly equal shares draw" in text) if code == "en"
                   else ("fast gleiche anteile ergeben ein unentschieden" in text),
                   f"{code}:{key} must explain the near-equal draw rule")

    # --- era roster replacement (issue #170): no stale cumulative-roster claims -------
    known_issues = read(ROOT / "docs" / "KNOWN_ISSUES.md")
    era_docs = {
        "PLAYER_GUIDE.md": guide_lower,
        "PLAYER_README.txt": collapse_ws(player_readme).lower(),
        "KNOWN_ISSUES.md": collapse_ws(known_issues).lower(),
    }
    for name, content in era_docs.items():
        for stale in (
            "previous-era unit cards remain available",
            "remain available after advancing",
            "keeps previous-era units trainable",
            "does not clear survivors",
            "existing units are not cleared",
            "cumulative roster",
            "`1`-`9`",
            "print their own shortcut",
            "later cards print",
            "does not clear units already on the field",
        ):
            expect(stale not in content,
                   f"{name} still carries the pre-#170 era claim: {stale}")
    for name in ("PLAYER_README.txt", "KNOWN_ISSUES.md"):
        content = era_docs[name]
        for required in (
            "refunded in full",
            "stay standing",
            "three turret choices",
        ):
            expect(required in content,
                   f"{name} does not describe the #170 era rule: {required}")
        expect("replaces" in content and "roster" in content,
               f"{name} does not say advancing replaces the roster")
    expect("keys 1-3" in era_docs["PLAYER_README.txt"],
           "PLAYER_README does not document keys 1-3 for the replacement roster")
    expect("`1`-`3`" in era_docs["KNOWN_ISSUES.md"],
           "KNOWN_ISSUES does not document keys 1-3 for the replacement roster")
    # Guide strings: en/de must describe field units leaving for BOTH eras in recruit.
    expect("leave" in en.get("ob.eras.more", "").lower()
           and "refunded in full" in en.get("ob.eras.more", "").lower()
           and "stay standing" in en.get("ob.eras.more", "").lower(),
           "en ob.eras.more must say old field units leave, queued refund, turrets stay")
    expect("keep their stats" not in en.get("ob.eras.more", "").lower(),
           "en ob.eras.more still says field units keep their stats after advancing")
    expect("verlassen das feld" in de.get("ob.eras.more", "").lower()
           and "voll zurückerstattet" in de.get("ob.eras.more", "").lower()
           and "bleiben stehen" in de.get("ob.eras.more", "").lower(),
           "de ob.eras.more must say old field units leave, queued refund, turrets stay")
    expect("behalten ihre werte" not in de.get("ob.eras.more", "").lower(),
           "de ob.eras.more still says field units keep their stats after advancing")
    recruit_en = en.get("ob.recruit.more", "").lower()
    expect("earlier-era" in recruit_en and "later-era" in recruit_en
           and "current era" in recruit_en,
           "en ob.recruit.more must cover earlier- and later-era units")
    recruit_de = de.get("ob.recruit.more", "").lower()
    expect("früheren zeitalters" in recruit_de and "späteren zeitalters" in recruit_de
           and "aktuellen zeitalters" in recruit_de,
           "de ob.recruit.more must cover earlier- and later-era units")
    # RosterCard refusal copy must be accurate for earlier-era units too.
    roster_card = (ROOT / "game" / "scripts" / "roster_card.gd").read_text(encoding="utf-8")
    locked_at = roster_card.find('"era locked":')
    locked_line = roster_card[locked_at:locked_at + 260].lower() if locked_at >= 0 else ""
    expect("earlier-era" in locked_line and "later-era" in locked_line
           and "current era" in locked_line,
           "RosterCard era-locked explanation must cover earlier- and later-era units")
    expect("this unit unlocks in a later era" not in locked_line,
           "RosterCard era-locked explanation still implies only later-era units are locked")

    # --- turret-default contract: `turret` names the default of exactly 3 `turrets` --
    structures_data = json.loads(
        (ROOT / "game" / "data" / "structures.json").read_text(encoding="utf-8"))
    structure_by_id = {row["id"]: row for row in structures_data.get("structures", [])}
    for row in era_rows:
        choices = row.get("turrets", [])
        expect(isinstance(choices, list) and len(choices) == 3
               and len(set(choices)) == 3,
               f"era {row.get('id')} must declare exactly 3 distinct turret choices",
               )
        expect(row.get("turret") in choices,
               f"era {row.get('id')} default turret must be one of its 3 choices")
        default_row = structure_by_id.get(str(row.get("turret", "")), {})
        expect(int(default_row.get("era_index", -1)) == int(row.get("index", -2)),
               f"era {row.get('id')} default turret belongs to another era")
        for choice in choices:
            expect(int(structure_by_id.get(str(choice), {}).get("era_index", -1))
                   == int(row.get("index", -2)),
                   f"era {row.get('id')} choice {choice} belongs to another era")
    game_data = (ROOT / "game" / "scripts" / "game_data.gd").read_text(encoding="utf-8")
    default_fn = game_data[game_data.find("func turret_for_era"):]
    default_fn = default_fn[:default_fn.find("\nfunc ")] if "\nfunc " in default_fn else default_fn
    expect('row.get("turret"' in default_fn and "structures.get(default_id" in default_fn,
           "GameData.turret_for_era must resolve the id named by the era `turret` field")
    expect("choices[0]" not in default_fn,
           "GameData.turret_for_era must not define the default as the first choice")
    expect("expected exactly 3" in game_data
           and "not one of its 3 turret choices" in game_data,
           "GameData validation must require exactly 3 turrets including the default")
    # The named generator must emit the same schema, not erase it on a run.
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "rewrite_eras", ROOT / "pipelines" / "rewrite_eras.py")
    generator = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(generator)
    expect([row["id"] for row in generator.TURRETS]
           == [row["id"] for row in structures_data.get("structures", [])],
           "rewrite_eras TURRETS no longer matches structures.json (would erase #170)")
    expect([row["id"] for row in generator.UNITS]
           == [row["id"] for row in units.get("units", [])],
           "rewrite_eras UNITS no longer matches units.json")
    for row, gen_era in zip(era_rows, generator.ERAS, strict=True):
        expect(gen_era.get("turrets") == row.get("turrets")
               and gen_era.get("turret") == row.get("turret"),
               f"rewrite_eras era {row.get('id')} turret schema diverged from ages.json")
        expect(generator.era_row(gen_era).get("turrets") == row.get("turrets"),
               f"rewrite_eras era_row({row.get('id')}) must emit the 3 turrets list")

    readme_expectations = {
        "Q": "mount a defensive turret",
        "E": "sell a mounted turret",
        "B": "reinforce the base",
        "R": "advance to the next era",
        "Space": "fire the era special",
        "V": "toggle combat effects",
        "Esc": "pause or resume",
        "F11": "toggle fullscreen",
    }
    for key, action_start in readme_expectations.items():
        match = re.search(rf"^- {re.escape(key)}: (.+)$", player_readme, re.MULTILINE)
        expect(match is not None, f"PLAYER_README has no control line for {key}")
        if match is not None:
            expect(match.group(1).lower().startswith(action_start),
                   f"PLAYER_README maps {key} to {match.group(1)!r}, not {action_start!r}")

    stale_plaintext = [
        "- T: Buy a turret",
        "- E: Advance to the next era",
        "- Space: Pause",
        "- R: Restart",
    ]
    for stale in stale_plaintext:
        expect(stale not in player_readme,
               f"PLAYER_README still contains stale control mapping: {stale}")
    stale_markdown = [
        (r"`T`\s*\|\s*Buy", "T/Buy turret"),
        (r"`E`\s*\|\s*Advance", "E/Advance era"),
        (r"`Space`\s*\|\s*Pause", "Space/Pause"),
        (r"`R`\s*\|\s*Restart", "R/Restart"),
    ]
    for pattern, label in stale_markdown:
        expect(re.search(pattern, guide) is None,
               f"PLAYER_GUIDE still contains stale control mapping: {label}")

    expect("docs/PLAYER_GUIDE.md" in readme, "README does not link to PLAYER_GUIDE")
    expect("docs/release/BETA_ANNOUNCEMENT.md" in readme,
           "README does not link to BETA_ANNOUNCEMENT")
    expect("TheTwelfthAge.exe" in announcement,
           "BETA_ANNOUNCEMENT does not name the Windows executable")

    active_contents: dict[str, str] = {}
    for path in active_release_qa_doc_paths():
        relative = path.relative_to(ROOT).as_posix()
        content = read(path)
        active_contents[relative] = content
        scan_content, historical_evidence_marked = release_identity_scan_text(relative, content)
        if relative == RELEASE_BLOCKERS_RELATIVE:
            expect(historical_evidence_marked,
                   "RELEASE_BLOCKERS no longer marks its preserved verified-build evidence section")
        for token in STALE_RELEASE_IDENTITY_TOKENS:
            expect(token not in scan_content,
                   f"{relative} retains stale release identity token: {token}")
    for relative, tokens in RELEASE_IDENTITY_EXPECTATIONS.items():
        content = active_contents.get(relative, "")
        for token in tokens:
            expect(token in content, f"{relative} does not carry current release identity: {token}")

    dev_state = json.loads((ROOT / "docs" / "DEV_STATE.json").read_text(encoding="utf-8"))
    expect(dev_state.get("project") == "The Twelfth Age",
           "DEV_STATE project identity is not The Twelfth Age")

    player_docs = {
        "PLAYER_GUIDE.md": guide,
        "PLAYER_README.txt": player_readme,
        "ITCH_BETA_KIT.md": itch_beta_kit,
        "BETA_ANNOUNCEMENT.md": announcement,
    }
    for value in canonical_tuning_numbers():
        pattern = number_pattern(value)
        for name, content in player_docs.items():
            expect(re.search(pattern, content) is None,
                   f"{name} copies canonical tuning value {value:g} from game/data")

    status = "PASS" if not FAILED else "FAIL"
    print(json.dumps({
        "suite": "player_docs",
        "status": status,
        "checks": CHECKS,
        "failed": FAILED,
    }, separators=(",", ":")))
    return 0 if not FAILED else 1


if __name__ == "__main__":
    sys.exit(main())
