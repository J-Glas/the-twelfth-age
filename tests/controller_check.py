"""Deterministic checks for the autonomous controller (REQ-F01, REQ-F06, task T-J01).

The controller is the one component no other suite looks at: it decides which task runs, what
a session may touch, what is staged and what the requirement ledger says. Every one of those
decisions is a function in scripts/develop.py, so it can be checked without a model session,
without a token and without touching the real working tree.

What is checked here, all of it against the real code:

  * the Vibe command line carries `--max-price 0` and a wall-clock and token bound (REQ-F06)
  * the run lock is exclusive against a live pid and reclaims a stale one (REQ-F02)
  * a set stop flag ends the run before any session starts (REQ-F03)
  * a session's revert and a task's commit touch only that session's paths, plus the ledger
    the run must persist (REQ-F05, D66, D71)
  * the requirement ledger is derived from the backlog, never accumulated, and the state file
    that is written carries the derived statuses (REQ-F05, D71)

The working directories are created under reports/_controller_check/, which is git-ignored,
and removed afterwards. Nothing here runs Godot, opens a window, or calls the network.

    python tests/controller_check.py

Prints one JSON line: {"suite": "controller", "status": ..., "checks": N, "failed": [...]}
"""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONTROLLER = ROOT / "scripts" / "develop.py"
WORK = ROOT / "reports" / "_controller_check"

IDENTITY = {
    "GIT_AUTHOR_NAME": "Jens Glasbrenner",
    "GIT_AUTHOR_EMAIL": "177459291+J-Glas@users.noreply.github.com",
    "GIT_COMMITTER_NAME": "Jens Glasbrenner",
    "GIT_COMMITTER_EMAIL": "177459291+J-Glas@users.noreply.github.com",
}

CHECKS = 0


class CheckFailed(AssertionError):
    pass


def expect(condition: object, message: str) -> None:
    global CHECKS
    CHECKS += 1
    if not condition:
        raise CheckFailed(message)


def load_controller():
    spec = importlib.util.spec_from_file_location("ageevo_develop", CONTROLLER)
    module = importlib.util.module_from_spec(spec)
    sys.modules["ageevo_develop"] = module
    spec.loader.exec_module(module)
    return module


@contextmanager
def isolated(dev, base: Path):
    """Point every controller path at a throwaway directory, then restore them."""
    names = ("ROOT", "RULES", "LOCK", "STOP_FLAG", "STATE_FILE", "BACKLOG_FILE", "RUNS", "LOG")
    saved = {name: getattr(dev, name) for name in names}
    base.mkdir(parents=True, exist_ok=True)
    try:
        dev.ROOT = base
        dev.RULES = base / "rules"
        dev.LOCK = dev.RULES / ".controller.lock"
        dev.STOP_FLAG = dev.RULES / ".controller.stop"
        dev.STATE_FILE = base / "docs" / "DEV_STATE.json"
        dev.BACKLOG_FILE = base / "docs" / "BACKLOG.json"
        dev.RUNS = base / "reports" / "autonomous"
        dev.LOG = dev.RUNS / "controller.log"
        dev.RULES.mkdir(parents=True, exist_ok=True)
        (base / "docs").mkdir(parents=True, exist_ok=True)
        yield base
    finally:
        for name, value in saved.items():
            setattr(dev, name, value)


@contextmanager
def identity_env():
    saved = {key: os.environ.get(key) for key in IDENTITY}
    os.environ.update(IDENTITY)
    try:
        yield
    finally:
        for key, value in saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def temp_task(dev, ident: str, status: str, requirements: list[str]):
    return dev.Task(id=ident, title=f"task {ident}", milestone="J", priority=50,
                    status=status, requires=[], requirements=requirements, verify=[])


def sleeping_child(dev) -> subprocess.Popen:
    return subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            creationflags=dev.creation_flags())


# --- REQ-F06: no paid usage --------------------------------------------------------------

def check_price_cap(dev) -> None:
    command = dev.vibe_command(Path("prompt.md"), Path("out"), 900, 1000, 20)
    expect("--max-price" in command, "the Vibe command line has no --max-price")
    expect(command[command.index("--max-price") + 1] == "0",
           f"--max-price is {command[command.index('--max-price') + 1]!r}, not 0")
    expect("--time-limit" in command and command[command.index("--time-limit") + 1] == "900",
           "the session is not bounded by a wall-clock --time-limit")
    expect("--max-tokens" in command, "the session is not bounded by --max-tokens")
    expect("--max-turns" in command, "the session is not bounded by --max-turns")
    for paid in ("--model", "--provider", "--api-key", "--base-url"):
        expect(paid not in command, f"the command line names {paid}; a paid model could be chosen")


# --- REQ-F02: one controller at a time ---------------------------------------------------

def check_lock_is_exclusive(dev) -> None:
    with isolated(dev, WORK / "lock-live"):
        child = sleeping_child(dev)
        try:
            write_json(dev.LOCK, {"pid": child.pid, "runId": "other", "startedAt": "now"})
            expect(dev.acquire_lock("mine") is None,
                   "a second controller acquired the lock while a live pid held it")
            expect(dev.LOCK.exists(), "the live holder's lock file was deleted")
            held = json.loads(dev.LOCK.read_text(encoding="utf-8"))
            expect(int(held["pid"]) == child.pid, "the live holder's lock was overwritten")
        finally:
            child.kill()
            child.wait()


def check_stale_pid_is_reclaimed(dev) -> None:
    with isolated(dev, WORK / "lock-stale"):
        child = sleeping_child(dev)
        child.kill()
        child.wait()                      # the pid is now certainly not running
        expect(not dev.pid_alive(child.pid), "the test pid is still alive; cannot test reclaim")
        write_json(dev.LOCK, {"pid": child.pid, "runId": "killed", "startedAt": "yesterday"})
        lock = dev.acquire_lock("mine")
        expect(lock is not None, "a stale lock deadlocked the next controller")
        expect(dev.LOCK.exists(), "acquiring the reclaimed lock wrote no lock file")
        held = json.loads(dev.LOCK.read_text(encoding="utf-8"))
        expect(int(held["pid"]) == os.getpid(), "the reclaimed lock does not name this process")
        dev.release_lock(lock)
        expect(not dev.LOCK.exists(), "releasing the lock left the file behind")


# --- REQ-F03: the stop flag --------------------------------------------------------------

def _backlog_with_one_task() -> dict:
    return {"tasks": [{"id": "T-X01", "title": "a task", "milestone": "J", "priority": 10,
                       "status": "pending", "requires": [], "requirements": ["REQ-X01"],
                       "verify": [], "attempts": 0, "notes": ""}]}


def check_stop_flag_ends_the_run(dev) -> None:
    """`-Stop` writes the flag while a session runs; the loop must honour it after it."""
    with isolated(dev, WORK / "stop-flag"):
        write_json(dev.STATE_FILE, {"requirements": {}, "run": {}})
        write_json(dev.BACKLOG_FILE, _backlog_with_one_task())
        sessions = []

        def stopping_session(task, state, run_id, index, limit):
            sessions.append(task.id)
            dev.STOP_FLAG.write_text("2026-12-09T00:00:00Z", encoding="utf-8")
            out_dir = dev.RUNS / f"session-{index:03d}-{task.id}"
            out_dir.mkdir(parents=True, exist_ok=True)
            return dev.SessionResult(ok=True, exit_code=0, timed_out=False, tokens=0,
                                     cost_usd=0.0, output_dir=out_dir, stdout_tail=[])

        saved = {name: getattr(dev, name) for name in
                 ("run_session", "run_suites", "commit_task", "write_backlog",
                  "push_if_due", "push_if_diverged")}
        dev.run_session = stopping_session
        dev.run_suites = lambda *a, **k: (True, {"status": "PASS", "suites": []})
        dev.commit_task = lambda *a, **k: (True, "committed")
        dev.write_backlog = lambda *a, **k: None
        dev.push_if_due = lambda *a, **k: None
        dev.push_if_diverged = lambda: None
        try:
            code = dev._run_loop("checkrun", 1.0, False, 0, False, None)
        finally:
            for name, value in saved.items():
                setattr(dev, name, value)
        expect(code == 0, f"the stopped run returned {code}, not a clean 0")
        expect(sessions == ["T-X01"],
               f"the loop ran {len(sessions)} sessions; the stop flag must end the run after "
               f"the one that was already running")
        state = json.loads(dev.STATE_FILE.read_text(encoding="utf-8"))
        expect(state["run"]["lastStopReason"] == "stop requested by the user",
               f"stop reason was {state['run']['lastStopReason']!r}")


def check_exhausted_budget_is_not_the_stop_flag(dev) -> None:
    with isolated(dev, WORK / "budget"):
        write_json(dev.STATE_FILE, {"requirements": {}, "run": {}})
        write_json(dev.BACKLOG_FILE, _backlog_with_one_task())
        saved_push = dev.push_if_diverged
        dev.push_if_diverged = lambda: None
        try:
            code = dev._run_loop("budgetrun", 0.001, False, 0, False, None)
        finally:
            dev.push_if_diverged = saved_push
        state = json.loads(dev.STATE_FILE.read_text(encoding="utf-8"))
        expect(code == 0, f"an exhausted budget returned {code}")
        expect(state["run"]["lastStopReason"] == "deadline reached",
               f"without a stop flag the run ended with "
               f"{state['run']['lastStopReason']!r}; the stop check may be answering for the "
               f"wrong reason")


# --- git: a session is a scoped transaction ----------------------------------------------

def make_repo(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    (path / "session.txt").write_text("base session\n", encoding="utf-8")
    (path / "unrelated.txt").write_text("base unrelated\n", encoding="utf-8")
    (path / "docs").mkdir(exist_ok=True)
    (path / "docs" / "DEV_STATE.json").write_text('{"requirements": {}}\n', encoding="utf-8")
    (path / "docs" / "BACKLOG.json").write_text('{"tasks": []}\n', encoding="utf-8")
    for command in (["init", "-q", "."], ["add", "--", "session.txt", "unrelated.txt",
                                          "docs/DEV_STATE.json", "docs/BACKLOG.json"],
                    ["commit", "-q", "-m", "base"]):
        done = subprocess.run(["git", *command], cwd=str(path), capture_output=True,
                              text=True, errors="replace",
                              creationflags=0x08000000 if os.name == "nt" else 0)
        if done.returncode != 0:
            raise CheckFailed(f"git {' '.join(command)} failed: "
                              f"{(done.stderr or done.stdout).strip()[:300]}")
    return path


def check_revert_is_scoped(dev) -> None:
    with identity_env():
        repo = make_repo(WORK / "revert")
        with isolated(dev, repo):
            (repo / "session.txt").write_text("session edit, longer\n", encoding="utf-8")
            (repo / "unrelated.txt").write_text("a human's edit\n", encoding="utf-8")
            (repo / "untracked-session.txt").write_text("new by the session\n", encoding="utf-8")

            dev.revert_paths(["session.txt"])
            expect((repo / "session.txt").read_text(encoding="utf-8") == "base session\n",
                   "the session's tracked path was not restored from HEAD")
            expect((repo / "unrelated.txt").read_text(encoding="utf-8") == "a human's edit\n",
                   "the revert destroyed a file the session never touched")
            expect((repo / "untracked-session.txt").exists(),
                   "the revert deleted an untracked path it was not given")

            dev.revert_paths(["untracked-session.txt"])
            expect(not (repo / "untracked-session.txt").exists(),
                   "an untracked path owned by the session survived the revert")
            expect((repo / "unrelated.txt").read_text(encoding="utf-8") == "a human's edit\n",
                   "the second revert touched the unrelated file")


def check_session_changes_are_the_delta(dev) -> None:
    with identity_env():
        repo = make_repo(WORK / "delta")
        with isolated(dev, repo):
            (repo / "unrelated.txt").write_text("dirty before the session\n", encoding="utf-8")
            before = dev.tree_state()
            (repo / "session.txt").write_text("changed during the session\n", encoding="utf-8")
            after = dev.tree_state()
            expect(dev.session_changes(before, after) == ["session.txt"],
                   f"the session delta was {dev.session_changes(before, after)}, not just "
                   f"the path the session moved")


def check_commit_is_scoped_and_carries_the_ledger(dev) -> None:
    with identity_env():
        repo = make_repo(WORK / "commit")
        with isolated(dev, repo):
            (repo / "session.txt").write_text("session work, longer\n", encoding="utf-8")
            (repo / "unrelated.txt").write_text("somebody else's work\n", encoding="utf-8")
            (repo / "docs" / "DEV_STATE.json").write_text(
                '{"requirements": {"REQ-X01": "TEST_VERIFIED"}}\n', encoding="utf-8")
            (repo / "docs" / "BACKLOG.json").write_text(
                '{"tasks": [{"id": "T-X01", "status": "done"}]}\n', encoding="utf-8")

            paths = dev.task_commit_paths(["session.txt"])
            expect("docs/DEV_STATE.json" in paths and "docs/BACKLOG.json" in paths,
                   "the task commit does not carry the ledger it just wrote")
            task = temp_task(dev, "T-X01", "done", ["REQ-X01"])
            ok, message = dev.commit_task(task, {"suites": [{"suite": "smoke",
                                                             "status": "PASS"}]}, paths)
            expect(ok, f"the scoped commit failed: {message}")
            shown = subprocess.run(["git", "show", "--name-only", "--pretty=format:", "HEAD"],
                                   cwd=str(repo), capture_output=True, text=True,
                                   errors="replace", creationflags=0x08000000 if os.name == "nt" else 0)
            committed = sorted(line.strip() for line in (shown.stdout or "").splitlines()
                               if line.strip())
            expect(committed == ["docs/BACKLOG.json", "docs/DEV_STATE.json", "session.txt"],
                   f"the commit contains {committed}; it must hold the session path and the "
                   f"ledger, nothing else")
            expect((repo / "unrelated.txt").read_text(encoding="utf-8")
                   == "somebody else's work\n",
                   "the commit staged a file the session never touched")


def check_blocked_paths_are_never_staged(dev) -> None:
    with identity_env():
        repo = make_repo(WORK / "blocked")
        with isolated(dev, repo):
            (repo / "tools").mkdir(exist_ok=True)
            (repo / "tools" / "weight.bin").write_text("not committed\n", encoding="utf-8")
            (repo / "session.txt").write_text("session work, longer\n", encoding="utf-8")
            ok, message, selected = dev.stage_paths(["tools/weight.bin", "session.txt"])
            expect(ok, f"staging failed: {message}")
            expect(selected == ["session.txt"],
                   f"the staging filter let {selected} through instead of the session path only")


# --- the ledger is derived from the backlog ----------------------------------------------

def check_derivation_rules(dev) -> None:
    tasks = [
        temp_task(dev, "T-1", "done", ["REQ-DONE"]),
        temp_task(dev, "T-2", "pending", ["REQ-OPEN"]),
        temp_task(dev, "T-3", "done", ["REQ-HIGHER"]),
        temp_task(dev, "T-4", "blocked", ["REQ-BLOCKED"]),
    ]
    derived = dev.derived_requirements(tasks)
    expect(derived.get("REQ-DONE") == "TEST_VERIFIED",
           "a done task does not derive TEST_VERIFIED for its requirement")
    expect("REQ-OPEN" not in derived, "a pending task was treated as evidence")
    expect("REQ-BLOCKED" not in derived, "a blocked task was treated as evidence")

    state = {"requirements": {"REQ-HIGHER": "RUNTIME_VERIFIED", "REQ-DONE": "IN_PROGRESS",
                              "_about": "ladder"}}
    ledger = dev.reconcile_requirements(state, tasks)
    expect(ledger["REQ-HIGHER"] == "RUNTIME_VERIFIED",
           "the reconciliation downgraded a requirement that was already runtime verified")
    expect(ledger["REQ-DONE"] == "TEST_VERIFIED",
           "the reconciliation kept a stale IN_PROGRESS next to a done task")
    expect(ledger.get("_about") == "ladder", "the reconciliation dropped the ledger's own notes")


def check_state_write_derives(dev) -> None:
    with identity_env():
        repo = make_repo(WORK / "derive")
        with isolated(dev, repo):
            saved_push = dev.push_if_diverged
            dev.push_if_diverged = lambda: None
            try:
                # Simulate the failure this task repairs: the stored ledger has lost the
                # status of a task the backlog already reports as done.
                write_json(dev.STATE_FILE, {"requirements": {"REQ-DONE": "NOT_STARTED"},
                                            "run": {}})
                state = json.loads(dev.STATE_FILE.read_text(encoding="utf-8"))
                tasks = [temp_task(dev, "T-1", "done", ["REQ-DONE"])]
                dev.update_state(state, tasks, tasks[0], {"suites": []}, None)
                written = json.loads(dev.STATE_FILE.read_text(encoding="utf-8"))
            finally:
                dev.push_if_diverged = saved_push
            expect(written["requirements"]["REQ-DONE"] == "TEST_VERIFIED",
                   "the state write did not recover the status the backlog proves")


def check_real_ledger_against_real_backlog(dev) -> None:
    dev.BACKLOG_FILE = ROOT / "docs" / "BACKLOG.json"
    dev.STATE_FILE = ROOT / "docs" / "DEV_STATE.json"
    _payload, tasks = dev.read_backlog()
    state = json.loads((ROOT / "docs" / "DEV_STATE.json").read_text(encoding="utf-8"))
    stored = {key: value for key, value in state.get("requirements", {}).items()
              if not key.startswith("_")}
    derived = dev.derived_requirements(tasks)
    verified = ("TEST_VERIFIED", "RUNTIME_VERIFIED", "DEPLOYMENT_VERIFIED", "COMPLETE")

    overclaimed = sorted(key for key, value in stored.items()
                         if value in verified and key not in derived)
    expect(not overclaimed,
           f"{overclaimed} are recorded as verified but no done task in docs/BACKLOG.json "
           f"back them")

    lagging = sorted({requirement for task in tasks if task.status == "done"
                      for requirement in task.requirements
                      if dev.verify_level(stored.get(requirement, "NOT_STARTED"))
                      <= dev.verify_level("NOT_STARTED")})
    expect(not lagging,
           f"{lagging} belong to a done task but read NOT_STARTED in docs/DEV_STATE.json")

    reconciled = dev.reconcile_requirements(state, tasks)
    regressed = sorted(key for key, value in stored.items()
                       if dev.verify_level(reconciled.get(key, "NOT_STARTED"))
                       < dev.verify_level(value))
    expect(not regressed,
           f"the derived ledger would weaken {regressed} against what is already recorded")


def remove_workdir(path: Path) -> None:
    """Delete a throwaway tree, including the read-only object files git leaves on Windows."""
    if not path.exists():
        return
    for root, _dirs, files in os.walk(path):
        for name in files:
            try:
                os.chmod(os.path.join(root, name), 0o700)
            except OSError:
                pass
    shutil.rmtree(path, ignore_errors=True)


def main() -> int:
    remove_workdir(WORK)
    dev = load_controller()
    checks = [
        ("the Vibe command line caps the price at zero", check_price_cap),
        ("the lock refuses a live holder", check_lock_is_exclusive),
        ("the lock reclaims a stale pid", check_stale_pid_is_reclaimed),
        ("the stop flag ends the run between sessions", check_stop_flag_ends_the_run),
        ("an exhausted budget ends the run", check_exhausted_budget_is_not_the_stop_flag),
        ("a revert touches only the session's paths", check_revert_is_scoped),
        ("a session's delta is the paths it moved", check_session_changes_are_the_delta),
        ("a commit is scoped and carries the ledger",
         check_commit_is_scoped_and_carries_the_ledger),
        ("excluded paths are never staged", check_blocked_paths_are_never_staged),
        ("the ledger derivation follows the evidence ladder", check_derivation_rules),
        ("the state write derives instead of accumulating", check_state_write_derives),
        ("the real ledger agrees with the real backlog",
         check_real_ledger_against_real_backlog),
    ]
    failed = []
    try:
        for name, function in checks:
            try:
                function(dev)
                print(f"ok   {name}", flush=True)
            except CheckFailed as exc:
                failed.append(name)
                print(f"FAIL {name}: {exc}", flush=True)
    finally:
        remove_workdir(WORK)

    payload = {
        "suite": "controller",
        "status": "PASS" if not failed else "FAIL",
        "checks": CHECKS,
        "failed": failed,
        "detail": ("the controller's invariants hold" if not failed
                   else f"{len(failed)} invariant(s) broken: " + "; ".join(failed)),
    }
    print(json.dumps(payload))
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
