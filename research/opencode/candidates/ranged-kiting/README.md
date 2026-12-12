# READY (with a named design decision) — ranged kiting behaviour (Priority 2)

Status: **READY; one production gate intentionally turns red and is named
below.** Written 2026-12-10 by the OpenCode track. Baseline: production
`efffda7`. Consumer: Mistral Vibe, under its own gates.

## The confirmed problem

Production's own balance report (`reports/BALANCE_TUNING_T-G08.md`) closes with
the finding it could not fix from a data-only task: *"`prehistoric_ranged` wins
0 of 22 duels. … A real fix is a behaviour change (kiting, or a ranged unit
that keeps its distance), which is outside a data-only task."* The playtesting
re-baseline confirmed the family: in the current engine a ranged unit stops at
its range and never moves again, so the melee row closes for free and the
free-fire window `(range - melee_range) / closing_speed` buys less damage than
the melee row's health advantage.

## The candidate

A data-gated kiting rule in `battle.gd::_unit_think`: a ranged body that a
gap-attacker has nearly reached (`gap < attack_range * kiting_break_ratio`)
steps back while recharging, **but only until it stands
`kiting_floor_offset` in front of its own base, where it holds**. The floor is
what makes the rule adoptable: without it the kite lures the chase into the
base zone (measured: 114 of 432 duel runs ended with base damage) and a
faster kiter can never be caught, un-resolving duels the window must decide.
With it, every chase resolves and no base is involved.

- `patches/0001-battle-gd-kiting.patch` — the behaviour, reading every number
  from `combat` in `balance.json`.
- `patches/0002-balance-json-kiting-gate.patch` — `kiting_enabled: false`
  (default off: nothing changes until the data says so), `kiting_break_ratio:
  0.5`, `kiting_floor_offset: 240`.

## Measured: the duel matrix, before and after

Both matrices are 144 pairings × 3 seeds × 90 s in the real `Battle` (production's
own harness). Baseline = production's committed `reports/duel_matrix.json`;
candidate = the same harness with the flag on
(`evidence/duel_matrix_kiting_on.json`, suite log included). **10 of 144
pairings flip; every one of them a ranged row beating a melee row it
previously lost to, on both lane sides:**

| pairing | before | after |
|---|---|---|
| `medieval_archer` vs `classical_spearman` | spearman | **archer** |
| `medieval_crossbow` vs `classical_spearman` | spearman | **crossbow** |
| `futuristic_scout` vs `medieval_knight` | knight | **scout** |
| `futuristic_scout` vs `medieval_armored` | armored | **scout** |
| `industrial_rifle` vs `futuristic_heavy` | heavy | **rifle** |

Each flip is consistent with the unit's own published blurb: the knight
"wants to be in your archers", the scout "outruns everything", the heavy
"cannot catch anything that runs". The duel contracts all hold with the floor:
every duel resolves inside the 90 s window, no base takes damage, and the
dominance ceiling (0.70) still passes.

What kiting does **not** fix, honestly: era 0. The hunter and sling still lose
to the club (speeds 58/50 vs 52 leave too little net closing for the kite to
buy a kill), and the archer still loses to the knight (210 hp is too much for
11.2 dps). Kiting is not a ranged resurrection; it is a late-era positioning
tool.

## The gate that turns red, and the decision it asks for

`REQ-G03 the only unit nobody beats is the dearest one` **fails with the flag
on**: `industrial_rifle` becomes unbeaten and `futuristic_heavy` (the dearest
unit) becomes beatable. Production's own rule is that a check is never edited
to make a candidate pass, so this package does not propose editing it. The
decision it presents, with the numbers above:

1. **Adopt the flag and re-derive the expectation** — the heavy's role changes
   from "the unit nobody beats" to "the melee-line counter that ranged units
   kite", which is what its blurb always promised. Re-record the matrix and
   the REQ-G03 wording together.
2. **Adopt with a companion data tweak** — e.g. a rifle speed or health pass
   that gives some row a rifle answer; any such number needs its own
   duel-before/duel-after run (the instrument is committed and ready).
3. **Decline the flag** — the ranged rows keep their current duel results and
   the 0-of-22 finding stands as a documented limit of the stop-at-range
   engine.

The flag ships default-off either way, so none of this is forced.

## Reproducing

The run happens in a production worktree (the research repository's own
`game/` is at the old baseline `bea50b0`, not at the candidate's baseline;
the measurement worktree `.scratch/kite/` in the research checkout is a
worktree of production `master` with the two patches applied — recreate it
from production at `efffda7` or later and apply the patches there):

```powershell
# from a production worktree at efffda7 or later:
git apply <this package>/patches/0001-battle-gd-kiting.patch
git apply <this package>/patches/0002-balance-json-kiting-gate.patch
# flip the gate on for the measurement:
#   game/data/balance.json -> combat.kiting_enabled = true
tools/godot/Godot_v4.7.2-stable_win64_console.exe --headless --path game --import
tools/godot/Godot_v4.7.2-stable_win64_console.exe --headless --path game `
  --script res://tests/duel.gd
python <research checkout>/research/opencode/candidates/ai-personalities/tools/compare_matrices.py `
  <baseline copy> reports/duel_matrix.json
```

## Rollback

Delete the two hunks (or `git checkout` the two files). The flag is false by
default, so the behaviour is inert until the data enables it and rollback is a
data edit.

## Known limitations

- The duel matrix is one unit against one unit; the playtesting lab's
  archetype matrix is the whole-match instrument. A flag-on lab run was not
  repeated here: the simulator twin does not model kiting yet, and inventing a
  model result would be exactly the kind of evidence this track refuses.
- Era-0 ranged rows remain duel-loser (see above); this candidate does not
  close the 0-of-22 finding, it closes the *behaviour* half of it.
- No human playtest: whether kiting reads as clever or as annoying in a real
  match is unmeasured.
