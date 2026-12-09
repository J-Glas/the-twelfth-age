# Simulator result files

Every file here was produced by `run_experiments.py` or `run_sweep.py` in this directory.
The JSON carries a `meta.data.sha256` (input data fingerprint) and `meta.config` (scenario
fingerprint). Do not hand-edit; re-run the command instead.

## Headline files

| File | Run | What it shows |
|---|---|---|
| `personality_matrix_baseline.json` | `--full --extended` | shipped rules: rush 100 %, builders 0 %, 68 % draws |
| `personality_matrix_depth_v1.json` | same | armour/upkeep/catch-up alone still loses 100 % to the rush |
| `personality_matrix_defense_v2.json` | same | base guard/no full heal: rush 0 % but 100 % draws and siege 74 % |
| `personality_matrix_defense_v6.json` | same | build time: base-end 91–100 %, draws 1–12 %, shield/spear mono 85–90 % |
| `personality_matrix_defense_v7.json` | `--config defense_v7 --extended --candidate-balance` | candidate: 60 seeds, 27–66 % decided, mono 0/16 (100 seeds), lead 63–83 %, median 9.1 min |
| `duel_matrix_<scenario>.json|.csv` | every scenario | 200 seeds per ordered pair; tier gap and within-tier counters |
| `mono_<scenario>.json|.csv` | every scenario | one-unit spam vs Balanced, 20 seeds |
| `lead_<scenario>.json` | every scenario | 1-era + 250-supply lead conversion, 30 seeds/side |
| `summary_full.json` | `--full` | index of the baseline/depth/defense runs |
| `sweep_defense.json` | `run_sweep.py --sweep defense` | early anti-rush sweep; all draws, which is why the report moved to build time |

## Reading the tables

- `win_rate` is wins / all matches; `win_rate_decided` excludes draws.
- The per-policy tables in `BALANCING_REPORT.md` are recomputed by
  `../tools/analyze_results.py`, which excludes the mirror cell and recomputes the Wilson
  interval on decided matches.
- A mirror cell (policy A vs A) is a design self-check, not a strength measure.
- A 0/20 mono result has a 95 % upper bound of 16 %; it is evidence of "not dominant",
  not proof of balance.

## Reproduce the headline

```powershell
cd research/opencode/simulator
python run_experiments.py --full --extended --duels 200 --personalities 10 --mono 20 --lead 30
python run_experiments.py --config defense_v7 --extended --candidate-balance `
  --duels 200 --personalities 60 --mono 20 --lead 30
python ../tools/analyze_results.py
```
