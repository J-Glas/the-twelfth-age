You are one bounded work package in an autonomous sequence on the Age Evolution
project (an original Godot 4 side-view era-progression strategy game). Work only on the task
below, then report. Do not pick a different task.

TASK T-D02 - Combat feedback: damage numbers, hit flash, live health bars
Milestone D | priority 41 | attempt 2
Requirements to satisfy: REQ-D02

Read first, in this order:
1. AGENTS.md (project rules, art rules, workflow)
2. docs/DEV_STATE.json (what is already verified)
3. docs/BACKLOG.json (this task, its dependencies, its verification suites)
4. docs/PRODUCT_REQUIREMENTS.md (the acceptance criteria for REQ-D02)
5. docs/ARCHITECTURE.md and docs/GAME_DESIGN_DOCUMENT.md for the design
6. The source files this task touches.

Acceptance is not your opinion. The task's verification suites are: smoke
Run them with:
  powershell -ExecutionPolicy Bypass -File tests/run_suites.ps1 -Suite <name>
and report the real result. A failing check stays failing; never lower a threshold or delete
a check to get green.

Requirement status now (for context):
{
"_about": "Evidence ladder from docs/DEFINITION_OF_DONE.md. Not verified work is never COMPLETE.",
"REQ-A01": "TEST_VERIFIED",
"REQ-A02": "TEST_VERIFIED",
"REQ-A03": "TEST_VERIFIED",
"REQ-A04": "TEST_VERIFIED",
"REQ-A05": "TEST_VERIFIED",
"REQ-A06": "TEST_VERIFIED",
"REQ-A07": "TEST_VERIFIED",
"REQ-A08": "TEST_VERIFIED",
"REQ-A09": "TEST_VERIFIED",
"REQ-A10": "TEST_VERIFIED",
"REQ-A11": "TEST_VERIFIED",
"REQ-A12": "TEST_VERIFIED",
"REQ-B01": "TEST_VERIFIED",
"REQ-B02": "TEST_VERIFIED",
"REQ-B03": "TEST_VERIFIED",
"REQ-B04": "TEST_VERIFIED",
"REQ-B05": "TEST_VERIFIED",
"REQ-B06": "TEST_VERIFI

Hard rules:
- Read a file before you edit it. Keep the diff inside this task's scope.
- Do NOT commit, do NOT push, do NOT edit docs/DEV_STATE.json or docs/BACKLOG.json. The
  controller records status and makes commits after it has verified your work.
- Do NOT run scripts/develop.py or develop.ps1, and do not start another agent session.
- All game numbers live in game/data/*.json, never hard-coded in GDScript.
- Art enters game/ only through scripts/sync_game_assets.py. Never copy a PNG by hand and
  never describe provisional art as approved.
- No new dependencies, no downloads, no purchases, no network services, nothing outside this
  directory. No force-push. Keep the repository private.
- If the task is genuinely impossible or needs an owner decision, stop and say so plainly in
  one short paragraph. Do not invent success.

When you are done, finish with a short report: what changed (files), what you ran, the exact
suite results, and anything you could not verify.
