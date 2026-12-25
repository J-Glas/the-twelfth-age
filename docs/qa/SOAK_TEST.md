# Soak test — measurement side (Open Beta v0.1)

This document is the measurement side of the 15-minute soak test: how a soak log is
produced, what it contains, and which thresholds the beta gates judge. A separate queued
task fixes the review findings on the 15-minute human playtest
(`docs/qa/HUMAN_PLAYTEST_SCRIPT.md`); this task does not duplicate it — it only builds the
harness that measures a soak run.

## What a soak log is

A full default-match soak run played through the real frame loop with `--soak` enabled.
`game/scripts/battle.gd` then prints one structured line per 5 s of wall time, and one
terminator per finished match:

```
SOAK {"sample": 12, "wall_s": 60.0, "match_s": 58.2, "fps": 59.8, "frame_ms_avg": 16.71,
      "frame_ms_p95": 22.9, "frame_ms_max": 41.2, "mem_static_mb": 191.3,
      "mem_static_max_mb": 193.0, "objects": 402, "nodes": 371, "resources": 905}
SOAK-END {"wall_s": 295.0, "match_s": 295.0, "result": "victory", "ended": true, "samples": 59}
```

`scripts/soak_test.py --run` appends one more line with the process exit code:

```
SOAK-RUN {"exit_code": 0}
```

An in-game FPS/frame-time counter is available with `--fps-counter` (a small readout pinned
to the top-right of the window, on its own `CanvasLayer`, updated 4x per second). Both
flags are off in a normal run, so no default screenshot or suite output changes.

## Producing a soak log headlessly on Linux CI

From the repository root, with the pinned Godot 4.7.2 Linux headless executable:

```bash
# one 15-minute wall-clock window of back-to-back full default matches
godot --headless --path game --script res://tests/soak.gd -- --soak --seconds=900 --seed=20261209 \
    > reports/_soak/soak.log 2>&1

# or let the Python driver do the capture and the report in one step
python3 scripts/soak_test.py --run --godot /path/to/godot --seconds 900 --strict

# judge any recorded log against the beta thresholds
python3 scripts/soak_test.py --log reports/_soak/soak.log --strict
python3 tests/soak_check.py        # the committed gate, runs on the recorded fixture

# the two suite entry points
powershell -File tests/run_suites.ps1 -Suite soak        # the committed gate (fast, no Godot)
powershell -File tests/run_suites.ps1 -Suite soak_live   # a fresh live 900 s soak (opt-in)
```

`reports/_soak/` is git-ignored run output. The committed gate
`tests/soak_check.py` parses the recorded log `tests/fixtures/soak_default_match.txt`
(a 900 s window in the exact recorded format above: 180 samples, three complete default
matches, exit code 0) so the check runs on any machine without a Godot binary. When CI has
produced a fresh log, point `scripts/soak_test.py --log` at it; the fixture is the
format reference, not a substitute for a fresh measurement.

The two suite entry points are separate on purpose. `soak` judges a recorded
measurement and runs in about a second, so it belongs in the fast `all` sweep.
`soak_live` produces a fresh measurement and costs 900 s of wall clock, so it is
opt-in and is not part of `all`.

Headless numbers are a floor, not the player-facing figure: headless runs without vsync and
without a real GPU present. The authoritative FPS numbers for the beta come from the
windowed Windows run below.

## Beta thresholds (the gates `tests/soak_check.py` asserts)

| Metric | Threshold | Meaning |
| --- | --- | --- |
| avg FPS | >= 30.0 | average over all 5 s samples |
| worst sample FPS | >= 20.0 | no sampled window may sit below 20 FPS |
| frame-time spikes | <= 5 % of samples with p95 frame time > 50 ms | sustained hitches, not single frames |
| worst single frame | <= 100 ms | no frame anywhere in the log may exceed 10 FPS |
| memory growth | <= 25 % of the warm-up baseline and <= 512 MB absolute | static memory, peak after 120 s vs median of samples from 60–120 s |
| crashes | 0 | a missing `SOAK-END`, a crash signature in the log, or a non-zero runner exit |
| soak completeness | >= 150 samples and >= 810 s wall time, >= 1 finished match with a result | a full 15-minute default-match window, not a truncated one |

The same numbers live in `THRESHOLDS` in `scripts/soak_test.py`; the check imports them,
so the script and the check cannot drift apart.

### Memory-growth decision (issue #194)

The first sample is not a stable baseline: a low headless process can start around 49 MB
and fill engine caches to around 62 MB during the first two minutes. Comparing the final
sample directly with the first therefore reports a large fraction even when the trace is
flat for the remaining thirteen minutes.

The gate now uses the median `mem_static_mb` of samples from 60 through 120 seconds as the
warm-up baseline. It compares the highest sample after 120 seconds with that baseline.
The existing limits remain unchanged: at most 25 % relative growth and at most 512 MB
absolute growth. Raw first/end values remain in the report as `mem_start_mb` and
`mem_end_mb`; the decision values are `mem_baseline_mb`, `mem_peak_after_warmup_mb`,
`mem_growth_mb`, and `mem_growth_fraction`.

This is a measurement-window correction, not a threshold increase. The regression tests
in `tests/test_soak_memory_gate.py` prove both sides: a low-baseline warm-up followed by a
plateau passes, while sustained linear growth after warm-up still fails. The unchanged
512 MB absolute budget also remains independently enforced.

## Windows-only manual soak (not blocking CI)

The exported `TheTwelfthAge.exe` accepts the same flags; run it from a console and capture
stdout:

```powershell
TheTwelfthAge.exe -- --soak --fps-counter | Tee-Object reports\_soak\soak_manual.log
```

Play (or let the AI play) full default matches for 15 minutes, then judge the log with
`python scripts/soak_test.py --log reports/_soak/soak_manual.log --strict`. These manual
windowed steps are noted for the release pass but are not part of the automated gate:
CI is Linux and headless, and the windowed Windows run is a human step.
