"""First Fire. Render the original stereo score using only Python's standard library."""

import random
import wave
from array import array
from functools import lru_cache
from math import exp, sin, tanh, tau
from pathlib import Path
from sys import byteorder

RATE = 24000
OUT = Path(__file__).resolve().parents[1] / "game/score"
# Eighth-note position, semitones above D, length in eighths.
CALL = [(0, 0, 2), (3, 7, 1), (4, 10, 2), (6, 9, 1), (7, 5, 3)]
ANSWER = [(11, 3, 1), (12, 5, 1), (14, 0, 2)]
TURN = [(10, 12, 2), (13, 10, 1), (14, 7, 2)]


@lru_cache(maxsize=128)
def voice(kind, note, frames):
    noise = random.Random(note)
    hz = 440 * 2 ** ((note - 69) / 12)
    attack = {"pad": .45, "reed": .04, "horn": .06}.get(kind, .003)
    samples = array("f")
    for i in range(frames):
        t = i / RATE
        p = tau * hz * t
        u = i / frames
        env = min(1, t / attack, (1 - u) * 5)
        if kind == "skin":
            q = p + 14 * (1 - exp(-32 * t))
            y = (sin(q) + .36 * sin(1.59 * q) + noise.uniform(-.4, .4) * exp(-80*t)) * exp(-8*t)
        elif kind == "sand":
            y = noise.uniform(-1, 1) * exp(-38*t)
        elif kind == "pad":
            y = sum(sin(p * detune) for detune in (.994, 1, 1.006)) / 3
            y += .23 * sin(2.003*p) + .12 * sin(3*p)
            env *= sin(u * tau / 2)
        elif kind == "pluck":
            y = (sin(p) + .45*sin(2*p) + .28*sin(4.01*p)) * exp(-5*u)
        elif kind == "reed":
            q = p + .09*sin(32*t) + .7*exp(-45*t)
            y = sin(q) + .21*sin(2*q) + .11*sin(3*q) + noise.uniform(-.04, .04)
        else:
            q = p + .17*sin(27*t)
            y = tanh(1.5*sin(q) + .55*sin(2*q) + .28*sin(3*q))
            if kind == "synth":
                y = .55*y + .45*sin(1.009*p + 1.4*exp(-6*t)*sin(2*p))
        samples.append(y * env)
    return samples


def render(name, bpm, level):
    ending = name in ("victory", "defeat")
    step = RATE * 30 / bpm
    size = round(step * (16 if ending else 64))
    mix = [array("f", [0]) * size for _ in range(2)]

    def hit(at, kind, note, length, gain, pan=0):
        start = round(step * at)
        sound = voice(kind, note, round(step * length))
        for channel, scale in zip(mix, (1-pan, 1+pan)):
            for i, sample in enumerate(sound, start):
                channel[i % size] += sample * gain * scale

    if ending:
        won = name == "victory"
        for at, pitch, length in CALL[:4] + [(7, 12 if won else -12, 7)]:
            hit(at, "horn", 62 + pitch, length, .47)
        for interval in (0, 7, 16 if won else 3):
            hit(6, "pad", 50 + interval if won else 38 + interval, 9, .48)
        hit(7, "skin", 35, 3, .9)
    else:
        lead = ("pluck", "reed", "horn", "synth")[level]
        for phrase in range(4):
            for at, pitch, duration in CALL + (TURN if phrase in (1, 2) else ANSWER):
                if phrase == 2 and at == 4:
                    pitch = 13 if level == 3 else 12
                hit(16*phrase + at, lead, (74, 74, 62, 62)[level] + pitch,
                    duration * (1.7 if not level else .96), .42, -.14)
        roots = [0, 0, -4, -2, 0, 3, -4, 1 if level == 3 else -2]
        for bar, root in enumerate(roots):
            b = bar * 8
            for interval, pan in [(0, -.38), (7, .38)]:
                hit(b, "pad", 50 + root + interval, 11, (.29, .12, .24, .45)[level], pan)
            if not level:
                hit(b, "pluck", 50 + root, 6, .35, .35)
                continue
            for at in (0, 3, 6):
                hit(b+at, "skin", 35 if at == 0 else 42, 2, .88 if at == 0 else .55)
            for at in (2, 5, 7):
                hit(b+at, "skin", 54, 1, .24, .4)
            for at in range(8):
                hit(b+at, "sand", 70+at, .6, .14 if at % 2 else .06, -.46)
            if level >= 2:
                for at in (0, 3, 4, 6):
                    hit(b+at, "horn", 38 + root, .85, .27 if level == 2 else .39)
                hit(b+4, "skin", 31, 2, .72)
            if level == 3:
                for at in range(16):
                    pitch = (0, 7, 14, 7, 12, 7, 15, 7)[at % 8]
                    hit(b+at/2, "pluck", 50+root+pitch, .88, .18, .45*(-1)**at)
    # Circular stereo reflections preserve releases over the downbeat.
    for side, channel in enumerate(mix):
        dry = channel[:]
        for delay, gain in [(0.113, .13), (.207, .1), (.351, .09), (.527, .055), (.811, .04)]:
            offset = round(RATE * (delay + side*.013))
            for i in range(size):
                channel[i] += dry[i-offset] * gain * (1.8 if level == 3 else 1)
    peak = max(max(map(abs, channel)) for channel in mix)
    pcm = array("h")
    for i, pair in enumerate(zip(*mix)):
        fade = min(1, i/240, (size-i-1)/RATE) if ending else 1
        pcm.extend(round(28000 * fade * tanh(1.45*x/peak)) for x in pair)
    if byteorder == "big":
        pcm.byteswap()
    with wave.open(str(OUT / (name + ".wav")), "wb") as file:
        file.setparams((2, 2, RATE, 0, "NONE", "NONE"))
        file.writeframes(pcm)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    for track in [("menu", 80, 0), ("dawn", 108, 1), ("empire", 120, 2),
                  ("orbit", 132, 3), ("victory", 128, 2), ("defeat", 88, 2)]:
        render(*track)
