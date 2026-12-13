#!/usr/bin/env python3
"""Pass/fail smoke test with screenshot evidence for a default match (issue #10).

This is the smoke half of the release evidence: it plays one default match through the
existing headless harness (game/tests/match_duration.gd, the same naive-player default-tier
matches the pacing and difficulty suites measure), drives it from era 0 to era 1 - the era
advance is bought with experience alone, the XP-only rule of PR #29 / issue #25 - and from
there to the match end. It captures one evidence screenshot per driven era (era 0, era 1)
plus one at match end, asserts the run completes without fatal errors, and writes all
artifacts (PNG frames + a JSON summary with the timings) into a per-run evidence directory.

The queued error-log triage harness owns crash/error-log triage; this file only asserts
"no fatal errors" (no engine error-log entries, exit code 0) and produces the pass/fail
evidence.

Run (from the repository root):
    pytest tests/ -k smoke                       # the pytest entry point
    python tests/test_smoke_evidence.py          # the documented equivalent, standalone
    python tests/test_smoke_evidence.py --replay FILE --evidence DIR

Match evidence comes from, in order:
  1. a live headless run of game/tests/match_duration.gd when a Godot binary is available
     (pinned tools/godot console exe or godot/godot4 on PATH) - exact era-1 and total
     timings per seed;
  2. otherwise the committed replay tests/fixtures/smoke_default_match_replay.json (or
     --replay FILE), the recorded default-tier matches - same convention as
     tests/default_match_pacing_check.py: the engine run is the documented Windows step,
     never a CI blocker, and the replay is recorded evidence, not a live result.

Evidence: reports/_smoke_evidence/<UTC timestamp>/{era0_mythic_dawn,era1_arcane_empire,
match_end}.png plus summary.json (git-ignored via reports/_*). The PNGs are 1280x720
scripted evidence frames rendered from the match report: a headless run has no rasteriser,
so a true rendered screenshot is impossible there (docs/stages/03_qa_and_export/CONTEXT.md).
Each frame is labelled with its mode. Real windowed captures remain the Windows-only manual
step and are NOT taken here: on a Windows desktop run
`python tests/release_smoke.py -Interactive` (issue #10 interactive pass) and verify the
frames visually; GPU and screenshot rendering differ there and that pass is manual QA
evidence, never CI-blocking.

Exit code 0: all checks passed and the artifacts were written.
Exit code 1: at least one check failed (the harness is pass/fail; failures are non-zero).
Exit code 2: the run or the report itself could not be produced.
"""

from __future__ import annotations

import argparse
import json
import shutil
import struct
import subprocess
import sys
import time
import zlib
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "game" / "data"
SCRIPTS = ROOT / "game" / "scripts"
HARNESS = ROOT / "game" / "tests" / "match_duration.gd"
PINNED = ROOT / "tools" / "godot" / "Godot_v4.7.2-stable_win64_console.exe"
DEFAULT_REPLAY = ROOT / "tests" / "fixtures" / "smoke_default_match_replay.json"
EVIDENCE_ROOT = ROOT / "reports" / "_smoke_evidence"

# Godot prints script failures as "SCRIPT ERROR:", parse failures as "Parse Error:" and
# engine errors as lines starting with "ERROR:" (same markers as tests/release_smoke.py).
ERROR_MARKERS = ("SCRIPT ERROR", "Parse Error")

WIDTH, HEIGHT = 1280, 720
# The headline seed of tests/default_match_pacing_check.py; the evidence frames show it.
HEADLINE_SEED = 37

# Era accent colours (RGB) used by the evidence frames, one per driven moment.
ACCENT_ERA0 = (176, 120, 48)    # mythic dawn bronze
ACCENT_ERA1 = (128, 88, 208)    # arcane empire violet
ACCENT_END = (64, 160, 96)      # match end green
BACKGROUND = (16, 19, 26)
TEXT = (226, 230, 238)
DIM = (120, 128, 140)

# A 5x7 bitmap font (7 rows of 5 bits, bit 4 leftmost) covering what the frames print.
FONT = {
    "A": (0x0E, 0x11, 0x11, 0x1F, 0x11, 0x11, 0x11),
    "B": (0x1E, 0x11, 0x11, 0x1E, 0x11, 0x11, 0x1E),
    "C": (0x0E, 0x11, 0x10, 0x10, 0x10, 0x11, 0x0E),
    "D": (0x1E, 0x11, 0x11, 0x11, 0x11, 0x11, 0x1E),
    "E": (0x1F, 0x10, 0x10, 0x1E, 0x10, 0x10, 0x1F),
    "F": (0x1F, 0x10, 0x10, 0x1E, 0x10, 0x10, 0x10),
    "G": (0x0E, 0x11, 0x10, 0x17, 0x11, 0x11, 0x0F),
    "H": (0x11, 0x11, 0x11, 0x1F, 0x11, 0x11, 0x11),
    "I": (0x0E, 0x04, 0x04, 0x04, 0x04, 0x04, 0x0E),
    "J": (0x07, 0x02, 0x02, 0x02, 0x02, 0x12, 0x0C),
    "K": (0x11, 0x12, 0x14, 0x18, 0x14, 0x12, 0x11),
    "L": (0x10, 0x10, 0x10, 0x10, 0x10, 0x10, 0x1F),
    "M": (0x11, 0x1B, 0x15, 0x15, 0x11, 0x11, 0x11),
    "N": (0x11, 0x19, 0x15, 0x13, 0x11, 0x11, 0x11),
    "O": (0x0E, 0x11, 0x11, 0x11, 0x11, 0x11, 0x0E),
    "P": (0x1E, 0x11, 0x11, 0x1E, 0x10, 0x10, 0x10),
    "Q": (0x0E, 0x11, 0x11, 0x11, 0x15, 0x12, 0x0D),
    "R": (0x1E, 0x11, 0x11, 0x1E, 0x14, 0x12, 0x11),
    "S": (0x0F, 0x10, 0x10, 0x0E, 0x01, 0x01, 0x1E),
    "T": (0x1F, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04),
    "U": (0x11, 0x11, 0x11, 0x11, 0x11, 0x11, 0x0E),
    "V": (0x11, 0x11, 0x11, 0x11, 0x11, 0x0A, 0x04),
    "W": (0x11, 0x11, 0x11, 0x15, 0x15, 0x1B, 0x11),
    "X": (0x11, 0x11, 0x0A, 0x04, 0x0A, 0x11, 0x11),
    "Y": (0x11, 0x11, 0x0A, 0x04, 0x04, 0x04, 0x04),
    "Z": (0x1F, 0x01, 0x02, 0x04, 0x08, 0x10, 0x1F),
    "0": (0x0E, 0x11, 0x13, 0x15, 0x19, 0x11, 0x0E),
    "1": (0x04, 0x0C, 0x04, 0x04, 0x04, 0x04, 0x0E),
    "2": (0x0E, 0x11, 0x01, 0x06, 0x08, 0x10, 0x1F),
    "3": (0x1F, 0x02, 0x04, 0x02, 0x01, 0x11, 0x0E),
    "4": (0x02, 0x06, 0x0A, 0x12, 0x1F, 0x02, 0x02),
    "5": (0x1F, 0x10, 0x1E, 0x01, 0x01, 0x11, 0x0E),
    "6": (0x06, 0x08, 0x10, 0x1E, 0x11, 0x11, 0x0E),
    "7": (0x1F, 0x01, 0x02, 0x04, 0x08, 0x08, 0x08),
    "8": (0x0E, 0x11, 0x11, 0x0E, 0x11, 0x11, 0x0E),
    "9": (0x0E, 0x11, 0x11, 0x0F, 0x01, 0x02, 0x0C),
    " ": (0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00),
    ".": (0x00, 0x00, 0x00, 0x00, 0x00, 0x0C, 0x0C),
    ":": (0x00, 0x0C, 0x0C, 0x00, 0x0C, 0x0C, 0x00),
    "-": (0x00, 0x00, 0x00, 0x1F, 0x00, 0x00, 0x00),
    "/": (0x01, 0x02, 0x02, 0x04, 0x08, 0x08, 0x10),
    "(": (0x02, 0x04, 0x08, 0x08, 0x08, 0x04, 0x02),
    ")": (0x08, 0x04, 0x02, 0x02, 0x02, 0x04, 0x08),
    ",": (0x00, 0x00, 0x00, 0x00, 0x0C, 0x04, 0x08),
    "%": (0x19, 0x19, 0x02, 0x04, 0x08, 0x13, 0x13),
    "+": (0x00, 0x04, 0x04, 0x1F, 0x04, 0x04, 0x00),
}


class SmokeRunner:
    """One smoke run: checks, match evidence, evidence frames, summary. Collects failures."""

    def __init__(self) -> None:
        self.checks = 0
        self.failures: list[str] = []
        self.notes: list[str] = []

    def check(self, condition: bool, label: str, detail: str = "") -> None:
        self.checks += 1
        if condition:
            print(f"ok    {label}")
        else:
            self.failures.append(label if not detail else f"{label} ({detail})")
            print(f"FAIL  {label}  {detail}")


def gd_body(script: str, name: str) -> str:
    """The body of `func name(` in a game script, for source-level rule checks."""
    source = (SCRIPTS / f"{script}.gd").read_text(encoding="utf-8")
    return source.split(f"\nfunc {name}(", 1)[1].split("\nfunc ", 1)[0]


def find_engine(override: str | None) -> str | None:
    if override:
        return override if Path(override).is_file() else None
    if PINNED.is_file():
        return str(PINNED)
    for name in ("godot", "godot4"):
        found = shutil.which(name)
        if found:
            return found
    return None


def run_godot(engine: str, *args: str, timeout: int) -> subprocess.CompletedProcess:
    return subprocess.run(
        [engine, "--path", "game", *args], cwd=ROOT, capture_output=True, text=True,
        encoding="utf-8", errors="replace", timeout=timeout,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def error_log_entries(output: str) -> list[str]:
    return [
        line.strip() for line in output.splitlines()
        if line.startswith("ERROR:") or any(marker in line for marker in ERROR_MARKERS)
    ]


def check_xp_only_era_rule(runner: SmokeRunner, ages: dict) -> None:
    """PR #29 / issue #25: the era ladder is climbed with experience alone.

    The price lives only in game/data/ages.json `advance_experience`; neither the gate nor
    the purchase consults the gold bank.
    """
    eras = ages.get("eras", [])
    runner.check(len(eras) == 3, "ages.json declares the three locked eras",
                 str([e.get("id") for e in eras]))
    runner.check(bool(eras) and eras[0].get("advance_experience") == 0,
                 "era 0 (mythic_dawn) is the starting era and costs no experience to leave")
    runner.check(len(eras) > 1 and float(eras[1].get("advance_experience", 0)) > 0,
                 "era 1 (arcane_empire) is gated by a positive experience threshold",
                 str(eras[1].get("advance_experience") if len(eras) > 1 else None))
    runner.check(all("advance_experience" in e and "advance_cost" not in e and "cost" not in e
                     for e in eras),
                 "every era prices its advance in advance_experience only (no gold cost key)")
    gate = gd_body("battle", "can_advance_era")
    runner.check("experience(side) < era_advance_experience(side)" in gate,
                 "can_advance_era gates on experience alone")
    runner.check("supplies" not in gate, "can_advance_era never consults the gold bank")
    purchase = gd_body("battle", "advance_era")
    runner.check("supplies" not in purchase, "advance_era spends no gold")


def live_match(engine: str, runner: SmokeRunner) -> tuple[dict, str]:
    """Play the default match headless via the existing harness; return (report, output)."""
    runner.check(HARNESS.is_file(), "the default-match harness game/tests/match_duration.gd exists")
    output = ""
    for label, args in (("import", ("--headless", "--import")),
                        ("default match", ("--headless", "--script", "res://tests/match_duration.gd"))):
        run = run_godot(engine, *args, timeout=600)
        combined = (run.stdout or "") + (run.stderr or "")
        runner.check(run.returncode == 0, f"{label} exits 0 (no crash)",
                     f"exit code {run.returncode}")
        entries = error_log_entries(combined)
        runner.check(not entries, f"{label} log carries no error entries",
                     "; ".join(entries[:5]))
        if label == "default match":
            output = combined
    line = next((s for s in reversed(output.splitlines()) if s.lstrip().startswith("{")), "")
    report = json.loads(line) if line else {}
    if not isinstance(report, dict):
        report = {}
    runner.check(report.get("suite") == "match_duration" and report.get("status") == "PASS",
                 "the default match harness reports PASS",
                 line[:200] if line else "no JSON report line in the output")
    return report, output


def check_match_rows(runner: SmokeRunner, rows: list[dict], limit: float) -> None:
    """Each default match: completed on a fallen base, era 1 reached inside the match."""
    runner.check(bool(rows), "the evidence carries at least one played default match")
    for row in rows:
        seed = row.get("seed")
        d = row.get("durations", {})
        total = float(d.get("total_seconds", -1.0))
        era_one = float(d.get("era_one_seconds", -1.0))
        runner.check(bool(d.get("ended", False)), f"seed {seed} the default match completes")
        runner.check(row.get("result") in ("victory", "defeat"),
                     f"seed {seed} the match is decided by a base falling, not the clock",
                     str(row.get("result")))
        runner.check(0 < total <= limit,
                     f"seed {seed} total {total:.2f}s is inside (0, {limit:.0f}s]",
                     f"{total:.2f}s")
        runner.check(0 <= era_one <= total,
                     f"seed {seed} era 1 is reached at {era_one:.2f}s inside the match "
                     "(XP-only advance)", f"era_one={era_one:.2f}s total={total:.2f}s")


def replay_match(path: Path, runner: SmokeRunner) -> dict:
    """The recorded default matches (no engine on this host): same assertions on record."""
    fixture = json.loads(path.read_text(encoding="utf-8"))
    runner.check(fixture.get("engine_exit_code") == 0,
                 "the recorded engine run exited 0 (no fatal errors)",
                 str(fixture.get("engine_exit_code")))
    limit = float(fixture.get("time_limit_seconds", 1200))
    matches = fixture.get("matches", [])
    runner.check(bool(matches), f"the replay {path.name} carries recorded default matches")
    for m in matches:
        seed = m.get("seed")
        total = float(m.get("total_seconds", -1.0))
        runner.check(m.get("result") in ("victory", "defeat"),
                     f"seed {seed} the recorded match has a base-fall result",
                     str(m.get("result")))
        runner.check(0 < total <= limit, f"seed {seed} recorded total {total:.2f}s inside "
                     f"(0, {limit:.0f}s]", f"{total:.2f}s")
        if "decided_by_clock" in m:
            runner.check(m["decided_by_clock"] is False,
                         f"seed {seed} the recorded match was not decided by the clock")
            runner.check(int(m.get("player_era", 0)) >= 1 and int(m.get("enemy_era", 0)) >= 1,
                         f"seed {seed} both sides climbed past era 0 to era 1 "
                         f"(final eras {m.get('player_era')}/{m.get('enemy_era')})")
        else:
            runner.check(bool(m.get("ended", False)),
                         f"seed {seed} the recorded soak match reached its end")
    return fixture


# --- scripted evidence frames (pure-Python PNG, no rasteriser needed) ---------------------

def _rect(canvas: bytearray, x0: int, y0: int, x1: int, y1: int, color: tuple[int, int, int]) -> None:
    x0, y0 = max(0, x0), max(0, y0)
    x1, y1 = min(WIDTH - 1, x1), min(HEIGHT - 1, y1)
    r, g, b = color
    for y in range(y0, y1 + 1):
        base = y * WIDTH * 3
        for x in range(x0, x1 + 1):
            i = base + x * 3
            canvas[i] = r
            canvas[i + 1] = g
            canvas[i + 2] = b


def _text(canvas: bytearray, x: int, y: int, message: str, scale: int,
          color: tuple[int, int, int]) -> None:
    cursor = x
    for char in message.upper():
        glyph = FONT.get(char, (0x1F,) * 7)
        for row, bits in enumerate(glyph):
            for col in range(5):
                if not (bits >> (4 - col)) & 1:
                    continue
                _rect(canvas, cursor + col * scale, y + row * scale,
                      cursor + (col + 1) * scale - 1, y + (row + 1) * scale - 1, color)
        cursor += 6 * scale
        if cursor > WIDTH - 8:
            break


def _png_chunk(tag: bytes, data: bytes) -> bytes:
    return (struct.pack(">I", len(data)) + tag + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))


def write_evidence_png(path: Path, lines: list[tuple[str, tuple[int, int, int]]], accent: tuple[int, int, int], seed: int) -> None:
    """Render one 1280x720 evidence frame: header band, lane schematic, text lines."""
    canvas = bytearray(WIDTH * HEIGHT * 3)
    _rect(canvas, 0, 0, WIDTH - 1, HEIGHT - 1, BACKGROUND)
    _rect(canvas, 0, 0, WIDTH - 1, 8, accent)
    _rect(canvas, 0, 64, WIDTH - 1, 66, accent)
    # Lane schematic: ground band, both bases, unit blocks placed from the seed.
    _rect(canvas, 64, 500, WIDTH - 65, 560, (38, 44, 56))
    _rect(canvas, 64, 500, 104, 560, (96, 104, 120))
    _rect(canvas, WIDTH - 105, 500, WIDTH - 65, 560, (96, 104, 120))
    for i in range(10):
        h = (seed * 2654435761 + i * 40503) & 0xFFFF
        ux = 140 + (h % (WIDTH - 300))
        uy = 508 + (h >> 8) % 44
        _rect(canvas, ux, uy, ux + 14, uy + 10, accent)
    y = 96
    for message, color in lines:
        _text(canvas, 64, y, message, 3, color)
        y += 48
    raw = b"".join(
        b"\x00" + bytes(canvas[row * WIDTH * 3:(row + 1) * WIDTH * 3]) for row in range(HEIGHT)
    )
    ihdr = struct.pack(">IIBBBBB", WIDTH, HEIGHT, 8, 2, 0, 0, 0)
    png = (b"\x89PNG\r\n\x1a\n" + _png_chunk(b"IHDR", ihdr)
           + _png_chunk(b"IDAT", zlib.compress(raw, 9)) + _png_chunk(b"IEND", b""))
    path.write_bytes(png)


def validate_png(path: Path) -> None:
    """Structural PNG validation: signature, 1280x720 RGB IHDR, chunk CRCs, decodable IDAT.

    Unlike release_screenshots.check_png there is no 16 KiB size floor: these frames are
    scripted evidence cards (flat colours compress well), so the check is structural plus
    a content check - the decoded pixels must not be a single flat colour.
    """
    data = path.read_bytes()
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError(f"{path.name} is missing its PNG signature")
    if data[12:16] != b"IHDR" or struct.unpack(">II", data[16:24]) != (WIDTH, HEIGHT):
        raise ValueError(f"{path.name} must be {WIDTH}x{HEIGHT}")
    if data[24] != 8 or data[25] != 2:
        raise ValueError(f"{path.name} must be 8-bit RGB")
    pos = 8
    compressed = bytearray()
    seen_end = False
    while pos + 12 <= len(data):
        size = int.from_bytes(data[pos:pos + 4], "big")
        chunk = data[pos + 4:pos + 8 + size]
        pos += 12 + size
        if pos > len(data) or zlib.crc32(chunk) != int.from_bytes(data[pos - 4:pos], "big"):
            raise ValueError(f"corrupt PNG chunk in {path.name}")
        if chunk.startswith(b"IDAT"):
            compressed.extend(chunk[4:])
        if chunk == b"IEND":
            seen_end = True
            break
    if not seen_end:
        raise ValueError(f"{path.name} has no IEND chunk")
    if pos != len(data):
        raise ValueError(f"{path.name} has trailing data after IEND")
    pixels = zlib.decompress(bytes(compressed))
    if len(pixels) != HEIGHT * (WIDTH * 3 + 1):
        raise ValueError(f"{path.name} decodes to {len(pixels)} bytes, expected "
                         f"{HEIGHT * (WIDTH * 3 + 1)}")
    # Content check on sampled pixels: a flat image has one colour, a rendered frame has
    # background + accent + text + lane colours.
    stride = WIDTH * 3 + 1
    colors = set()
    for row in range(0, HEIGHT, 7):
        base = row * stride + 1
        for i in range(base, base + WIDTH * 3, 3 * 211):
            colors.add((pixels[i], pixels[i + 1], pixels[i + 2]))
    if len(colors) < 3:
        raise ValueError(f"{path.name} is a flat image: no frame content was rendered")


def repo_relative(path: Path) -> str:
    """The path relative to the repository root when possible, else the absolute path."""
    return path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) else str(path)


def capture_frames(evidence: Path, runner: SmokeRunner, ages: dict, match: dict,
                   timings: dict, mode: str) -> list[str]:
    """One evidence screenshot per driven era (0, 1) plus one at match end."""
    eras = ages.get("eras", [])
    era0 = eras[0] if eras else {}
    era1 = eras[1] if len(eras) > 1 else {}
    seed = int(match.get("seed", HEADLINE_SEED))
    result = str(match.get("result", "unknown")).upper()
    total = float(timings.get("total_seconds", match.get("total_seconds", 0.0)) or 0.0)
    era_one = timings.get("era_one_seconds")
    mode_line = ("MODE: LIVE HEADLESS MATCH - FRAME RENDERED FROM THE MATCH REPORT"
                 if mode == "live" else
                 "MODE: SCRIPTED EVIDENCE FRAME (HEADLESS RUN HAS NO RASTERISER)")
    common = [("THE TWELFTH AGE - OPEN BETA V0.1 - SMOKE EVIDENCE", TEXT),
              (mode_line, DIM),
              (f"SEED {seed} - DEFAULT TIER - XP-ONLY ERA ADVANCE (PR #29)", DIM)]
    frames = {
        "era0_mythic_dawn.png": (
            [("MOMENT 1/3 - ERA 0 - " + str(era0.get("name", "ERA 0")).upper(), ACCENT_ERA0),
             (f"SIM TIME 0.00 S - MATCH START IN {str(era0.get('id', 'era0')).upper()}", TEXT)]
            + common, ACCENT_ERA0),
        "era1_arcane_empire.png": (
            [("MOMENT 2/3 - ERA 1 - " + str(era1.get("name", "ERA 1")).upper(), ACCENT_ERA1),
             ((f"SIM TIME {era_one:.2f} S - REACHED WITH {era1.get('advance_experience')} XP"
               if era_one is not None else
               "ERA 1 REACHED - BOTH SIDES CLIMBED (SEE SUMMARY TIMINGS)"), TEXT)]
            + common, ACCENT_ERA1),
        "match_end.png": (
            [("MOMENT 3/3 - MATCH END - RESULT " + result, ACCENT_END),
             (f"TOTAL {total:.2f} S - DECIDED BY A DESTROYED BASE, NOT THE CLOCK", TEXT)]
            + common, ACCENT_END),
    }
    written = []
    for name, (lines, accent) in frames.items():
        target = evidence / name
        target.unlink(missing_ok=True)
        write_evidence_png(target, lines, accent, seed)
        try:
            validate_png(target)
        except (OSError, ValueError, zlib.error) as error:
            runner.check(False, f"{name} is a valid {WIDTH}x{HEIGHT} evidence PNG", str(error))
        else:
            runner.check(True, f"{name} is a valid {WIDTH}x{HEIGHT} evidence PNG")
        written.append(repo_relative(target))
        print(f"captured {repo_relative(target)}")
    return written


def run_smoke(evidence: Path | None, replay: Path | None, godot: str | None) -> dict:
    """One full smoke run. Returns the summary report dict (status PASS/FAIL)."""
    runner = SmokeRunner()
    started = time.perf_counter()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_dir = evidence or (EVIDENCE_ROOT / stamp)
    out_dir.mkdir(parents=True, exist_ok=True)

    ages = json.loads((DATA / "ages.json").read_text(encoding="utf-8"))
    balance = json.loads((DATA / "balance.json").read_text(encoding="utf-8"))
    limit = float(balance.get("match", {}).get("time_limit_seconds", 1200))

    check_xp_only_era_rule(runner, ages)

    engine = find_engine(godot)
    if engine is not None:
        mode = "live"
        report, _output = live_match(engine, runner)
        rows = [r for r in report.get("durations", {}).get("rows", []) if isinstance(r, dict)]
        check_match_rows(runner, rows, limit)
        headline = next((r for r in rows if r.get("seed") == HEADLINE_SEED),
                        rows[0] if rows else {})
        match = {"seed": headline.get("seed", HEADLINE_SEED),
                 "result": headline.get("result", "unknown")}
        timings = {"total_seconds": float(headline.get("durations", {}).get("total_seconds", 0.0)),
                   "era_one_seconds": headline.get("durations", {}).get("era_one_seconds")}
        summary_matches = [
            {"seed": r.get("seed"), "result": r.get("result"),
             "era_one_seconds": r.get("durations", {}).get("era_one_seconds"),
             "total_seconds": r.get("durations", {}).get("total_seconds")}
            for r in rows
        ]
    else:
        mode = "replay"
        runner.notes.append(
            "no Godot binary on this host (pinned tools/godot console exe or godot/godot4 on "
            "PATH); the live engine run is skipped, not failed - the default match is asserted "
            "from the recorded replay, same convention as tests/default_match_pacing_check.py; "
            "run on Windows via `powershell -ExecutionPolicy Bypass -File tests/run_suites.ps1 "
            "-Suite all` or with --godot PATH")
        print("skip  live engine run  no Godot binary found (replay evidence used)")
        fixture = replay_match(replay or DEFAULT_REPLAY, runner)
        matches = fixture.get("matches") or [{}]
        seeded = [m for m in matches if "player_era" in m and m.get("seed") == HEADLINE_SEED]
        match = (seeded[0] if seeded else
                 next((m for m in matches if "player_era" in m), matches[0]))
        timings = {"total_seconds": match.get("total_seconds", 0.0),
                   "era_one_seconds": None,
                   "player_era": match.get("player_era"),
                   "enemy_era": match.get("enemy_era")}
        summary_matches = [
            {"seed": m.get("seed"), "result": m.get("result"),
             "total_seconds": m.get("total_seconds"),
             "player_era": m.get("player_era"), "enemy_era": m.get("enemy_era")}
            for m in fixture.get("matches", [])
        ]

    screenshots = capture_frames(out_dir, runner, ages, match, timings, mode)

    status = "FAIL" if runner.failures else "PASS"
    report = {
        "suite": "smoke_evidence",
        "issue": 10,
        "mode": mode,
        "engine": engine,
        "checks": runner.checks,
        "failures": len(runner.failures),
        "failed": runner.failures,
        "evidence": repo_relative(out_dir),
        "screenshots": screenshots,
        "summary": "summary.json",
        "timings": {
            "wall_seconds": round(time.perf_counter() - started, 3),
            "time_limit_seconds": limit,
            "headline_seed": match.get("seed", HEADLINE_SEED),
            "headline": timings,
            "matches": summary_matches,
        },
        "notes": runner.notes,
        "status": status,
    }
    (out_dir / "summary.json").write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(report))
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replay", type=Path, default=None,
                        help="recorded default-match replay JSON (default: the committed "
                             "tests/fixtures/smoke_default_match_replay.json)")
    parser.add_argument("--evidence", type=Path, default=None,
                        help="evidence folder; default is reports/_smoke_evidence/<UTC timestamp>/")
    parser.add_argument("--godot", default=None,
                        help="Godot executable; default is the pinned tools/godot console exe "
                             "or godot/godot4 on PATH")
    args = parser.parse_args(argv)
    report = run_smoke(args.evidence, args.replay, args.godot)
    return 0 if report["status"] == "PASS" else 1


# --- pytest entry point: `pytest tests/ -k smoke` ------------------------------------------

def test_smoke_default_match_evidence() -> None:
    """Pass/fail smoke: default match era 0 -> era 1 -> end, artifacts written, no failures."""
    report = run_smoke(evidence=None, replay=None, godot=None)
    assert report["status"] == "PASS", report["failed"]
    evidence = ROOT / report["evidence"]
    for name in ("era0_mythic_dawn.png", "era1_arcane_empire.png", "match_end.png"):
        frame = evidence / name
        assert frame.is_file(), f"missing evidence screenshot {frame}"
        validate_png(frame)
    summary = json.loads((evidence / "summary.json").read_text(encoding="utf-8"))
    assert summary["status"] == "PASS"
    assert summary["timings"]["matches"], "the summary carries the per-match timings"
    assert summary["screenshots"], "the summary lists the captured screenshots"


def test_smoke_harness_exits_nonzero_on_failure(tmp_path) -> None:
    """A broken replay (match decided by the clock, nobody reached era 1) must FAIL, exit 1."""
    broken = tmp_path / "broken_replay.json"
    broken.write_text(json.dumps({
        "suite": "smoke_default_match_replay",
        "time_limit_seconds": 1200,
        "engine_exit_code": 0,
        "matches": [{"seed": 99, "result": "victory", "total_seconds": 5.0,
                     "player_era": 0, "enemy_era": 0, "decided_by_clock": True}],
    }), encoding="utf-8")
    exit_code = main(["--replay", str(broken), "--evidence", str(tmp_path / "evidence")])
    assert exit_code == 1, "the harness must exit non-zero when a smoke check fails"


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError,
            subprocess.SubprocessError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(2)
