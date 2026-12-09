# Independent Design Decisions (OpenCode track)

These are the decisions this track made while working beside the main implementation. They
are recorded here so a later reader can see why the artefacts look the way they do. They do
not override the project's `docs/DECISIONS.md`; where the two disagree, the project decision
wins until an integration task is accepted.

| ID | Decision | Rationale | Evidence |
|---|---|---|---|
| OD-01 | Work in a separate clone at `bea50b0`; never rebase the original | The main agent is actively editing; a moving baseline would make every finding ambiguous. | `BASELINE.json` |
| OD-02 | Freeze the five prototype era indices 0–4 | Changing them invalidates unit data, AI, tests and in-flight work. The ten-era ladder is a separate migration. | `GAME_DESIGN.md` §8 |
| OD-03 | Define the canonical 10-era ladder as Stone→…→Futuristic with Gunpowder/Modern/Information/Robotic/Exotic inserted | The five prototype eras are a compressed ladder; the full game needs the intermediate questions, not five more rows after Futuristic. | `ROSTER_SPECIFICATIONS.json` |
| OD-04 | Counter web is data, not code branches | A six-by-five multiplier table can be tuned and tested without a new script; the simulator and the game can share it. | `GAME_DESIGN.md` §5.2 |
| OD-05 | Counters are a within-tier tool, not a tier equaliser | Measured: a tier-1 impact unit does not beat a tier-5 heavy. The design must provide a comparable platform per tier. | `BALANCING_REPORT.md` §5 |
| OD-06 | A siege role is mandatory; the prototype has none | Equal production plus a defender's spawn advantage locks the lane. Long-range, fragile, tunnel-visioned siege is the pressure valve. | `BALANCING_REPORT.md` §3 |
| OD-07 | The anti-rush package is base guard + no era full heal + lower base health + build time | Each layer alone fails: depth alone loses 100 % to the rush; base guard alone creates 100 % draws; build time makes a win convert. | `BALANCING_REPORT.md` §3 |
| OD-08 | The AI never gets a resource multiplier; difficulty is decision quality | A hidden bonus is unfair and unlearnable. The baseline AI is already honest; the candidate adds threat response, not income. | `AI_DESIGN.md` §6 |
| OD-09 | No tech tree, hero units or second lane in the prototype | The era ladder and composition already provide the decisions; a tech tree would double the UI and AI surface for little depth. | `GAME_DESIGN.md` §14 |
| OD-10 | Accessibility is defaults, not a settings retrofit | Shape + text + direction + contrast from the start; the asset audit verified the disc/diamond and CVD separation. | `ASSET_AUDIT.md` §3.8, `GAME_DESIGN.md` §13 |
| OD-11 | The asset audit is advisory; it cannot approve art | Pixel metrics can find a detached club head and a weak gate; only a human can say a frame looks right. | `ASSET_AUDIT.md` §7 |
| OD-12 | The simulator is a model; a game-side run is mandatory before a balance claim | The game calibration confirms the stalemate shape but differs on exact damage; 5/5 draws vs a simulator time decision. | `BALANCING_REPORT.md` §2b |
| OD-13 | Every handoff task has a verification and an obsolescence note | The main branch moves; a task without a way to check it becomes folklore. | `INTEGRATION_HANDOFF.md` |

## Rejected alternatives

| Alternative | Why rejected |
|---|---|
| Nerf the club only | The rush is a system: cheap unit + 24 px base guard + full-heal era. A single nerf moves the dominant unit, not the shape. |
| Raise the base guard to 150/16 and stop | Measured: rusher 0 %, but 100 % draws and siege 74 %. A different dominant strategy. |
| Add armour without an early answer | The shield bearer beats the spearman 100 %; the multiplier is right, the roster is empty at tier 2. |
| Full 10-era migration now | It changes every `era_index` and every test that assumes five eras; do it after the prototype acceptance suite is stable. |
| A trained vision model for asset quality | It needs data and a GPU; the CPU-only probe already finds a concrete defect the existing gates miss. |
| Harder AI as the balance fix | `defense_v6` looked better partly because the AI defended; `defense_v7` still has the rusher at 27 %. AI cannot hide a game flaw. |
