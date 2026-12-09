#!/usr/bin/env python3
"""Phase 05 audio - the soundscape, synthesised here rather than downloaded.

Every cue is generated from oscillators and shaped noise with numpy, written as 16-bit mono
WAV at 44.1 kHz. Nothing is sampled, bought, streamed or licensed from a third party, so the
provenance of every sound in the pack is this file. That is the reason it is synthesised at
all: a prototype that ships a coherent soundscape must not quietly acquire one.

The cues are deliberately short and dry. A hit is a transient with a body, not a movie
explosion; the ambience is a filtered noise bed that loops without a click.

Output goes to `assets/phase05/audio/` and enters the project through
`scripts/sync_game_assets.py` like every other asset.

Usage:
  tools/venv/Scripts/python.exe pipelines/phase05_audio.py
"""
from __future__ import annotations

import math
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets" / "phase05" / "audio"
RATE = 44100
RNG = np.random.default_rng(20261209)


def write(name: str, samples: np.ndarray) -> Path:
    data = np.clip(samples, -1.0, 1.0)
    pcm = (data * 32767.0).astype("<i2")
    path = OUT / f"{name}.wav"
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(RATE)
        handle.writeframes(pcm.tobytes())
    return path


def env(length: int, attack: float, decay: float, curve: float = 2.0) -> np.ndarray:
    """Attack-then-decay envelope, both in seconds, never reaching zero mid-cue."""
    t = np.arange(length) / RATE
    rise = np.clip(t / max(attack, 1e-4), 0.0, 1.0)
    fall = np.clip(1.0 - (t - attack) / max(decay, 1e-4), 0.0, 1.0) ** curve
    return rise * fall


def noise(length: int) -> np.ndarray:
    return RNG.standard_normal(length)


def lowpass(signal: np.ndarray, cutoff: float) -> np.ndarray:
    """One-pole low pass: enough shaping for a thud or a wind bed, no scipy needed."""
    alpha = math.exp(-2.0 * math.pi * cutoff / RATE)
    out = np.empty_like(signal)
    previous = 0.0
    for index, value in enumerate(signal):
        previous = (1.0 - alpha) * value + alpha * previous
        out[index] = previous
    return out


def highpass(signal: np.ndarray, cutoff: float) -> np.ndarray:
    return signal - lowpass(signal, cutoff)


def seconds(value: float) -> int:
    return int(RATE * value)


def click() -> np.ndarray:
    length = seconds(0.09)
    body = np.sin(2.0 * math.pi * 880.0 * np.arange(length) / RATE)
    return (body * 0.5 + noise(length) * 0.12) * env(length, 0.002, 0.085, 3.0)


def melee() -> np.ndarray:
    length = seconds(0.22)
    thump = np.sin(2.0 * math.pi * 120.0 * np.arange(length) / RATE)
    crack = highpass(noise(length), 1800.0)
    return (thump * 0.65 + crack * 0.45) * env(length, 0.003, 0.20, 2.6)


def ranged() -> np.ndarray:
    length = seconds(0.30)
    t = np.arange(length) / RATE
    sweep = np.sin(2.0 * math.pi * (1400.0 * np.exp(-9.0 * t) + 220.0) * t)
    air = highpass(noise(length), 2600.0)
    return (sweep * 0.4 + air * 0.35) * env(length, 0.004, 0.27, 2.2)


def structure_hit() -> np.ndarray:
    length = seconds(0.42)
    t = np.arange(length) / RATE
    low = np.sin(2.0 * math.pi * 74.0 * t) + 0.5 * np.sin(2.0 * math.pi * 51.0 * t)
    rubble = lowpass(noise(length), 900.0)
    return (low * 0.55 + rubble * 0.5) * env(length, 0.004, 0.39, 2.4)


def recruit() -> np.ndarray:
    length = seconds(0.45)
    t = np.arange(length) / RATE
    notes = (392.0, 523.25, 659.25)
    signal = np.zeros(length)
    for index, frequency in enumerate(notes):
        start = int(index * 0.07 * RATE)
        tail = length - start
        tone = np.sin(2.0 * math.pi * frequency * np.arange(tail) / RATE)
        tone += 0.35 * np.sin(2.0 * math.pi * frequency * 2.0 * np.arange(tail) / RATE)
        signal[start:] += tone * env(tail, 0.006, 0.30, 2.0)
    return signal * 0.4


def era_advance() -> np.ndarray:
    length = seconds(1.30)
    t = np.arange(length) / RATE
    # A low swell under a rising fourth: the same shape for every era, so the cue is
    # information rather than decoration.
    swell = np.sin(2.0 * math.pi * 98.0 * t) * env(length, 0.35, 0.9, 1.6)
    horn = np.sin(2.0 * math.pi * 196.0 * t + 0.4 * np.sin(2.0 * math.pi * 5.0 * t))
    horn += 0.5 * np.sin(2.0 * math.pi * 261.63 * t)
    horn *= np.clip((t - 0.25) / 0.2, 0.0, 1.0) * np.clip(1.0 - (t - 0.45) / 0.8, 0.0, 1.0)
    return (swell * 0.45 + horn * 0.4)


def victory() -> np.ndarray:
    length = seconds(2.0)
    chords = ((261.63, 329.63, 392.0), (349.23, 440.0, 523.25), (523.25, 659.25, 783.99))
    signal = np.zeros(length)
    for index, chord in enumerate(chords):
        start = int(index * 0.34 * RATE)
        tail = length - start
        t = np.arange(tail) / RATE
        block = np.zeros(tail)
        for frequency in chord:
            block += np.sin(2.0 * math.pi * frequency * t)
            block += 0.3 * np.sin(2.0 * math.pi * frequency * 2.0 * t)
        block *= env(tail, 0.02, 1.1, 1.8)
        signal[start:] += block / len(chord)
    return signal * 0.45


def defeat() -> np.ndarray:
    length = seconds(1.9)
    t = np.arange(length) / RATE
    signal = np.zeros(length)
    for index, frequency in enumerate((196.0, 174.61, 146.83, 110.0)):
        start = int(index * 0.30 * RATE)
        tail = length - start
        local = np.arange(tail) / RATE
        tone = np.sin(2.0 * math.pi * frequency * local)
        tone += 0.4 * np.sin(2.0 * math.pi * frequency * 0.5 * local)
        signal[start:] += tone * env(tail, 0.03, 0.75, 2.2)
    return signal * 0.4


def ambience() -> np.ndarray:
    """A seamless wind bed: shaved noise, cross-faded at the loop point."""
    length = seconds(6.0)
    bed = lowpass(noise(length), 420.0)
    bed += 0.35 * lowpass(noise(length), 90.0)
    # Slow swell so silence never sits flat.
    t = np.arange(length) / RATE
    bed *= 0.55 + 0.45 * (0.5 + 0.5 * np.sin(2.0 * math.pi * t / 6.0))
    # Cross-fade the last 0.4 s into the first, so looping has no click.
    fade = seconds(0.4)
    ramp = np.linspace(0.0, 1.0, fade)
    bed[:fade] = bed[:fade] * ramp + bed[-fade:] * (1.0 - ramp)
    bed = bed[:-fade]
    return bed / (np.abs(bed).max() + 1e-9) * 0.55


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    cues = {
        "ui_click": click(),
        "melee_impact": melee(),
        "ranged_shot": ranged(),
        "structure_impact": structure_hit(),
        "recruit": recruit(),
        "era_advance": era_advance(),
        "victory": victory(),
        "defeat": defeat(),
        "ambience": ambience(),
    }
    total = 0.0
    for name, samples in cues.items():
        path = write(name, samples)
        duration = len(samples) / RATE
        total += duration
        print(f"{name:18s} {duration:5.2f} s  {path.stat().st_size // 1024:4d} KiB")
    print(f"\n{len(cues)} cues, {total:.1f} s, synthesised at {RATE} Hz mono 16-bit")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
