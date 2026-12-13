"""Deterministic DE/EN localization parity checker (issue #77).

Every localization file in game/data/ carries the player-facing strings for both languages
under strings.en and strings.de. This checker answers the questions that are objectively
answerable from that data, with no window, no network and no randomness:

  * SAME KEYS       - en and de carry exactly the same set of string keys.
  * SAME PLACEHOLDERS - for every shared key the brace tokens ({shown}, {total}, {era}, ...)
                      are the same multiset in en and de, so a translation cannot drop or
                      rename a substitution the game will try to fill.
  * NO EMPTY STRINGS - no string is empty once stripped, in either language.
  * NO DUPLICATE KEYS - the raw file text has no key written twice inside strings.en or
                      strings.de. json.load silently keeps the last of a duplicated pair, so
                      this check parses with an object_pairs_hook over the raw text instead.

Localization files are discovered, not hard-coded: every *.json under game/data whose
top-level object has a 'strings' object with both an 'en' and a 'de' map is checked.

Run:
    python tools/i18n_check.py

Prints a readable header and one 'ok'/'FAIL' line per check, then a single machine-readable
line: {"suite": "i18n", "checks": N, "failures": M, "failed": [...], "status": "PASS"|"FAIL"}.
Exit code 0 means every check passed; 1 means at least one failed.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "game" / "data"

# A placeholder is a brace token the game fills at runtime, e.g. {shown}, {total}, {era}.
PLACEHOLDER = re.compile(r"\{[^}]*\}")


def placeholders(text: str) -> list[str]:
    """Return the brace tokens in a string as a sorted list, so duplicates are kept and the
    comparison does not depend on the order they appear in the sentence."""
    return sorted(PLACEHOLDER.findall(text))


def duplicate_keys_in_strings(raw_text: str) -> list[str]:
    """Report any key written more than once inside strings.en or strings.de.

    Duplicate detection is scoped to the keys inside strings.en / strings.de, the
    player-facing string keys issue #77 names; a repeated key at another object level (for
    example a top-level 'strings' object written twice) is outside that scope and is not
    reported here.

    json.load keeps only the last value of a duplicated key, so a duplicate is invisible to
    the parsed dict. Parsing with object_pairs_hook sees every pair, including the repeated
    ones. The hook records duplicates out of band, keyed by the identity of the dict it
    returns, instead of writing a marker into the parsed key namespace. That keeps any real
    key name (even one literally named "__duplicated__") from colliding with the detector.
    """
    # Out-of-band record owned by this function: object id -> its sorted duplicate keys.
    duplicates_by_object: dict[int, list[str]] = {}

    def hook(pairs: list[tuple[str, object]]) -> dict:
        seen: Counter[str] = Counter(key for key, _ in pairs)
        obj = dict(pairs)
        duplicated = sorted(key for key, count in seen.items() if count > 1)
        if duplicated:
            # Key by identity of the returned dict, not by any key written into it.
            duplicates_by_object[id(obj)] = duplicated
        return obj

    try:
        parsed = json.loads(raw_text, object_pairs_hook=hook)
    except json.JSONDecodeError:
        # A file that does not parse is reported by the caller as invalid JSON; no duplicates
        # can be read from it here.
        return []

    strings = parsed.get("strings") if isinstance(parsed, dict) else None
    if not isinstance(strings, dict):
        return []
    found: list[str] = []
    for language in ("en", "de"):
        language_map = strings.get(language)
        if isinstance(language_map, dict):
            for key in duplicates_by_object.get(id(language_map), []):
                found.append(f"{language}:{key}")
    return sorted(found)


def check_localization(name: str, en: dict, de: dict, raw_text: str) -> list[str]:
    """Run the four parity rules on one localization file and return the failure labels.

    This is the real logic the suite and the self-test both call. An empty list means the
    file passed every rule.
    """
    failures: list[str] = []

    # (1) SAME KEYS: en and de must carry the same set of keys.
    missing_in_de = sorted(set(en) - set(de))
    missing_in_en = sorted(set(de) - set(en))
    for key in missing_in_de:
        failures.append(f"{name}: key {key!r} present in en but missing in de")
    for key in missing_in_en:
        failures.append(f"{name}: key {key!r} present in de but missing in en")

    # (2) SAME PLACEHOLDERS: for every shared key the brace tokens must match as a multiset.
    for key in sorted(set(en) & set(de)):
        en_tokens = placeholders(str(en[key]))
        de_tokens = placeholders(str(de[key]))
        if en_tokens != de_tokens:
            failures.append(
                f"{name}: key {key!r} placeholder mismatch en={en_tokens} de={de_tokens}"
            )

    # (3) NO EMPTY STRINGS: no value may be empty once stripped, in either language.
    for language, language_map in (("en", en), ("de", de)):
        for key in sorted(language_map):
            value = language_map[key]
            if not str(value).strip():
                failures.append(f"{name}: empty string for {language} key {key!r}")

    # (4) NO DUPLICATE KEYS: the raw text must not repeat a key inside strings.en/strings.de.
    for duplicate in duplicate_keys_in_strings(raw_text):
        failures.append(f"{name}: duplicate key {duplicate!r} in the raw file")

    return failures


def discover_localization_files() -> list[Path]:
    """Return every *.json under game/data whose top-level object has strings.en and
    strings.de, sorted for a deterministic order."""
    matched: list[Path] = []
    for path in sorted(DATA.glob("**/*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            # A file that does not parse is not a localization file for this checker's
            # purpose; the suites that own that file report its own breakage.
            continue
        if not isinstance(data, dict):
            continue
        strings = data.get("strings")
        if isinstance(strings, dict) and isinstance(strings.get("en"), dict) \
                and isinstance(strings.get("de"), dict):
            matched.append(path)
    return matched


def main() -> int:
    failures: list[str] = []
    checks = 0

    def check(condition: bool, label: str, detail: str = "") -> None:
        nonlocal checks
        checks += 1
        if condition:
            print(f"ok   {label}")
        else:
            failures.append(label if not detail else f"{label}  {detail}")
            print(f"FAIL {label}  {detail}")

    files = discover_localization_files()

    # The checker must have something to check: no localization file found is itself a FAIL.
    check(bool(files), "at least one localization file was discovered under game/data")

    for path in files:
        raw_text = path.read_text(encoding="utf-8")
        data = json.loads(raw_text)
        name = path.relative_to(ROOT).as_posix()
        en = data["strings"]["en"]
        de = data["strings"]["de"]
        print(f"--- {name}: en={len(en)} keys, de={len(de)} keys")
        file_failures = check_localization(name, en, de, raw_text)
        # One check() per discovered failure keeps the failing key named in the report, and a
        # single summary check() per file keeps a clean file visible as an 'ok' line.
        for failure in file_failures:
            check(False, failure)
        check(not file_failures, f"{name} is consistent across en and de")

    print(json.dumps({
        "suite": "i18n",
        "checks": checks,
        "failures": len(failures),
        "failed": failures,
        "status": "PASS" if not failures else "FAIL",
    }))
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
