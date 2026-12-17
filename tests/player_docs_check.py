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
KNOWN_ISSUES_PATH = ROOT / "docs" / "KNOWN_ISSUES.md"
README_PATH = ROOT / "README.md"
PLAYER_README_PATH = ROOT / "docs" / "release" / "PLAYER_README.txt"
ITCH_BETA_KIT_PATH = ROOT / "docs" / "release" / "ITCH_BETA_KIT.md"
ITCH_RELEASE_CHECKLIST_PATH = ROOT / "docs" / "release" / "ITCH_IO_RELEASE_CHECKLIST.md"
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
    known_issues = read(KNOWN_ISSUES_PATH)
    readme = read(README_PATH)
    player_readme = read(PLAYER_README_PATH)
    itch_beta_kit = read(ITCH_BETA_KIT_PATH)
    itch_release_checklist = read(ITCH_RELEASE_CHECKLIST_PATH)
    announcement = read(ANNOUNCEMENT_PATH)
    guide_strings = json.loads(read(GUIDE_STRINGS_PATH))
    hud = (ROOT / "game" / "scripts" / "hud.gd").read_text(encoding="utf-8")
    shortcuts = (ROOT / "game" / "scripts" / "keyboard_shortcuts.gd").read_text(encoding="utf-8")
    battle = (ROOT / "game" / "scripts" / "battle.gd").read_text(encoding="utf-8")
    balance = json.loads((ROOT / "game" / "data" / "balance.json").read_text(encoding="utf-8"))
    ages = json.loads((ROOT / "game" / "data" / "ages.json").read_text(encoding="utf-8"))
    units = json.loads((ROOT / "game" / "data" / "units.json").read_text(encoding="utf-8"))
    specials = json.loads((ROOT / "game" / "data" / "specials.json").read_text(encoding="utf-8"))

    handler = key_handler_block(hud)
    expect(handler, "hud.gd handle_key_code block could not be isolated")

    expected_bindings = {
        "train_1": "KEY_1", "train_2": "KEY_2", "train_3": "KEY_3", "train_4": "KEY_4",
        "turret_1": "KEY_Q", "turret_2": "KEY_W", "turret_3": "KEY_T", "sell": "KEY_E",
        "speed_down": "KEY_MINUS", "speed_up": "KEY_EQUAL",
        "pause": "KEY_SPACE", "advance": "KEY_ENTER",
        "reinforce": "KEY_B", "effects": "KEY_V", "fullscreen": "KEY_F11",
    }
    bindings_start = shortcuts.find("const BINDINGS := {")
    bindings_end = shortcuts.find("}", bindings_start)
    bindings_block = (shortcuts[bindings_start:bindings_end]
                      if bindings_start >= 0 and bindings_end > bindings_start else "")
    actual_bindings = dict(re.findall(r'"([^"]+)":\s*(KEY_[A-Z0-9_]+)', bindings_block))
    expect(actual_bindings == expected_bindings,
           f"keyboard_shortcuts.gd does not declare the canonical battle map: {actual_bindings}")
    expect("KEY_R" not in bindings_block,
           "the canonical battle map still reserves obsolete R actions")

    documented_dispatches = {
        "speed_down": "_adjust_speed(-1)",
        "speed_up": "_adjust_speed(1)",
        "pause": "battle.toggle_pause()",
        "advance": "_advance_era()",
        "reinforce": "_upgrade_base()",
        "effects": "_toggle_effects()",
        "fullscreen": "_toggle_fullscreen()",
        "sell": "_sell_turret()",
    }
    for action, dispatch in documented_dispatches.items():
        position = handler.find(f'Shortcuts.BINDINGS["{action}"]')
        expect(position >= 0, f"hud.gd no longer handles canonical action {action}")
        if position >= 0:
            expect(dispatch in handler[position:position + 180],
                   f"canonical action {action} no longer dispatches to {dispatch}")
    expect("for slot in range(4)" in handler
           and 'Shortcuts.BINDINGS["train_%d" % (slot + 1)]' in handler
           and "_train(_cards[slot].unit_id)" in handler,
           "hud.gd no longer trains the three live cards through canonical keys 1-4")
    expect("for slot in range(3)" in handler
           and 'Shortcuts.BINDINGS["turret_%d" % (slot + 1)]' in handler
           and "_buy_turret(slot)" in handler,
           "hud.gd no longer buys turret choices through canonical keys Q/W/T")
    expect(handler.count("KEY_ESCAPE") >= 1
           and "if code == KEY_ESCAPE and battle.ended:" in handler
           and "_to_menu()" in handler,
           "Esc must return to the menu only after the match has ended")
    expect('_special_button.pressed.connect(func() -> void: _use_special())' in hud
           and '_sell_turret_button = _button(actions,' in hud
           and 'HudText.t("sell.button_touch" if touch_ui() else "sell.button")' in hud
           and 'Shortcuts.BINDINGS["sell"]' in handler,
           "special stays mouse/touch and Sell opens the choice sheet with E")
    expect("Mouse or tap" in hud and "Esc resumes play" not in hud
           and "Space resumes play" in hud,
           "HUD action tooltips must describe mouse/touch special/sell and Space resume")

    shortcut_keys = balance.get("recruitment", {}).get("shortcut_keys", [])
    expect(shortcut_keys == ["1", "2", "3", "4"],
           "the recruitment shortcut map is no longer exactly 1/2/3/4")
    expect("battle.data.shortcut_for_slot(slot)" in hud
           and 'Shortcuts.BINDINGS["train_%d" % (slot + 1)]' in handler,
           "hud.gd no longer trains through the canonical card shortcut map")
    for key in shortcut_keys:
        expect(f"`{key}`" in guide, f"PLAYER_GUIDE does not document unit shortcut `{key}`")
    turret_shortcut_keys = balance.get("recruitment", {}).get("turret_shortcut_keys", [])
    expect(turret_shortcut_keys == ["Q", "W", "T"],
           "the turret shortcut map is no longer exactly Q/W/T")
    expect('Shortcuts.BINDINGS["turret_%d" % (slot + 1)]' in handler
           and "_buy_turret(slot)" in handler,
           "hud.gd no longer buys turret choices through their canonical shortcuts")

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
        expect(len(row.get("units", [])) == 4,
               f"canonical era {name} no longer ships exactly four unit cards")
        expect(name in guide_flat, f"PLAYER_GUIDE omits era {name}")
        expect(name in announcement_flat, f"BETA_ANNOUNCEMENT omits era {name}")
    for row in units.get("units", []):
        name = str(row.get("name", ""))
        expect(name in guide_flat, f"PLAYER_GUIDE omits unit {name}")
    for row in specials.get("specials", []):
        name = str(row.get("name", ""))
        expect(name in guide_flat, f"PLAYER_GUIDE omits era special {name}")
    for role in ("Melee", "Skirmisher", "Ranged", "Heavy"):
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
    expect(balance.get("difficulty", {}).get("default") == "soldier"
           and len(tiers) >= 2 and tiers[1].get("name") == "Normal",
           "the default tier is not the stable second internal tier displayed as Normal")
    expect(all("hint" not in tier for tier in tiers),
           "a difficulty tier still carries a parenthesised hint")

    difficulty_series = "Easy, Normal, Harder, Nightmare, and Impossible"
    expect(difficulty_series in guide_flat,
           "PLAYER_GUIDE does not enumerate the renamed difficulty tiers")
    expect("Normal is the default" in guide_flat,
           "PLAYER_GUIDE does not name Normal as the default difficulty")
    itch_flat = collapse_ws(itch_beta_kit)
    expect(difficulty_series in itch_flat,
           "ITCH_BETA_KIT does not enumerate the renamed difficulty tiers")
    expect("new matches default to Normal" in itch_flat,
           "ITCH_BETA_KIT does not name Normal as the default difficulty")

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
        "KNOWN_ISSUES.md": known_issues,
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
        expect(re.search(r"`-`\s*/\s*`\+`\s*\|\s*decrease / increase playback speed",
                         content, re.IGNORECASE) is not None,
               f"{name} does not document the -/+ playback-speed controls")
        expect(re.search(r"`space`\s*\|\s*pause\s*(?:or|/)\s*resume", content, re.IGNORECASE) is not None,
               f"{name} does not bind Space to pause/resume")
        expect(re.search(r"`enter`\s*\|\s*advance to the next era", content, re.IGNORECASE) is not None,
               f"{name} does not bind Enter to era advance")
        expect(re.search(r"`e`\s+or\s+click/tap\s+sell\s*\|\s*open the turret sell-choice sheet",
                         content, re.IGNORECASE) is not None,
               f"{name} does not document E/click/tap turret selling")
        expect(re.search(r"click or tap the era special\s*\|\s*fire", content, re.IGNORECASE) is not None,
               f"{name} does not document mouse/touch era specials")
        expect(re.search(r"`esc`\s*\|\s*after (?:a |the )?match", content, re.IGNORECASE) is not None,
               f"{name} does not restrict Esc to after the match")
    expect(re.search(r"-\s*1\s*/\s*2\s*/\s*3\s*/\s*4:\s*train the current era's four unit cards",
                     player_readme, re.IGNORECASE) is not None,
           "PLAYER_README does not bind 1/2/3/4 to exactly the current era's four unit cards")
    expect(re.search(r"-\s*q\s*/\s*w\s*/\s*t:\s*buy the current era's three turret choices",
                     player_readme, re.IGNORECASE) is not None,
           "PLAYER_README does not bind Q/W/T to the current era's three turret choices")
    expect(re.search(r"-\s*-\s*/\s*\+:\s*decrease / increase playback speed",
                     player_readme, re.IGNORECASE) is not None,
           "PLAYER_README does not document the -/+ playback-speed controls")
    expect(re.search(r"-\s*Space:\s*pause or resume", player_readme, re.IGNORECASE) is not None,
           "PLAYER_README does not bind Space to pause/resume")
    expect(re.search(r"-\s*Enter:\s*advance to the next era", player_readme, re.IGNORECASE) is not None,
           "PLAYER_README does not bind Enter to era advance")
    expect(re.search(r"-\s*E or Click/tap Sell:\s*open the turret sell-choice sheet",
                     player_readme, re.IGNORECASE) is not None,
           "PLAYER_README does not document E/click/tap turret selling")
    expect(re.search(r"-\s*Click or tap the era special:\s*fire", player_readme, re.IGNORECASE) is not None,
           "PLAYER_README does not document mouse/touch era specials")
    expect(re.search(r"-\s*Esc:\s*after the match ends", player_readme, re.IGNORECASE) is not None,
           "PLAYER_README does not restrict Esc to after the match")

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
        "KNOWN_ISSUES.md": collapse_ws(known_issues).lower(),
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
        "one per card",
        "eine pro karte",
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
            expect(re.search(r"(?:four|4) (?:unit cards|units)", content) is not None,
                   f"{name} does not describe the four unit cards")
        for phrase in stale_roster_phrases:
            expect(phrase not in content,
                   f"{name} still contains stale era-roster wording: {phrase}")

    for code, table in (("en", en), ("de", de)):
        for key in ("glossary.era.body", "ob.eras.body", "lesson.advance.body"):
            text = table.get(key, "").lower()
            if code == "en":
                expect(re.search(r"(?:four|4) (?:unit )?cards|(?:four|4) units", text) is not None,
                       f"en:{key} does not describe the four unit cards")
            else:
                expect(re.search(r"(?:vier|4) (?:einheitenkarten|einheiten karten|karten|einheiten)", text) is not None,
                       f"de:{key} does not describe the four unit cards")
        for key, text in table.items():
            if key.startswith(("pr.hint", "pr.mistake", "pr.recover")):
                expect(re.search(r"\bR\b", text) is None,
                       f"{code}:{key} still instructs the player to press R")
        for key in ("pr.hint.advance", "pr.hint2.advance",
                    "pr.mistake.falling_behind_era", "pr.recover.advance"):
            expect("Enter" in table.get(key, ""),
                   f"{code}:{key} does not instruct the player to press Enter")

    readme_expectations = {
        "1 / 2 / 3 / 4": "train the current era's four unit cards",
        "Q / W / T": "buy the current era's three turret choices",
        "E or Click/tap Sell": "open the turret sell-choice sheet",
        "- / +": "decrease / increase playback speed",
        "Space": "pause or resume",
        "Enter": "advance to the next era",
        "Click or tap the era special": "fire it when charged",
        "B": "reinforce the base",
        "V": "toggle combat effects",
        "Esc": "after the match ends",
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
        "- E: Sell a mounted turret",
        "- Space: Fire the era special",
        "- R: Advance to the next era",
        "- R: Restart",
    ]
    for stale in stale_plaintext:
        expect(stale not in player_readme,
               f"PLAYER_README still contains stale control mapping: {stale}")
    stale_markdown = [
        (r"`E`\s*\|\s*Advance", "E/Advance era"),
        (r"`Q`\s*/\s*`W`\s*/\s*`E`", "Q/W/E turret purchases"),
        (r"`Space`\s*\|\s*Fire", "Space/Fire special"),
        (r"`R`\s*\|\s*Advance", "R/Advance era"),
        (r"`R`\s*\|\s*Restart", "R/Restart"),
    ]
    for pattern, label in stale_markdown:
        expect(re.search(pattern, guide, re.MULTILINE) is None,
               f"PLAYER_GUIDE still contains stale control mapping: {label}")
    active_control_docs = {
        "PLAYER_GUIDE.md": guide,
        "KNOWN_ISSUES.md": known_issues,
        "ITCH_BETA_KIT.md": itch_beta_kit,
        "ITCH_IO_RELEASE_CHECKLIST.md": itch_release_checklist,
    }
    for name, content in active_control_docs.items():
        expect(re.search(r"`Q`\s*/\s*`W`\s*/\s*`E`", content) is None,
               f"{name} still maps E to a turret purchase instead of Q/W/T")
        expect(re.search(r"`E`\s*\|\s*Advance", content, re.MULTILINE) is None,
               f"{name} still maps E to era advance instead of Enter")
    expect(re.search(r"^\| Advance Era \|[^|]*\| `Enter` \|$",
                     itch_release_checklist, re.MULTILINE) is not None,
            "ITCH_IO_RELEASE_CHECKLIST target controls must map Advance Era to Enter")
    expect(re.search(r"^\| Turret actions \|[^|]*\| `Q` / `W` / `T` buy; "
                     r"`E` opens the sell-choice sheet \|$",
                     itch_release_checklist, re.MULTILINE) is not None,
            "ITCH_IO_RELEASE_CHECKLIST target controls must map Q/W/T to purchases "
            "and E to the sell-choice sheet")
    expect(re.search(r"^\| Advance Era \|[^|]*\| `E` \|$",
                     itch_release_checklist, re.MULTILINE) is None,
            "ITCH_IO_RELEASE_CHECKLIST still maps target Advance Era to E")
    expect(re.search(r"^\| Turret actions \|[^|]*\| `Q` / `W` / `E`",
                     itch_release_checklist, re.MULTILINE) is None,
            "ITCH_IO_RELEASE_CHECKLIST still maps target turret purchases to Q/W/E")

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
