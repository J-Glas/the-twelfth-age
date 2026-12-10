# Re-baseline verdicts — production `efffda7`, 2026-12-10

This is the Priority 0 closure record for the autonomous gameplay marathon. The
playtesting laboratory was originally measured against this repository's own
`game/` snapshot (data commit `4cfa31ec`, the `bea50b0` lineage). Production
(`C:/Users/jensg/agentic-coding/age-evolution`, owned by Mistral Vibe) has since
integrated the P0 correctness fixes, the base-defence package, the rifle/spearman
data pass, the era-heal rule and the attrition phase, so **every finding had to
be re-measured against the shipped game before any of it could be called open or
closed**.

Method: production master `efffda7` was fetched read-only into this repository's
object store (`git fetch origin`, never pushed), the lab's snapshot was pinned to
it (`snapshot.DEFAULT_BASELINE_COMMIT`; the pin resolves to the last commit
inside that history that touches `game/data` — `dbc631627e71` — whose four
measured data files are byte-identical to `efffda7`'s), the simulator gained the
shipped rules it did not model yet (attrition, the missing-health era-up
formula, the time-limit draw band), and the model was calibrated against the
game's own headless mirror before any suite ran.

## Calibration against the game itself

`tools/calibrate_mirror.py` runs the honest shipped-policy mirror on seeds 1-5.
The game's own `sim` suite (production `game/tests/match_sim.gd`, run in an
isolated worktree of `efffda7`) produced:

| seed | game result | game duration | simulator result | simulator duration |
|---|---|---|---|---|
| 1 | defeat | 416.08 s | enemy | 424.50 s |
| 2 | defeat | 423.25 s | enemy | 401.30 s |
| 3 | victory | 421.30 s | player | 402.20 s |
| 4 | defeat | 414.77 s | enemy | 405.80 s |
| 5 | defeat | 425.22 s | enemy | 421.20 s |

Same winner on 5/5 seeds, same decision mechanism (attrition base fall),
durations within ~5 %, both sides reach era 4. The game's own 4-defeats-to-1
split is reproduced. The model is honest for this baseline; the suites below
measure with it.

## Verdict table

| Finding | Old measurement (be50b0 lineage) | New measurement (efffda7) | Verdict |
|---|---|---|---|
| F1 first wave decides, AI loses opening | champion 12/12, 59 s; 72 % of genomes win | champion 12/12, **61.7 s** (fresh seeds 12/12); **100 % of 90 genomes win** | **OPEN — worse** |
| F2 AI opens with losing unit (roster order) | first buy `prehistoric_hunter` (first roster row) | first buy `prehistoric_hunter` (dearest era-0 row; policy is now cost-descending) | **OPEN — cause transformed** (PT-R02) |
| F3 ranged strictly dominated | hunter/ranged/archer mono 0/4 | hunter mono **6/6**, sling mono **6/6**; every era≥2 unit 0/4 at 72 s | **CLOSED as stated** (PT-R03 promoted); the dead content moved to the late roster |
| F4 turret_spam dominates PvP | turret_spam beats 7/7 archetypes | best archetype 6 of 14 cells; turret_spam 3 of 14 | **CLOSED as stated** (PT-R05 promoted) |
| F4b (new) lane-decided pairs | not present | 10 of 28 pairs produce no winner in either direction; whoever plays the player side loses | **OPEN — new defect** (PT-R07) |
| F5 era advance = free full repair | up to 4240 HP, 886 HP per 100 supplies | largest heal **0 HP** at every step (production ships `era_advance_heal_fraction: 0.0`) | **CLOSED** (PT-R04 promoted) |
| F6 strategy space flat | 72 % of 90 genomes win, median genome 100 % | **100 % of 90 genomes win**, median 100 % | **OPEN — worse** |
| F7 symmetric stalemate | 8/8 time-limit, 0 % base damage | 0/8 time-limit, decided ~411 s by attrition | **CLOSED** (production D72) |
| F8 roster above era 2 dead | 8 of 12 never bought | same 8 of 12 never bought | **OPEN** (PT-R06) |
| F9 resource/population state sound | 8/8 refusals, 0 fuzz violations | same | **STILL SOUND** |
| F10 AI fix leaves 600 s draws | smart reserve 0/8, all undecided | smart reserve **0/8, all decided by play** at ~560 s, defender base within 0.05 % of falling; candidate overtime adds nothing | **TRANSFORMED** — the fix is now safe to adopt; the objection ("the game cannot end") no longer holds |
| F11 no snowball, cap binding | 25 % income edge: 0/6, all 600 s undecided | 25 % income edge: 0/6, decided by attrition | **OPEN** — and the tie resolves against the player side (see F4b) |

Production-fixed findings the lab can now retire: the P0 pause/turret/splash/RNG
defects (probe green in production), the knight/armored ranged dominance (T-G08),
the affordability of every era's roster, and the mirror's clock dependency
(attrition). Nothing here restates those as open.

## What is actually still wrong, in priority order

1. **The opponent does not contest the opening, and the flatness got worse.**
   100 % of sampled spending strategies beat the shipped AI; the champion ends
   the match at 61.7 s. The measured cause is no longer roster order: the
   shipped policy banks the era cost as soon as the experience gate is met
   (`reserve = next_cost` at XP ≥ gate), which starves the opening; every
   no-reserve variant holds the champion to 0/8 (`fixes.json`). The old
   recommendation P0-1 (scored purchase + smart reserve) is confirmed by the new
   numbers and is now safe (F10's objection is gone). This is the flagship
   Priority 1 work package (opponent policy profiles).
2. **The attrition tie-break is a lane.** An equal-fraction endgame always drops
   the player-side base (12/12 seeds; 10/28 archetype pairs). The game's own
   mirror shows the same 4:1 tilt. Candidate fix: resolve exact ties on kill
   counts, then on a seeded coin flip. Small, isolated, measurable (PT-R07
   flips).
3. **The late roster is dead content.** 8 of 12 units are never bought because
   the opening decides the match (F8/PT-R06). Fixing 1 is the prerequisite;
   no new content should be added until the opening is contestable.
4. **Income cannot convert into a win.** A 25 % income edge produces 0 wins
   (F11): the population cap, not the economy, binds. Any difficulty design
   that grants income multipliers will measure nothing; difficulty must act on
   the opponent's decisions (Priority 4).

## Reproducing

```powershell
cd research/opencode/playtesting
python run_lab.py --suite all --seeds 8      # ~110 s, writes results/
python -m unittest discover -s tests -v      # 10 guards, 4 expected failures
python tools/verify_claims.py                # fresh seeds 500-511
python tools/calibrate_mirror.py             # the table above
```

The old baseline's results remain archived in `results_archive_be50b0/` and
`FINDINGS_be50b0.md`; the old report is superseded by `FINDINGS.md`, which is
generated from the new measurements.

## Honest limits

- The simulator steps at dt = 0.1 with a simplified projectile model; it agrees
  with the game on outcome, era progression and duration band, not bit-for-bit.
  `calibrate_mirror.py` is the standing check.
- 3 seeds per archetype cell in the matrix: the "10 of 28 pairs" count is exact
  for those seeds but the win rates per cell carry wide intervals. The lane
  finding (PT-R07) is deterministic and seed-independent.
- No human playtest. Fun, clarity and feel remain unmeasured; every number
  here is a simulation of the shipped rules.
- Production may have advanced past `efffda7` by the time this is read;
  `snapshot.DEFAULT_BASELINE_COMMIT` states exactly what was measured.
