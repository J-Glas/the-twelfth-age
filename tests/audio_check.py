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


def wav_samples(path: Path) -> tuple[array, int, int, int]:
    with wave.open(str(path), "rb") as stream:
        channels = stream.getnchannels()
        width = stream.getsampwidth()
        rate = stream.getframerate()
        pcm = array("h", stream.readframes(stream.getnframes()))
    if sys.byteorder == "big":
        pcm.byteswap()
    return pcm, channels, width, rate


def wav_info(path: Path) -> tuple[int, int, int, int, int, int]:
    pcm, channels, width, rate = wav_samples(path)
    frames = len(pcm) // channels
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
    check(len(sounds) == 193, "the complete take catalogue is still present", str(len(sounds)))
    check(len(rows) >= 26, "every game cue remains represented", str(len(rows)))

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

    specials = read_json(GAME / "data" / "specials.json").get("specials", [])
    era_ids = [row["id"] for row in read_json(GAME / "data" / "ages.json").get("eras", [])]
    check(len(specials) == len(era_ids) == 12
          and all(row.get("sound") == "special" for row in specials),
          "all twelve era specials fire the dedicated special cue")
    special = rows.get("special", {})
    check(special.get("event") == "special.era_special",
          "the special cue has its own deterministic sound event")
    special_variants = special.get("variants", [])
    covered = {row.get("era") for row in special_variants}
    # The pack ships three dedicated takes; AudioDirector._pick falls back to the
    # nearest covered era on the ages ladder, so every one of the twelve eras must
    # resolve to a take and the covered set must be exactly the shipped three.
    def nearest_covered(era: str) -> str:
        at = era_ids.index(era)
        return min(covered, key=lambda c: (abs(era_ids.index(c) - at), era_ids.index(c)))
    check(len(special_variants) == 3
          and covered == {"mythic_dawn", "arcane_empire", "orbital"}
          and all(nearest_covered(era) in covered for era in era_ids),
          "the special cue's three dedicated takes cover all twelve eras by nearest era",
          str({era: nearest_covered(era) for era in era_ids}))
    special_sounds = [sound for sound in sounds if sound["event"] == "special.era_special"]
    check(len(special_sounds) == 3
          and len({sound["sha256"] for sound in special_sounds}) == 3
          and all(sound["file"].startswith("sfx/progression/era_special_")
                  for sound in special_sounds),
          "the three dedicated era-special takes are distinct generated assets")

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
    era_ids = [row["id"] for row in read_json(GAME / "data/ages.json").get("eras", [])]
    era_tracks = read_json(GAME / "data/music.json").get("eras", {})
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
        if name in era_tracks.values():
            if row.get("listening_kind") != "preview" or not review.is_file():
                review_problems.append(name)
                continue
            preview_channels, preview_width, preview_rate, preview_frames, preview_peak, preview_clipped = wav_info(review)
            if (preview_channels, preview_width, preview_rate, preview_clipped) != (2, 2, 44100, 0):
                review_problems.append(f"{name} preview format")
            if abs(preview_frames / preview_rate - 30.0) > 0.01:
                review_problems.append(f"{name} preview duration")
            if preview_peak / 32768.0 > 10.0 ** (-2.0 / 20.0):
                review_problems.append(f"{name} preview peak")
        elif not review.is_file() or review.read_bytes() != score.read_bytes():
            review_problems.append(name)
    check(not score_problems, "the score is stereo PCM with headroom and no clipping",
          ", ".join(score_problems))
    check(not review_problems, "every era preview and full listening master is valid",
          ", ".join(review_problems))
    check(report.get("listening", {}).get("era_previews") == len(era_ids) == 12
          and all(report.get("checks", {}).values()),
          "the report records twelve approved-format previews and passing audio checks")

    sheet = REVIEW / "sfx_sheet.wav"
    sheet_index = read_json(REVIEW / "sfx_sheet.json")
    entries = sheet_index.get("entries", [])
    sheet_specials = [entry for entry in entries if entry.get("cue") == "special"]
    check(len(sheet_specials) == 3
          and {entry.get("era") for entry in sheet_specials}
          == {"mythic_dawn", "arcane_empire", "orbital"},
          "the SFX sheet includes every dedicated era-special take (nearest-era cover)")
    sheet_problems = []
    sheet_pcm, channels, width, rate = wav_samples(sheet)
    frames = len(sheet_pcm) // channels
    peak = max((abs(value) for value in sheet_pcm), default=0)
    clipped = sum(1 for value in sheet_pcm if abs(value) >= 32767)
    if (channels, width, rate, clipped) != (2, 2, 44100, 0):
        sheet_problems.append("format")
    if peak / 32768.0 > 10.0 ** (-1.0 / 20.0):
        sheet_problems.append("peak")
    gap_before = round(0.35 * rate)
    gap_after = round(0.18 * rate)
    previous_end = 0
    for index, entry in enumerate(entries):
        source = ROOT / entry["source"]
        if not source.is_file():
            sheet_problems.append(str(entry.get("source", "")))
            continue
        clip, source_channels, source_width, source_rate = wav_samples(source)
        start = round(float(entry["start_s"]) * rate)
        gap_start = start - gap_before
        expected_start = previous_end + gap_before + (gap_after if index else 0)
        if (source_channels not in {1, 2} or source_width != 2 or source_rate != rate
                or abs(float(entry["start_s"]) - start / rate) > 1e-6
                or start != expected_start or gap_start < 0
                or any(sheet_pcm[gap_start * 2:start * 2])):
            sheet_problems.append(f"start {entry['source']}")
        expected = (array("h", [value for sample in clip for value in (sample, sample)])
                    if source_channels == 1 else clip)
        end = start + len(clip)
        if end * 2 > len(sheet_pcm) or sheet_pcm[start * 2:end * 2] != expected:
            sheet_problems.append(f"audio {entry['source']}")
        if abs(float(entry["duration_s"]) - len(clip) / source_rate) > 1e-6:
            sheet_problems.append(f"duration {entry['source']}")
        previous_end = end
    if not entries or previous_end > frames:
        sheet_problems.append("index")
    check(not sheet_problems, "the SFX sheet is indexed, complete and unclipped",
          ", ".join(sheet_problems[:4]))

    licences = (ROOT / "docs" / "LICENSES.md").read_text(encoding="utf-8")
    unlicensed = [path.name for path in GAME.rglob("*.wav") if path.name not in licences]
    check(not unlicensed, "every shipped WAV has a recorded licence entry",
          ", ".join(sorted(set(unlicensed))[:4]))
    director = (GAME / "scripts" / "audio_director.gd").read_text(encoding="utf-8")
    # Owner defaults 2026-12-14: music .7 / ambience .5 / sfx .8, each slider 0-100%.
    check("const DEFAULT_MUSIC_VOLUME := 0.7" in director
          and "var music_volume: float = DEFAULT_MUSIC_VOLUME" in director
          and "const DEFAULT_AMBIENCE_VOLUME := 0.5" in director
          and "var ambience_volume: float = DEFAULT_AMBIENCE_VOLUME" in director
          and "const DEFAULT_SFX_VOLUME := 0.8" in director
          and "var sfx_volume: float = DEFAULT_SFX_VOLUME" in director,
          "music/ambience/sfx start enabled at the locked default volumes .7/.5/.8")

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
