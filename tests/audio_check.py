"""Verify the rebuilt audio catalogue, listening pack and deterministic render."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import wave
from array import array
from pathlib import Path

from checklib import check, finish

ROOT = Path(__file__).resolve().parents[1]
GAME = ROOT / "game"
PACK = ROOT / "assets" / "phase07" / "audio"
REVIEW = ROOT / "assets" / "audio_review"
MANIFEST = PACK / "SOUND_MANIFEST.json"
CUES = GAME / "data" / "audio_cues.json"
REPORT = REVIEW / "report.json"
GENERATOR = ROOT / "pipelines" / "regenerate_audio.py"


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def wav_info(path: Path) -> tuple[int, int, int, int, int, int]:
    with wave.open(str(path), "rb") as stream:
        channels = stream.getnchannels()
        width = stream.getsampwidth()
        rate = stream.getframerate()
        frames = stream.getnframes()
        pcm = array("h", stream.readframes(frames))
    if sys.byteorder == "big":
        pcm.byteswap()
    peak = max((abs(value) for value in pcm), default=0)
    clipped = sum(1 for value in pcm if abs(value) >= 32767)
    return channels, width, rate, frames, peak, clipped


def main() -> int:
    manifest = read_json(MANIFEST)
    cues = read_json(CUES)
    report = read_json(REPORT)
    sounds = manifest.get("sounds", [])
    rows = cues.get("cues", {})

    check(manifest.get("version") == "2.0.0", "the rebuilt pack declares its new version")
    check(manifest.get("deterministic") is True, "the pack declares deterministic generation")
    check(report.get("status") == "PENDING_OWNER_APPROVAL",
          "the listening pack does not claim owner approval")
    check(len(sounds) == 190, "the complete take catalogue is still present", str(len(sounds)))
    check(len(rows) >= 25, "every game cue remains represented", str(len(rows)))

    named: dict[str, int] = {}
    for cue, row in rows.items():
        for variant in row.get("variants", []):
            path = str(variant.get("file", "")).removeprefix("res://assets/audio/")
            named[path] = named.get(path, 0) + 1
    delivered = {sound["file"] for sound in sounds}
    check(set(named) == delivered, "the cue table reaches every delivered take and no other")
    check(all(count == 1 for count in named.values()), "no delivered take is named twice")
    check(cues.get("counts", {}).get("files") == len(delivered),
          "the cue table's file count agrees with the manifest")

    hash_problems = []
    format_problems = []
    sync_problems = []
    level_problems = []
    for sound in sounds:
        relative = sound["file"]
        staged = PACK / relative
        packaged = GAME / "assets" / "audio" / relative
        if not staged.is_file():
            hash_problems.append(f"missing {relative}")
            continue
        payload = staged.read_bytes()
        if hashlib.sha256(payload).hexdigest() != sound["sha256"]:
            hash_problems.append(f"hash {relative}")
        channels, width, rate, frames, peak, clipped = wav_info(staged)
        if (channels, width, rate) != (sound["channels"], 2, sound["sample_rate"]):
            format_problems.append(f"format {relative}")
        if frames != sound["frames"] or abs(frames / rate - sound["duration_s"]) > 1e-6:
            format_problems.append(f"duration {relative}")
        if not packaged.is_file() or packaged.read_bytes() != payload:
            sync_problems.append(relative)
        if clipped or peak / 32768.0 > 10.0 ** (-1.0 / 20.0):
            level_problems.append(relative)
    check(not hash_problems, "every take matches its manifest SHA-256",
          ", ".join(hash_problems[:4]))
    check(not format_problems, "every take has the declared WAV format and duration",
          ", ".join(format_problems[:4]))
    check(not sync_problems, "every staged take reached game/assets unchanged",
          ", ".join(sync_problems[:4]))
    check(not level_problems, "every take has headroom and zero clipped samples",
          ", ".join(level_problems[:4]))

    legacy_problems = []
    for staged in sorted((ROOT / "assets" / "phase05" / "audio").glob("*.wav")):
        packaged = GAME / "assets" / "audio" / staged.name
        if not packaged.is_file() or packaged.read_bytes() != staged.read_bytes():
            legacy_problems.append(staged.name)
    check(not legacy_problems, "every regenerated fallback cue reached the game unchanged",
          ", ".join(legacy_problems))

    score_problems = []
    review_problems = []
    for name, row in report.get("score", {}).items():
        score = GAME / "score" / f"{name}.wav"
        review = ROOT / row["listening_file"]
        channels, width, rate, frames, peak, clipped = wav_info(score)
        if (channels, width, rate, clipped) != (2, 2, 44100, 0):
            score_problems.append(name)
        if peak / 32768.0 > 10.0 ** (-2.0 / 20.0):
            score_problems.append(f"{name} peak")
        if abs(frames / rate - row["duration_s"]) > 1e-6:
            score_problems.append(f"{name} duration")
        if not review.is_file() or review.read_bytes() != score.read_bytes():
            review_problems.append(name)
    check(not score_problems, "the score is stereo PCM with headroom and no clipping",
          ", ".join(score_problems))
    check(not review_problems, "the owner listening masters match the shipped score",
          ", ".join(review_problems))

    sheet = REVIEW / "sfx_sheet.wav"
    sheet_index = read_json(REVIEW / "sfx_sheet.json")
    entries = sheet_index.get("entries", [])
    sheet_problems = []
    for entry in entries:
        source = ROOT / entry["source"]
        if not source.is_file() or entry["start_s"] < 0.0:
            sheet_problems.append(str(entry.get("source", "")))
    channels, width, rate, frames, peak, clipped = wav_info(sheet)
    if (channels, width, rate, clipped) != (2, 2, 44100, 0):
        sheet_problems.append("format")
    if peak / 32768.0 > 10.0 ** (-1.0 / 20.0):
        sheet_problems.append("peak")
    if not entries or entries[-1]["start_s"] + entries[-1]["duration_s"] > frames / rate:
        sheet_problems.append("index")
    check(not sheet_problems, "the SFX sheet is indexed, complete and unclipped",
          ", ".join(sheet_problems[:4]))

    licences = (ROOT / "docs" / "LICENSES.md").read_text(encoding="utf-8")
    unlicensed = [path.name for path in GAME.rglob("*.wav") if path.name not in licences]
    check(not unlicensed, "every shipped WAV has a recorded licence entry",
          ", ".join(sorted(set(unlicensed))[:4]))
    director = (GAME / "scripts" / "audio_director.gd").read_text(encoding="utf-8")
    check("const DEFAULT_MUSIC_VOLUME := 0.3" in director
          and "var music_volume: float = DEFAULT_MUSIC_VOLUME" in director,
          "music starts enabled at the sane default volume")

    render = subprocess.run(
        [sys.executable, str(GENERATOR), "--check"],
        cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=900, check=False,
    )
    check(render.returncode == 0, "a fresh deterministic render matches every generated byte",
          (render.stderr or render.stdout).strip()[-500:])
    return finish("audio")


if __name__ == "__main__":
    raise SystemExit(main())
