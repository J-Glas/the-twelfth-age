#!/usr/bin/env python3
"""Static, CPU-only engineering probe for the Age Evolution baseline.

It does not replace reading the code. It produces repeatable evidence for the review:
where risky APIs are used, which requirements are referenced by tests, whether the data
has two sources of truth, and which release metadata is empty.

    python research/opencode/tools/static_audit.py --root . --out evidence/static_audit.json
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

REQUIREMENT = re.compile(r"REQ-[A-F]\d{2}")
RISK_PATTERNS = {
    "os_execute": re.compile(r"OS\.(execute|shell_open)"),
    "network": re.compile(r"\b(HTTPRequest|HTTPClient|StreamPeerTCP|PacketPeerUDP)\b"),
    "file_write": re.compile(r"FileAccess\.open\([^)]*FileAccess\.WRITE"),
    "user_data": re.compile(r"user://"),
    "process_spawn": re.compile(r"\b(subprocess\.|Popen\(|Start-Process|& \$)"),
    "eval": re.compile(r"\b(eval\(|Expression\.parse|JavaScriptBridge)\b"),
    "todo": re.compile(r"\b(TODO|FIXME|HACK|XXX)\b"),
    "secret_shape": re.compile(r"(sk-[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16})"),
}


def read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def count_functions(text: str, language: str) -> int:
    if language == "gd":
        return len(re.findall(r"^\s*func\s+\w+", text, re.MULTILINE))
    return len(re.findall(r"^\s*(?:async\s+)?def\s+\w+", text, re.MULTILINE))


def scan_files(root: Path, pattern: str, language: str) -> list[dict[str, Any]]:
    rows = []
    for path in sorted(root.rglob(pattern)):
        if any(part in {".git", "tools", "assets", "__pycache__", ".godot"} for part in path.parts):
            continue
        text = read(path)
        rel = path.relative_to(root).as_posix()
        rows.append({
            "path": rel,
            "lines": text.count("\n") + 1,
            "functions": count_functions(text, language),
            "classes": len(re.findall(r"^\s*class\s+\w+", text, re.MULTILINE)),
            "requirement_refs": sorted(set(REQUIREMENT.findall(text))),
            "risks": {
                name: len(pat.findall(text)) for name, pat in RISK_PATTERNS.items()
                if pat.search(text)
            },
        })
    return rows


def data_findings(root: Path) -> dict[str, Any]:
    data = root / "game" / "data"
    ages = json.loads(read(data / "ages.json") or "{}")
    units = json.loads(read(data / "units.json") or "{}")
    by_id = {row["id"]: row for row in units.get("units", [])}
    mismatches = []
    listed = set()
    for era in ages.get("eras", []):
        for uid in era.get("units", []):
            listed.add(uid)
            row = by_id.get(uid)
            if row is None:
                mismatches.append(f"{era['id']} lists unknown unit {uid}")
            elif int(row.get("era_index", -1)) > int(era.get("index", -1)):
                mismatches.append(f"{uid} listed in {era['id']} before its era")
    missing_from_eras = sorted(set(by_id) - listed)
    return {
        "eras": len(ages.get("eras", [])),
        "units": len(by_id),
        "age_unit_list_mismatches": mismatches,
        "units_not_listed_in_any_era_roster": missing_from_eras,
        "note": "game_data.roster() filters units by units.json era_index; the ages.json units list is not read by the game and can drift.",
    }


def release_findings(root: Path) -> dict[str, Any]:
    project = read(root / "game" / "project.godot")
    preset = read(root / "game" / "export_presets.cfg")
    return {
        "project_version": re.search(r'config/version="([^"]+)"', project).group(1)
        if re.search(r'config/version="([^"]+)"', project) else None,
        "features": re.search(r"config/features=(.+)", project).group(1)
        if re.search(r"config/features=(.+)", project) else None,
        "icon_empty": 'application/icon=""' in preset,
        "copyright_empty": 'application/copyright=""' in preset,
        "company_empty": 'application/company_name=""' in preset,
        "encrypt_pck": "encrypt_pck=true" in preset,
        "export_excludes": re.search(r'exclude_filter="([^"]*)"', preset).group(1)
        if re.search(r'exclude_filter="([^"]*)"', preset) else None,
        "ci_workflows": [p.name for p in (root / ".github" / "workflows").glob("*")]
        if (root / ".github" / "workflows").is_dir() else [],
    }


def licence_findings(root: Path) -> dict[str, Any]:
    text = read(root / "docs" / "LICENSES.md")
    return {
        "exists": bool(text),
        "mentions_godot": "Godot" in text,
        "mentions_comfyui": "ComfyUI" in text,
        "mentions_gpl_boundary": "GPL" in text,
        "mentions_third_party_art": "Third-party artwork" in text,
        "mentions_store_disclosure": "disclosure" in text.lower(),
        "mentions_no_legal_advice": "not legal advice" in text.lower(),
    }


def test_coverage(root: Path) -> dict[str, Any]:
    req_text = read(root / "docs" / "PRODUCT_REQUIREMENTS.md")
    requirements = sorted(set(REQUIREMENT.findall(req_text)))
    test_text = "\n".join(
        read(p) for p in (root / "tests").glob("*") if p.is_file()
    ) + "\n".join(
        read(p) for p in (root / "game" / "tests").glob("*") if p.is_file()
    )
    referenced = sorted(set(REQUIREMENT.findall(test_text)))
    return {
        "requirements": len(requirements),
        "referenced_by_tests": len(referenced),
        "unreferenced": [r for r in requirements if r not in referenced],
        "referenced": referenced,
        "note": "A reference is not proof the assertion covers the requirement; it only shows the suite mentions it.",
    }


def pause_guard(root: Path) -> dict[str, Any]:
    text = read(root / "game" / "scripts" / "battle.gd")
    functions = {}
    for name in ("can_train", "advance_era", "buy_turret", "upgrade_base"):
        match = re.search(rf"func {name}\(.*?\n(.*?)(?=\nfunc |\Z)", text, re.S)
        body = match.group(1) if match else ""
        functions[name] = {
            "checks_paused": "paused" in body,
            "checks_ended": "ended" in body,
            "chars": len(body),
        }
    return {
        "functions": functions,
        "hud_processes_keys_when_paused": "func _process" in read(
            root / "game" / "scripts" / "hud.gd"
        ) and "paused" not in read(root / "game" / "scripts" / "hud.gd").split("func _process", 1)[-1],
        "note": "Battle.step() returns on paused, but purchase methods are still reachable from the HUD; the HUD does not gate input on battle.paused.",
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=".")
    parser.add_argument("--out", default="evidence/static_audit.json")
    args = parser.parse_args()
    root = Path(args.root).resolve()
    report = {
        "kind": "static_audit",
        "root": str(root),
        "gdscript": scan_files(root / "game", "*.gd", "gd"),
        "python": scan_files(root, "*.py", "py"),
        "data": data_findings(root),
        "release": release_findings(root),
        "licences": licence_findings(root),
        "test_coverage": test_coverage(root),
        "pause_guard": pause_guard(root),
    }
    out = Path(args.out)
    if not out.is_absolute():
        out = root / out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "out": str(out),
        "gd_files": len(report["gdscript"]),
        "py_files": len(report["python"]),
        "test_coverage": report["test_coverage"],
        "release": report["release"],
        "pause_guard": report["pause_guard"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
