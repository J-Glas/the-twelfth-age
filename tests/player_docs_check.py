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

CURRENT_DIFFICULTY_NAMES = ["Easy", "Normal", "Harder", "Nightmare", "Impossible"]
CURRENT_DIFFICULTY_IDS = ["initiate", "soldier", "veteran", "tactician", "grandmaster"]
RETIRED_DIFFICULTY_NAMES = ["Initiate", "Soldier", "Veteran", "Tactician", "Grandmaster"]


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
    # Crunch 2026-12-16: four units per era; turret choices remain three.
    expect(shortcut_keys == ["1", "2", "3", "4"],
           "the recruitment shortcuts are no longer 1/2/3/4")
    expect("RosterCard.keycode_for" in hud and "shortcut" in hud,
           "hud.gd no longer trains through card-declared shortcuts")
    for key in shortcut_keys:
        expect(f"`{key}`" in guide, f"PLAYER_GUIDE does not document unit shortcut `{key}`")
    turret_shortcut_keys = balance.get("recruitment", {}).get("turret_shortcut_keys", [])
    expect(turret_shortcut_keys[:3] == ["Q", "W", "T"],
           "the first turret shortcuts are no longer Q/W/T")
    expect("turret_shortcut_for_slot" in handler and "_buy_turret(slot)" in handler,
           "hud.gd no longer buys turret choices through their declared shortcuts")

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
    expect(len(era_rows) == 12
           and [row.get("index") for row in era_rows] == list(range(12)),
           "the era ladder is no longer the documented twelve eras")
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

    tiers = balance.get("difficulty", {}).get("tiers", [])
    expect([str(tier.get("name", "")) for tier in tiers] == CURRENT_DIFFICULTY_NAMES,
           "balance.json no longer names the renamed difficulty tiers in order")
    expect([str(tier.get("id", "")) for tier in tiers] == CURRENT_DIFFICULTY_IDS,
           "the internal difficulty ids changed; saved or scripted tier choices would break")
    expect(balance.get("difficulty", {}).get("default") == "veteran"
           and len(tiers) >= 3 and tiers[2].get("name") == "Harder",
           "the default tier is not the stable third internal tier displayed as Harder")
    expect(all("hint" not in tier for tier in tiers),
           "a difficulty tier still carries a parenthesised hint")

    difficulty_series = "Easy, Normal, Harder, Nightmare, and Impossible"
    expect(difficulty_series in guide_flat,
           "PLAYER_GUIDE does not enumerate the renamed difficulty tiers")
    expect("Harder is the default" in guide_flat,
           "PLAYER_GUIDE does not name Harder as the default difficulty")
    itch_flat = collapse_ws(itch_beta_kit)
    expect(difficulty_series in itch_flat,
           "ITCH_BETA_KIT does not enumerate the renamed difficulty tiers")
    expect("new matches default to Harder" in itch_flat,
           "ITCH_BETA_KIT does not name Harder as the default difficulty")

    player_facing_text = {
        "PLAYER_GUIDE.md": guide,
        "PLAYER_README.txt": player_readme,
        "ITCH_BETA_KIT.md": itch_beta_kit,
        "BETA_ANNOUNCEMENT.md": announcement,
    }
    for retired in RETIRED_DIFFICULTY_NAMES:
        pattern = rf"(?<![A-Za-z]){re.escape(retired)}(?![A-Za-z])"
        for name, content in player_facing_text.items():
            expect(re.search(pattern, content) is None,
                   f"{name} still uses retired difficulty name {retired}")
    localized_text = json.dumps(guide_strings.get("strings", {}), ensure_ascii=False)
    for retired in RETIRED_DIFFICULTY_NAMES:
        pattern = rf"(?<![A-Za-z]){re.escape(retired)}(?![A-Za-z])"
        expect(re.search(pattern, localized_text) is None,
               f"guide localization still uses retired difficulty name {retired}")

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

    markdown_control_tables = {
        "PLAYER_GUIDE.md": guide,
        "ITCH_BETA_KIT.md": itch_beta_kit,
    }
    # Crunch 2026-12-16: four units per era; turret choices remain three.
    for name, content in markdown_control_tables.items():
        expect(re.search(r"`1`,\s*`2`,\s*`3`,\s*`4`\s*\|\s*train the current era's four unit cards",
                         content, re.IGNORECASE) is not None,
               f"{name} does not bind 1/2/3/4 to exactly the current era's four unit cards")
        expect(re.search(r"`q`,\s*`w`,\s*`t`\s*\|\s*buy the current era's three turret choices",
                         content, re.IGNORECASE) is not None,
               f"{name} does not bind Q/W/T to the current era's three turret choices")
    expect(re.search(r"-\s*1\s*/\s*2\s*/\s*3\s*/\s*4:\s*train the current era's four unit cards",
                     player_readme, re.IGNORECASE) is not None,
           "PLAYER_README does not bind 1/2/3/4 to exactly the current era's four unit cards")
    expect(re.search(r"-\s*q\s*/\s*w\s*/\s*t:\s*buy the current era's three turret choices",
                     player_readme, re.IGNORECASE) is not None,
           "PLAYER_README does not bind Q/W/T to the current era's three turret choices")

    for code, table in (("en", en), ("de", de)):
        turret_terms = (("3 turret choices", "three turret choices") if code == "en"
                        else ("3 turmauswahlen", "drei turmauswahlen"))
        for key in ("glossary.turret.body", "ob.turrets.body"):
            text = table.get(key, "").lower()
            expect("q/w/t" in text and any(term in text for term in turret_terms),
                   f"{code}:{key} does not document Q/W/T as the era's three turret choices")
        for key in ("glossary.era_advance.body", "ob.eras.more"):
            text = table.get(key, "").lower()
            if code == "en":
                expect("clears earlier-era units" in text and "on the field" in text
                       and "on both sides" in text,
                       f"en:{key} does not state that earlier-era field units are cleared on both sides")
                expect("queued orders are dropped and fully refunded" in text,
                       f"en:{key} does not state that queued orders are dropped and fully refunded")
                expect("turrets stay standing" in text,
                       f"en:{key} does not state that built turrets stay standing")
            else:
                expect("entfernt einheiten früherer zeitalter" in text and "auf dem feld" in text
                       and "auf beiden seiten" in text,
                       f"de:{key} does not state that earlier-era field units are cleared on both sides")
                expect("warteschlangen-bestellungen werden verworfen und vollständig erstattet" in text,
                       f"de:{key} does not state that queued orders are dropped and fully refunded")
                expect("türme stehen bleiben" in text or "türme bleiben stehen" in text,
                       f"de:{key} does not state that built turrets stay standing")

    # Guide/HUD prose that used to lag the shipped data and code (issue #106; retry of
    # task 368). Each expectation mirrors a rule read from game/data or the scripts in
    # this same run, so the wording cannot silently drift from the mechanics again.
    multipliers = balance.get("combat", {}).get("multipliers", {})
    non_neutral = any(
        float(value) != 1.0
        for row in multipliers.values() if isinstance(row, dict)
        for value in row.values())
    expect(non_neutral,
           "balance.json combat matrix is all-neutral again; revisit the guide wording")
    stats_en = en.get("lesson.stats.limit", "").lower()
    stats_de = de.get("lesson.stats.limit", "").lower()
    expect("not neutral" in stats_en and "counter" in stats_en and "baseline" in stats_en,
           "en:lesson.stats.limit must state the counter matrix and its neutral baseline")
    expect("currently neutral" not in stats_en
           and "automatically in its damage figures" not in stats_en,
           "en:lesson.stats.limit still claims neutral types or automatic multipliers")
    expect("nicht neutral" in stats_de and "kontern" in stats_de and "basiswerte" in stats_de,
           "de:lesson.stats.limit must state the counter matrix and its neutral baseline")
    expect("derzeit neutral" not in stats_de,
           "de:lesson.stats.limit still claims all types are neutral")

    expect("on both sides" in en.get("lesson.mistakes.body", "").lower(),
           "en:lesson.mistakes.body does not state that the era clear hits both sides")
    expect("auf beiden seiten" in de.get("lesson.mistakes.body", "").lower(),
           "de:lesson.mistakes.body does not state that the era clear hits both sides")
    expect("first of 3" in en.get("era.turret", "").lower(),
           "English era turret heading must present the shown turret as the first of 3 choices")
    expect("erste von 3" in de.get("era.turret", "").lower(),
           "German era turret heading must present the shown turret as the first of 3 choices")
    expect("unverbrauchte" in de.get("pba.row.supplies", "").lower()
           and "ungespielte" not in de.get("pba.row.supplies", "").lower(),
           "German pba.row.supplies must mean unspent supplies, not unplayed ones")

    expect("those with an area blast" in en.get("role.desc.siege", "").lower(),
           "en:role.desc.siege must not claim every Heavy unit has an area blast")
    expect("einheiten mit flächenwirkung" in de.get("role.desc.siege", "").lower(),
           "de:role.desc.siege must not claim every Heavy unit has an area blast")
    expect("with a blast radius of at least" in en.get("glossary.siege.body", "").lower(),
           "en:glossary.siege.body must scope the blast radius to units that have one")
    expect("mit mindestens" in de.get("glossary.siege.body", "").lower(),
           "de:glossary.siege.body must scope the blast radius to units that have one")

    units_page = (ROOT / "game" / "scenes" / "guide" / "page_units.gd").read_text(
        encoding="utf-8")
    expect('"~ "' in units_page and "detail.provisional" in units_page,
           "the unit guide no longer shows the ~ provisional chip; revisit the glossary entry")
    expect("unit guide marks" in en.get("glossary.provisional.body", "").lower()
           and "recruitment cards" not in en.get("glossary.provisional.body", "").lower(),
           "en:glossary.provisional.body must place the ~ mark in the unit guide")
    expect("einheitenhandbuch markiert" in de.get("glossary.provisional.body", "").lower()
           and "rekrutierungskarten" not in de.get("glossary.provisional.body", "").lower(),
           "de:glossary.provisional.body must place the ~ mark in the unit guide")

    expect("a turret button" in en.get("pr.hint.turret", "").lower(),
           "en:pr.hint.turret must name a turret button, not a single Turret button")
    expect("eine turm-schaltfläche" in de.get("pr.hint.turret", "").lower(),
           "de:pr.hint.turret must name a turret button, not a single Turret button")

    expect(hud.count("stay standing") >= 2,
           "hud.gd era-button tooltips must both state that built turrets stay standing")
    expect("damage numbers on or off" in hud and "damage numbers are unchanged" not in hud,
           "hud.gd effects tooltip must say damage numbers toggle with the effects")
    expect(hud.count("larger health share at the time limit") >= 2,
           "hud.gd end panel must name the time-limit share decision for victory and defeat")

    localized_copy = collapse_ws(" ".join(
        str(value)
        for table in strings.values()
        if isinstance(table, dict)
        for value in table.values()
    )).lower()
    roster_copy = {
        "PLAYER_GUIDE.md": collapse_ws(guide).lower(),
        "PLAYER_README.txt": collapse_ws(player_readme).lower(),
        "ITCH_BETA_KIT.md": collapse_ws(itch_beta_kit).lower(),
        "guide_strings.json": localized_copy,
    }
    stale_roster_phrases = (
        "units on the field keep their stats",
        "einheiten auf dem feld behalten ihre werte",
        "previous-era unit cards remain available",
        "existing units are not cleared",
        "keeps previous-era units trainable",
        "does not clear survivors",
        "everything unlocked so far",
        "alles bisher freigeschaltete",
        "train the first three visible unit cards",
        "later cards print their own shortcut",
        "plus its own turret and era special",
        "plus a turret and an era special",
        "a new turret, and a new special",
        "the turret of the chosen era",
        "den turm des gewählten zeitalters",
    )
    for name, content in roster_copy.items():
        if name != "guide_strings.json":
            expect("clears earlier-era" in content and "on both sides" in content,
                   f"{name} does not state the both-sides earlier-era field clear")
            expect("queued orders" in content and "drop" in content
                   and ("fully refunded" in content or "full refund" in content),
                   f"{name} does not state the dropped full-refund queue rule")
            expect("turrets" in content and "standing" in content,
                   f"{name} does not state that built turrets remain standing")
        for phrase in stale_roster_phrases:
            expect(phrase not in content,
                   f"{name} still contains stale era-roster wording: {phrase}")

    readme_expectations = {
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
        (r"^\|\s*`T`\s*\|\s*Buy", "T/Buy turret"),
        (r"`E`\s*\|\s*Advance", "E/Advance era"),
        (r"`Space`\s*\|\s*Pause", "Space/Pause"),
        (r"`R`\s*\|\s*Restart", "R/Restart"),
    ]
    for pattern, label in stale_markdown:
        expect(re.search(pattern, guide, re.MULTILINE) is None,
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
            # A PR/issue reference ("PR #29") is not a copied tuning value; with 36
            # units/36 turrets the tuning set now collides with small PR numbers.
            scrubbed = re.sub(r"(?i)\b(?:pr|issue)\s*#\s*\d+", "", content)
            expect(re.search(pattern, scrubbed) is None,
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
