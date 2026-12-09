"""Original background music and environmental ambience, generated per era.

The music is not a sample and not a cover: each era gets its own mode, tempo,
chord loop, instrument set and rhythmic feel, and the notes are synthesised
sample by sample.  Loops are seamless by construction:

* the loop is an exact whole number of bars,
* notes and reverb tails that run past the loop point are folded back onto the
  start (``dsp.wrap_tail``),
* every slow modulation in the ambience completes a whole number of cycles in
  the loop, so the modulation itself has no seam.

The result is a loop whose last sample flows into its first with no click and
no gap - which the quality gate then verifies independently.
"""

from __future__ import annotations

import math
from array import array

from . import dsp
from .dsp import SR, TAU
from .voices import Era


def _hz(midi: float) -> float:
    return 440.0 * 2.0 ** ((midi - 69.0) / 12.0)


def _place_m(out: array, src, t: float, gain: float = 1.0,
             pan: float = 0.0) -> None:
    """Place a mono source into a mono buffer (pan is accepted and ignored)."""
    dsp.add(out, src, int(t * SR), gain)


def _place(block, src, t: float, gain: float = 1.0, pan: float = 0.0) -> None:
    if pan <= -0.999:
        gl, gr = 1.0, 0.0
    elif pan >= 0.999:
        gl, gr = 0.0, 1.0
    else:
        ang = (pan + 1.0) * 0.25 * math.pi
        gl = math.cos(ang)
        gr = math.sin(ang)
    dsp.add(block[0], src, int(t * SR), gain * gl)
    dsp.add(block[1], src, int(t * SR), gain * gr)


def _send(mono_bus: array, src, t: float, gain: float) -> None:
    dsp.add(mono_bus, src, int(t * SR), gain)


# --------------------------------------------------------------------------
# Instruments
# --------------------------------------------------------------------------


def _env(n: int, attack: float, release: float, curve: float = 1.0) -> array:
    e = dsp.zeros(n)
    a = max(1, int(attack * SR))
    r = max(1, int(release * SR))
    for i in range(n):
        if i < a:
            v = i / a
        elif i > n - r:
            v = max(0.0, (n - i) / r)
        else:
            v = 1.0
        e[i] = v ** curve
    return e


def pluck(freq: float, dur: float, rng: dsp.Rng, decay: float = 0.996,
          bright: float = 0.55) -> array:
    n = dsp.n_samples(dur)
    v = dsp.karplus_strong(n, freq, rng, decay=decay, brightness=bright)
    e = _env(n, 0.001, min(0.18, dur * 0.5))
    for i in range(n):
        v[i] *= e[i]
    dsp.biquad(v, "hp", 90.0, 0.7)
    return v


def bell(freq: float, dur: float, rng: dsp.Rng, amp: float = 1.0) -> array:
    n = dsp.n_samples(dur)
    modes = ((freq, 0.55, 0.6), (freq * 2.01, 0.40, 0.28),
             (freq * 3.02, 0.28, 0.16), (freq * 4.17, 0.18, 0.09),
             (freq * 5.43, 0.12, 0.05))
    v = dsp.modal(n, modes, rng, detune=0.002)
    e = _env(n, 0.002, min(0.4, dur * 0.5))
    for i in range(n):
        v[i] *= e[i] * amp
    return v


def flute(freq: float, dur: float, rng: dsp.Rng, breath: float = 0.18,
          vibrato: float = 0.006) -> array:
    n = dsp.n_samples(dur)
    tone = dsp.sine(n, lambda t: freq * (1.0 + vibrato * math.sin(
        TAU * 5.2 * t) * min(1.0, t / 0.25)))
    v = dsp.zeros(n)
    dsp.add(v, tone, 0, 0.9)
    dsp.add(v, dsp.sine(n, freq * 2.0, amp=0.10))
    dsp.add(v, dsp.sine(n, freq * 3.0, amp=0.04))
    br = dsp.pink(n, rng)
    dsp.biquad(br, "bp", min(6000.0, freq * 6.0 + 900.0), 1.2)
    for i in range(n):
        br[i] *= breath
    dsp.add(v, br)
    e = _env(n, min(0.09, dur * 0.25), min(0.16, dur * 0.35), 0.8)
    for i in range(n):
        v[i] *= e[i]
    return v


def pad(freq: float, dur: float, rng: dsp.Rng, cutoff: float = 1400.0,
        detune: float = 0.006) -> array:
    n = dsp.n_samples(dur)
    v = dsp.zeros(n)
    for d in (-detune, 0.0, detune):
        s = dsp.saw(n, freq * (1.0 + d), amp=0.33)
        dsp.add(v, s)
    dsp.biquad(v, "lp", cutoff, 0.8)
    e = _env(n, min(0.8, dur * 0.3), min(1.0, dur * 0.4), 1.2)
    for i in range(n):
        v[i] *= e[i]
    return v


def bass(freq: float, dur: float, rng: dsp.Rng, kind: str = "round") -> array:
    n = dsp.n_samples(dur)
    v = dsp.sine(n, freq, amp=0.75)
    dsp.add(v, dsp.sine(n, freq * 2.0, amp=0.12))
    if kind == "grit":
        s = dsp.saw(n, freq, amp=0.30)
        dsp.biquad(s, "lp", 260.0, 0.9)
        dsp.add(v, s)
    elif kind == "pulse":
        s = dsp.square(n, freq, amp=0.22, width=0.3)
        dsp.biquad(s, "lp", 320.0, 0.9)
        dsp.add(v, s)
    e = dsp.perc_env(n, 0.006, max(0.05, dur * 0.55))
    for i in range(n):
        v[i] *= e[i]
    dsp.soft_saturate(v, 1.3, makeup=0.95)
    return v


def brass(freq: float, dur: float, rng: dsp.Rng) -> array:
    n = dsp.n_samples(dur)
    v = dsp.saw(n, freq, amp=0.45)
    dsp.add(v, dsp.saw(n, freq * 1.004, amp=0.30))
    dsp.add(v, dsp.saw(n, freq * 0.5, amp=0.18))
    dsp.biquad(v, "lp", 2400.0, 0.8)
    dsp.biquad(v, "peak", 900.0, 1.0, 3.0)
    e = _env(n, min(0.08, dur * 0.2), min(0.3, dur * 0.3), 1.0)
    for i in range(n):
        v[i] *= e[i]
    return v


def synth_lead(freq: float, dur: float, rng: dsp.Rng, bright: float = 1.0) -> array:
    n = dsp.n_samples(dur)
    v = dsp.square(n, freq, amp=0.30, width=0.42)
    dsp.add(v, dsp.saw(n, freq * 1.003, amp=0.22))
    dsp.add(v, dsp.sine(n, freq * 2.0, amp=0.10))
    dsp.biquad(v, "lp", 2600.0 * bright, 1.0)
    e = dsp.adsr(n, 0.006, min(0.12, dur * 0.3), 0.55,
                 min(0.2, dur * 0.4))
    for i in range(n):
        v[i] *= e[i]
    return v


# --------------------------------------------------------------------------
# Percussion
# --------------------------------------------------------------------------


def kick(rng: dsp.Rng, weight: float = 1.0) -> array:
    n = dsp.n_samples(0.34)
    v = dsp.sine_sweep(n, 150.0 * weight, 44.0, amp=1.0)
    e = dsp.perc_env(n, 0.002, 0.055)
    for i in range(n):
        v[i] *= e[i]
    click = dsp.noise_burst(int(0.012 * SR), rng, 0.0002, 0.002,
                            hp=1800.0, lp=9000.0)
    dsp.add(v, click, 0, 0.25)
    dsp.soft_saturate(v, 1.6, makeup=0.92)
    return v


def frame_drum(rng: dsp.Rng, tone: float = 1.0) -> array:
    n = dsp.n_samples(0.28)
    v = dsp.modal(n, ((112.0 * tone, 0.085, 0.8), (196.0 * tone, 0.05, 0.5),
                      (317.0 * tone, 0.03, 0.25)), rng, detune=0.01)
    skin = dsp.noise_burst(n, rng, 0.0008, 0.012, lp=1800.0, hp=180.0,
                           color="pink")
    dsp.add(v, skin, 0, 0.45)
    return v


def taiko(rng: dsp.Rng) -> array:
    n = dsp.n_samples(0.55)
    v = dsp.sine_sweep(n, 110.0, 52.0, amp=0.9)
    e = dsp.perc_env(n, 0.003, 0.10)
    for i in range(n):
        v[i] *= e[i]
    skin = dsp.noise_burst(n, rng, 0.001, 0.02, lp=1200.0, hp=90.0,
                           color="brown")
    dsp.add(v, skin, 0, 0.5)
    dsp.soft_saturate(v, 1.5, makeup=0.94)
    return v


def snare(rng: dsp.Rng, bright: float = 1.0) -> array:
    n = dsp.n_samples(0.22)
    v = dsp.noise_burst(n, rng, 0.0004, 0.030, hp=1400.0 * bright,
                        lp=9000.0)
    tone = dsp.modal(n, ((186.0, 0.035, 0.5), (279.0, 0.025, 0.3)),
                     rng, detune=0.01)
    dsp.add(v, tone, 0, 0.5)
    dsp.soft_saturate(v, 1.4, makeup=0.95)
    return v


def hat(rng: dsp.Rng, open_: bool = False) -> array:
    n = dsp.n_samples(0.16 if open_ else 0.07)
    v = dsp.noise_burst(n, rng, 0.0002, 0.030 if open_ else 0.008,
                        hp=7000.0, lp=16000.0)
    return v


def shaker(rng: dsp.Rng) -> array:
    n = dsp.n_samples(0.13)
    v = dsp.noise_burst(n, rng, 0.006, 0.024, hp=4200.0, lp=13000.0)
    return v


def tambourine(rng: dsp.Rng) -> array:
    n = dsp.n_samples(0.30)
    v = dsp.noise_burst(n, rng, 0.002, 0.045, hp=5000.0, lp=14000.0)
    jingle = dsp.modal(n, ((2650.0, 0.06, 0.25), (3980.0, 0.04, 0.15),
                           (5210.0, 0.025, 0.08)), rng, detune=0.008)
    dsp.add(v, jingle, 0, 0.6)
    return v


def anvil(rng: dsp.Rng, freq: float = 1180.0) -> array:
    n = dsp.n_samples(0.5)
    v = dsp.modal(n, ((freq, 0.16, 0.5), (freq * 2.31, 0.11, 0.3),
                      (freq * 3.77, 0.07, 0.18), (freq * 5.1, 0.04, 0.1)),
                  rng, detune=0.004)
    hit = dsp.noise_burst(int(0.02 * SR), rng, 0.0002, 0.0025,
                          hp=2000.0, lp=10000.0)
    dsp.add(v, hit, 0, 0.3)
    return v


def steam(rng: dsp.Rng, dur: float = 0.7) -> array:
    n = dsp.n_samples(dur)
    src = dsp.pink(n, rng)
    v = dsp.svf_sweep(src, 1200.0, 4200.0, q=0.8, mode="bp")
    e = dsp.adsr(n, 0.03, 0.15, 0.45, 0.4)
    for i in range(n):
        v[i] *= e[i]
    return v


def glitch_tick(rng: dsp.Rng) -> array:
    n = dsp.n_samples(0.09)
    v = dsp.square(n, lambda t: 2400.0 * (0.2 ** (t / 0.09)), amp=0.3)
    e = dsp.perc_env(n, 0.0004, 0.008)
    for i in range(n):
        v[i] *= e[i]
    nz = dsp.noise_burst(n, rng, 0.0002, 0.004, hp=4000.0, lp=15000.0)
    dsp.add(v, nz, 0, 0.5)
    return v


# --------------------------------------------------------------------------
# Music
# --------------------------------------------------------------------------


class MusicSpec:
    __slots__ = ("era", "bpm", "bars", "root_midi", "scale", "prog",
                 "drums", "bass_kind", "lead", "pad_on", "arp")

    def __init__(self, era, bpm, bars, root_midi, scale, prog, drums,
                 bass_kind, lead, pad_on, arp):
        self.era = era
        self.bpm = bpm
        self.bars = bars
        self.root_midi = root_midi
        self.scale = scale
        self.prog = prog
        self.drums = drums
        self.bass_kind = bass_kind
        self.lead = lead
        self.pad_on = pad_on
        self.arp = arp


MUSIC_SPECS = {
    "stone": MusicSpec(
        era="stone", bpm=80, bars=8, root_midi=50,
        scale=(0, 3, 5, 7, 10),                 # minor pentatonic on D
        prog=(0, 0, 5, 3),
        drums="frame", bass_kind="drone", lead="flute", pad_on=True, arp=False),
    "classical": MusicSpec(
        era="classical", bpm=88, bars=8, root_midi=50,
        scale=(0, 2, 3, 5, 7, 9, 10),           # D dorian
        prog=(0, 5, 3, 10),
        drums="hand", bass_kind="round", lead="flute", pad_on=False, arp=True),
    "medieval": MusicSpec(
        era="medieval", bpm=96, bars=8, root_midi=45,
        scale=(0, 2, 3, 5, 7, 8, 10),           # A aeolian
        prog=(0, 8, 3, 10),
        drums="tambourine", bass_kind="round", lead="recorder", pad_on=True,
        arp=True),
    "industrial": MusicSpec(
        era="industrial", bpm=104, bars=12, root_midi=45,
        scale=(0, 2, 3, 5, 7, 8, 11),           # A harmonic minor
        prog=(0, 5, 8, 7),
        drums="march", bass_kind="grit", lead="brass", pad_on=False, arp=False),
    "futuristic": MusicSpec(
        era="futuristic", bpm=112, bars=12, root_midi=40,
        scale=(0, 1, 3, 5, 7, 8, 10),           # E phrygian
        prog=(0, 1, 5, 7),
        drums="glitch", bass_kind="pulse", lead="synth", pad_on=True,
        arp=True),
}

# Melodic contour in scale degrees; mapped through each chord root so the
# line stays consonant without hand-writing 40 bars of notation.
CONTOURS = {
    "stone": (5, 3, 2, 4, 3, 1, 2, 0),
    "classical": (4, 2, 3, 1, 3, 5, 4, 2),
    "medieval": (2, 4, 3, 5, 4, 2, 6, 4),
    "industrial": (0, 2, 4, 3, 1, 3, 5, 4),
    "futuristic": (0, 3, 2, 5, 4, 2, 1, 4),
}

# (beat_offset_in_bar, duration_in_beats)
RHYTHMS = {
    "stone": ((0.0, 1.5), (2.0, 1.0), (3.0, 0.9)),
    "classical": ((0.0, 0.9), (1.0, 0.9), (2.0, 1.4), (3.5, 0.45)),
    "medieval": ((0.0, 0.45), (0.5, 0.45), (1.5, 0.9), (2.5, 0.45),
                 (3.0, 0.9)),
    "industrial": ((0.0, 0.9), (1.0, 0.45), (1.5, 0.45), (2.5, 0.9),
                   (3.5, 0.45)),
    "futuristic": ((0.0, 0.45), (0.5, 0.45), (1.0, 0.9), (2.0, 0.45),
                   (2.5, 0.9), (3.5, 0.45)),
}


def _degree_hz(root_hz: float, scale, degree: int, chord: int) -> float:
    """Map a scale degree onto the current chord's root, wrapping octaves."""
    steps = degree
    octave, idx = divmod(steps, len(scale))
    semis = scale[idx] + octave * 12
    return root_hz * 2.0 ** ((chord + semis) / 12.0)


def music_loop(era: Era) -> list:
    spec = MUSIC_SPECS[era.id]
    beat = 60.0 / spec.bpm
    bar = 4.0 * beat
    loop_len = spec.bars * bar
    n_loop = dsp.n_samples(loop_len)
    tail = dsp.n_samples(3.0)
    block = [dsp.zeros(n_loop + tail), dsp.zeros(n_loop + tail)]
    send = dsp.zeros(n_loop + tail)

    rng = dsp.Rng(dsp.seed_from("music", era.id, "v1"))
    root_hz = _hz(spec.root_midi)
    chord_count = 4
    bars_per_chord = spec.bars // chord_count
    chord_dur = bars_per_chord * bar

    def chord_at(t: float) -> int:
        return spec.prog[min(chord_count - 1, int(t / chord_dur))]

    # ---------------------------------------------------------------- pad
    if spec.pad_on:
        for c in range(chord_count):
            off = spec.prog[c]
            start = c * chord_dur
            dur = chord_dur + 0.6
            for mult, gain, pan in ((1.0, 0.22, -0.25), (1.5, 0.16, 0.25)):
                v = pad(root_hz * mult * 2.0 ** (off / 12.0), dur, rng,
                        cutoff=900.0 + 260.0 * era.index)
                _place(block, v, start, gain, pan)
                _send(send, v, start, gain * 0.5)

    # --------------------------------------------------------------- bass
    if spec.bass_kind == "drone":
        for c in range(chord_count):
            off = spec.prog[c]
            f = root_hz * 2.0 ** ((off - 24) / 12.0)
            v = bass(f, chord_dur * 0.98, rng, "round")
            for i in range(len(v)):
                v[i] *= 1.0 - 0.15 * (i / len(v))
            _place(block, v, c * chord_dur, 0.55)
    else:
        for b in range(spec.bars):
            t0 = b * bar
            chord = chord_at(t0 + 1e-6)
            f = root_hz * 2.0 ** ((chord - 24) / 12.0)
            if spec.bass_kind == "grit":
                steps = ((0.0, 0.9), (1.5, 0.4), (2.0, 0.9), (3.5, 0.4))
            elif spec.bass_kind == "pulse":
                steps = tuple((k * 0.5, 0.4) for k in range(8))
            else:
                steps = ((0.0, 1.6), (2.0, 1.4))
            for off_b, dur_b in steps:
                v = bass(f, dur_b * beat, rng, spec.bass_kind)
                _place(block, v, t0 + off_b * beat, 0.5)

    # ---------------------------------------------------------------- arp
    if spec.arp:
        step = 0.5 if spec.era != "futuristic" else 0.5
        pattern = (0, 2, 4, 2) if spec.era != "futuristic" else (0, 4, 2, 5)
        for b in range(spec.bars):
            t0 = b * bar
            chord = chord_at(t0 + 1e-6)
            k = 0
            for s in range(int(4 / step)):
                deg = pattern[k % len(pattern)]
                k += 1
                f = _degree_hz(root_hz, spec.scale, deg, chord) * 2.0
                v = pluck(f, 0.6, rng, decay=0.994, bright=0.6)
                if spec.era == "futuristic":
                    v = dsp.zeros(dsp.n_samples(0.5))
                    base = dsp.sine(len(v), f, amp=0.4)
                    dsp.add(base, dsp.saw(len(v), f * 2.0, amp=0.08))
                    e = dsp.perc_env(len(v), 0.002, 0.09)
                    for i in range(len(v)):
                        base[i] *= e[i]
                    v = base
                _place(block, v, t0 + s * step * beat, 0.20,
                       pan=0.45 if (s % 2) else -0.45)
                _send(send, v, t0 + s * step * beat, 0.12)

    # -------------------------------------------------------------- melody
    contour = CONTOURS[spec.era]
    rhythm = RHYTHMS[spec.era]
    motif_bars = 2
    for b in range(0, spec.bars, motif_bars):
        chord = chord_at(b * bar + 1e-6)
        # second half of the loop answers the first with an octave lift
        lift = 0 if b < spec.bars // 2 else 1
        # leave room once: the loop breathes rather than plays wall to wall
        if spec.era == "stone" and b == spec.bars // 2:
            continue
        for bi in range(motif_bars):
            t0 = (b + bi) * bar
            c = chord_at(t0 + 1e-6)
            for k, (off_b, dur_b) in enumerate(rhythm):
                deg = contour[(bi * len(rhythm) + k) % len(contour)] + lift
                f = _degree_hz(root_hz, spec.scale, deg, c)
                if spec.lead == "flute":
                    v = flute(f, dur_b * beat * 1.05, rng)
                elif spec.lead == "recorder":
                    v = flute(f, dur_b * beat * 1.0, rng, breath=0.24,
                              vibrato=0.004)
                    dsp.biquad(v, "peak", 2600.0, 1.4, 3.0)
                elif spec.lead == "brass":
                    v = brass(f, dur_b * beat * 1.05, rng)
                else:
                    v = synth_lead(f, dur_b * beat * 1.1, rng,
                                   bright=1.2 if lift else 1.0)
                _place(block, v, t0 + off_b * beat, 0.34,
                       pan=-0.2 if bi else 0.2)
                _send(send, v, t0 + off_b * beat, 0.26)

    # --------------------------------------------------------------- drums
    for b in range(spec.bars):
        t0 = b * bar
        fill = (b % 4 == 3)
        if spec.drums == "frame":
            for off_b, g in ((0.0, 0.9), (2.5, 0.55)):
                _place(block, frame_drum(rng), t0 + off_b * beat, g)
            for k in range(4):
                _place(block, shaker(rng), t0 + (k + 0.5) * beat, 0.10)
            if fill:
                for k in range(4):
                    _place(block, frame_drum(rng, 1.35 + 0.08 * k),
                           t0 + (3.0 + 0.25 * k) * beat, 0.35 + 0.06 * k)
        elif spec.drums == "hand":
            for off_b, g in ((0.0, 0.55), (2.0, 0.4)):
                _place(block, frame_drum(rng, 1.2), t0 + off_b * beat, g)
            for off_b in (1.0, 3.0):
                _place(block, snare(rng, 0.8), t0 + off_b * beat, 0.16)
            for k in range(8):
                _place(block, shaker(rng), t0 + k * 0.5 * beat, 0.07)
        elif spec.drums == "tambourine":
            for off_b, g in ((0.0, 0.75), (2.0, 0.5)):
                _place(block, taiko(rng), t0 + off_b * beat, g)
            for k in range(8):
                _place(block, tambourine(rng), t0 + k * 0.5 * beat,
                       0.10 if k % 2 else 0.16)
            if fill:
                _place(block, taiko(rng), t0 + 3.5 * beat, 0.4)
        elif spec.drums == "march":
            for off_b, g in ((0.0, 0.85), (2.0, 0.6), (3.5, 0.35)):
                _place(block, kick(rng, 0.95), t0 + off_b * beat, g)
            for k in range(4):
                _place(block, snare(rng, 1.0), t0 + (k + 0.5) * beat,
                       0.25 + 0.05 * k)
            if fill:
                for k in range(4):
                    _place(block, snare(rng, 1.1), t0 + (3.0 + 0.25 * k) * beat,
                           0.2 + 0.05 * k)
            if b % 4 == 0:
                _place(block, steam(rng, 0.8), t0 + 0.5 * beat, 0.10, 0.3)
                _place(block, anvil(rng, 980.0), t0 + 2.0 * beat, 0.10, -0.3)
        else:  # glitch
            for off_b, g in ((0.0, 0.9), (2.5, 0.55)):
                _place(block, kick(rng, 0.9), t0 + off_b * beat, g)
            for k in range(8):
                if k % 2 == 0:
                    _place(block, hat(rng, open_=(k == 6)),
                           t0 + k * 0.5 * beat, 0.10)
                else:
                    _place(block, glitch_tick(rng), t0 + k * 0.5 * beat, 0.07)
            for off_b in (1.0, 3.0):
                _place(block, snare(rng, 1.2), t0 + off_b * beat, 0.12)
            if fill:
                for k in range(3):
                    _place(block, glitch_tick(rng), t0 + (3.0 + 0.3 * k) * beat,
                           0.12 + 0.04 * k)

    # ------------------------------------------------------------- effects
    wet = dsp.reverb(send, wet=0.35 if spec.era != "futuristic" else 0.45,
                     size=1.3, damping=0.35)
    dsp.add(block[0], wet, 0, 0.55)
    dsp.add(block[1], wet, 0, 0.55)

    block = dsp.wrap_tail(block, n_loop)
    for ch in block:
        dsp.dc_block(ch, 28.0)
        dsp.soft_saturate(ch, 1.2, makeup=0.97)
    dsp.block_normalize(block, -18.0, ceiling_db=-3.5, mode="rms")
    return block


# --------------------------------------------------------------------------
# Ambience
# --------------------------------------------------------------------------


def _lfo(n: int, cycles: float, phase: float = 0.0) -> array:
    out = dsp.zeros(n)
    for i in range(n):
        out[i] = math.sin(TAU * cycles * i / n + phase)
    return out


def _wind(n: int, rng: dsp.Rng, base_lp: float, depth: float,
          gusts: float) -> array:
    src = dsp.pink(n, rng)
    dsp.biquad(src, "lp", base_lp, 0.6)
    dsp.biquad(src, "hp", 60.0, 0.7)
    mod = _lfo(n, 2.0, 0.0)
    mod2 = _lfo(n, 3.0, 1.1)
    gust = _lfo(n, 5.0, 2.3)
    for i in range(n):
        v = 1.0 + depth * mod[i] + 0.5 * depth * mod2[i]
        v *= 1.0 + gusts * max(0.0, gust[i]) ** 3
        src[i] *= v * 0.35
    return src


def _bird(dur: float, rng: dsp.Rng, f0: float, f1: float) -> array:
    n = dsp.n_samples(dur)
    v = dsp.sine(n, lambda t: f0 + (f1 - f0) * (t / dur), amp=0.5)
    trill = dsp.zeros(n)
    for i in range(n):
        t = i / SR
        trill[i] = 0.5 + 0.5 * math.sin(TAU * (18.0 + 6.0 * math.sin(
            TAU * 3.0 * t)) * t)
    e = dsp.perc_env(n, 0.01, dur * 0.35)
    for i in range(n):
        v[i] *= e[i] * trill[i]
    return v


def _crow(rng: dsp.Rng) -> array:
    n = dsp.n_samples(0.34)
    v = dsp.saw(n, lambda t: 420.0 * (0.75 ** (t / 0.34)), amp=0.5)
    dsp.biquad(v, "bp", 1100.0, 1.6)
    nz = dsp.noise_burst(n, rng, 0.004, 0.05, hp=700.0, lp=5000.0)
    dsp.add(v, nz, 0, 0.4)
    e = dsp.adsr(n, 0.01, 0.06, 0.5, 0.14)
    for i in range(n):
        v[i] *= e[i]
    return v


def ambience_loop(era: Era, length: float = 32.0) -> array:
    n_loop = dsp.n_samples(length)
    tail = dsp.n_samples(2.5)
    n = n_loop + tail
    rng = dsp.Rng(dsp.seed_from("ambience", era.id, "v1"))
    out = dsp.zeros(n)

    # 1. continuous bed: wind or machine room
    if era.id == "industrial":
        bed = _wind(n, rng, 380.0, 0.10, 0.15)
    elif era.id == "futuristic":
        bed = _wind(n, rng, 900.0, 0.08, 0.10)
    elif era.id == "medieval":
        bed = _wind(n, rng, 620.0, 0.14, 0.22)
    elif era.id == "classical":
        bed = _wind(n, rng, 820.0, 0.12, 0.18)
    else:
        bed = _wind(n, rng, 520.0, 0.16, 0.28)
    dsp.add(out, bed, 0, 1.0)

    # 2. a low drone or hum: the ground tone of the place
    if era.id == "industrial":
        for k, (f, g) in enumerate(((50.0, 0.16), (100.0, 0.07),
                                    (150.0, 0.035), (200.0, 0.02))):
            tone = dsp.sine(n, f, amp=g)
            drift = _lfo(n, 1.0, 0.4 * k)
            for i in range(n):
                tone[i] *= 1.0 + 0.12 * drift[i]
            dsp.add(out, tone)
    elif era.id == "futuristic":
        for k, (f, g) in enumerate(((55.0, 0.14), (82.5, 0.08),
                                    (110.0, 0.05))):
            tone = dsp.sine(n, f, amp=g)
            mod = _lfo(n, 1.0 + k, 0.7 * k)
            for i in range(n):
                tone[i] *= 0.7 + 0.3 * mod[i]
            dsp.add(out, tone)
        # airy pad, two detuned saws through a low pass
        for f, pan in ((220.0, -0.4), (330.0, 0.4)):
            v = pad(f, length + 2.0, rng, cutoff=1600.0, detune=0.004)
            dsp.add(out, v, 0, 0.10)
    else:
        base, fifth = (58.0, 87.0) if era.id == "stone" else (65.41, 98.0)
        for f, g in ((base, 0.13), (fifth, 0.05)):
            tone = dsp.sine(n, f, amp=g)
            mod = _lfo(n, 2.0, 0.9)
            for i in range(n):
                tone[i] *= 1.0 + 0.15 * mod[i]
            dsp.add(out, tone)

    # 3. sparse events, placed with a deterministic random walk
    if era.id == "stone":
        for _ in range(3):
            t = rng.random() * (length - 1.0)
            _place_m(out, _bird(0.18, rng, 2100.0, 2900.0), t, 0.10, 0.6)
        for _ in range(14):
            t = rng.random() * (length - 0.4)
            c = dsp.noise_burst(int(0.03 * SR), rng, 0.0004, 0.004,
                                hp=1500.0, lp=6000.0)
            _place_m(out, c, t, 0.05 + 0.05 * rng.random(), rng.random() * 1.6 - 0.8)
        for _ in range(2):
            t = rng.random() * (length - 1.0)
            _place_m(out, frame_drum(rng, 0.7), t, 0.10, rng.random() - 0.5)
    elif era.id == "classical":
        for _ in range(2):
            t = rng.random() * (length - 1.0)
            _place_m(out, _bird(0.22, rng, 1800.0, 2400.0), t, 0.09, -0.5)
        for _ in range(2):
            t = rng.random() * (length - 2.0) + 0.5
            f = _hz(62) * 2.0
            _place_m(out, pluck(f, 0.9, rng, decay=0.996, bright=0.5),
                   t, 0.10, 0.4)
        for k in range(10):
            t = k * length / 10.0 + rng.random() * 0.2
            _place_m(out, shaker(rng), t, 0.03, rng.random() * 1.4 - 0.7)
    elif era.id == "medieval":
        for _ in range(3):
            t = rng.random() * (length - 1.0)
            _place_m(out, _crow(rng), t, 0.13, rng.random() - 0.5)
        for t in (7.5, 23.0):
            _place_m(out, bell(_hz(57), 2.6, rng, amp=0.55), t, 0.09, 0.5)
        for _ in range(12):
            t = rng.random() * (length - 0.5)
            c = dsp.noise_burst(int(0.05 * SR), rng, 0.0008, 0.008,
                                hp=900.0, lp=4000.0, color="pink")
            _place_m(out, c, t, 0.05 + 0.06 * rng.random(),
                   rng.random() * 1.6 - 0.8)
    elif era.id == "industrial":
        for k in range(4):
            t = 3.0 + k * 7.0 + rng.random()
            _place_m(out, steam(rng, 0.7), t, 0.16, rng.random() - 0.5)
        for k in range(3):
            t = 5.0 + k * 9.0 + rng.random()
            _place_m(out, anvil(rng, 900.0 + 180.0 * rng.random()), t,
                   0.10, rng.random() - 0.5)
        for k in range(6):
            t = k * length / 6.0 + rng.random() * 0.4
            thud = dsp.sine_sweep(int(0.25 * SR), 120.0, 55.0, amp=0.5)
            e = dsp.perc_env(len(thud), 0.002, 0.05)
            for i in range(len(thud)):
                thud[i] *= e[i]
            _place_m(out, thud, t, 0.08, rng.random() - 0.5)
    else:
        for k in range(10):
            t = rng.random() * (length - 0.5)
            _place_m(out, glitch_tick(rng), t, 0.05 + 0.05 * rng.random(),
                   rng.random() * 1.6 - 0.8)
        for k in range(3):
            t = 2.0 + k * 9.0 + rng.random()
            n2 = dsp.n_samples(1.1)
            wh = dsp.sine(n2, lambda x: 240.0 * (2.2 ** (x / 1.1)
                                                 if x < 0.55 else
                                                 (2.2 ** (0.55 / 1.1))
                                                 * (0.45 ** ((x - 0.55) / 0.55))),
                           amp=0.35)
            e = dsp.adsr(n2, 0.15, 0.2, 0.6, 0.4)
            for i in range(n2):
                wh[i] *= e[i]
            _place_m(out, wh, t, 0.12, rng.random() - 0.5)
        for t in (11.5, 26.0):
            _place_m(out, bell(_hz(76), 2.2, rng, amp=0.35), t, 0.07, -0.4)

    # Filters run on the full buffer *before* the loop is cut, so their state is
    # continuous across the wrap; a filter started at sample 0 of a loop would
    # otherwise produce exactly the click the seam gate is looking for.
    dsp.dc_block(out, 26.0)
    dsp.biquad(out, "hp", 30.0, 0.7)
    out = dsp.crossfade_head([out], n_loop, tail)[0]
    # keep peaks in check before the RMS target
    p = dsp.peak(out)
    if p > 0:
        dsp.gain(out, min(1.0, 0.7 / p))
    dsp.normalize_rms(out, -22.0, ceiling_db=-8.0)
    return out
