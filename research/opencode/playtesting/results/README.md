# Evidence files

One JSON file per suite, written by `python run_lab.py`. Every file carries the
`meta` block: the data commit, the four `game/data` blob hashes, and the
simulator config.

| File | Produced by | What it contains |
|---|---|---|
| `snapshot.json` | any run | the pinned data commit, blob hashes and config |
| `invariants.json` | `--suite invariants` | 8 directed refusal checks with before/after state, and the fuzz summary + any violations |
| `probes.json` | `--suite probes` | era-heal table, AI purchase order, turret-spam run, population probe, supply-cap probe, unit reachability + mono ladder, ablation, stalemate breaker |
| `depth.json` | `--suite depth` | shipped-AI mirror (honest and double-hesitation), difficulty ladder, 8×7 archetype matrix |
| `search.json` | `--suite search` | 90 sampled genomes, landscape summary, hill-climb history, champion genome and its 12 fresh-seed validation runs with timelines |
| `fixes.json` | `--suite fixes` | champion win rate against each candidate AI policy |

Reading rules:

- A win rate is accompanied by a Wilson interval in the same object.
- `undecided` means a time-limit decision where neither base fell below 90 %.
- `median_base_loss_*` is the fraction of the base's maximum health lost.
- Timelines sample every 15 s: base health fractions, era, army size, supplies,
  kills.

These files are committed on purpose: a finding without its numbers is an
opinion. To check a claim, read the file named in `FINDINGS.md` rather than
trusting the prose.
