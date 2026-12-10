"""Autonomous development controller for Age Evolution.

One controller, one bounded session at a time. Each session gets a compact, task-specific
brief, a wall-clock limit and a token cap; the controller then decides for itself whether
the work landed by running the project's own deterministic suites. Nothing is committed
because a model said it was done.

    python scripts/develop.py run --hours 4
    python scripts/develop.py run --hours 48 --until-complete
    python scripts/develop.py status
    python scripts/develop.py stop

Use `develop.ps1` for the same commands on Windows; it exists because the mission brief
asks for a PowerShell entry point and because it is what a human will type.

Why this shape (see docs/DECISIONS.md D53-D55):

- The deadline is `time.monotonic()`, not a sentence in a prompt.
- The Vibe session is bounded by the CLI's own `--time-limit`, `--max-tokens` and
  `--max-price 0`, so an overrun is stopped by the process, not by good intentions.
- A session never commits and never edits the backlog. It implements and reports; the
  controller verifies and records. That split is what makes the verification independent.
- Suites decide. A session that reports success against a failing suite is reverted.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RULES = ROOT / "rules"
LOCK = RULES / ".controller.lock"
STOP_FLAG = RULES / ".controller.stop"
STATE_FILE = ROOT / "docs" / "DEV_STATE.json"
BACKLOG_FILE = ROOT / "docs" / "BACKLOG.json"
RUNS = ROOT / "reports" / "autonomous"
LOG = RUNS / "controller.log"
SUITES_RESULT = ROOT / "reports" / "_suites.json"

RESERVE_SECONDS = 300          # kept back for final suites, commit and cleanup
SESSION_MAX_SECONDS = 1500     # one task-level session is bounded even with hours left
SESSION_MAX_TURNS = 120
SESSION_MAX_TOKENS = int(os.environ.get("AGEEVO_SESSION_MAX_TOKENS", "7000000"))
MAX_ATTEMPTS = 3
# Set by cmd_run. A dry run inspects and reports; it must not write state and must not
# publish. Both were observed during a dry run on 2026-12-10.
_DRY_RUN = False
# A task is one bounded work package. A session that moves more paths than this has left its
# own scope - one regenerated the whole asset set for a task that names two cycles, burned the
# token cap and took the run down with it. The budget fails the session instead of committing
# the blast radius (T-J07).
SESSION_WARN_PATHS = 40
SESSION_PATH_BUDGET = 150
STAGNATION_LIMIT = 3
PUSH_EVERY_N_COMMITS = 5

BLUE = "\033[38;5;39m"
ORANGE = "\033[38;5;214m"
GREEN = "\033[38;5;71m"
RED = "\033[38;5;203m"
DIM = "\033[38;5;245m"
RESET = "\033[0m"

SECRET_PATTERNS = [
    re.compile(r"sk-[A-Za-z0-9]{20,}"),
    re.compile(r"ghp_[A-Za-z0-9]{20,}"),
    re.compile(r"github_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
]


def colour(text: str, code: str) -> str:
    if os.environ.get("NO_COLOR") or not sys.stdout.isatty():
        return text
    return f"{code}{text}{RESET}"


def badge(label: str, code: str) -> str:
    """An indicator always carries a word; colour is the secondary channel (REQ-F04)."""
    return colour(f"[{label}]", code)


def now() -> datetime:
    return datetime.now(timezone.utc)


def iso(moment: datetime) -> str:
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def log(message: str) -> None:
    RUNS.mkdir(parents=True, exist_ok=True)
    line = f"{iso(now())} {message}"
    print(line)
    with LOG.open("a", encoding="utf-8") as handle:
        handle.write(line + "\n")


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def save(path: Path, payload: dict) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)


# --- process helpers -------------------------------------------------------------------

def python_exe() -> str:
    local = ROOT / "tools" / "venv" / "Scripts" / "python.exe"
    return str(local) if local.is_file() else sys.executable


TOOLCHAIN_CONFIG = RULES / "controller.env.json"


def ensure_toolchain() -> list[str]:
    """Make the tools the commit hooks call resolvable from this process.

    The global pre-commit hook runs `node` for the identity gate and the staged-content
    scan. A controller is a non-interactive process, so it does not inherit the shim
    directories an interactive shell gets; every commit then failed with exit 127 *after*
    the suites were green, and the run stopped on stagnation (D61). The directories come
    from rules/controller.env.json - project-local, so nothing is installed globally and
    the hook itself is never bypassed or edited.
    """
    prepend: list[str] = []
    if TOOLCHAIN_CONFIG.is_file():
        try:
            prepend = [str(item) for item in (load(TOOLCHAIN_CONFIG).get("path_prepend") or [])]
        except (json.JSONDecodeError, OSError):
            prepend = []
    if not prepend:
        bases = [Path(os.environ.get("FNM_DIR", "")) / "node-versions",
                 Path.home() / "AppData" / "Roaming" / "fnm" / "node-versions"]
        for base in bases:
            if not base.is_dir():
                continue
            for version in sorted(base.iterdir(), reverse=True):
                exe = version / "installation" / "node.exe"
                if exe.is_file():
                    prepend = [str(exe.parent)]
                    break
            if prepend:
                break
    applied = []
    for entry in reversed([item for item in prepend if item]):
        if Path(entry).is_dir() and entry not in os.environ.get("PATH", "").split(os.pathsep):
            os.environ["PATH"] = entry + os.pathsep + os.environ.get("PATH", "")
            applied.append(entry)
    if prepend and shutil.which("node") is None:
        log(badge("ORANGE WARN", ORANGE) + " node is still not on PATH; a commit will fail")
    return applied


CREATE_NO_WINDOW = 0x08000000


def creation_flags() -> int:
    """Windows: never allocate a console window for an automated child (AGENTS.md, D67).

    The owner uses the desktop while a run proceeds. A console child of a console-less
    parent allocates its own console window and takes the foreground, which is what made
    every session flash a black box. AGEEVO_BACKGROUND=0 is the explicit interactive opt-in.
    """
    if os.name != "nt":
        return 0
    if os.environ.get("AGEEVO_BACKGROUND", "1") == "0":
        return 0
    return CREATE_NO_WINDOW


def run(cargs: list[str], timeout: float | None = None, cwd: Path | None = None,
        env: dict | None = None) -> subprocess.CompletedProcess:
    merged = dict(os.environ)
    if env:
        merged.update(env)
    return subprocess.run(cargs, cwd=str(cwd or ROOT), capture_output=True, text=True,
                          timeout=timeout, env=merged, errors="replace",
                          creationflags=creation_flags())


def git(*args: str) -> subprocess.CompletedProcess:
    return run(["git", *args])


# Windows builds a child's command line into ~32 kB; a session that touches hundreds of paths
# (one regenerated the whole asset set) overflowed it and killed the run loop with exit 1 and
# no record of why. Paths are therefore handed to git in chunks (T-J06).
PATH_CHUNK = 40


def git_paths(verb: str, paths: list[str], *extra: str) -> list[subprocess.CompletedProcess]:
    """git <verb> for many paths, in chunks, so no command line can overflow."""
    results = []
    for start in range(0, len(paths), PATH_CHUNK):
        chunk = paths[start:start + PATH_CHUNK]
        results.append(git(verb, *extra, "--", *chunk))
    return results


def pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if sys.platform == "win32":
        result = run(["tasklist", "/FI", f"PID eq {pid}", "/NH"])
        return str(pid) in (result.stdout or "")
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


# --- lock ------------------------------------------------------------------------------

@dataclass
class Lock:
    path: Path
    pid: int
    run_id: str
    acquired: bool = False


def acquire_lock(run_id: str) -> Lock | None:
    RULES.mkdir(parents=True, exist_ok=True)
    if LOCK.exists():
        try:
            held = json.loads(LOCK.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            held = {}
        holder = int(held.get("pid", 0))
        if holder and pid_alive(holder) and holder != os.getpid():
            log(f"refusing to start: controller pid {holder} is running (run {held.get('runId')})")
            return None
        log(f"reclaiming stale lock from pid {holder}")
        LOCK.unlink(missing_ok=True)
    try:
        fd = os.open(str(LOCK), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        log("refusing to start: lock appeared between check and create")
        return None
    payload = {"pid": os.getpid(), "runId": run_id, "startedAt": iso(now())}
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        json.dump(payload, handle)
    return Lock(LOCK, os.getpid(), run_id, acquired=True)


def release_lock(lock: Lock) -> None:
    if lock.acquired:
        LOCK.unlink(missing_ok=True)
        lock.acquired = False


# --- task selection --------------------------------------------------------------------

@dataclass
class Task:
    id: str
    title: str
    milestone: str
    priority: int
    status: str
    requires: list[str]
    requirements: list[str]
    verify: list[str]
    attempts: int = 0
    notes: str = ""
    raw: dict = field(default_factory=dict)


def read_backlog() -> tuple[dict, list[Task]]:
    payload = load(BACKLOG_FILE)
    tasks = [
        Task(
            id=row["id"], title=row["title"], milestone=row["milestone"],
            priority=int(row.get("priority", 99)), status=row.get("status", "pending"),
            requires=list(row.get("requires", [])), requirements=list(row.get("requirements", [])),
            verify=list(row.get("verify", [])), attempts=int(row.get("attempts", 0)),
            notes=row.get("notes", ""), raw=row,
        )
        for row in payload.get("tasks", [])
    ]
    return payload, tasks


def write_backlog(payload: dict, tasks: list[Task]) -> None:
    # Reload first: the plan may have been extended while the session ran, and the
    # in-memory copy is only authoritative for the statuses of the tasks it saw (D66).
    try:
        fresh = load(BACKLOG_FILE)
        if fresh.get("tasks"):
            payload = fresh
    except (json.JSONDecodeError, OSError):
        pass
    by_id = {task.id: task for task in tasks}
    for row in payload.get("tasks", []):
        task = by_id.get(row["id"])
        if task is None:
            continue
        row["status"] = task.status
        row["attempts"] = task.attempts
        if task.notes:
            row["notes"] = task.notes
    payload["updated"] = iso(now())
    save(BACKLOG_FILE, payload)


def select_task(tasks: list[Task]) -> Task | None:
    done = {task.id for task in tasks if task.status == "done"}
    candidates = [
        task for task in tasks
        if task.status in ("pending", "failed") and all(r in done for r in task.requires)
    ]
    # A task left in_progress by a killed run is not lost work: it is simply still open.
    candidates += [task for task in tasks if task.status == "in_progress"]
    if not candidates:
        return None
    candidates.sort(key=lambda task: (task.priority, task.id))
    return candidates[0]


# --- suites ----------------------------------------------------------------------------

def run_suites(names: list[str], timeout: float = 600) -> tuple[bool, dict]:
    if not names:
        return True, {"status": "SKIPPED", "suites": [], "reason": "task names no suite"}
    results = []
    for name in names:
        result = run(["powershell", "-ExecutionPolicy", "Bypass", "-File",
                      str(ROOT / "tests" / "run_suites.ps1"), "-Suite", name],
                     timeout=timeout)
        status = "FAIL"
        if result.returncode == 0:
            status = "PASS"
        elif result.returncode == 3:
            status = "BLOCKED"
        results.append({"suite": name, "status": status, "exit": result.returncode,
                        "tail": (result.stdout or "").strip().splitlines()[-6:]})
    # BLOCKED is not a pass and it is not a code failure: the task is recorded as blocked
    # and the controller moves on rather than retrying something the project cannot supply.
    if any(item["status"] == "FAIL" for item in results):
        overall = "FAIL"
    elif any(item["status"] == "BLOCKED" for item in results):
        overall = "BLOCKED"
    else:
        overall = "PASS"
    return overall == "PASS", {"status": overall, "suites": results}


# --- prompts ---------------------------------------------------------------------------

TYPE_BY_MILESTONE = {
    "A": "feat(game)", "B": "feat(game)", "C": "feat(art)",
    "D": "feat(polish)", "E": "chore(build)", "F": "feat(controller)",
    "G": "feat(alpha)",
}


def build_prompt(task: Task, state: dict) -> str:
    acceptance = "\n".join(f"- {name}" for name in task.requirements)
    suites = ", ".join(task.verify) if task.verify else "(none - explain the verification you ran)"
    current = json.dumps(state.get("requirements", {}), indent=0)[:600]
    return f"""You are one bounded work package in an autonomous sequence on the Age Evolution
project (an original Godot 4 side-view era-progression strategy game). Work only on the task
below, then report. Do not pick a different task.

TASK {task.id} - {task.title}
Milestone {task.milestone} | priority {task.priority} | attempt {task.attempts + 1}
Requirements to satisfy: {", ".join(task.requirements) or "see docs/PRODUCT_REQUIREMENTS.md"}

Read first, in this order:
1. AGENTS.md (project rules, art rules, workflow)
2. docs/DEV_STATE.json (what is already verified)
3. docs/BACKLOG.json (this task, its dependencies, its verification suites)
4. docs/PRODUCT_REQUIREMENTS.md (the acceptance criteria for {", ".join(task.requirements)})
5. docs/ARCHITECTURE.md and docs/GAME_DESIGN_DOCUMENT.md for the design
6. The source files this task touches.

Acceptance is not your opinion. The task's verification suites are: {suites}
Run them with:
  powershell -ExecutionPolicy Bypass -File tests/run_suites.ps1 -Suite <name>
and report the real result. A failing check stays failing; never lower a threshold or delete
a check to get green.

Requirement status now (for context):
{current}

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
"""


# --- session ---------------------------------------------------------------------------

@dataclass
class SessionResult:
    ok: bool
    exit_code: int
    timed_out: bool
    tokens: int
    cost_usd: float
    output_dir: Path
    stdout_tail: list[str]
    stop_reason: str = ""


def vibe_command(prompt_path: Path, out_dir: Path, time_limit: int, max_tokens: int,
                 max_turns: int) -> list[str]:
    exe = shutil.which("vibe") or "vibe"
    return [
        exe,
        "--prompt-file", str(prompt_path),
        "--output", "json",
        "--output-dir", str(out_dir),
        "--max-turns", str(max_turns),
        "--max-tokens", str(max_tokens),
        "--max-price", "0",
        "--time-limit", str(max(60, time_limit)),
        "--auto-approve",
        "--trust",
        "--workdir", str(ROOT),
    ]


def read_usage(out_dir: Path) -> tuple[int, float, str]:
    export = out_dir / "export.json"
    if not export.is_file():
        return 0, 0.0, ""
    try:
        payload = json.loads(export.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return 0, 0.0, ""
    usage = payload.get("usage") or payload.get("tokenUsage") or {}
    tokens = 0
    if isinstance(usage, dict):
        # The CLI writes input_tokens/output_tokens/total_tokens (and cached_input_tokens,
        # which is already part of input). Older shapes used total/prompt/completion; both
        # are read so an upgrade does not silently record zero.
        tokens = int(usage.get("total_tokens") or usage.get("total")
                     or usage.get("totalTokens") or 0)
        if not tokens:
            tokens = (int(usage.get("input_tokens", 0) or usage.get("prompt", 0) or 0)
                      + int(usage.get("output_tokens", 0) or usage.get("completion", 0) or 0))
    cost = float(payload.get("cost_usd") or payload.get("cost") or payload.get("costUsd") or 0.0)
    outcome = str(payload.get("outcome") or "")
    reason = str(payload.get("stop_reason") or payload.get("stopReason") or outcome or "")
    return tokens, cost, reason


def run_session(task: Task, state: dict, run_id: str, index: int,
                time_limit: int) -> SessionResult:
    session_dir = RUNS / run_id / f"session-{index:03d}-{task.id}"
    session_dir.mkdir(parents=True, exist_ok=True)
    prompt = build_prompt(task, state)
    prompt_path = session_dir / "prompt.md"
    prompt_path.write_text(prompt, encoding="utf-8")

    cargs = vibe_command(prompt_path, session_dir, time_limit, SESSION_MAX_TOKENS,
                         SESSION_MAX_TURNS)
    log(f"session {index} for {task.id}: limit {time_limit}s, {SESSION_MAX_TOKENS} tokens")
    started = time.monotonic()
    timed_out = False
    try:
        result = run(cargs, timeout=time_limit + 90,
                     env={"AGEEVO_CONTROLLER_SESSION": "1"})
        stdout, stderr, code = result.stdout or "", result.stderr or "", result.returncode
    except subprocess.TimeoutExpired as exc:
        timed_out = True
        stdout = (exc.stdout or b"").decode("utf-8", "replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        stderr = (exc.stderr or b"").decode("utf-8", "replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
        code = 124
    elapsed = time.monotonic() - started

    (session_dir / "session.log").write_text(stdout + "\n--- stderr ---\n" + stderr,
                                             encoding="utf-8")
    tokens, cost, stop_reason = read_usage(session_dir)
    tail = [line for line in stdout.strip().splitlines()[-8:]]
    hit_limit = timed_out or code == 124 or code == 3 or stop_reason in (
        "interrupted", "token_limit", "time_limit", "max_turns")
    log(f"session {index} finished in {elapsed:.0f}s, exit {code}, {tokens} tokens, "
        f"${cost:.4f}, stop reason {stop_reason or 'n/a'}"
        + (" (stopped on a limit: the work is verified, not assumed)" if hit_limit else ""))
    return SessionResult(ok=code == 0, exit_code=code, timed_out=hit_limit, tokens=tokens,
                         cost_usd=cost, output_dir=session_dir, stdout_tail=tail,
                         stop_reason=stop_reason)


# --- git -------------------------------------------------------------------------------

BLOCKED_PATHS = ("tools/", "assets/generated/", "game/export/", ".vibe/", "reports/_")

# The two files that record what was verified. They belong to the controller, not to a
# session, and they must travel in the task's own commit: a state write that is never
# committed is discarded by the next iteration's `git checkout HEAD -- docs/DEV_STATE.json`,
# which is how this run lost the requirement ledger (D71).
LEDGER_PATHS = ("docs/DEV_STATE.json", "docs/BACKLOG.json")


def tree_state() -> dict[str, str]:
    """A cheap identity for every path git calls changed.

    Two snapshots around a session define that session's transaction: only the paths whose
    identity moved belong to it. That is what makes the cleanup safe - anything else in the
    tree (a human's edit, an earlier session's unfinished work) is never touched.
    """
    result = git("status", "--porcelain")
    snapshot: dict[str, str] = {}
    for line in (result.stdout or "").splitlines():
        if len(line) < 4:
            continue
        code = line[:2].strip() or "?"
        path = line[3:].strip().strip('"')
        if " -> " in path:
            path = path.split(" -> ", 1)[1]
        if any(path.startswith(blocked) for blocked in BLOCKED_PATHS):
            continue
        target = ROOT / path
        try:
            stat = target.stat()
            fingerprint = f"{code}:{stat.st_size}:{stat.st_mtime_ns}"
        except OSError:
            fingerprint = f"{code}:gone"
        snapshot[path] = fingerprint
    return snapshot


def session_changes(before: dict[str, str], after: dict[str, str]) -> list[str]:
    return sorted(path for path in set(before) | set(after) if before.get(path) != after.get(path))


def revert_paths(paths: list[str]) -> None:
    """Undo exactly what this session touched. Nothing else is disturbed."""
    restored = removed = 0
    tracked_paths: list[str] = []
    untracked_paths: list[str] = []
    for path in paths:
        if git("ls-files", "--error-unmatch", "--", path).returncode == 0:
            tracked_paths.append(path)
        else:
            untracked_paths.append(path)
    for result in git_paths("checkout", tracked_paths, "HEAD"):
        if result.returncode != 0:
            log(f"checkout reported: {(result.stderr or '').strip()[:160]}")
    restored = len(tracked_paths)
    for path in untracked_paths:
        target = ROOT / path
        if target.is_file() or target.is_symlink():
            target.unlink(missing_ok=True)
            removed += 1
        elif target.is_dir():
            shutil.rmtree(target, ignore_errors=True)
            removed += 1
    log(f"reverted {restored} tracked and removed {removed} untracked path(s) owned by the session")


def changed_paths() -> list[str]:
    result = git("status", "--porcelain")
    paths: list[str] = []
    for line in (result.stdout or "").splitlines():
        if len(line) < 4:
            continue
        path = line[3:].strip().strip('"')
        if " -> " in path:
            path = path.split(" -> ", 1)[1]
        if any(path.startswith(blocked) for blocked in BLOCKED_PATHS):
            continue
        paths.append(path)
    return paths


def diff_text() -> str:
    return (git("diff", "HEAD").stdout or "") + (git("diff", "--cached").stdout or "")


def scan_secrets(text: str) -> list[str]:
    hits = []
    for pattern in SECRET_PATTERNS:
        if pattern.search(text):
            hits.append(pattern.pattern)
    return hits


def task_commit_paths(touched: list[str]) -> list[str]:
    """The paths a task commit carries: what the session touched, plus the ledger.

    Nothing else. A concurrent writer's file is never swept in (D66), and the status record
    is always part of the same commit as the code it describes (D71).
    """
    return list(dict.fromkeys([*touched, *LEDGER_PATHS]))


def stage_paths(paths: list[str] | None = None) -> tuple[bool, str, list[str]]:
    """Stage exactly the given paths, minus the paths the project never commits."""
    selected = [item for item in (paths if paths is not None else changed_paths())
                if not any(item.startswith(blocked) for blocked in BLOCKED_PATHS)]
    if not selected:
        return False, "no changes to commit", []
    secret_hits = scan_secrets(diff_text())
    if secret_hits:
        return False, f"refusing to commit: secret-shaped content ({'; '.join(secret_hits)})", []

    for result in git_paths("add", selected):
        if result.returncode != 0:
            return False, f"git add failed: {(result.stderr or '').strip()[:200]}", []
    return True, "staged", selected


def commit_task(task: Task, suites: dict, paths: list[str] | None = None) -> tuple[bool, str]:
    staged, message, _selected = stage_paths(paths)
    if not staged:
        return False, message

    summary = ", ".join(item["suite"] + "=" + item["status"] for item in suites.get("suites", []))
    body = (
        f"{task.title}\n\n"
        f"Task: {task.id} (milestone {task.milestone})\n"
        f"Requirements: {', '.join(task.requirements) or 'n/a'}\n"
        f"Verification: {summary or 'no suite named'}\n"
        f"Evidence: docs/DEV_STATE.json, reports/_suites.json\n"
    )
    message = f"{TYPE_BY_MILESTONE.get(task.milestone, 'chore(project)')}: {task.title}\n\n{body}"
    committed = run(["git", "commit", "-m", message])
    if committed.returncode != 0:
        return False, f"git commit failed: {(committed.stderr or committed.stdout).strip()[:300]}"
    return True, "committed"


def revert_work() -> None:
    """Deprecated: kept only for an explicit full reset, never called by the run loop.

    `git reset --hard` plus `git clean -fd` discards work that belongs to somebody else
    (a human, another agent, a concurrent plan edit). Sessions are now reverted through
    revert_paths(), scoped to the paths that session actually touched (D66).
    """
    git("reset", "--hard", "HEAD")
    keep = {".vibe", "tools", "assets/generated", "game/export"}
    result = git("clean", "-fd")
    if result.returncode != 0:
        log(f"git clean reported: {(result.stderr or '').strip()[:200]}")
    log(f"reverted the working tree (ignored paths kept: {', '.join(sorted(keep))})")


def push_if_diverged() -> None:
    """Push at the end of a run if the local branch is ahead of the remote."""
    branch = (git("rev-parse", "--abbrev-ref", "HEAD").stdout or "").strip()
    if not branch or branch == "HEAD":
        return
    ahead = git("rev-list", "--count", f"origin/{branch}..HEAD")
    try:
        count = int((ahead.stdout or "0").strip())
    except ValueError:
        count = 0
    if count > 0:
        push_if_due(count, force=True)


def push_if_due(commits_since_push: int, force: bool = False) -> None:
    if not force and commits_since_push < PUSH_EVERY_N_COMMITS:
        return
    if commits_since_push == 0 and not force:
        return
    branch = (git("rev-parse", "--abbrev-ref", "HEAD").stdout or "").strip()
    if not branch or branch == "HEAD":
        log("not pushing: detached HEAD")
        return
    pushed = git("push", "origin", branch)
    if pushed.returncode != 0:
        log(f"{badge('ORANGE WARN', ORANGE)} push failed: "
            f"{(pushed.stderr or pushed.stdout).strip()[:300]}")
        return
    local = (git("rev-parse", "HEAD").stdout or "").strip()
    remote = (git("ls-remote", "origin", f"refs/heads/{branch}").stdout or "").split()
    ok = bool(remote) and remote[0] == local
    log(f"{badge('BLUE PUSHED', BLUE)} {branch} -> origin; remote head verified: {ok}")


# --- state -----------------------------------------------------------------------------

# The evidence ladder from docs/DEFINITION_OF_DONE.md, weakest first. A requirement is never
# rewritten to a weaker level: the ledger only ever gains evidence it can point at.
EVIDENCE_LADDER = (
    "NOT_STARTED", "IN_PROGRESS", "IMPLEMENTED", "BUILD_VERIFIED", "TEST_VERIFIED",
    "RUNTIME_VERIFIED", "DEPLOYMENT_VERIFIED", "COMPLETE",
)


def verify_level(status: str) -> int:
    try:
        return EVIDENCE_LADDER.index(status)
    except ValueError:
        return -1


def derived_requirements(tasks: list[Task]) -> dict[str, str]:
    """The statuses the backlog alone proves: a done task is TEST_VERIFIED evidence.

    A task in any other state proves nothing about its requirement, so it is not mentioned.
    This replaces the old accumulate-and-hope update: the ledger is a function of the plan,
    so a lost state write can no longer silently drop the records of finished work (D71).
    """
    derived: dict[str, str] = {}
    for task in tasks:
        if task.status != "done":
            continue
        for requirement in task.requirements:
            derived[requirement] = "TEST_VERIFIED"
    return derived


def reconcile_requirements(state: dict, tasks: list[Task]) -> dict[str, str]:
    """The stored ledger with the backlog-derived evidence folded in, never downgraded."""
    ledger = dict(state.get("requirements") or {})
    for requirement, level in derived_requirements(tasks).items():
        current = ledger.get(requirement, "NOT_STARTED")
        if verify_level(level) > verify_level(current):
            ledger[requirement] = level
    return ledger


def update_state(state: dict, tasks: list[Task], task: Task, suites: dict,
                 session: SessionResult | None) -> None:
    # Same reason as write_backlog: a long session must not roll the state file back to the
    # copy that was loaded when it started.
    try:
        fresh = load(STATE_FILE)
        if fresh.get("requirements") is not None:
            fresh.setdefault("run", state.get("run", {}))
            state = fresh
    except (json.JSONDecodeError, OSError):
        pass
    state["requirements"] = reconcile_requirements(state, tasks)
    for item in suites.get("suites", []) or []:
        state.setdefault("tests", {})[item["suite"]] = {
            "status": item["status"],
            "exit": item["exit"],
            "at": iso(now()),
        }
    if session is not None:
        run_state = state.setdefault("run", {})
        tokens = run_state.setdefault("tokens", {"prompt": 0, "completion": 0, "total": 0})
        tokens["total"] = int(tokens.get("total", 0)) + session.tokens
        run_state["costUsd"] = round(float(run_state.get("costUsd", 0.0)) + session.cost_usd, 4)
        run_state["sessionsCompleted"] = int(run_state.get("sessionsCompleted", 0)) + 1
    state["currentMilestone"] = task.milestone
    state["updated"] = iso(now())
    recent = (git("log", "--oneline", "-8").stdout or "").strip().splitlines()
    state["recentCommits"] = recent
    save(STATE_FILE, state)


def requirements_summary(state: dict) -> tuple[int, int, dict[str, int]]:
    rows = {key: value for key, value in state.get("requirements", {}).items()
            if not key.startswith("_")}
    counts: dict[str, int] = {}
    for value in rows.values():
        counts[value] = counts.get(value, 0) + 1
    complete = sum(1 for v in rows.values()
                   if v in ("COMPLETE", "RUNTIME_VERIFIED", "TEST_VERIFIED"))
    return complete, len(rows), counts


# --- commands --------------------------------------------------------------------------

def _describe_build(build) -> str:
    if not build:
        blocked = [b for b in (load(STATE_FILE).get("blockers") or [])
                   if "REQ-E01" in (b.get("blocking") or [])]
        if blocked:
            return "none (" + str(blocked[0].get("id")) + ": " + str(blocked[0].get("what")) + ")"
        return "none"
    if isinstance(build, str):
        return build
    path = build.get("path", "?")
    size = build.get("size_mb") or build.get("sizeMb")
    engine = build.get("engine", "")
    verified = build.get("verifiedAt", "")
    parts = [path]
    if size:
        parts.append(f"{size} MB")
    if engine:
        parts.append(f"engine {engine.split('.official')[0]}")
    if verified:
        parts.append(f"verified {verified}")
    return ", ".join(str(part) for part in parts)


def as_records(value) -> list[dict]:
    """Read a DEV_STATE collection that may be a list or an id-keyed object.

    Both shapes are used in the committed state: `blockers` and `resolvedBlockers` are
    objects keyed by id with a leading `_about` note, `ownerActions` and `pending` are
    lists. A string entry is a note, not a record. Normalising here keeps `status`
    readable instead of raising on the first metadatum.
    """
    if isinstance(value, dict):
        items = [(key, entry) for key, entry in value.items() if not key.startswith("_")]
    elif isinstance(value, list):
        items = [(None, entry) for entry in value]
    else:
        return []
    records = []
    for key, entry in items:
        if isinstance(entry, dict):
            record = dict(entry)
            if key and not record.get("id"):
                record["id"] = key
            records.append(record)
        elif isinstance(entry, str) and entry.strip():
            records.append({"id": key or "", "what": entry})
    return records


def cmd_status() -> int:
    if not STATE_FILE.is_file():
        print("no docs/DEV_STATE.json; the project has not been initialised")
        return 1
    state = load(STATE_FILE)
    _payload, tasks = read_backlog()
    done = sum(1 for task in tasks if task.status == "done")
    complete, total, _counts = requirements_summary(state)
    run_state = state.get("run", {})
    print()
    print(colour("AGE EVOLUTION - autonomous development status", BLUE))
    print(colour("=" * 62, DIM))
    print(f"  {badge('BLUE MILESTONE', BLUE)} {state.get('currentMilestone')}"
          f"  |  current task {state.get('currentTask')}")
    print(f"  {badge('BLUE TASKS', BLUE)} {done}/{len(tasks)} done"
          f"  |  {badge('BLUE REQUIREMENTS', BLUE)} {complete}/{total} verified")
    lock_present = LOCK.exists()
    if lock_present:
        holder = {}
        try:
            holder = json.loads(LOCK.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            pass
        running = pid_alive(int(holder.get("pid", 0)))
        label = "BLUE RUNNING" if running else "ORANGE STALE LOCK"
        print(f"  {badge(label, BLUE if running else ORANGE)} pid {holder.get('pid')}"
              f" run {holder.get('runId')} since {holder.get('startedAt')}")
    else:
        print(f"  {badge('DIM IDLE', DIM)} no controller is running")

    deadline = run_state.get("deadlineAt")
    if deadline:
        remaining = ""
        try:
            end = datetime.strptime(deadline, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
            remaining = str(timedelta(seconds=max(0, int((end - now()).total_seconds()))))
        except ValueError:
            remaining = "unknown"
        print(f"  time: authorised {run_state.get('hoursAuthorised')}h,"
              f" elapsed {run_state.get('elapsedSeconds')}s, remaining {remaining}")
    tokens = run_state.get("tokens", {})
    cost = float(run_state.get("costUsd", 0.0))
    token_badge = "BLUE TOKENS" if cost == 0.0 else "ORANGE PAID USAGE"
    print(f"  {badge(token_badge, BLUE if cost == 0.0 else ORANGE)}"
          f" total {tokens.get('total', 0)}  |  cost ${cost:.4f}")
    print(f"  sessions completed: {run_state.get('sessionsCompleted', 0)}"
          f"  |  last stop reason: {run_state.get('lastStopReason') or 'n/a'}")

    print()
    print(colour("  tests", BLUE))
    for name, entry in (state.get("tests") or {}).items():
        if name.startswith("_") or not isinstance(entry, dict):
            continue
        if entry is None:
            print(f"    {name:<9} {badge('ORANGE NEVER RUN', ORANGE)}")
            continue
        code = {"PASS": GREEN, "FAIL": RED, "BLOCKED": ORANGE}.get(entry.get("status"), DIM)
        print(f"    {name:<9} {badge(entry.get('status', '?'), code)} at {entry.get('at', '?')}")

    blockers = as_records(state.get("blockers"))
    print()
    if blockers:
        for blocker in blockers:
            print(f"  {badge('ORANGE BLOCKER', ORANGE)} {blocker.get('id')}: "
                  f"{blocker.get('what')} -> {blocker.get('requiredAction')}")
    else:
        print(f"  {badge('BLUE BLOCKERS', BLUE)} none")
    for action in as_records(state.get("ownerActions")):
        blocking = "" if action.get("blocking") else " (non-blocking)"
        print(f"  {badge('BLUE OWNER', BLUE)} {action.get('id')}: "
              f"{action.get('what')}{blocking}")

    print(f"  {badge('BLUE BUILD', BLUE)} {_describe_build(state.get('latestBuild'))}")
    print()
    print(colour("  recent commits", BLUE))
    for line in (state.get("recentCommits") or [])[:6]:
        print(f"    {line}")
    print()
    return 0


def cmd_stop() -> int:
    if not LOCK.exists():
        print(f"{badge('DIM IDLE', DIM)} no controller is running")
        return 0
    RULES.mkdir(parents=True, exist_ok=True)
    STOP_FLAG.write_text(iso(now()), encoding="utf-8")
    print(f"{badge('BLUE STOP REQUESTED', BLUE)} the controller will stop after the current "
          f"session (or immediately if it is between sessions)")
    return 0


def cmd_run(hours: float, until_complete: bool, max_sessions: int, dry_run: bool,
            only_task: str | None) -> int:
    global _DRY_RUN
    run_id = now().strftime("%Y%m%dT%H%M%SZ")
    lock = acquire_lock(run_id)
    if lock is None:
        return 2
    _DRY_RUN = dry_run
    try:
        return _run_loop(run_id, hours, until_complete, max_sessions, dry_run, only_task)
    except Exception as exc:  # noqa: BLE001 - a crashed loop must still leave a record
        # A session that moved 821 paths overflowed a git command line and the loop died with
        # exit 1 and no stop reason, leaving the tree dirty and the run unexplained (T-J06).
        # Whatever happens now, the run ends with a named reason instead of vanishing.
        reason = f"crashed: {type(exc).__name__}: {exc}"
        log(f"{badge('ORANGE CRASH', ORANGE)} the run loop raised {reason}")
        try:
            _finish(load(STATE_FILE), run_id, reason)
        except Exception:  # noqa: BLE001 - never mask the original failure
            log("could not record the stop reason")
        return 1
    finally:
        release_lock(lock)


def _run_loop(run_id: str, hours: float, until_complete: bool, max_sessions: int,
              dry_run: bool, only_task: str | None) -> int:
    STOP_FLAG.unlink(missing_ok=True)
    deadline = time.monotonic() + hours * 3600
    state = load(STATE_FILE)
    run_state = state.setdefault("run", {})
    run_state.update({
        "id": run_id,
        "startedAt": iso(now()),
        "deadlineAt": iso(now() + timedelta(hours=hours)),
        "hoursAuthorised": hours,
        "elapsedSeconds": 0,
        "lastStopReason": "",
    })
    (RUNS / run_id).mkdir(parents=True, exist_ok=True)
    if not dry_run:
        save(STATE_FILE, state)

    log(f"run {run_id} started: {hours}h, untilComplete={until_complete}, "
        f"maxSessions={max_sessions or 'unbounded'}")

    sessions = 0
    commits_since_push = 0
    consecutive_failures = 0
    no_progress = 0

    while True:
        remaining = deadline - time.monotonic()
        budget = remaining - RESERVE_SECONDS
        if STOP_FLAG.exists():
            _finish(state, run_id, "stop requested by the user")
            return 0
        if budget <= 60:
            _finish(state, run_id, "deadline reached")
            return 0
        if max_sessions and sessions >= max_sessions:
            _finish(state, run_id, f"session limit reached ({max_sessions})")
            return 0

        backlog, tasks = read_backlog()
        task = None
        if only_task:
            task = next((t for t in tasks if t.id == only_task), None)
        else:
            task = select_task(tasks)
        if task is None:
            if until_complete:
                _finish(state, run_id, "no unblocked work remains")
                return 0
            log("no unblocked task; waiting 120s")
            time.sleep(min(120, max(5, budget)))
            continue

        if dry_run:
            print(f"{badge('BLUE DRY RUN', BLUE)} would run {task.id}: {task.title} "
                  f"(suites: {', '.join(task.verify) or 'none'})")
            sessions += 1
            continue

        state["currentTask"] = task.id
        state["currentMilestone"] = task.milestone
        save(STATE_FILE, state)

        task.status = "in_progress"
        write_backlog(backlog, tasks)

        limit = int(min(SESSION_MAX_SECONDS, budget))
        before = tree_state()
        session = run_session(task, state, run_id, sessions + 1, limit)
        sessions += 1
        touched = session_changes(before, tree_state())
        over_scope = len(touched) > SESSION_PATH_BUDGET
        if touched:
            log(f"session {sessions} touched {len(touched)} path(s): "
                + ", ".join(touched[:6]) + ("..." if len(touched) > 6 else ""))
        if len(touched) > SESSION_WARN_PATHS:
            log(f"{badge('ORANGE WARN', ORANGE)} session {sessions} moved {len(touched)} paths, "
                f"above the {SESSION_WARN_PATHS}-path warning line")

        if session.cost_usd > 0.0:
            log(f"{badge('ORANGE PAID USAGE', ORANGE)} the session reported "
                f"${session.cost_usd:.4f}; stopping so nothing bills the owner")
            _finish(state, run_id, "paid usage detected - stopped")
            return 4

        # Restore the files the controller owns: a session that edited its own status file
        # has not changed reality, and the record must describe what was verified, not what
        # was claimed. This runs before the suites so they judge the tracked state.
        git("checkout", "HEAD", "--", "docs/BACKLOG.json", "docs/DEV_STATE.json")

        if over_scope:
            consecutive_failures += 1
            task.attempts += 1
            task.status = "failed" if task.attempts < MAX_ATTEMPTS else "blocked"
            task.notes = (task.notes + " | " if task.notes else "") + (
                f"session moved {len(touched)} paths, above the {SESSION_PATH_BUDGET} budget")
            log(f"{badge('ORANGE OVER SCOPE', ORANGE)} {task.id}: the session moved "
                f"{len(touched)} paths; reverting without committing")
            write_backlog(backlog, tasks)
            update_state(state, tasks, task, {"status": "NOT_RUN", "suites": []}, session)
            revert_paths(touched)
            continue

        if not session.ok and not session.timed_out:
            consecutive_failures += 1
            task.attempts += 1
            backup = min(30 * (2 ** (consecutive_failures - 1)), 300)
            log(f"{badge('ORANGE WARN', ORANGE)} session for {task.id} exited "
                f"{session.exit_code}; backing off {backup}s")
            task.status = "failed" if task.attempts >= MAX_ATTEMPTS else "pending"
            if task.attempts >= MAX_ATTEMPTS:
                task.status = "blocked"
                task.notes = (task.notes + " | " if task.notes else "") + \
                    f"blocked after {task.attempts} attempts"
                log(f"{badge('ORANGE BLOCKED', ORANGE)} {task.id} blocked after "
                    f"{task.attempts} attempts")
            write_backlog(backlog, tasks)
            if touched:
                revert_paths(touched)
            update_state(state, tasks, task, {"status": "NOT_RUN", "suites": []}, session)
            time.sleep(min(backup, max(5, budget)))
            if consecutive_failures >= 3 and not touched:
                _finish(state, run_id, "repeated session failures with no changes")
                return 5
            continue

        if not touched:
            # A session that moved no path has verified nothing: the suites judge a tree this
            # session did not change, so they pass on work that was never done. Committing here
            # records a success nobody earned - a limit-stopped 11-second session did exactly
            # that to T-K05 on 2026-12-10 and pushed the claim to origin.
            consecutive_failures += 1
            task.attempts += 1
            task.status = "failed" if task.attempts >= MAX_ATTEMPTS else "pending"
            if task.attempts >= MAX_ATTEMPTS:
                task.status = "blocked"
                task.notes = (task.notes + " | " if task.notes else "") + \
                    f"blocked after {task.attempts} attempts with no changes"
            log(f"{badge('ORANGE NO CHANGE', ORANGE)} {task.id}: the session moved no path; "
                f"not verified, not committed")
            write_backlog(backlog, tasks)
            update_state(state, tasks, task, {"status": "NOT_RUN", "suites": []}, session)
            if consecutive_failures >= 3:
                _finish(state, run_id, "repeated sessions with no changes")
                return 5
            time.sleep(min(30 * (2 ** (consecutive_failures - 1)), max(5, budget)))
            continue

        consecutive_failures = 0
        passed, suites = run_suites(task.verify, timeout=min(600, max(120, budget)))
        (session.output_dir / "suites.json").write_text(
            json.dumps(suites, indent=2) + "\n", encoding="utf-8")

        if suites.get("status") == "BLOCKED":
            task.status = "blocked"
            task.attempts += 1
            task.notes = (task.notes + " | " if task.notes else "") + \
                "verification reported BLOCKED (a prerequisite the project cannot supply)"
            log(f"{badge('ORANGE BLOCKED', ORANGE)} {task.id}: verification blocked")
            state.setdefault("blockers", [])
            write_backlog(backlog, tasks)
            update_state(state, tasks, task, suites, session)
            if touched:
                revert_paths(touched)
            continue

        if not passed:
            task.attempts += 1
            task.status = "failed" if task.attempts < MAX_ATTEMPTS else "blocked"
            log(f"{badge('ORANGE WARN', ORANGE)} suites failed for {task.id} "
                f"(attempt {task.attempts}); reverting")
            write_backlog(backlog, tasks)
            update_state(state, tasks, task, suites, session)
            if touched:
                revert_paths(touched)
            no_progress += 1
            if no_progress >= STAGNATION_LIMIT:
                _finish(state, run_id, "stagnation: three sessions without a green suite")
                return 6
            continue

        # The record is written before the commit and travels inside it: a ledger edit left
        # uncommitted is erased by the next iteration's checkout, which is how this run lost
        # the requirement statuses it had already earned (D71).
        task.status = "done"
        update_state(state, tasks, task, suites, session)
        write_backlog(backlog, tasks)
        committed, message = commit_task(task, suites, task_commit_paths(touched))
        if not committed:
            task.attempts += 1
            task.status = "failed" if task.attempts < MAX_ATTEMPTS else "blocked"
            log(f"{badge('ORANGE WARN', ORANGE)} {task.id}: {message}")
            write_backlog(backlog, tasks)
            update_state(state, tasks, task, suites, session)
            no_progress += 1
            if no_progress >= STAGNATION_LIMIT:
                _finish(state, run_id, "stagnation: three sessions without a commit")
                return 6
            continue

        no_progress = 0
        commits_since_push += 1
        log(f"{badge('BLUE DONE', BLUE)} {task.id}: verified and committed")

        # Mark the requirements complete once their milestone's tasks are all done.
        push_if_due(commits_since_push)
        if commits_since_push >= PUSH_EVERY_N_COMMITS:
            commits_since_push = 0


def _finish(state: dict, run_id: str, reason: str) -> None:
    if _DRY_RUN:
        log(f"{badge('BLUE RUN ENDED', BLUE)} {run_id}: {reason} (dry run: nothing written)")
        return
    state = load(STATE_FILE)
    run_state = state.setdefault("run", {})
    run_state["lastStopReason"] = reason
    started = run_state.get("startedAt")
    if started:
        try:
            began = datetime.strptime(started, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
            run_state["elapsedSeconds"] = int((now() - began).total_seconds())
        except ValueError:
            pass
    state["updated"] = iso(now())
    save(STATE_FILE, state)
    push_if_diverged()
    log(f"{badge('BLUE RUN ENDED', BLUE)} {run_id}: {reason}")


# --- entry point -----------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    run_parser = sub.add_parser("run", help="run the controller")
    run_parser.add_argument("--hours", type=float, default=4.0)
    run_parser.add_argument("--until-complete", action="store_true")
    run_parser.add_argument("--max-sessions", type=int, default=0)
    run_parser.add_argument("--task", default=None, help="run only this task id")
    run_parser.add_argument("--dry-run", action="store_true")

    sub.add_parser("status", help="print the current development status")
    sub.add_parser("stop", help="ask a running controller to stop")

    args = parser.parse_args(argv)
    ensure_toolchain()
    if args.command == "status":
        return cmd_status()
    if args.command == "stop":
        return cmd_stop()
    return cmd_run(args.hours, args.until_complete, args.max_sessions, args.dry_run,
                   args.task)


if __name__ == "__main__":
    raise SystemExit(main())
