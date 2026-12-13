#!/usr/bin/env python3
"""Rebuild all The Twelfth Age music and effect assets from seeded arithmetic.

The generator uses only Python's standard library. It writes the score masters, the
complete Phase 07 take catalogue, the Phase 05 fallback cues and a listening pack for
owner review. Run with --check to render and compare every byte without writing.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
import random
import subprocess
import sys
import wave
from array import array
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RATE = 44100
TAU = math.tau
SCORE_DIR = ROOT / "game" / "score"
PACK_DIR = ROOT / "assets" / "phase07" / "audio"
LEGACY_DIR = ROOT / "assets" / "phase05" / "audio"
REVIEW_DIR = ROOT / "assets" / "audio_review"
MANIFEST_PATH = PACK_DIR / "SOUND_MANIFEST.json"
REPORT_PATH = REVIEW_DIR / "report.json"
TEXT_PAYLOAD_SUFFIXES = frozenset({".json", ".txt"})

TRACKS = (
    ("menu", 80, 0, 16, False),
    ("dawn", 104, 1, 24, False),
    ("empire", 116, 2, 24, False),
    ("orbit", 128, 3, 24, False),
    ("victory", 112, 2, 8, True),
    ("defeat", 84, 2, 8, True),
)
SCORE_REVIEW_NAMES = {
    "menu": "menu.wav",
    "dawn": "mythic_dawn.wav",
    "empire": "arcane_empire.wav",
    "orbit": "orbital.wav",
    "victory": "victory.wav",
    "defeat": "defeat.wav",
}
PACK_MUSIC_SOURCES = {
    "music_stone_loop": "dawn",
    "music_classical_loop": "dawn",
    "music_medieval_loop": "empire",
    "music_industrial_loop": "empire",
    "music_futuristic_loop": "orbit",
}
LEGACY_SOURCES = {
    "ui_click": "sfx/ui/menu_click_01.wav",
    "melee_impact": "sfx/impact/sword_impact_stone_01.wav",
    "ranged_shot": "sfx/projectile/sling_release_stone_01.wav",
    "structure_impact": "sfx/battle/base_damage_stone_01.wav",
    "recruit": "sfx/recruit/recruit_stone_01.wav",
    "era_advance": "sfx/progression/era_advance_classical_01.wav",
    "victory": "sfx/result/victory_01.wav",
    "defeat": "sfx/result/defeat_01.wav",
    "ambience": "ambience/ambience_stone_loop.wav",
}
ERA_TO_GAME = {
    "stone": "mythic_dawn",
    "classical": "mythic_dawn",
    "medieval": "arcane_empire",
    "industrial": "arcane_empire",
    "futuristic": "orbital",
}
ERA_ROOTS = {
    "stone": 38,
    "classical": 38,
    "medieval": 38,
    "industrial": 38,
    "futuristic": 38,
}
MOTIF = ((0.0, 0, 1.25), (1.25, 3, 0.5), (1.75, 7, 0.75),
         (2.5, 12, 1.0), (3.5, 10, 0.5))
PROGRESSION = (0, -4, -7, -2, 0, -5, -4, -2)
CHORDS = (
    (0, 3, 7, 14),
    (-4, 0, 4, 11),
    (-7, 0, 3, 10),
    (-2, 3, 5, 13),
    (0, 3, 7, 14),
    (-5, 0, 4, 7),
    (-4, 0, 4, 11),
    (-2, 3, 7, 13),
)


def seed_for(label: str) -> int:
    payload = ("age-evolution-169/" + label).encode("utf-8")
    return int.from_bytes(hashlib.sha256(payload).digest()[:8], "big")


def buffer_for(seconds: float, channels: int = 1) -> list[array]:
    size = max(1, round(seconds * RATE))
    return [array("f", [0.0]) * size for _ in range(channels)]


def mix_at(target: list[array], sound: array, at: float, gain: float = 1.0,
           pan: float = 0.0, wrap: bool = False) -> None:
    size = len(target[0])
    start = round(at * RATE)
    if wrap:
        start %= size
    elif start >= size:
        return
    pan = max(-1.0, min(1.0, pan))
    if len(target) == 1:
        left = right = 1.0
    else:
        angle = (pan + 1.0) * math.pi / 4.0
        left, right = math.cos(angle), math.sin(angle)
    for index, sample in enumerate(sound):
        position = start + index
        if wrap:
            position %= size
        elif position >= size:
            break
        target[0][position] += sample * gain * left
        if len(target) > 1:
            target[1][position] += sample * gain * right


def envelope(size: int, attack: float, release: float, decay: float = 0.0) -> array:
    samples = array("f")
    duration = size / RATE
    for index in range(size):
        t = index / RATE
        rise = min(1.0, t / max(attack, 1e-5))
        fall = min(1.0, (duration - t) / max(release, 1e-5))
        samples.append(rise * fall * math.exp(-decay * t))
    return samples


def tone(size: int, hz: float, kind: str = "sine", attack: float = 0.005,
         release: float = 0.08, decay: float = 0.0, vibrato: float = 0.0,
         phase: float = 0.0) -> array:
    samples = array("f")
    env = envelope(size, attack, release, decay)
    for index in range(size):
        t = index / RATE
        p = TAU * hz * t + phase + vibrato * math.sin(TAU * 5.2 * t)
        if kind == "pluck":
            value = (math.sin(p) + 0.38 * math.sin(2.0 * p)
                     + 0.16 * math.sin(3.0 * p) + 0.07 * math.sin(4.01 * p))
        elif kind == "pad":
            value = (math.sin(p * 0.996) + math.sin(p) + math.sin(p * 1.004)) / 3.0
            value += 0.16 * math.sin(2.002 * p) + 0.07 * math.sin(3.0 * p)
        elif kind == "reed":
            value = math.sin(p) + 0.22 * math.sin(2.0 * p) + 0.09 * math.sin(3.0 * p)
        elif kind == "horn":
            value = math.tanh(1.25 * math.sin(p) + 0.48 * math.sin(2.0 * p)
                              + 0.22 * math.sin(3.0 * p))
        elif kind == "synth":
            value = math.sin(p + 0.72 * math.exp(-4.0 * t) * math.sin(1.5 * p))
            value = 0.72 * value + 0.28 * math.sin(1.006 * p)
        elif kind == "bell":
            value = (math.sin(p) + 0.34 * math.sin(2.01 * p)
                     + 0.16 * math.sin(3.98 * p)) * math.exp(-2.8 * t)
        else:
            value = math.sin(p)
        samples.append(value * env[index])
    return samples


def filtered_noise(size: int, cutoff: float, seed: int) -> array:
    rng = random.Random(seed)
    alpha = 1.0 - math.exp(-TAU * min(cutoff, RATE * 0.45) / RATE)
    previous = 0.0
    samples = array("f")
    for _ in range(size):
        previous += alpha * (rng.uniform(-1.0, 1.0) - previous)
        samples.append(previous)
    return samples


def sweep(size: int, start_hz: float, end_hz: float, attack: float = 0.004,
          release: float = 0.08, curve: float = 1.0) -> array:
    samples = array("f")
    env = envelope(size, attack, release)
    phase = 0.0
    for index in range(size):
        u = index / max(1, size - 1)
        hz = start_hz + (end_hz - start_hz) * u ** curve
        phase += TAU * hz / RATE
        samples.append(math.sin(phase) * env[index])
    return samples


def thump(size: int, hz: float, seed: int, cutoff: float = 420.0,
          noise_gain: float = 0.18, drop: float = 34.0) -> array:
    air = filtered_noise(size, cutoff, seed)
    samples = array("f")
    env = envelope(size, 0.002, min(0.12, size / RATE / 3.0), 5.0)
    for index in range(size):
        t = index / RATE
        phase = TAU * (hz * t + drop * (1.0 - math.exp(-32.0 * t)) / 32.0)
        body = math.sin(phase) + 0.24 * math.sin(2.0 * phase)
        samples.append((body + air[index] * noise_gain) * env[index])
    return samples


def midi_hz(note: float) -> float:
    return 440.0 * 2.0 ** ((note - 69.0) / 12.0)


def add_note(target: list[array], at: float, duration: float, note: float,
             kind: str, gain: float, pan: float = 0.0, wrap: bool = False,
             attack: float = 0.005, release: float = 0.08, decay: float = 0.0,
             vibrato: float = 0.0) -> None:
    size = max(1, round(duration * RATE))
    sound = tone(size, midi_hz(note), kind, attack, release, decay, vibrato)
    mix_at(target, sound, at, gain, pan, wrap)


def add_drum(target: list[array], at: float, hz: float, duration: float,
             gain: float, seed: int, pan: float = 0.0, wrap: bool = False,
             cutoff: float = 420.0, noise_gain: float = 0.18,
             drop: float = 34.0) -> None:
    size = max(1, round(duration * RATE))
    mix_at(target, thump(size, hz, seed, cutoff, noise_gain, drop), at, gain, pan, wrap)


def add_shaker(target: list[array], at: float, duration: float, gain: float,
               seed: int, pan: float, wrap: bool) -> None:
    size = max(1, round(duration * RATE))
    sound = filtered_noise(size, 5200.0, seed)
    env = envelope(size, 0.001, duration * 0.8, 18.0)
    for index in range(size):
        sound[index] *= env[index]
    mix_at(target, sound, at, gain, pan, wrap)


def reverb(buffer: list[array], amount: float) -> None:
    taps = ((0.127, 0.16), (0.239, 0.11), (0.413, 0.075), (0.691, 0.045))
    size = len(buffer[0])
    for side, channel in enumerate(buffer):
        dry = channel[:]
        for delay, gain in taps:
            offset = round(RATE * (delay + side * 0.017))
            for index in range(size):
                channel[index] += dry[index - offset] * gain * amount


def pcm_metrics(pcm: array, channels: int) -> dict:
    if sys.byteorder == "big":
        pcm.byteswap()
    count = len(pcm)
    peak = max((abs(value) for value in pcm), default=0) / 32768.0
    mean = sum(pcm) / max(1, count) / 32768.0
    rms = math.sqrt(sum(value * value for value in pcm) / max(1, count)) / 32768.0
    clipped = sum(1 for value in pcm if abs(value) >= 32767)
    max_step = max((abs(pcm[i] - pcm[i - 1]) for i in range(1, count)), default=0) / 32768.0
    return {
        "peak_dbfs": round(20.0 * math.log10(max(peak, 1e-12)), 3),
        "rms_dbfs": round(20.0 * math.log10(max(rms, 1e-12)), 3),
        "crest_db": round(20.0 * math.log10(max(peak, 1e-12) / max(rms, 1e-12)), 3),
        "dc_offset": round(mean, 8),
        "clipped_samples": clipped,
        "max_second_difference": round(max_step, 6),
        "frames": count // channels,
        "channels": channels,
        "sample_rate": RATE,
        "duration_s": round(count / channels / RATE, 6),
    }


def normalize(buffer: list[array], target_rms: float | None, ceiling: float,
              ending: bool = False, target_peak: float | None = None) -> tuple[array, dict]:
    size = len(buffer[0])
    for channel in buffer:
        mean = sum(channel) / size
        for index in range(size):
            value = channel[index] - mean
            channel[index] = math.tanh(1.08 * value) / math.tanh(1.08)
    peak = max(max(map(abs, channel)) for channel in buffer)
    rms = math.sqrt(sum(sum(value * value for value in channel)
                        for channel in buffer) / (size * len(buffer)))
    peak_target = ceiling if target_peak is None else min(ceiling, target_peak)
    scale = 10.0 ** (peak_target / 20.0) / max(peak, 1e-12)
    if target_rms is not None:
        scale = min(scale, 10.0 ** (target_rms / 20.0) / max(rms, 1e-12))
    for channel in buffer:
        for index in range(size):
            channel[index] *= scale
    if ending:
        fade_in = min(round(0.025 * RATE), size // 4)
        fade_out = min(round(0.65 * RATE), size // 3)
        for channel in buffer:
            for index in range(fade_in):
                channel[index] *= index / max(1, fade_in - 1)
            for index in range(fade_out):
                channel[size - 1 - index] *= index / max(1, fade_out - 1)
    pcm = array("h")
    for values in zip(*buffer):
        for value in values:
            pcm.append(max(-32767, min(32767, round(value * 32767.0))))
    metrics = pcm_metrics(pcm, len(buffer))
    metrics["seam_jump"] = round(abs(pcm[0] - pcm[-len(buffer)]) / 32768.0, 8)
    return pcm, metrics


def wav_bytes(pcm: array, channels: int) -> bytes:
    output = io.BytesIO()
    with wave.open(output, "wb") as handle:
        handle.setnchannels(channels)
        handle.setsampwidth(2)
        handle.setframerate(RATE)
        handle.writeframes(pcm.tobytes())
    return output.getvalue()


def decode_wav(payload: bytes) -> tuple[array, int]:
    with wave.open(io.BytesIO(payload), "rb") as handle:
        channels = handle.getnchannels()
        pcm = array("h", handle.readframes(handle.getnframes()))
    if sys.byteorder == "big":
        pcm.byteswap()
    return pcm, channels


def render_music(name: str, bpm: int, level: int, bars: int, ending: bool) -> tuple[bytes, dict]:
    beat = 60.0 / bpm
    duration = bars * 4.0 * beat
    mix = buffer_for(duration, 2)
    seed = seed_for("music:" + name)
    lead = ("pluck", "reed", "horn", "synth")[level]
    lead_note = (62, 62, 50, 62)[level]
    pad_gain = (0.12, 0.15, 0.19, 0.23)[level]

    if ending:
        won = name == "victory"
        root = 50 if won else 38
        chord = (0, 4, 7, 12) if won else (0, 3, 7, 13)
        for index, interval in enumerate(chord):
            add_note(mix, 0.0, duration * 0.92, root + interval, "pad", pad_gain,
                     (-0.55, 0.5, -0.2, 0.25)[index], True, 0.08, 1.2)
        melody = ((0, 0, 1.5), (1.5, 4 if won else 3, 0.5), (2, 7, 1.0),
                  (3, 12 if won else 10, 1.0), (4, 7 if won else 6, 2.5))
        for at, interval, length in melody:
            add_note(mix, at * beat, length * beat, root + 12 + interval, lead, 0.34,
                     -0.12, True, 0.02, 0.35, 1.0, 0.012)
        for at in (0.0, 2.0, 4.0, 6.0):
            add_drum(mix, at * beat, 46.0 if at == 0.0 else 58.0, 0.65, 0.3,
                     seed + int(at), 0.0, True, 360.0, 0.12)
        reverb(mix, 1.25 if won else 1.0)
        pcm, metrics = normalize(mix, -18.0, -2.0, ending=True)
        return wav_bytes(pcm, 2), metrics

    for bar in range(bars):
        root = PROGRESSION[bar % len(PROGRESSION)]
        intervals = CHORDS[bar % len(CHORDS)]
        if level == 2 and bar % 4 == 3:
            intervals = (0, 1, 5, 8)
        if level == 3 and bar % 4 == 3:
            intervals = (0, 3, 6, 9)
        start = bar * 4.0 * beat
        for voice, interval in enumerate(intervals):
            add_note(mix, start, 4.35 * beat, 50 + root + interval, "pad", pad_gain,
                     (-0.62, 0.58, -0.28, 0.3)[voice], True, 0.32, 0.7)
        if level == 0:
            add_note(mix, start, 3.4 * beat, 50 + root, "pluck", 0.2, 0.32, True,
                     0.004, 0.5, 1.4)
            continue
        for at in (0.0, 2.0):
            add_note(mix, start + at * beat, 1.5 * beat, 38 + root, "synth", 0.24,
                     0.0, True, 0.01, 0.2, 1.2)
        if level == 1:
            add_drum(mix, start, 44.0, 0.5, 0.34, seed + bar * 7, 0.0, True)
            add_drum(mix, start + 2.0 * beat, 52.0, 0.38, 0.24,
                     seed + bar * 7 + 1, 0.12, True)
            for eighth in range(8):
                add_shaker(mix, start + eighth * 0.5 * beat, 0.09, 0.035,
                           seed + bar * 17 + eighth, -0.42 if eighth % 2 else 0.38, True)
        elif level == 2:
            for at, hz, gain in ((0.0, 42.0, 0.42), (1.5, 55.0, 0.22),
                                 (2.0, 46.0, 0.34), (3.5, 58.0, 0.2)):
                add_drum(mix, start + at * beat, hz, 0.48, gain,
                         seed + bar * 11 + int(at * 2), 0.0, True, 340.0, 0.16)
            for at in (0.0, 3.0, 4.0, 6.0):
                add_note(mix, start + at * beat, 0.72 * beat, 38 + root, "horn", 0.16,
                         0.0, True, 0.025, 0.18, 1.4)
        else:
            for at in (0.0, 2.0):
                add_drum(mix, start + at * beat, 40.0, 0.55, 0.44,
                         seed + bar * 13 + int(at), 0.0, True, 300.0, 0.12)
            for at in (1.0, 3.0):
                add_drum(mix, start + at * beat, 72.0, 0.3, 0.18,
                         seed + bar * 13 + int(at), 0.08, True, 900.0, 0.32)
            for sixteenth in range(16):
                add_shaker(mix, start + sixteenth * 0.25 * beat, 0.055, 0.026,
                           seed + bar * 31 + sixteenth,
                           -0.5 if sixteenth % 2 else 0.5, True)
            for eighth in range(8):
                interval = intervals[eighth % len(intervals)] + (12 if eighth % 3 == 0 else 0)
                add_note(mix, start + eighth * 0.5 * beat, 0.42 * beat,
                         50 + root + interval, "pluck", 0.11,
                         -0.55 if eighth % 2 else 0.55, True, 0.003, 0.12, 3.2)

    for phrase in range(bars // 2):
        if level == 0 and phrase % 2:
            continue
        phrase_start = phrase * 8.0 * beat
        transpose = 0
        if phrase % 4 == 2:
            transpose = -2 if level < 3 else 1
        for at, interval, length in MOTIF:
            add_note(mix, phrase_start + at * beat, length * beat,
                     lead_note + interval + transpose, lead, 0.3 if level else 0.26,
                     -0.14, True, 0.018 if level else 0.004, 0.28, 0.7,
                     0.012 if level == 1 else 0.0)
        if phrase % 2 == 1:
            answer = ((4.0, 7, 0.75), (4.75, 5, 0.75), (5.5, 3, 1.5))
            for at, interval, length in answer:
                add_note(mix, phrase_start + at * beat, length * beat,
                         lead_note + interval + transpose, lead, 0.2,
                         0.18, True, 0.02, 0.3, 0.9)

    reverb(mix, (0.55, 0.8, 1.0, 1.35)[level])
    pcm, metrics = normalize(mix, -18.0 if level == 0 else -17.0, -2.0)
    return wav_bytes(pcm, 2), metrics


def render_ambience(sound: dict) -> tuple[bytes, dict]:
    era = sound.get("era") or "stone"
    duration = float(sound["duration_s"])
    seed = seed_for("ambience:" + sound["id"])
    mix = buffer_for(duration, 1)
    root = ERA_ROOTS.get(era, 38)
    add_note(mix, 0.0, duration, root, "pad", 0.18, 0.0, True, 0.8, 0.8)
    add_note(mix, 0.0, duration, root + 7, "pad", 0.1, 0.0, True, 1.1, 1.1)
    air = filtered_noise(len(mix[0]), 260.0 if era != "futuristic" else 420.0, seed)
    for index in range(len(air)):
        t = index / RATE
        lfo = 0.62 + 0.38 * math.sin(TAU * t / 8.0) ** 2
        mix[0][index] += air[index] * 0.12 * lfo
    pcm, metrics = normalize(mix, -22.0, -8.0)
    return wav_bytes(pcm, 1), metrics


def add_ping(target: list[array], at: float, hz: float, duration: float, gain: float,
             seed: int, pan: float = 0.0) -> None:
    size = max(1, round(duration * RATE))
    sound = tone(size, hz, "bell", 0.002, min(0.12, duration / 3.0), 1.2)
    mix_at(target, sound, at, gain, pan)


def add_debris(target: list[array], duration: float, seed: int, gain: float) -> None:
    rng = random.Random(seed)
    for _ in range(max(3, round(duration * 7))):
        at = rng.uniform(0.02, max(0.03, duration * 0.72))
        length = rng.uniform(0.035, 0.13)
        size = round(length * RATE)
        sound = filtered_noise(size, rng.uniform(500.0, 1500.0), seed + _)
        env = envelope(size, 0.002, length * 0.8, 22.0)
        for index in range(size):
            sound[index] *= env[index]
        mix_at(target, sound, at, gain * rng.uniform(0.4, 1.0), rng.uniform(-0.4, 0.4))


def render_sfx(sound: dict, policy: dict) -> tuple[bytes, dict]:
    duration = float(sound["duration_s"])
    event = sound["event"]
    identifier = sound["id"]
    era = sound.get("era") or "stone"
    variant = int(sound.get("variant", 1))
    seed = seed_for("sfx:" + identifier)
    mix = buffer_for(duration, 1)
    era_shift = {"stone": 0, "classical": 1, "medieval": 2,
                 "industrial": 3, "futuristic": 4}.get(era, 0)

    if event == "combat.melee_hit":
        if "club" in identifier:
            add_drum(mix, 0.0, 92.0 + variant * 7.0, min(0.42, duration), 0.72,
                     seed, cutoff=520.0, noise_gain=0.3, drop=26.0)
            add_ping(mix, 0.0, 210.0 + variant * 24.0, min(0.32, duration), 0.22, seed + 1)
        else:
            swish = filtered_noise(round(min(0.1, duration) * RATE), 2600.0, seed)
            swish_env = envelope(len(swish), 0.004, 0.07, 12.0)
            for index in range(len(swish)):
                swish[index] *= swish_env[index]
            mix_at(mix, swish, 0.0, 0.2)
            add_drum(mix, 0.025, 138.0 + variant * 12.0, min(0.32, duration), 0.5,
                     seed + 2, cutoff=620.0, noise_gain=0.2, drop=30.0)
            add_ping(mix, 0.02, 940.0 + variant * 110.0 + era_shift * 35.0,
                     min(0.5, duration), 0.2, seed + 3, -0.12)
    elif event == "combat.blunt_hit":
        add_drum(mix, 0.0, 76.0 + variant * 6.0, min(0.5, duration), 0.78,
                 seed, cutoff=460.0, noise_gain=0.34, drop=24.0)
        add_ping(mix, 0.0, 176.0 + variant * 18.0, min(0.36, duration), 0.2, seed + 1)
    elif event == "combat.projectile_loose":
        if "energy" in identifier:
            mix_at(mix, sweep(round(min(0.42, duration) * RATE), 320.0, 1450.0,
                              release=0.16, curve=0.55), 0.0, 0.42)
            add_ping(mix, 0.0, 1200.0, min(0.3, duration), 0.12, seed + 1, 0.2)
        elif "grenade" in identifier:
            add_drum(mix, 0.0, 105.0, min(0.4, duration), 0.58,
                     seed, cutoff=700.0, noise_gain=0.24, drop=32.0)
            mix_at(mix, sweep(round(min(0.24, duration) * RATE), 240.0, 120.0,
                              release=0.12), 0.02, 0.2)
        else:
            size = round(min(0.28, duration) * RATE)
            air = filtered_noise(size, 3400.0, seed)
            env = envelope(size, 0.003, 0.2, 9.0)
            for index in range(size):
                air[index] *= env[index]
            mix_at(mix, air, 0.0, 0.26)
            add_ping(mix, 0.0, 185.0 + variant * 16.0, min(0.32, duration), 0.26, seed + 1)
    elif event == "combat.projectile_hit":
        if "energy" in identifier:
            mix_at(mix, sweep(round(min(0.5, duration) * RATE), 1350.0, 310.0,
                              release=0.24, curve=1.6), 0.0, 0.34)
            add_ping(mix, 0.0, 880.0 + variant * 90.0, min(0.42, duration), 0.16, seed + 1)
        else:
            add_drum(mix, 0.0, 165.0 + variant * 14.0, min(0.3, duration), 0.54,
                     seed, cutoff=760.0, noise_gain=0.26, drop=36.0)
            add_ping(mix, 0.0, 520.0 + variant * 45.0, min(0.24, duration), 0.12, seed + 1)
    elif event == "combat.gunshot":
        add_drum(mix, 0.0, 82.0 + variant * 5.0, min(0.5, duration), 0.76,
                 seed, cutoff=820.0, noise_gain=0.5, drop=42.0)
        size = round(min(0.16, duration) * RATE)
        body = filtered_noise(size, 1250.0, seed + 1)
        env = envelope(size, 0.001, 0.12, 18.0)
        for index in range(size):
            body[index] *= env[index]
        mix_at(mix, body, 0.0, 0.34)
        add_ping(mix, 0.0, 190.0, min(0.28, duration), 0.14, seed + 2)
    elif event == "combat.energy_weapon":
        if "charge" in identifier:
            size = len(mix[0])
            mix_at(mix, sweep(size, 150.0, 920.0, attack=0.12, release=0.3, curve=1.4),
                   0.0, 0.4)
            add_ping(mix, duration * 0.68, 1380.0, duration * 0.3, 0.16, seed + 1)
        elif "shield" in identifier:
            for index, note in enumerate((62, 69, 74)):
                add_note(mix, index * 0.035, duration * 0.88, note, "pad", 0.16,
                         (-0.4, 0.0, 0.4)[index], False, 0.03, 0.25)
        else:
            size = len(mix[0])
            mix_at(mix, sweep(size, 1650.0 if "laser" in identifier else 520.0,
                              280.0 if "laser" in identifier else 95.0,
                              release=min(0.24, duration / 3.0), curve=1.3), 0.0, 0.46)
            add_drum(mix, 0.0, 120.0, min(0.3, duration), 0.2,
                     seed + 1, cutoff=640.0, noise_gain=0.14)
    elif event == "unit.footstep":
        add_drum(mix, 0.0, 68.0 + variant * 8.0 + era_shift * 3.0,
                 min(0.28, duration), 0.5, seed, cutoff=360.0, noise_gain=0.2, drop=18.0)
    elif event == "unit.trained":
        notes = (0, 7, 12) if variant == 1 else (0, 4, 9)
        for index, interval in enumerate(notes):
            add_note(mix, index * 0.12, duration * 0.72, 62 + interval,
                     "bell" if era == "futuristic" else "horn", 0.24,
                     (-0.2, 0.0, 0.2)[index], False, 0.008, 0.28, 1.0)
    elif event == "unit.died":
        size = len(mix[0])
        mix_at(mix, sweep(size, 230.0 + variant * 18.0, 82.0, attack=0.006,
                          release=min(0.35, duration / 3.0), curve=1.8), 0.0, 0.38)
        air = filtered_noise(size, 680.0, seed + 1)
        env = envelope(size, 0.015, min(0.4, duration / 3.0), 2.2)
        for index in range(size):
            air[index] *= env[index]
        mix_at(mix, air, 0.0, 0.16)
    elif event == "base.destroyed":
        size = len(mix[0])
        add_note(mix, 0.0, duration, 38, "pad", 0.3, 0.0, False, 0.015, 0.8, 0.35)
        add_drum(mix, 0.0, 48.0, min(1.2, duration), 0.7,
                 seed, cutoff=300.0, noise_gain=0.42, drop=16.0)
        add_debris(mix, duration, seed + 1, 0.24)
    elif event == "structure.built":
        for index in range(5):
            add_ping(mix, index * 0.11, 280.0 + index * 55.0, 0.12, 0.12, seed + index,
                     -0.25 + index * 0.12)
        for index, interval in enumerate((0, 7, 12)):
            add_note(mix, 0.48 + index * 0.1, duration * 0.42, 62 + interval,
                     "bell", 0.18, 0.0, False, 0.006, 0.25, 1.2)
    elif event == "base.damage":
        add_drum(mix, 0.0, 58.0 + variant * 5.0, min(0.8, duration), 0.66,
                 seed, cutoff=420.0, noise_gain=0.36, drop=20.0)
        add_debris(mix, min(duration, 0.9), seed + 1, 0.16)
    elif event == "turret.fire":
        add_drum(mix, 0.0, 74.0 + era_shift * 6.0, min(0.42, duration), 0.58,
                 seed, cutoff=540.0, noise_gain=0.3, drop=30.0)
        mix_at(mix, sweep(round(min(0.32, duration) * RATE), 420.0, 130.0,
                          release=0.16, curve=1.4), 0.01, 0.24)
        add_ping(mix, 0.04, 320.0 + variant * 35.0, min(0.3, duration), 0.12, seed + 1)
    elif event == "structure.destroyed":
        add_note(mix, 0.0, duration, 41, "pad", 0.22, 0.0, False, 0.02, 0.7, 0.5)
        add_drum(mix, 0.0, 52.0, min(1.0, duration), 0.62,
                 seed, cutoff=340.0, noise_gain=0.4, drop=18.0)
        add_debris(mix, duration, seed + 1, 0.26)
    elif event == "economy.collect":
        add_ping(mix, 0.0, 740.0 + era_shift * 45.0, min(0.22, duration), 0.22, seed, -0.15)
        add_ping(mix, 0.09, 1110.0 + era_shift * 45.0, min(0.3, duration), 0.18, seed + 1, 0.18)
    elif event == "special.era_special":
        if era == "stone":
            for index, at in enumerate((0.0, 0.42, 0.84)):
                add_drum(mix, at, 58.0 - index * 6.0, min(0.78, duration - at), 0.72,
                         seed + index, cutoff=280.0, noise_gain=0.5, drop=22.0)
                mix_at(mix, sweep(round(min(0.34, duration - at) * RATE), 1800.0, 140.0,
                                  release=0.24, curve=1.8), at, 0.18)
            add_debris(mix, min(duration, 1.8), seed + 4, 0.12)
        elif era == "medieval":
            mix_at(mix, sweep(len(mix[0]), 180.0, 960.0, attack=0.16, release=0.65,
                              curve=1.4), 0.0, 0.36)
            for index, interval in enumerate((0, 7, 12, 19)):
                add_note(mix, 0.28 + index * 0.11, duration * 0.52, 62 + interval,
                         "bell", 0.17, -0.35 + index * 0.23, False, 0.008, 0.4, 1.1)
            add_drum(mix, duration * 0.62, 52.0, min(0.9, duration * 0.3), 0.38,
                     seed + 5, cutoff=360.0, noise_gain=0.2, drop=18.0)
        else:
            mix_at(mix, sweep(round(min(0.9, duration * 0.35) * RATE), 2400.0, 180.0,
                              release=0.3, curve=1.5), 0.0, 0.44)
            add_ping(mix, duration * 0.28, 1560.0, 0.34, 0.16, seed + 1, 0.2)
            add_drum(mix, duration * 0.36, 64.0, min(0.8, duration * 0.3), 0.5,
                     seed + 2, cutoff=520.0, noise_gain=0.24, drop=28.0)
            for index, interval in enumerate((0, 3, 7, 12)):
                add_note(mix, duration * 0.4 + index * 0.06, duration * 0.46,
                         50 + interval, "synth", 0.15, -0.3 + index * 0.2,
                         False, 0.04, 0.45, 1.6)
            add_ping(mix, duration * 0.72, 920.0, 0.24, 0.12, seed + 3, -0.2)
    elif event == "progression.era_advanced":
        for index, interval in enumerate((0, 3, 7, 10, 12, 15, 19)):
            add_note(mix, 0.25 + index * 0.32, duration * 0.32, 50 + interval,
                     "horn" if era != "futuristic" else "synth", 0.18,
                     -0.3 + index * 0.1, False, 0.02, 0.35, 0.8)
        for index, interval in enumerate((0, 7, 12, 16)):
            add_note(mix, duration * 0.62, duration * 0.34, 50 + interval,
                     "pad", 0.15, (-0.45, 0.4, -0.15, 0.2)[index], False, 0.18, 0.6)
        add_drum(mix, duration * 0.6, 44.0, min(1.1, duration * 0.3), 0.34,
                 seed + 1, cutoff=320.0, noise_gain=0.16)
    elif event.startswith("ui."):
        if event == "ui.hover":
            add_ping(mix, 0.0, 920.0 + variant * 80.0, min(0.1, duration), 0.18, seed, 0.1)
        elif event == "ui.click":
            add_drum(mix, 0.0, 240.0 + variant * 30.0, min(0.12, duration), 0.28,
                     seed, cutoff=1400.0, noise_gain=0.16, drop=18.0)
            add_ping(mix, 0.0, 660.0 + variant * 70.0, min(0.16, duration), 0.16, seed + 1)
        elif event == "ui.confirm":
            add_ping(mix, 0.0, 660.0, min(0.22, duration), 0.2, seed, -0.12)
            add_ping(mix, 0.1, 990.0, min(0.32, duration), 0.18, seed + 1, 0.12)
        elif event == "ui.back":
            add_ping(mix, 0.0, 620.0, min(0.16, duration), 0.18, seed, 0.1)
            add_ping(mix, 0.07, 410.0, min(0.22, duration), 0.16, seed + 1, -0.1)
        else:
            add_ping(mix, 0.0, 310.0, min(0.18, duration), 0.18, seed, -0.1)
            add_ping(mix, 0.11, 233.0, min(0.24, duration), 0.16, seed + 1, 0.1)
    elif event == "result.victory":
        for index, interval in enumerate((0, 4, 7, 12)):
            add_note(mix, index * 0.16, duration * 0.72, 62 + interval,
                     "horn" if index < 2 else "bell", 0.2,
                     (-0.35, 0.3, -0.15, 0.2)[index], False, 0.015, 0.6, 0.7)
        add_drum(mix, 0.0, 48.0, min(0.9, duration), 0.3,
                 seed, cutoff=340.0, noise_gain=0.14)
    elif event == "result.defeat":
        for index, interval in enumerate((0, 3, 7, 6)):
            add_note(mix, index * 0.2, duration * 0.76, 50 + interval,
                     "horn", 0.2, -0.25 + index * 0.16, False, 0.025, 0.7, 0.8)
        add_note(mix, duration * 0.45, duration * 0.5, 38, "pad", 0.18,
                 0.0, False, 0.15, 0.8)

    fade = min(round(0.06 * RATE), len(mix[0]) // 3)
    for index in range(fade):
        mix[0][len(mix[0]) - 1 - index] *= index / max(1, fade - 1)
    mode = policy.get("mode", "peak")
    target = float(policy.get("target", -6.0))
    pcm, metrics = normalize(mix, target if mode == "rms" else None,
                             float(policy.get("ceiling", -1.0)),
                             target_peak=target if mode == "peak" else None)
    return wav_bytes(pcm, 1), metrics


def update_sound(sound: dict, payload: bytes, metrics: dict) -> None:
    sound["file_bytes"] = len(payload)
    sound["sha256"] = hashlib.sha256(payload).hexdigest()
    sound["duration_s"] = metrics["duration_s"]
    sound["frames"] = metrics["frames"]
    sound["channels"] = metrics["channels"]
    sound["sample_rate"] = metrics["sample_rate"]
    sound["bit_depth"] = 16
    for key in ("peak_dbfs", "rms_dbfs", "crest_db", "dc_offset", "clipped_samples",
                "max_second_difference"):
        sound[key] = metrics[key]
    for key in ("leading_silence_ms", "trailing_silence_ms", "min_window_db",
                "window_dip_db", "lr_corr", "spectral"):
        sound.pop(key, None)
    if sound.get("loop"):
        sound["seam"] = {
            "jump": metrics["seam_jump"],
            "head_dbfs": metrics["peak_dbfs"],
            "tail_dbfs": metrics["peak_dbfs"],
        }


def json_bytes(payload: dict) -> bytes:
    return (json.dumps(payload, indent=1, ensure_ascii=False) + "\n").encode("utf-8")


def lf_normalized(payload: bytes) -> bytes:
    return payload.replace(b"\r\n", b"\n")


def generated_payload_matches(path: Path, expected: bytes) -> bool:
    actual = path.read_bytes()
    if path.suffix.lower() in TEXT_PAYLOAD_SUFFIXES:
        return lf_normalized(actual) == lf_normalized(expected)
    return actual == expected


def content_hash(manifest: dict) -> str:
    digest = hashlib.sha256()
    for sound in sorted(manifest["sounds"], key=lambda row: row["file"]):
        digest.update(sound["file"].encode("utf-8") + b"\0")
        digest.update(sound["sha256"].encode("ascii") + b"\n")
    return digest.hexdigest()


def build_sfx_sheet(manifest: dict, assets: dict[str, bytes]) -> tuple[bytes, list[dict]]:
    from phase07_audio_prepare import CUE_EVENTS

    sounds = manifest["sounds"]
    chosen: list[dict] = []
    for cue, event in CUE_EVENTS.items():
        if cue in {"music", "ambience"}:
            continue
        candidates = [sound for sound in sounds if sound["event"] == event]
        groups: dict[tuple[str, str], list[dict]] = {}
        for sound in candidates:
            game_era = ERA_TO_GAME.get(sound.get("era") or "", "any")
            key = (game_era, str(sound.get("selector_value", "")))
            groups.setdefault(key, []).append(sound)
        for (game_era, selector), takes in sorted(groups.items()):
            take = sorted(takes, key=lambda row: (int(row.get("variant", 1)), row["id"]))[0]
            chosen.append((cue, game_era, selector, take))

    pcm = array("h")
    entries = []
    gap_before = round(0.35 * RATE)
    gap_after = round(0.18 * RATE)
    for cue, game_era, selector, sound in chosen:
        payload = assets["assets/phase07/audio/" + sound["file"]]
        clip, channels = decode_wav(payload)
        pcm.extend(array("h", [0]) * (gap_before * 2))
        start = len(pcm) / (2 * RATE)
        if channels == 1:
            for sample in clip:
                pcm.extend((sample, sample))
        else:
            pcm.extend(clip)
        entries.append({
            "cue": cue,
            "event": sound["event"],
            "era": game_era,
            "selector": selector,
            "source": "assets/phase07/audio/" + sound["file"],
            "start_s": round(start, 6),
            "duration_s": sound["duration_s"],
            "peak_dbfs": sound["peak_dbfs"],
        })
        pcm.extend(array("h", [0]) * (gap_after * 2))
    metrics = pcm_metrics(pcm, 2)
    if metrics["peak_dbfs"] > -1.0:
        scale = 10.0 ** (-1.0 / 20.0) / (10.0 ** (metrics["peak_dbfs"] / 20.0))
        for index, sample in enumerate(pcm):
            pcm[index] = round(sample * scale)
        metrics = pcm_metrics(pcm, 2)
    return wav_bytes(pcm, 2), entries


def review_readme() -> bytes:
    text = """The Twelfth Age audio listening pack - issue #169

STATUS: PENDING OWNER APPROVAL. Do not merge before the owner listens and approves.

Regenerate with:
  python3 pipelines/regenerate_audio.py
Verify every generated byte with:
  python3 pipelines/regenerate_audio.py --check

Music masters:
  menu.wav
  mythic_dawn.wav
  arcane_empire.wav
  orbital.wav
  victory.wav
  defeat.wav

Effects:
  sfx_sheet.wav
  sfx_sheet.json lists the exact cue order, era, source take and start time.

report.json records duration, peak, RMS, crest, clipping and seam measurements.
All audio is original deterministic synthesis from pipelines/regenerate_audio.py.
No recordings, samples, soundfonts, third-party music, network or paid services are used.
"""
    return text.encode("utf-8")


def build_assets() -> tuple[dict[str, bytes], dict, dict]:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    assets: dict[str, bytes] = {}
    score_metrics: dict[str, dict] = {}
    for name, bpm, level, bars, ending in TRACKS:
        payload, metrics = render_music(name, bpm, level, bars, ending)
        assets[f"game/score/{name}.wav"] = payload
        score_metrics[name] = metrics
        assets[f"assets/audio_review/{SCORE_REVIEW_NAMES[name]}"] = payload

    for sound in manifest["sounds"]:
        category = sound["category"]
        if category == "music":
            source = PACK_MUSIC_SOURCES[sound["id"]]
            payload = assets[f"game/score/{source}.wav"]
            metrics = dict(score_metrics[source])
        elif category == "ambience":
            payload, metrics = render_ambience(sound)
        else:
            payload, metrics = render_sfx(sound, manifest["mix_policy"][category])
        assets["assets/phase07/audio/" + sound["file"]] = payload
        update_sound(sound, payload, metrics)

    for name, source in LEGACY_SOURCES.items():
        assets[f"assets/phase05/audio/{name}.wav"] = assets["assets/phase07/audio/" + source]

    manifest["version"] = "2.0.0"
    manifest["title"] = "The Twelfth Age - Rebuilt Original Audio"
    manifest["about"] = (
        "Original deterministic audio rebuilt in this repository by "
        "pipelines/regenerate_audio.py from seeded oscillators, envelopes and filtered noise. "
        "No recordings, samples, soundfonts, third-party music, model weights or network."
    )
    manifest["determinism"] = (
        "seed = first eight bytes of SHA-256('age-evolution-169/' + stable asset id); "
        "Python standard-library arithmetic only; no clock or OS randomness"
    )
    manifest["channel_policy"] = "mono effects and ambience; stereo music"
    manifest["content_hash"] = content_hash(manifest)
    assets["assets/phase07/audio/SOUND_MANIFEST.json"] = json_bytes(manifest)

    sheet, sheet_entries = build_sfx_sheet(manifest, assets)
    assets["assets/audio_review/sfx_sheet.wav"] = sheet
    assets["assets/audio_review/sfx_sheet.json"] = json_bytes({
        "status": "PENDING_OWNER_APPROVAL",
        "sample_rate": RATE,
        "channels": 2,
        "entries": sheet_entries,
    })
    assets["assets/audio_review/README.txt"] = review_readme()

    pack_metrics = [sound for sound in manifest["sounds"]]
    report = {
        "status": "PENDING_OWNER_APPROVAL",
        "generator": "pipelines/regenerate_audio.py",
        "seed_rule": manifest["determinism"],
        "sample_rate": RATE,
        "format": "RIFF/WAVE PCM 16-bit little-endian",
        "music_default": "enabled in game/scripts/audio_director.gd",
        "score": {
            name: {
                **metrics,
                "game_file": f"game/score/{name}.wav",
                "listening_file": f"assets/audio_review/{SCORE_REVIEW_NAMES[name]}",
            }
            for name, metrics in score_metrics.items()
        },
        "pack": {
            "files": len(pack_metrics),
            "seconds": round(sum(sound["duration_s"] for sound in pack_metrics), 3),
            "peak_dbfs_max": max(sound["peak_dbfs"] for sound in pack_metrics),
            "rms_dbfs_min": min(sound["rms_dbfs"] for sound in pack_metrics),
            "rms_dbfs_max": max(sound["rms_dbfs"] for sound in pack_metrics),
            "clipped_samples": sum(sound["clipped_samples"] for sound in pack_metrics),
            "content_hash": manifest["content_hash"],
        },
        "listening": {
            "sfx_sheet": "assets/audio_review/sfx_sheet.wav",
            "sfx_sheet_index": "assets/audio_review/sfx_sheet.json",
            "sfx_sheet_entries": len(sheet_entries),
            "sfx_sheet_peak_dbfs": pcm_metrics(*decode_wav(sheet))["peak_dbfs"],
        },
    }
    report["checks"] = {
        "no_clipping": report["pack"]["clipped_samples"] == 0
                       and report["listening"]["sfx_sheet_peak_dbfs"] <= -1.0,
        "music_peaks_have_headroom": all(row["peak_dbfs"] <= -2.0
                                         for row in report["score"].values()),
        "loop_seams_are_quiet": all(row["seam_jump"] < 0.02
                                    for row in report["score"].values() if row["duration_s"] > 30.0),
    }
    assets["assets/audio_review/report.json"] = json_bytes(report)
    return assets, manifest, report


def write_assets(assets: dict[str, bytes]) -> None:
    for relative, payload in assets.items():
        path = ROOT / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(payload)


def check_assets(assets: dict[str, bytes]) -> int:
    problems = []
    for relative, payload in assets.items():
        path = ROOT / relative
        if not path.is_file():
            problems.append(f"missing: {relative}")
        elif not generated_payload_matches(path, payload):
            problems.append(f"stale: {relative}")
    for problem in problems[:30]:
        print(problem, file=sys.stderr)
    if problems:
        print(f"{len(problems)} generated audio file(s) differ", file=sys.stderr)
        return 1
    print(f"PASS {len(assets)} generated audio files match the deterministic render")
    return 0


def run_pipeline() -> int:
    prepare = subprocess.run(
        [sys.executable, str(ROOT / "pipelines" / "phase07_audio_prepare.py")], cwd=ROOT
    )
    if prepare.returncode:
        return prepare.returncode
    print("run scripts/sync_game_assets.py --no-import to copy staged audio into game/")
    return 0


def regenerate_legacy() -> int:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    by_file = {sound["file"]: sound for sound in manifest["sounds"]}
    for name, source in LEGACY_SOURCES.items():
        sound = by_file[source]
        path = LEGACY_DIR / f"{name}.wav"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes((PACK_DIR / source).read_bytes())
        print(f"{name:18s} {sound['duration_s']:5.2f} s  {path.stat().st_size // 1024:4d} KiB")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="render and compare without writing")
    parser.add_argument("--legacy-only", action="store_true", help="refresh the Phase 05 fallbacks")
    args = parser.parse_args(argv)
    if args.legacy_only:
        return regenerate_legacy()
    assets, _manifest, report = build_assets()
    if args.check:
        return check_assets(assets)
    write_assets(assets)
    print(f"wrote {len(assets)} files; pack peak {report['pack']['peak_dbfs_max']:.2f} dBFS; "
          f"clipped samples {report['pack']['clipped_samples']}")
    return run_pipeline()


if __name__ == "__main__":
    raise SystemExit(main())
