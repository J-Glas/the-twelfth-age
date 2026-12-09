#!/usr/bin/env python3
"""Phase 03 stress test - does an interrupted batch really resume?

The driver claims three things: a job whose output exists and whose parameters hash
matches is skipped, an interrupted job is simply redone, and the queue survives a
crash. This script tests all three against a live ComfyUI instead of trusting the
code path.

  1. baseline  - run one cycle, record the state records and the wall time
  2. interrupt - start the same cycle with --force and kill the driver mid-generation
  3. resume    - run it again; it must finish and it must not touch other jobs
  4. cache     - run it a third time; every job must be skipped as cached

Usage:
  tools/venv/Scripts/python.exe tests/phase03_stress.py [--unit X --cycle hit]
"""
import argparse
import json
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = os.path.join(ROOT, "tools", "venv", "Scripts", "python.exe")
DRIVER = os.path.join(ROOT, "scripts", "phase03_produce.py")
STATE = os.path.join(ROOT, "reports", "_p03_state.json")
OUT = os.path.join(ROOT, "reports", "_p03_stress.json")


def state():
    return json.load(open(STATE, encoding="utf-8"))


def run(only, force=False, timeout=900, kill_after=None):
    # --stage cycles keeps the character reference out of it: regenerating the
    # reference would invalidate every other cycle of that unit
    argv = [PY, DRIVER, "--only", only, "--stage", "cycles"]
    if force:
        # --regen also bypasses Sprite Forge's own manifest cache, otherwise the
        # "interrupted" run finishes in 3 s from cache and nothing is interrupted
        argv.append("--regen")
    started = time.time()
    p = subprocess.Popen(argv, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if kill_after:
        time.sleep(kill_after)
        if p.poll() is None:
            p.kill()
    out, _ = p.communicate(timeout=timeout)
    return {"exit": p.returncode, "wall_s": round(time.time() - started, 1),
            "cached_lines": out.count(": cached"), "log_tail": out[-1200:]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--unit", default="medieval_armored")
    ap.add_argument("--cycle", default="hit")
    ap.add_argument("--kill-after", type=float, default=20.0)
    a = ap.parse_args()
    sel = f"{a.unit}/{a.cycle}"
    job = None
    for name, rec in state()["jobs"].items():
        if rec.get("unit") == a.unit and rec.get("cycle") == a.cycle:
            job = name
            break
    if job is None:
        raise SystemExit(f"no job recorded for {sel} - run the production driver first")

    report = {"unit": a.unit, "cycle": a.cycle, "job": job,
              "note": "one GPU job at a time; every stage below waits for the previous one"}

    print(f"[1/4] baseline {job}")
    before = state()["jobs"][job]
    report["baseline"] = run(sel)
    report["baseline"]["wall_s_recorded"] = state()["jobs"][job].get("wall_s")
    report["baseline"]["cached"] = state()["jobs"][job].get("cached")

    print(f"[2/4] interrupt after {a.kill_after}s")
    report["interrupt"] = run(sel, force=True, kill_after=a.kill_after)
    report["interrupt"]["killed_early"] = report["interrupt"]["exit"] not in (0, 2)

    print("[3/4] resume")
    others_before = {k: v.get("wall_s") for k, v in state()["jobs"].items() if k != job}
    report["resume"] = run(sel)
    after = state()["jobs"][job]
    report["resume"]["job_completed"] = after.get("exit") in (0, 2)
    report["resume"]["job_wall_s"] = after.get("wall_s")
    others_after = {k: v.get("wall_s") for k, v in state()["jobs"].items() if k != job}
    report["resume"]["other_jobs_untouched"] = others_before == others_after

    print("[4/4] cache")
    report["cache"] = run(sel)
    report["cache"]["skipped_everything"] = report["cache"]["cached_lines"] >= 1 and report["cache"]["wall_s"] < 15

    verdicts = {
        "interrupt_actually_killed": report["interrupt"]["killed_early"],
        "resume_completed_after_interrupt": report["resume"]["job_completed"],
        "resume_left_other_jobs_alone": report["resume"]["other_jobs_untouched"],
        "rerun_is_a_cache_hit": report["cache"]["skipped_everything"],
    }
    report["verdicts"] = verdicts
    report["status"] = "PASS" if all(verdicts.values()) else "FAIL"
    json.dump(report, open(OUT, "w", encoding="utf-8"), indent=1)
    print(json.dumps(verdicts, indent=1))
    print(f"status: {report['status']} -> {os.path.relpath(OUT, ROOT)}")
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
