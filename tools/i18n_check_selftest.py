"""Negative test for the localization checker (issue #77).

A checker is only trustworthy if it can be shown to fail on broken input. This builds
deliberately broken localization fixtures in a temporary directory and asserts that the real
per-file logic in tools/i18n_check.py reports a failure for each one, plus a correct fixture
that must report none. It exercises the real check_localization function, not a copy.

Injected defects, one per fixture:
  * a key present in en but missing from de,
  * a placeholder mismatch ({count} in en vs {anzahl} in de),
  * an empty de string,
  * a raw-text duplicate key inside strings.de.

It also proves two regression guards:
  * a localization key literally named "__duplicated__" (with a normal value and no actual
    duplicate) must report NO failure, confirming duplicate detection does not leak a marker
    into the key namespace, and
  * the real discover_localization_files()/main() path against a temporary game/data tree:
    a well-formed localization file is matched, a non-localization json is ignored, and
    main() returns 1 when discovery finds nothing.

Run:
    python tools/i18n_check_selftest.py

Exit code 0 means the checker caught every injected error (the self-test PASSES when the
checker FAILS on broken input). Exit code 1 means the checker missed one.
"""

from __future__ import annotations

import importlib.util
import json
import tempfile
from pathlib import Path

CHECKER = Path(__file__).resolve().parent / "i18n_check.py"


def load_checker():
    spec = importlib.util.spec_from_file_location("ageevo_i18n_check_impl", CHECKER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run_case(mod, name: str, en: dict, de: dict, raw_text: str | None = None) -> list[str]:
    """Run the real per-file checker. When raw_text is None, serialize a clean file so the
    duplicate-key check sees valid, non-duplicated JSON."""
    if raw_text is None:
        raw_text = json.dumps({"strings": {"en": en, "de": de}})
    return mod.check_localization(name, en, de, raw_text)


def main() -> int:
    mod = load_checker()
    outcomes: list[tuple[str, bool]] = []

    # A correct fixture must report NO failure.
    good_en = {"hud.count": "{count} of {total}", "app.title": "FIELD GUIDE"}
    good_de = {"hud.count": "{count} von {total}", "app.title": "FELDHANDBUCH"}
    good_raw = json.dumps({"strings": {"en": good_en, "de": good_de}})
    good_failures = run_case(mod, "good", good_en, good_de, good_raw)
    outcomes.append(("a correct fixture reports no failure", not good_failures))

    # (a) key in en missing from de.
    missing_failures = run_case(
        mod, "missing_key",
        {"a.one": "one", "a.two": "two"},
        {"a.one": "eins"},
    )
    outcomes.append(("a key missing in de is caught", bool(missing_failures)))

    # (b) placeholder mismatch: {count} vs {anzahl}.
    placeholder_failures = run_case(
        mod, "placeholder",
        {"a.count": "{count} items"},
        {"a.count": "{anzahl} Dinge"},
    )
    outcomes.append(("a placeholder mismatch is caught", bool(placeholder_failures)))

    # (c) empty de string.
    empty_failures = run_case(
        mod, "empty",
        {"a.msg": "hello"},
        {"a.msg": "   "},
    )
    outcomes.append(("an empty de string is caught", bool(empty_failures)))

    # (d) duplicate key in the raw text inside strings.de. json.load would collapse it, so
    # the fixture is raw text rather than a dict.
    duplicate_raw = (
        '{"strings": {"en": {"a.k": "v"}, '
        '"de": {"a.k": "w", "a.k": "x"}}}'
    )
    duplicate_en = {"a.k": "v"}
    duplicate_de = json.loads(duplicate_raw)["strings"]["de"]
    duplicate_failures = run_case(mod, "duplicate", duplicate_en, duplicate_de, duplicate_raw)
    outcomes.append(("a duplicate raw key is caught", bool(duplicate_failures)))

    # (e) a real key literally named "__duplicated__" with a normal value and NO actual
    # duplicate must report NO failure. This guards against the detector leaking a marker
    # into the key namespace (the old sentinel approach misreported this key).
    sentinel_en = {"__duplicated__": "marker-like but real", "a.k": "v"}
    sentinel_de = {"__duplicated__": "markierungsartig aber echt", "a.k": "w"}
    sentinel_failures = run_case(mod, "sentinel_name", sentinel_en, sentinel_de)
    outcomes.append(
        ("a real key named __duplicated__ is not misreported", not sentinel_failures)
    )

    # Drive the real discover_localization_files()/main() path against a temporary game/data
    # tree, so globbing, schema matching, the empty-discovery FAIL branch and the exit wiring
    # are exercised without touching the real repo data. The module-level DATA path is
    # monkeypatched and restored afterward.
    original_data = mod.DATA
    try:
        # A tree with one well-formed localization file and one non-localization json. The
        # localization file must be matched; the plain json must be ignored. The temp tree is
        # created under mod.ROOT so main()'s path.relative_to(ROOT) report stays valid.
        with tempfile.TemporaryDirectory(dir=mod.ROOT) as tmp:
            data_root = Path(tmp)
            good = {"strings": {"en": good_en, "de": good_de}}
            (data_root / "guide").mkdir()
            (data_root / "guide" / "loc.json").write_text(
                json.dumps(good), encoding="utf-8"
            )
            (data_root / "not_localization.json").write_text(
                json.dumps({"languages": ["en", "de"], "note": "no strings map"}),
                encoding="utf-8",
            )
            mod.DATA = data_root
            discovered = mod.discover_localization_files()
            names = sorted(p.name for p in discovered)
            outcomes.append(
                ("discovery matches a well-formed localization file", names == ["loc.json"])
            )
            outcomes.append(
                ("discovery ignores a non-localization json",
                 "not_localization.json" not in names)
            )
            # main() must return 0 when the only discovered file is consistent.
            outcomes.append(("main returns 0 on a consistent temp tree", mod.main() == 0))

        # An empty tree: discovery finds nothing, so main() must FAIL (return 1).
        with tempfile.TemporaryDirectory(dir=mod.ROOT) as empty:
            mod.DATA = Path(empty)
            outcomes.append(("main returns 1 when no file is discovered", mod.main() == 1))
    finally:
        # Restore the real module state so nothing leaks between runs.
        mod.DATA = original_data

    all_passed = all(ok for _, ok in outcomes)
    for label, ok in outcomes:
        print(f"{'ok  ' if ok else 'FAIL'} {label}")

    print(json.dumps({
        "suite": "i18n_selftest",
        "checks": len(outcomes),
        "failures": sum(1 for _, ok in outcomes if not ok),
        "failed": [label for label, ok in outcomes if not ok],
        "status": "PASS" if all_passed else "FAIL",
    }))
    return 0 if all_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
