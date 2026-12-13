"""Suite entry for the DE/EN localization parity checker (issue #77).

The checker itself lives at tools/i18n_check.py, as the issue requires. This thin wrapper
loads it by path and runs its main() so the suite invokes it exactly like the other Python
checkers (tests/balance_check.py, tests/controller_check.py). The import-by-path pattern
mirrors the loader in tests/controller_check.py.

Run:
    python tests/i18n_check.py
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

CHECKER = Path(__file__).resolve().parents[1] / "tools" / "i18n_check.py"


def load_checker():
    spec = importlib.util.spec_from_file_location("ageevo_i18n_check", CHECKER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


if __name__ == "__main__":
    raise SystemExit(load_checker().main())
