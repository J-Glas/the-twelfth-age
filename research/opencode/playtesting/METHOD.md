# Method

## What this laboratory is

A CPU-only harness that plays the committed game against itself, against
scripted player strategies, and against candidate AI fixes, and reports what it
measured. It is not a second balance simulator: it drives the one that already
exists (`research/opencode/simulator/age_sim`) and adds the layers that
simulator does not have — scripted strategy genomes, exploit probes, invariant
fuzzing, automated search, interventions and regressions.

## Pinned to a committed snapshot

`lab/snapshot.py` materialises `game/data/{units,ages,structures,balance}.json`
from the **last commit that changed `game/data`**, via `git show`. It never
reads the working tree unless `allow_worktree=True` is passed explicitly, and
every evidence file records the commit, the per-file SHA-256 and the byte size.

Consequence: a run is reproducible from the commit id even after this
laboratory's own files change, and a finding cannot be attributed to an
uncommitted edit.

## The opponent

The shipped AI is `battle.gd::_ai_decide`. The simulator models it as
`LegacyPolicy`, but its `_tick_ai` also rolls `config.ai_hesitation_chance`
before calling `decide`, and `LegacyPolicy.decide` rolls the same chance again.
The game rolls once.

`harness.honest_legacy()` zeroes the policy's `hesitation_multiplier`, leaving
exactly one roll — the game's behaviour. `harness.double_hesitation()` keeps the
simulator's baseline. Both are measured in the depth suite so the difference is
a number, not an argument.

This matters for every win rate in this report: the honest opponent is the
stronger one, so the exploit numbers are conservative.

## The player

The game gives a player five verbs and no tactical control, so a strategy is a
spending policy. `lab/strategies.py` encodes it as a 17-number genome:

- 12 unit weights (0 = never buy, 3 = buy first),
- era eagerness (probability of taking an upgrade the moment it is legal),
- turret and base-upgrade targets,
- a reserve fraction of the next era cost,
- a cheap-first flag.

`GenomePolicy` executes the genome against the same `Match` API the game's AI
drives, at the same think interval. Nothing about it is privileged.

## What is measured

| Suite | Question | Sample |
|---|---|---|
| `invariants` | Can the state be driven out of bounds? Can a refused action mutate it? | 8 directed checks + 60 fuzz trials × 140 actions |
| `probes` | Which single mechanic can be exploited, and by how much? | directed, 3-12 seeds per probe |
| `depth` | What does symmetric play look like, and is there counter-play? | 8 mirror seeds, 8-seed ladder, 8×7 archetype matrix |
| `search` | How large is the space of winning strategies, and what is the best one? | 90 random genomes × 8 seeds, 6 hill-climb rounds, champion re-validated on 12 fresh seeds |
| `fixes` | Does a candidate fix remove the exploit? | 8 seeds per intervention |

Win rates carry a 95 % Wilson interval. `0/6` is reported as "not viable"
(upper bound 39 %), never as "impossible".

## Deliberate non-duplication

The existing simulator already measures a duel matrix, six personalities, mono
units and a lead experiment. This laboratory does **not** re-derive those as its
findings. Where it touches the same ground, it says so:

- **F3 (ranged units are dominated)** runs mono strategies again, but with a
  different opponent (the honest shipped AI instead of the candidate baseline),
  a different seed set, and a new arithmetic explanation. It is presented as a
  confirmation plus a cause, not as a new discovery. The simulator's
  `mono_baseline.csv` already showed hunter/ranged at 0/20.
- **F7 (mirror stalemate)** is new for `LegacyPolicy`; the simulator's
  personality matrix showed rusher-vs-rusher draws, which is a different
  opponent.
- **F1, F2, F4, F6, F9, F10** have no counterpart in the simulator: they are
  the strategy search, the purchase-order probe, the archetype matrix, the
  invariant fuzz and the intervention measurements.

The regression suite in `tests/` does not repeat the simulator's 27 tests; it
asserts the properties this laboratory measured, at the public action API.

## Limits

- **The simulator is not the game.** It shares the rules through `game/data`
  and a faithful `LegacyPolicy`, but it steps at 0.1 s, has no rendering, no
  input latency and no animation cancel. A result here is a balance trend.
- **Scripted players are not humans.** A genome cannot feint, focus-fire or
  retreat. If a human can do something a genome cannot, the exploit may be
  worse than measured; if a genome does something a human would not, the
  finding is labelled as such.
- **The AI model may drift.** `honest_legacy()` is the simulator's model of
  `_ai_decide`; if `battle.gd` changes, the model must change with it.
- **Search is bounded.** 90 random genomes and one hill climb are a sample, not
  an exhaustive proof. The landscape is reported with its spread so the reader
  can see how coarse the sample is.
- **One balance snapshot.** All results are for the commit named in
  `results/snapshot.json`. A later data change invalidates them until re-run.
