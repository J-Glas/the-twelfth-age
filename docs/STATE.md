# STATE — Age Evolution (Open Beta v0.1)

Persistent session state. Update this file, `docs/TASKS.md` and
`docs/factory/BETA_DECISIONS.md` in the commit of the task that changes them.
Never record a status other than `DONE`, `TODO`, `BLOCKED`, `PASS`, `FAIL`, `NOT VERIFIED`.

## Now

| Field | Value |
| --- | --- |
| Phase | Stage 00 — doc consolidation for the public beta |
| Target release | Windows `.zip`, itch.io `Age Evolution - Open Beta v0.1` |
| Feature freeze | Sunday 18:00 CET |
| Open `P0` tasks | `T-002` .. `T-009` |
| Next task | `T-002` (source 9 pixel-art unit sheets) |
| Budget | 0 EUR |
| Last verified commit | `60ba563` (`docs(plan): name the commit the polish closure landed in`) |

## Verified evidence

| Gate | Status | Evidence |
| --- | --- | --- |
| `python tests/controller_check.py` | `PASS` | 44 checks, `{"suite": "controller", "status": "PASS"}` |
| Static doc consolidation (`T-001`) | `DONE` | Byte-identical `cmp` against `origin/devin/release-kit`, `../age-evolution-qa-audit`, `../age-evolution-ux-polish` |

## Blockers

None.

## Guardrails active in this phase

- Budget 0 EUR. Private repositories only. Never touch `netcup-vps` or `~/.agents/`.
- Static assets only (`PNG`, `WAV`, `OGG`, `TTF`, `OTF`, `JSON`, `TXT`, `LICENSE`).
  Never run a third-party script or binary.
- Every Godot CLI run is `--headless` and windowless.
- Never weaken or skip a test. Max 3 repair attempts per blocker, then set `BLOCKED`.
- `docs/DEV_STATE.json` and `docs/BACKLOG.json` stay the canonical machine ledgers.
  `docs/TASKS.md` is the beta working ledger and does not replace them.
