"""Pin the laboratory to a committed snapshot of the game's balance data.

The brief says to read committed snapshots of the main repository without
modifying it.  This module therefore reads ``game/data/*.json`` out of a git
object (``<commit>:game/data/units.json``), never from the working tree, writes
those blobs to a temporary directory and hands that directory to the simulator's
loader.  Every evidence file records the commit, the blob hashes and the data
fingerprint, so a finding can be tied to an exact set of numbers.

If git is unavailable, the laboratory refuses to guess: ``load()`` raises unless
the caller explicitly allows the working tree, and the resulting snapshot is
marked ``source="worktree"`` and "uncommitted" in the evidence.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

DATA_FILES = ("units.json", "ages.json", "structures.json", "balance.json")

# The baseline the laboratory measures by default: production `age-evolution` at the
# named commit, fetched read-only into this repository's object store (`git fetch
# origin`, never pushed). The pin is explicit on purpose — when production advances, a
# re-baselining commit updates this constant and re-runs every suite, so a finding is
# always tied to a production revision rather than to whatever `HEAD` happens to be.
# "auto" resolves the last commit touching game/data in this repository's own HEAD,
# which is what the lab did before the production baseline existed.
DEFAULT_BASELINE_COMMIT = "efffda7"


class SnapshotError(RuntimeError):
    pass


@dataclass(frozen=True)
class Snapshot:
    commit: str
    dirty: bool
    source: str          # "git" or "worktree"
    blobs: dict          # file name -> {"sha256": ..., "bytes": ...}
    data_dir: str

    @property
    def short(self) -> str:
        return self.commit[:12] if self.commit else "worktree"

    def serialise(self) -> dict:
        return {
            "commit": self.commit,
            "short": self.short,
            "dirty_worktree": self.dirty,
            "source": self.source,
            "files": self.blobs,
        }


def _git(args, cwd: str) -> bytes:
    result = subprocess.run(["git"] + args, cwd=cwd, capture_output=True)
    if result.returncode != 0:
        raise SnapshotError(result.stderr.decode("utf-8", "replace").strip())
    return result.stdout


def find_repo_root(start: str | Path | None = None) -> Path:
    here = Path(start or __file__).resolve()
    for parent in [here] + list(here.parents):
        if (parent / ".git").exists():
            return parent
    raise SnapshotError("no git repository above %s" % here)


def load(repo_root: str | Path | None = None, allow_worktree: bool = False,
         commit: str = "auto") -> Snapshot:
    """Materialise ``game/data`` from a committed snapshot.

    ``commit`` may be any revision the repository knows: ``"auto"`` resolves the last
    commit that changed ``game/data`` in this repository's own HEAD (the lab's original
    behaviour), an explicit hash or ``origin/master`` pins to a fetched production
    revision, and ``"worktree"`` reads the uncommitted files (refused unless
    ``allow_worktree``). Resolving the data commit inside the given revision keeps the
    snapshot stable across commits that only touch this laboratory; the evidence then
    points at the balance revision it actually measured.
    """
    root = Path(repo_root) if repo_root else find_repo_root()
    revision = DEFAULT_BASELINE_COMMIT if commit == "auto" else commit
    try:
        head = _git(["rev-parse", revision], str(root)).decode().strip()
        try:
            data_commit = _git(
                ["log", "-1", "--format=%H", revision, "--", "game/data"],
                str(root)).decode().strip()
        except SnapshotError:
            data_commit = head
        commit_sha = data_commit or head
        dirty = bool(_git(["status", "--porcelain", "--", "game/data"],
                          str(root)).strip())
    except SnapshotError:
        if not allow_worktree:
            raise
        return _from_worktree(root)

    blobs = {}
    tmp = tempfile.mkdtemp(prefix="ae_playtest_snapshot_")
    for name in DATA_FILES:
        raw = _git(["show", "%s:game/data/%s" % (commit_sha, name)], str(root))
        # Validate before the simulator ever sees it.
        json.loads(raw.decode("utf-8"))
        blobs[name] = {
            "sha256": hashlib.sha256(raw).hexdigest(),
            "bytes": len(raw),
        }
        Path(tmp, name).write_bytes(raw)
    return Snapshot(commit=commit_sha, dirty=dirty, source="git", blobs=blobs,
                    data_dir=tmp)


def _from_worktree(root: Path) -> Snapshot:
    game = root / "game" / "data"
    blobs = {}
    tmp = tempfile.mkdtemp(prefix="ae_playtest_worktree_")
    for name in DATA_FILES:
        raw = (game / name).read_bytes()
        blobs[name] = {"sha256": hashlib.sha256(raw).hexdigest(),
                       "bytes": len(raw)}
        Path(tmp, name).write_bytes(raw)
    return Snapshot(commit="", dirty=True, source="worktree", blobs=blobs,
                    data_dir=tmp)


def load_game_data(snapshot: Snapshot):
    """Load the simulator's GameData from a materialised snapshot."""
    import sys
    sim_dir = Path(__file__).resolve().parents[2] / "simulator"
    if str(sim_dir) not in sys.path:
        sys.path.insert(0, str(sim_dir))
    from age_sim.data import load_game_data as _load
    return _load(snapshot.data_dir)


def compare_with_worktree(snapshot: Snapshot, root: Path) -> list:
    """Return the files whose working-tree copy differs from the snapshot."""
    diffs = []
    for name in DATA_FILES:
        path = root / "game" / "data" / name
        if not path.exists():
            diffs.append(name + ":missing")
            continue
        sha = hashlib.sha256(path.read_bytes()).hexdigest()
        if sha != snapshot.blobs[name]["sha256"]:
            diffs.append(name)
    return diffs
