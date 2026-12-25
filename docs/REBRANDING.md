# Rebrand allowance record

The player-facing and active project name is **The Twelfth Age**. The former
name remains only where changing it would destroy evidence, reproducibility,
or compatibility:

| Allowlisted class | Examples | Why it stays |
|---|---|---|
| Historical reports, archives, decisions, and ledgers | `reports/`, `docs/archive/`, `docs/decisions/`, `AUDIT.md`, `docs/BACKLOG.json` | They record what was true when written. |
| Generated asset provenance | `assets/**`, `game/assets/art_manifest.json` | Atlas metadata and source paths describe the generating tool or external art repository. |
| External research/art repositories | `age-evolution-art`, `age-evolution-opencode`, `age-evolution-codex`, `age-evolution-devin` | These are real external checkout names, not this game's display name. |
| Deterministic audio seed namespace | `age-evolution-169/` | Changing it would change every generated audio byte and invalidate committed hashes. |
| Legacy Windows user-data directory | `Godot/app_userdata/Age Evolution` | Existing settings and guide progress load in place without migration. |
| Legacy backup directory | `/d/AgeEvolution-Backups/bundles` | Existing bundles remain discoverable; new bundle filenames use the current name. |
| Stale-name regression fixtures | `tests/player_docs_check.py`, `tests/fixtures/soak_default_match.txt` | They prove old release identities are rejected or preserve a recorded log. |
| This record and its checker | `docs/REBRANDING.md`, `tests/rebrand_check.py` | They must name the patterns they allow. |

The GitHub slug is already `the-twelfth-age`; no repository rename is performed.
The repository description still needs an owner-side metadata update if it has
not already been changed.

Run `python3 tests/rebrand_check.py` to enforce this allowance list.
