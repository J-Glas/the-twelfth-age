"""Sound design: every event family, parameterised by era.

The sonic identity of an era is the *material* it is made of: bone and hide,
bronze, steel, gunmetal, hard light.  Each family below builds its sound from
the same five ingredients (transient, modal body, weight, surface noise,
space) but reads the material table for that era, so a club hitting a shield
in the Stone Age and in the Industrial Age are the same event with a different
body - which is what an era progression should sound like.

All functions return a mono ``array('d')`` at 44.1 kHz.  They are pure: given
the same ``Rng`` they return the same samples.
"""

from __future__ import annotations

import math
from array import array
from dataclasses import dataclass

from . import dsp
from .dsp import SR, TAU


# --------------------------------------------------------------------------
# Era material tables
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class Era:
    id: str
    index: int
    name: str
    modes: tuple          # (freq, tau, amp) of the struck material
    detune: float         # partial spread; higher == more organic/less pure
    thump: tuple          # (start_hz, end_hz)
    thump_tau: float
    noise_lp: float
    noise_hp: float
    drive: float
    space: float          # reverb wet
    tempo: int
    tag: str


ERAS = (
    Era("stone", 0, "Stone Age",
        modes=((163, 0.15, 0.95), (287, 0.12, 0.66), (452, 0.095, 0.48),
               (703, 0.070, 0.34), (1046, 0.045, 0.21), (1580, 0.028, 0.11)),
        detune=0.014, thump=(148, 50), thump_tau=0.10,
        noise_lp=3200.0, noise_hp=170.0, drive=1.7, space=0.07,
        tempo=80, tag="bone, hide, wood"),
    Era("classical", 1, "Classical Age",
        modes=((349, 0.25, 0.90), (712, 0.21, 0.62), (1147, 0.17, 0.46),
               (1689, 0.12, 0.33), (2410, 0.085, 0.21), (3170, 0.055, 0.13),
               (4120, 0.034, 0.07)),
        detune=0.006, thump=(126, 47), thump_tau=0.095,
        noise_lp=5200.0, noise_hp=230.0, drive=1.45, space=0.11,
        tempo=88, tag="bronze, leather, reed"),
    Era("medieval", 2, "Medieval Age",
        modes=((523, 0.34, 0.86), (1046, 0.30, 0.64), (1571, 0.24, 0.50),
               (2101, 0.19, 0.37), (2794, 0.14, 0.26), (3610, 0.10, 0.17),
               (4590, 0.070, 0.10), (5320, 0.045, 0.06)),
        detune=0.0035, thump=(112, 44), thump_tau=0.10,
        noise_lp=7400.0, noise_hp=280.0, drive=1.3, space=0.13,
        tempo=96, tag="steel, mail, stone"),
    Era("industrial", 3, "Industrial Age",
        modes=((440, 0.30, 0.88), (890, 0.26, 0.64), (1387, 0.20, 0.48),
               (1937, 0.155, 0.35), (2610, 0.115, 0.24), (3480, 0.080, 0.16),
               (4620, 0.052, 0.10), (5450, 0.032, 0.06)),
        detune=0.0045, thump=(105, 41), thump_tau=0.11,
        noise_lp=9200.0, noise_hp=330.0, drive=1.9, space=0.10,
        tempo=104, tag="gunmetal, cordite, rivet"),
    Era("futuristic", 4, "Futuristic Age",
        modes=((623, 0.36, 0.60), (1490, 0.28, 0.44), (2377, 0.21, 0.32),
               (3341, 0.15, 0.22), (4560, 0.10, 0.14)),
        detune=0.0020, thump=(92, 36), thump_tau=0.13,
        noise_lp=11000.0, noise_hp=380.0, drive=1.15, space=0.20,
        tempo=112, tag="hard light, alloy, servo"),
)

ERA_BY_ID = {e.id: e for e in ERAS}


def era_at(index: int) -> Era:
    return ERAS[max(0, min(len(ERAS) - 1, index))]


# --------------------------------------------------------------------------
# Building blocks
# --------------------------------------------------------------------------


def _place(out: array, src, t: float, gain: float = 1.0) -> None:
    dsp.add(out, src, int(t * SR), gain)


def _modes(era: Era, pitch: float, decay: float, bright: float,
           low_bias: float = 0.0) -> tuple:
    """Scale the era's material table into a concrete modal bank."""
    out = []
    for i, (f, tau, a) in enumerate(era.modes):
        amp = a * (bright ** (i * 0.5))
        if low_bias:
            amp *= 1.0 + low_bias * max(0.0, 1.0 - i / 3.0)
        out.append((f * pitch, tau * decay * (1.0 + 0.04 * i), amp))
    return tuple(out)


def _surface(era: Era, rng: dsp.Rng, dur: float, tau: float,
             lp_scale: float = 1.0, hp_scale: float = 1.0,
             attack: float = 0.0006) -> array:
    n = dsp.n_samples(dur)
    buf = dsp.noise_burst(n, rng, attack=attack, tau=tau,
                          lp=era.noise_lp * lp_scale,
                          hp=era.noise_hp * hp_scale, color="pink")
    return buf


def _weight(era: Era, rng: dsp.Rng, dur: float, pitch_scale: float = 1.0,
            tau_scale: float = 1.0) -> array:
    n = dsp.n_samples(dur)
    f0 = era.thump[0] * pitch_scale
    f1 = era.thump[1] * pitch_scale
    body = dsp.sine_sweep(n, f0, f1, amp=1.0, curve="exp")
    env = dsp.perc_env(n, attack=0.002, tau=era.thump_tau * tau_scale)
    for i in range(n):
        body[i] *= env[i]
    return body


def _space(buf: array, era: Era, amount: float = 1.0) -> array:
    if era.space <= 0.0:
        return buf
    wet = dsp.reverb(buf, wet=era.space * amount, size=1.0,
                     damping=0.4, predelay=0.012)
    dsp.add(buf, wet, 0, 1.0)
    return buf


def _finish_impact(buf: array, era: Era, drive_scale: float = 1.0) -> array:
    dsp.dc_block(buf, 22.0)
    dsp.soft_saturate(buf, era.drive * drive_scale, makeup=0.96)
    dsp.biquad(buf, "hp", max(28.0, era.noise_hp * 0.12), 0.707)
    return buf


def _fm_hit(n: int, rng: dsp.Rng, carrier: float, ratio: float,
            index: float, tau: float) -> array:
    """Two-operator FM with an exponentially decaying modulation index."""
    out = dsp.zeros(n)
    pc = 0.0
    pm = 0.0
    dec = math.exp(-1.0 / max(1e-5, tau * SR))
    idx = index
    det = 1.0 + rng.uniform(-0.004, 0.004)
    for i in range(n):
        out[i] = math.sin(pc + idx * math.sin(pm))
        pc += TAU * carrier * det / SR
        pm += TAU * carrier * ratio / SR
        idx *= dec
    return out


def _creak(dur: float, rng: dsp.Rng, f0: float, f1: float,
           roughness: float = 1.0) -> array:
    """Wood/rope creak: narrow noise with an irregular amplitude gate."""
    n = dsp.n_samples(dur)
    src = dsp.pink(n, rng)
    # random-walk centre frequency through an SVF, done in small blocks
    out = dsp.zeros(n)
    low = 0.0
    band = 0.0
    fc = f0
    damp = 0.9
    gate = 0.0
    gate_target = 1.0
    for i in range(n):
        t = i / max(1, n - 1)
        target = f0 * (f1 / f0) ** t
        fc += (target - fc) * 0.0006
        if (i & 255) == 0:
            gate_target = 0.25 + 0.75 * rng.random() ** roughness
        gate += (gate_target - gate) * 0.004
        f = 2.0 * math.sin(math.pi * min(fc, SR / 6.0) / SR)
        high = src[i] - low - damp * band
        band += f * high
        low += f * band
        out[i] = band * gate * 0.25
    return out


# --------------------------------------------------------------------------
# Impacts: sword and club
# --------------------------------------------------------------------------


def sword_impact(era: Era, variant: int, rng: dsp.Rng) -> array:
    """Blade edge on a body: bright shearing transient, metal ring, weight."""
    dur = 0.62 + 0.07 * era.index + rng.uniform(0.0, 0.08)
    n = dsp.n_samples(dur)
    out = dsp.zeros(n)
    pitch = (0.94, 1.0, 1.06)[variant % 3] * (1.0 + rng.uniform(-0.015, 0.015))
    decay = (1.0, 0.88, 1.12)[variant % 3]

    # 1. the shear: a 4 ms high transient, this is what the ear localises
    shear = dsp.noise_burst(int(0.016 * SR), rng, attack=0.0001, tau=0.0028,
                            hp=2600.0 + 400.0 * era.index, lp=14000.0,
                            color="white")
    _place(out, shear, 0.0, 0.85)

    # 2. the chink: a slightly longer band of 3-9 kHz energy.  Without this the
    #    impact reads as a dull thud no matter how loud the ring is.
    chink = dsp.noise_burst(int(0.10 * SR), rng, attack=0.0002, tau=0.018,
                            hp=3000.0, lp=11000.0)
    _place(out, chink, 0.001, 0.55)

    # 3. one high ring partial above the material's own top mode
    top = era.modes[-1][0]
    ring = dsp.modal(int(0.32 * SR),
                     ((top * 1.35, 0.10 * decay, 0.30),
                      (top * 1.95, 0.07 * decay, 0.18)),
                     rng, detune=era.detune * 0.6)
    _place(out, ring, 0.0, 0.45)

    # 4. a brief scrape just before the ring settles
    scrape = dsp.noise_burst(int(0.070 * SR), rng, attack=0.001, tau=0.020,
                             hp=1800.0, lp=era.noise_lp)
    _place(out, scrape, 0.002, 0.34)

    # 5. the material body
    body = dsp.modal(n, _modes(era, pitch, decay, 1.35), rng, detune=era.detune)
    _place(out, body, 0.0, 0.75)

    # 6. the weight behind the blow (deliberately modest: this is an edge)
    weight = _weight(era, rng, 0.22, pitch_scale=pitch * 1.02,
                     tau_scale=decay * 0.62)
    _place(out, weight, 0.0, 0.34)

    # 7. grit: a few tiny debris grains a few ms later
    for k in range(3):
        g = dsp.noise_burst(int(0.008 * SR), rng, 0.0002, 0.0015,
                            hp=2500.0, lp=9000.0)
        _place(out, g, 0.004 + rng.uniform(0.0, 0.045), 0.10 + 0.05 * rng.random())
    _space(out, era, 0.9)
    return _finish_impact(out, era)


def club_impact(era: Era, variant: int, rng: dsp.Rng) -> array:
    """Blunt mass: duller, heavier, longer low body, a short woody crack."""
    dur = 0.72 + 0.05 * era.index + rng.uniform(0.0, 0.1)
    n = dsp.n_samples(dur)
    out = dsp.zeros(n)
    pitch = (0.90, 0.96, 1.04)[variant % 3] * (1.0 + rng.uniform(-0.012, 0.012))
    decay = (1.0, 0.85, 1.15)[variant % 3]

    # the crack of the contact itself, duller and shorter than a blade
    crack = dsp.noise_burst(int(0.035 * SR), rng, 0.0002, 0.008,
                            hp=800.0 + 150.0 * era.index, lp=9000.0)
    _place(out, crack, 0.0, 0.65)
    mid = dsp.noise_burst(int(0.11 * SR), rng, 0.0003, 0.018,
                          hp=600.0, lp=4200.0)
    _place(out, mid, 0.001, 0.45)

    thud = dsp.noise_burst(int(0.030 * SR), rng, 0.0004, 0.006,
                           lp=900.0 + 300.0 * era.index, hp=60.0, color="pink")
    _place(out, thud, 0.0, 0.60)

    body = dsp.modal(n, _modes(era, pitch * 0.55, decay * 1.35, 0.85,
                               low_bias=0.5), rng, detune=era.detune * 1.4)
    _place(out, body, 0.0, 0.85)

    weight = _weight(era, rng, 0.36, pitch_scale=pitch * 0.82,
                     tau_scale=decay * 1.0)
    _place(out, weight, 0.0, 0.62)

    surface = _surface(era, rng, 0.24, 0.05, lp_scale=0.9, hp_scale=0.9)
    _place(out, surface, 0.001, 0.55)

    _space(out, era, 0.8)
    dsp.soft_saturate(out, 0.6, makeup=0.9)
    return _finish_impact(out, era, 1.05)


# --------------------------------------------------------------------------
# Projectiles
# --------------------------------------------------------------------------


def _whoosh(dur: float, rng: dsp.Rng, f_start: float, f_end: float,
            q: float = 1.2, amp: float = 1.0) -> array:
    n = dsp.n_samples(dur)
    src = dsp.pink(n, rng)
    swept = dsp.svf_sweep(src, f_start, f_end, q=q, mode="bp")
    # a whoosh that keeps its top octave is a hiss; arrow and rock flight are
    # dominated by the 400-2500 Hz band
    dsp.biquad(swept, "lp", 3600.0, 0.7)
    env = dsp.perc_env(n, attack=0.03, tau=dur * 0.32)
    for i in range(n):
        swept[i] *= env[i] * amp
    return swept


def arrow_release(kind: str, variant: int, rng: dsp.Rng) -> array:
    """Bow, sling, crossbow, grenade launch or energy bolt leaving the hand."""
    vp = (0.90, 1.0, 1.10)[(variant - 1) % 3]
    if kind == "sling":
        dur = 0.34
        out = dsp.zeros(dsp.n_samples(dur))
        _place(out, _whoosh(0.30, rng, 320.0 * vp, 900.0 * vp, q=1.6),
               0.0, 0.9)
        snap = dsp.noise_burst(int(0.02 * SR), rng, 0.0002, 0.003,
                               hp=900.0, lp=4200.0)
        _place(out, snap, 0.004, 0.55)
        rope = dsp.modal(int(0.16 * SR),
                         ((188.0 * vp, 0.05, 0.6), (376.0 * vp, 0.03, 0.3)),
                         rng, detune=0.01)
        _place(out, rope, 0.004, 0.35)
        dsp.add(out, dsp.reverb(out, wet=0.10, size=0.8, damping=0.5), 0, 1.0)
        return out

    if kind == "bow":
        dur = 0.55 * (1.0, 0.88)[(variant - 1) % 2]
        vp = (1.0, 0.86)[(variant - 1) % 2]
        out = dsp.zeros(dsp.n_samples(dur))
        string = dsp.karplus_strong(int(0.40 * SR * (1.0, 0.85)[(variant - 1) % 2]),
                                    174.0 * vp, rng,
                                    decay=(0.9955, 0.993)[(variant - 1) % 2],
                                    brightness=(0.6, 0.45)[(variant - 1) % 2])
        env = dsp.perc_env(len(string), 0.0008, 0.10)
        for i in range(len(string)):
            string[i] *= env[i]
        dsp.biquad(string, "lp", 4200.0, 0.7)
        _place(out, string, 0.0, 0.55)
        _place(out, _whoosh(0.34 * (1.0, 0.9)[(variant - 1) % 2], rng,
                            420.0 * vp, 1500.0 * vp, q=1.1), 0.006, 0.55)
        creak = _creak(0.09, rng, 380.0 * vp, 260.0 * vp, 1.3)
        _place(out, creak, 0.0, 0.5)
        dsp.add(out, dsp.reverb(out, wet=0.09, size=0.9, damping=0.55), 0, 1.0)
        return out

    if kind == "crossbow":
        dur = 0.48
        out = dsp.zeros(dsp.n_samples(dur))
        clack = dsp.noise_burst(int(0.03 * SR), rng, 0.0002, 0.004,
                                hp=700.0, lp=6500.0)
        _place(out, clack, 0.0, 0.8)
        latch = dsp.modal(int(0.12 * SR),
                          ((820.0 * vp, 0.02, 0.5), (1310.0 * vp, 0.015, 0.35),
                           (2140.0 * vp, 0.01, 0.2)), rng, detune=0.004)
        _place(out, latch, 0.002, 0.5)
        string = dsp.karplus_strong(int(0.22 * SR), 126.0 * vp, rng, decay=0.993,
                                    brightness=0.4)
        dsp.biquad(string, "lp", 3800.0, 0.7)
        _place(out, string, 0.004, 0.35)
        _place(out, _whoosh(0.30, rng, 500.0 * vp, 1700.0 * vp, q=1.3),
               0.012, 0.4)
        dsp.add(out, dsp.reverb(out, wet=0.08, size=0.8, damping=0.5), 0, 1.0)
        return out

    if kind == "grenade":
        dur = 0.62
        out = dsp.zeros(dsp.n_samples(dur))
        puff = dsp.noise_burst(int(0.20 * SR), rng, 0.004, 0.035,
                               lp=1600.0 * vp, hp=120.0, color="pink")
        _place(out, puff, 0.0, 0.7)
        thump = dsp.sine_sweep(int(0.22 * SR), 110.0 * vp, 46.0 * vp, amp=0.9)
        env = dsp.perc_env(len(thump), 0.003, 0.05)
        for i in range(len(thump)):
            thump[i] *= env[i]
        _place(out, thump, 0.0, 0.85)
        clank = dsp.modal(int(0.25 * SR),
                          ((640.0 * vp, 0.04, 0.4), (1180.0 * vp, 0.03, 0.3),
                           (1830.0 * vp, 0.02, 0.2)), rng, detune=0.008)
        _place(out, clank, 0.008, 0.35)
        dsp.add(out, dsp.reverb(out, wet=0.12, size=1.0, damping=0.45), 0, 1.0)
        return out

    # energy bolt
    dur = 0.46
    zd = 0.18 * (1.0, 1.28)[(variant - 1) % 2]
    out = dsp.zeros(dsp.n_samples(dur))
    zap = dsp.sine_sweep(int(zd * SR), 2600.0 * vp, 260.0 * vp, amp=0.8,
                         curve="exp")
    env = dsp.perc_env(len(zap), 0.0008, 0.035)
    for i in range(len(zap)):
        zap[i] *= env[i]
    _place(out, zap, 0.0, 0.55)
    buzz = dsp.square(int(0.12 * SR), lambda t: 1400.0 * vp * (0.3 ** (t / 0.12)),
                      amp=0.25)
    env2 = dsp.perc_env(len(buzz), 0.001, 0.03)
    for i in range(len(buzz)):
        buzz[i] *= env2[i]
    _place(out, buzz, 0.002, 0.3)
    air = _whoosh(0.36, rng, 900.0, 3000.0, q=2.2)
    _place(out, air, 0.01, 0.28)
    shimmer = dsp.sine(int(0.30 * SR), 3150.0 * vp, amp=0.12)
    env3 = dsp.perc_env(len(shimmer), 0.004, 0.08)
    for i in range(len(shimmer)):
        shimmer[i] *= env3[i]
    _place(out, shimmer, 0.0, 0.35)
    dsp.add(out, dsp.reverb(out, wet=0.16, size=1.2, damping=0.3), 0, 1.0)
    dsp.soft_saturate(out, 1.2, makeup=0.95)
    return out


def arrow_impact(kind: str, era: Era, variant: int, rng: dsp.Rng) -> array:
    """Arrow or bolt striking a body, or an energy bolt discharging."""
    vp = (0.86, 1.0, 1.16)[(variant - 1) % 3]
    ep = 0.78 + 0.09 * era.index
    if kind == "energy":
        dur = 0.55
        out = dsp.zeros(dsp.n_samples(dur))
        burst = dsp.noise_burst(int(0.08 * SR), rng, 0.0004, 0.010,
                                hp=1400.0, lp=9000.0)
        _place(out, burst, 0.0, 0.7)
        tone = dsp.modal(int(0.45 * SR),
                         ((480.0 * vp, 0.12, 0.5), (960.0 * vp, 0.09, 0.35),
                          (1720.0 * vp, 0.06, 0.22),
                          (2680.0 * vp, 0.04, 0.12)),
                         rng, detune=0.004)
        _place(out, tone, 0.0, 0.5)
        crackle = dsp.noise_burst(int(0.30 * SR), rng, 0.001, 0.04,
                                  hp=2200.0, lp=12000.0)
        for k in range(5):
            _place(out, crackle, 0.03 + rng.uniform(0.0, 0.22),
                   0.15 * rng.random())
        dsp.add(out, dsp.reverb(out, wet=0.20, size=1.3, damping=0.3), 0, 1.0)
        dsp.soft_saturate(out, 1.3, makeup=0.95)
        return out

    dur = 0.36 + 0.02 * era.index + rng.uniform(0.0, 0.08)
    decay = 0.82 + 0.10 * era.index
    out = dsp.zeros(dsp.n_samples(dur))
    thunk = dsp.modal(int(0.34 * SR),
                      ((196.0 * vp * ep, 0.055 * decay, 0.8),
                       (392.0 * vp * ep, 0.040 * decay, 0.45),
                       (780.0 * vp * ep, 0.025 * decay, 0.25),
                       (1310.0 * vp * ep, 0.015 * decay, 0.12)),
                      rng, detune=0.012 + 0.004 * era.index)
    _place(out, thunk, 0.0, 0.85)
    hit = dsp.noise_burst(int(0.03 * SR), rng, 0.0002, 0.004,
                          hp=800.0, lp=5200.0)
    _place(out, hit, 0.0, 0.55)
    # 5. the shaft's own tick against the target
    tick = dsp.noise_burst(int(0.018 * SR), rng, 0.0002, 0.0025,
                           hp=2400.0 * ep, lp=8000.0)
    _place(out, tick, 0.0, 0.30)

    # shaft rattle
    for k in range(2):
        _place(out, dsp.noise_burst(int(0.02 * SR), rng, 0.0004, 0.003,
                                    hp=1600.0, lp=7000.0),
               0.012 + rng.uniform(0.0, 0.05), 0.18)
    weight = dsp.sine_sweep(int(0.14 * SR), 120.0 * ep, 55.0, amp=0.5)
    env = dsp.perc_env(len(weight), 0.002, 0.04)
    for i in range(len(weight)):
        weight[i] *= env[i]
    _place(out, weight, 0.0, 0.45)
    dsp.add(out, dsp.reverb(out, wet=0.10, size=0.9, damping=0.5), 0, 1.0)
    return _finish_impact(out, era, 0.8)


# --------------------------------------------------------------------------
# Gunfire and energy weapons
# --------------------------------------------------------------------------


def gunfire(kind: str, variant: int, rng: dsp.Rng) -> array:
    """Industrial rifle, emplacement gun, or futuristic pulse carbine."""
    if kind == "pulse":
        # the carbine's two takes differ in pitch and pulse length, not only
        # in noise: variant 1 is short and high, variant 2 lower and longer
        vp = (1.0, 0.86)[(variant - 1) % 2]
        dur = 0.40
        out = dsp.zeros(dsp.n_samples(dur))
        chirp = dsp.square(int((0.09 if variant % 2 else 0.12) * SR),
                           lambda t: 1800.0 * vp * (0.18 ** (t / 0.09)),
                           amp=0.5)
        env = dsp.perc_env(len(chirp), 0.0005, 0.02)
        for i in range(len(chirp)):
            chirp[i] *= env[i]
        _place(out, chirp, 0.0, 0.55)
        snap = dsp.noise_burst(int(0.05 * SR), rng, 0.0002, 0.006,
                               hp=1800.0 * vp, lp=12000.0)
        _place(out, snap, 0.0, 0.5)
        sub = dsp.sine_sweep(int(0.16 * SR), 160.0 * vp, 48.0, amp=0.6)
        env2 = dsp.perc_env(len(sub), 0.001, 0.045)
        for i in range(len(sub)):
            sub[i] *= env2[i]
        _place(out, sub, 0.0, 0.5)
        whine = dsp.sine(int(0.26 * SR), 2480.0 * vp, amp=0.12)
        env3 = dsp.perc_env(len(whine), 0.004, 0.06)
        for i in range(len(whine)):
            whine[i] *= env3[i]
        _place(out, whine, 0.01, 0.4)
        dsp.add(out, dsp.reverb(out, wet=0.18, size=1.2, damping=0.3), 0, 1.0)
        dsp.soft_saturate(out, 1.4, makeup=0.95)
        return out

    heavy = kind == "heavy"
    vp = (1.0, 0.93, 1.07)[(variant - 1) % 3]
    dur = (0.90 if heavy else 0.62) + rng.uniform(0.0, 0.06)
    out = dsp.zeros(dsp.n_samples(dur))
    # crack
    crack = dsp.noise_burst(int(0.020 * SR), rng, 0.0001, 0.0030,
                            hp=1500.0 * vp if not heavy else 1000.0 * vp,
                            lp=17000.0, color="white")
    _place(out, crack, 0.0, 1.0)
    # the bright part of the blast, the part a rifle shot is recognised by
    sizzle = dsp.noise_burst(int(0.10 * SR), rng, 0.0002, 0.022,
                             hp=3400.0 * vp, lp=15000.0)
    _place(out, sizzle, 0.0005, 0.55)
    # blast body
    blast = dsp.noise_burst(int(0.22 * SR), rng, 0.0008, 0.024,
                            lp=(4200.0 if not heavy else 3000.0) * vp,
                            hp=110.0, color="pink")
    _place(out, blast, 0.001, 0.80)
    # muzzle weight
    boom = dsp.sine_sweep(int(0.30 * SR),
                          (150.0 if not heavy else 105.0) * vp,
                          42.0, amp=1.0)
    env = dsp.perc_env(len(boom), 0.001, 0.055 if not heavy else 0.085)
    for i in range(len(boom)):
        boom[i] *= env[i]
    _place(out, boom, 0.0, 0.85)
    # action: bolt and case
    for t, g in ((0.055, 0.22), (0.125, 0.12), (0.19, 0.07)):
        if t < dur * 0.8:
            tick = dsp.noise_burst(int(0.012 * SR), rng, 0.0002, 0.0025,
                                   hp=2600.0, lp=10000.0)
            _place(out, tick, t + rng.uniform(0.0, 0.01), g)
    # room
    dsp.add(out, dsp.reverb(out, wet=0.16 if not heavy else 0.20,
                            size=1.1, damping=0.4), 0, 1.0)
    dsp.dc_block(out, 26.0)
    dsp.soft_saturate(out, 2.0 if not heavy else 2.4, makeup=0.92)
    return out


def energy_weapon(kind: str, variant: int, rng: dsp.Rng) -> array:
    vp = (0.86, 1.0, 1.15)[(variant - 1) % 3]
    if kind == "laser":
        dur = 0.34
        out = dsp.zeros(dsp.n_samples(dur))
        core = dsp.sine_sweep(int(0.12 * SR), 4200.0 * vp, 620.0 * vp, amp=0.7)
        env = dsp.perc_env(len(core), 0.0004, 0.028)
        for i in range(len(core)):
            core[i] *= env[i]
        _place(out, core, 0.0, 0.6)
        _place(out, dsp.noise_burst(int(0.06 * SR), rng, 0.0002, 0.006,
                                    hp=3000.0 * vp, lp=14000.0), 0.0, 0.35)
        tail = dsp.sine(int(0.26 * SR), 1180.0 * vp, amp=0.15)
        env2 = dsp.perc_env(len(tail), 0.002, 0.05)
        for i in range(len(tail)):
            tail[i] *= env2[i]
        _place(out, tail, 0.005, 0.4)
        dsp.add(out, dsp.reverb(out, wet=0.22, size=1.4, damping=0.25), 0, 1.0)
        dsp.soft_saturate(out, 1.3, makeup=0.95)
        return out

    if kind == "plasma":
        dur = 0.62
        out = dsp.zeros(dsp.n_samples(dur))
        hit = _fm_hit(int(0.50 * SR), rng, 210.0 * vp, 1.414,
                      3.2, 0.09 * (1.0 + 0.12 * (variant - 1)))
        env = dsp.perc_env(len(hit), 0.0008, 0.07)
        for i in range(len(hit)):
            hit[i] *= env[i]
        _place(out, hit, 0.0, 0.6)
        burst = dsp.noise_burst(int(0.14 * SR), rng, 0.0004, 0.016,
                                lp=4200.0 * vp, hp=240.0)
        _place(out, burst, 0.0, 0.6)
        sub = dsp.sine_sweep(int(0.28 * SR), 130.0 * vp, 40.0, amp=0.8)
        env2 = dsp.perc_env(len(sub), 0.002, 0.06)
        for i in range(len(sub)):
            sub[i] *= env2[i]
        _place(out, sub, 0.0, 0.7)
        dsp.add(out, dsp.reverb(out, wet=0.24, size=1.5, damping=0.3), 0, 1.0)
        dsp.soft_saturate(out, 1.6, makeup=0.94)
        return out

    if kind == "shield":
        dur = 0.72
        out = dsp.zeros(dsp.n_samples(dur))
        ring = dsp.modal(int(0.68 * SR),
                         ((742.0 * vp, 0.30, 0.7), (1483.0 * vp, 0.24, 0.5),
                          (2213.0 * vp, 0.18, 0.36), (3120.0 * vp, 0.12, 0.24),
                          (4180.0 * vp, 0.08, 0.14)), rng, detune=0.003)
        _place(out, ring, 0.0, 0.55)
        sweep = dsp.sine_sweep(int(0.30 * SR), 520.0 * vp, 2600.0 * vp,
                               amp=0.25)
        env = dsp.perc_env(len(sweep), 0.004, 0.08)
        for i in range(len(sweep)):
            sweep[i] *= env[i]
        _place(out, sweep, 0.0, 0.5)
        noise = dsp.noise_burst(int(0.08 * SR), rng, 0.0005, 0.010,
                                hp=2600.0 * vp, lp=13000.0)
        _place(out, noise, 0.0, 0.4)
        dsp.add(out, dsp.reverb(out, wet=0.26, size=1.6, damping=0.28), 0, 1.0)
        return out

    # charge-up
    dur = 1.15
    n = dsp.n_samples(dur)
    out = dsp.zeros(n)
    # an immediate ignition tick: the player must hear the button land at once,
    # even though the body of the sound swells over the next second
    ignition = dsp.sine_sweep(int(0.05 * SR), 1900.0, 700.0, amp=0.35)
    igenv = dsp.perc_env(len(ignition), 0.0004, 0.006)
    for i in range(len(ignition)):
        ignition[i] *= igenv[i]
    _place(out, ignition, 0.0, 0.6)
    _place(out, dsp.noise_burst(int(0.02 * SR), rng, 0.0002, 0.003,
                                hp=2500.0, lp=13000.0), 0.0, 0.35)
    rise = dsp.sine_sweep(n, 180.0, 1650.0, amp=0.5)
    trem = dsp.zeros(n)
    for i in range(n):
        t = i / SR
        rate = 6.0 + 26.0 * (i / n)
        trem[i] = 0.55 + 0.45 * math.sin(TAU * rate * t)
    for i in range(n):
        x = i / n
        rise[i] *= (x ** 1.6) * trem[i]
    dsp.add(out, rise)
    hiss = dsp.pink(n, rng)
    dsp.biquad(hiss, "bp", 2400.0, 1.4)
    for i in range(n):
        hiss[i] *= (i / n) ** 2.2 * 0.22
    dsp.add(out, hiss)
    dsp.add(out, dsp.reverb(out, wet=0.2, size=1.3, damping=0.3), 0, 1.0)
    dsp.fade(out, 0.02, 0.06)
    return out


# --------------------------------------------------------------------------
# Footsteps
# --------------------------------------------------------------------------


def footstep(era: Era, variant: int, rng: dsp.Rng) -> array:
    """One step.  Variants are heel, toe and a softer unshod step."""
    dur = 0.30 + 0.03 * era.index
    n = dsp.n_samples(dur)
    out = dsp.zeros(n)
    weight = (0.8, 1.0, 0.6)[variant % 3]

    if era.id == "stone":
        crunch = dsp.noise_burst(int(0.10 * SR), rng, 0.001, 0.018,
                                 lp=1900.0, hp=180.0, color="pink")
        _place(out, crunch, 0.0, 0.55 * weight)
        # dry twigs and grit
        for k in range(5):
            _place(out, dsp.noise_burst(int(0.010 * SR), rng, 0.0002, 0.0018,
                                        hp=1400.0, lp=6000.0),
                   0.008 + rng.uniform(0.0, 0.07), 0.12 * rng.random())
        thud = dsp.sine_sweep(int(0.12 * SR), 110.0, 55.0, amp=0.5)
        env = dsp.perc_env(len(thud), 0.002, 0.028)
        for i in range(len(thud)):
            thud[i] *= env[i]
        _place(out, thud, 0.0, 0.35 * weight)
    elif era.id == "classical":
        crunch = dsp.noise_burst(int(0.09 * SR), rng, 0.0012, 0.016,
                                 lp=2600.0, hp=260.0, color="pink")
        _place(out, crunch, 0.0, 0.5 * weight)
        slap = dsp.noise_burst(int(0.03 * SR), rng, 0.0003, 0.004,
                               hp=700.0, lp=4000.0)
        _place(out, slap, 0.0, 0.4 * weight)
        jingle = dsp.modal(int(0.16 * SR),
                           ((1580.0, 0.02, 0.2), (2410.0, 0.015, 0.12)),
                           rng, detune=0.01)
        _place(out, jingle, 0.006, 0.18 * weight)
    elif era.id == "medieval":
        vp = (1.0, 0.90, 1.12)[variant % 3]
        glen = 0.12 * (1.0, 1.35, 0.8)[variant % 3]
        click = dsp.noise_burst(int(0.025 * SR), rng, 0.0002, 0.0035,
                                hp=900.0 * vp, lp=7000.0 * vp)
        _place(out, click, 0.0, 0.6 * weight)
        slap = dsp.noise_burst(int(0.08 * SR), rng, 0.0008, 0.012,
                               lp=3200.0 * vp, hp=200.0, color="pink")
        _place(out, slap, 0.0, 0.45 * weight)
        grit = dsp.noise_burst(int(glen * SR), rng, 0.002, 0.03,
                               lp=2400.0 * vp, hp=400.0 * vp, color="pink")
        _place(out, grit, 0.004, 0.2 * weight)
    elif era.id == "industrial":
        crunch = dsp.noise_burst(int(0.11 * SR), rng, 0.0006, 0.020,
                                 lp=4200.0, hp=280.0, color="pink")
        _place(out, crunch, 0.0, 0.5 * weight)
        for k in range(3):
            _place(out, dsp.noise_burst(int(0.008 * SR), rng, 0.0002, 0.0015,
                                        hp=3200.0, lp=11000.0),
                   0.01 + rng.uniform(0.0, 0.05), 0.2 * rng.random())
        rattle = dsp.modal(int(0.18 * SR),
                           ((1180.0, 0.03, 0.18), (1870.0, 0.02, 0.12),
                            (2760.0, 0.014, 0.08)), rng, detune=0.006)
        _place(out, rattle, 0.008, 0.22 * weight)
        thud = dsp.sine_sweep(int(0.10 * SR), 120.0, 58.0, amp=0.45)
        env = dsp.perc_env(len(thud), 0.002, 0.024)
        for i in range(len(thud)):
            thud[i] *= env[i]
        _place(out, thud, 0.0, 0.3 * weight)
    else:  # futuristic
        vp = (1.0, 0.87, 1.16)[variant % 3]
        slen = 0.14 * (1.0, 1.3, 0.85)[variant % 3]
        servo = dsp.square(int(slen * SR),
                           lambda t: 210.0 * vp * (0.55 ** (t / slen)),
                           amp=0.18)
        env = dsp.perc_env(len(servo), 0.004, 0.035)
        for i in range(len(servo)):
            servo[i] *= env[i]
        _place(out, servo, 0.0, 0.5 * weight)
        tick = dsp.modal(int(0.10 * SR),
                         ((1480.0 * vp, 0.012, 0.3),
                          (2210.0 * vp, 0.009, 0.2)),
                         rng, detune=0.004)
        _place(out, tick, 0.012, 0.4 * weight)
        air = dsp.noise_burst(int(0.12 * SR), rng, 0.002, 0.024,
                              lp=2200.0, hp=300.0, color="pink")
        _place(out, air, 0.0, 0.30 * weight)
        thud = dsp.sine_sweep(int(0.11 * SR), 96.0, 44.0, amp=0.4)
        env2 = dsp.perc_env(len(thud), 0.002, 0.026)
        for i in range(len(thud)):
            thud[i] *= env2[i]
        _place(out, thud, 0.0, 0.35 * weight)

    dsp.add(out, dsp.reverb(out, wet=era.space * 0.6, size=0.8, damping=0.55),
            0, 1.0)
    dsp.dc_block(out, 30.0)
    dsp.fade(out, 0.0004, 0.04)
    return out


# --------------------------------------------------------------------------
# Economy and UI
# --------------------------------------------------------------------------


def recruit(era: Era, variant: int, rng: dsp.Rng) -> array:
    """A short 'unit ready' signature: horn, fanfare, whistle or chime."""
    dur = 1.55 + 0.10 * era.index
    n = dsp.n_samples(dur)
    out = dsp.zeros(n)

    if era.id in ("stone", "classical"):
        base = 98.0 if era.id == "stone" else 131.0
        base *= (1.0, 1.122, 0.891)[variant % 3]
        horn = dsp.saw(n, base, amp=0.5)
        form = dsp.biquad(array("d", horn), "bp", 520.0, 1.6)
        form2 = dsp.biquad(array("d", horn), "bp", 1180.0, 2.0)
        buf = dsp.zeros(n)
        dsp.add(buf, form, 0, 0.7)
        dsp.add(buf, form2, 0, 0.35)
        env = dsp.adsr(n, 0.09, 0.25, 0.62, 0.45)
        for i in range(n):
            buf[i] *= env[i]
        out = buf
        if era.id == "classical":
            # a fifth above, entering a moment later
            up = dsp.saw(n, base * 1.5, amp=0.25)
            dsp.biquad(up, "bp", 900.0, 1.4)
            env2 = dsp.adsr(n, 0.14, 0.22, 0.5, 0.4)
            for i in range(n):
                up[i] *= env2[i]
            dsp.add(out, up, int(0.10 * SR), 0.5)
        hit = dsp.modal(int(0.3 * SR), _modes(era, 1.0, 0.7, 0.6),
                        rng, detune=era.detune)
        _place(out, hit, 0.01, 0.22)
    elif era.id == "medieval":
        # three-note brass call: root, third, fifth
        notes = (261.6, 329.6, 392.0) if variant % 2 == 0 else (261.6, 349.2, 523.2)
        for k, f in enumerate(notes):
            nd = int((0.26 if k < 2 else 0.75) * SR)
            v = dsp.saw(nd, f, amp=0.4)
            v2 = dsp.saw(nd, f * 1.005, amp=0.25)
            dsp.add(v, v2)
            dsp.biquad(v, "lp", 2600.0, 0.9)
            env = dsp.adsr(nd, 0.025, 0.10, 0.7, 0.12 if k < 2 else 0.5)
            for i in range(nd):
                v[i] *= env[i]
            _place(out, v, 0.02 + k * 0.20, 0.9)
        _place(out, dsp.modal(int(0.4 * SR), ((523.0, 0.12, 0.2),
                                              (1046.0, 0.08, 0.12)),
                              rng, detune=0.004), 0.0, 0.3)
    elif era.id == "industrial":
        # snare roll then a whistle; the two takes differ in roll length and
        # whistle pitch so a mass recruit does not sound like one file
        vp = (1.0, 0.87)[(variant - 1) % 2]
        for k in range(5 + variant):
            t = k * 0.055
            sn = dsp.noise_burst(int(0.05 * SR), rng, 0.0005, 0.006,
                                 hp=1200.0, lp=7000.0)
            _place(out, sn, t, 0.30 + 0.08 * k)
        whistle_n = int(0.9 * SR)
        w = dsp.sine(whistle_n, 1180.0 * vp, amp=0.38)
        for i in range(whistle_n):
            t = i / SR
            w[i] *= 0.5 + 0.5 * math.sin(TAU * 7.0 * t)
            w[i] *= math.sin(math.pi * min(1.0, i / whistle_n)) ** 0.5
        _place(out, w, 0.34, 0.6)
        thud = dsp.sine_sweep(int(0.2 * SR), 120.0 * vp, 50.0, amp=0.5)
        env = dsp.perc_env(len(thud), 0.002, 0.05)
        for i in range(len(thud)):
            thud[i] *= env[i]
        _place(out, thud, 0.0, 0.6)
        _place(out, thud, 0.30, 0.45)
        # regimental body: a low brass fifth under the whole call
        for f, g in ((58.27, 0.20), (87.31, 0.09)):
            hold = dsp.sine(int(1.35 * SR), f, amp=g)
            henv = dsp.adsr(len(hold), 0.08, 0.2, 0.8, 0.5)
            for i in range(len(hold)):
                hold[i] *= henv[i]
            _place(out, hold, 0.0, 0.8)
    else:
        # futuristic: rising arpeggio, glassy
        notes = (523.25, 659.25, 783.99, 1046.5) if variant % 2 == 0 else \
                (440.0, 587.33, 880.0, 1174.7)
        # a held confirmation under the arpeggio: without it the chime is very
        # sparse and sits 8 dB under the horns of the other eras
        bodyf = 261.63 if variant % 2 == 0 else 220.0
        body = dsp.sine(int(1.25 * SR), bodyf, amp=0.28)
        dsp.add(body, dsp.sine(int(1.25 * SR), bodyf * 1.5, amp=0.12))
        benv = dsp.adsr(len(body), 0.06, 0.15, 0.7, 0.5)
        for i in range(len(body)):
            body[i] *= benv[i]
        _place(out, body, 0.0, 0.5)
        for k, f in enumerate(notes):
            nd = int(0.55 * SR)
            v = dsp.sine(nd, f, amp=0.32)
            dsp.add(v, dsp.sine(nd, f * 2.0, amp=0.10))
            dsp.add(v, dsp.sine(nd, f * 3.01, amp=0.05))
            env = dsp.adsr(nd, 0.008, 0.12, 0.4, 0.30)
            for i in range(nd):
                v[i] *= env[i]
            _place(out, v, 0.03 + k * 0.10, 0.9)
        sub = dsp.sine_sweep(int(0.5 * SR), 90.0, 60.0, amp=0.4)
        env = dsp.perc_env(len(sub), 0.004, 0.12)
        for i in range(len(sub)):
            sub[i] *= env[i]
        _place(out, sub, 0.0, 0.5)

    # ------------------------------------------------------------- effects
    # a final bell so the fanfare resolves instead of stopping short
    if era.id == "futuristic":
        root = 523.25 if variant % 2 == 0 else 587.33
        tail_bell = dsp.modal(int(1.5 * SR),
                              ((root, 0.7, 0.28), (root * 2.01, 0.5, 0.16),
                               (root * 3.02, 0.3, 0.09)), rng, detune=0.003)
        _place(out, tail_bell, 0.55, 0.6)
    dsp.add(out, dsp.reverb(out, wet=0.18 + 0.05 * era.index, size=1.1,
                            damping=0.35), 0, 1.0)
    dsp.dc_block(out, 28.0)
    dsp.fade(out, 0.002, 0.10)
    return out


def resource_collect(kind: str, era: Era, variant: int, rng: dsp.Rng) -> array:
    dur = 0.55
    n = dsp.n_samples(dur)
    out = dsp.zeros(n)

    if kind == "stone":
        base = 880.0 * (1.0, 1.09, 0.92)[(variant - 1) % 3]
        for k, (f, a) in enumerate(((base, 0.5), (base * 1.5, 0.3),
                                    (base * 2.0, 0.15))):
            v = dsp.sine(int(0.26 * SR), f, amp=a)
            env = dsp.perc_env(len(v), 0.001, 0.05 + 0.02 * k)
            for i in range(len(v)):
                v[i] *= env[i]
            _place(out, v, 0.0, 0.7)
        _place(out, dsp.noise_burst(int(0.03 * SR), rng, 0.0002, 0.003,
                                    hp=2200.0, lp=9000.0), 0.0, 0.3)
    elif kind in ("coin", "industrial"):
        # a classical coin rings once and short; the medieval coin is struck
        # twice and rings longer, which is also what makes the two eras read
        # differently at a glance in the HUD
        f0 = (1380.0 + 140.0 * era.index) * (1.0 + 0.05 * (variant - 1))
        tau = 0.045 + 0.022 * era.index
        strikes = (0.0,) if era.id == "classical" else (0.0, 0.038)
        for st in strikes:
            for det in (1.0, 1.004, 1.5):
                v = dsp.sine(int(0.30 * SR), f0 * det, amp=0.4)
                env = dsp.perc_env(len(v), 0.0008, tau)
                for i in range(len(v)):
                    v[i] *= env[i]
                _place(out, v, st, 0.6 if st == 0.0 else 0.35)
            _place(out, dsp.noise_burst(int(0.02 * SR), rng, 0.0002, 0.0025,
                                        hp=3000.0, lp=12000.0), st,
                   0.35 if st == 0.0 else 0.2)
        if kind == "industrial":
            _place(out, dsp.noise_burst(int(0.18 * SR), rng, 0.004, 0.03,
                                        lp=1600.0, hp=400.0, color="pink"),
                   0.03, 0.18)
    else:  # futuristic
        base = 1046.5 if variant % 2 else 1318.5
        for k, f in enumerate((base, base * 1.5)):
            v = dsp.sine(int(0.22 * SR), f, amp=0.4)
            env = dsp.perc_env(len(v), 0.002, 0.035)
            for i in range(len(v)):
                v[i] *= env[i]
            _place(out, v, k * 0.075, 0.7)
        shimmer = dsp.sine(int(0.35 * SR), base * 3.0, amp=0.10)
        env = dsp.perc_env(len(shimmer), 0.004, 0.06)
        for i in range(len(shimmer)):
            shimmer[i] *= env[i]
        _place(out, shimmer, 0.05, 0.4)
        # a short filtered noise swoosh keeps the two variants from being the
        # same two blips at a different pitch
        swoosh = dsp.noise_burst(int(0.12 * SR), rng, 0.01, 0.03,
                                 hp=2000.0, lp=12000.0)
        _place(out, swoosh, 0.0, 0.18)

    dsp.add(out, dsp.reverb(out, wet=0.12, size=0.9, damping=0.4), 0, 1.0)
    dsp.dc_block(out, 40.0)
    dsp.fade(out, 0.0005, 0.06)
    return out


def menu(kind: str, variant: int, rng: dsp.Rng) -> array:
    vp = (1.0, 1.18, 0.86)[(variant - 1) % 3]
    if kind == "hover":
        dur = 0.11 if variant == 1 else 0.09
        out = dsp.zeros(dsp.n_samples(dur))
        v = dsp.sine(int(0.09 * SR), 1860.0 * vp, amp=0.5)
        env = dsp.perc_env(len(v), 0.002, 0.020 if variant == 1 else 0.014)
        for i in range(len(v)):
            v[i] *= env[i]
        _place(out, v, 0.0, 0.6)
        _place(out, dsp.noise_burst(int(0.012 * SR), rng, 0.0002, 0.0015,
                                    hp=3000.0 * vp, lp=12000.0), 0.0, 0.2)
    elif kind == "click":
        dur = 0.20
        out = dsp.zeros(dsp.n_samples(dur))
        for k, f in enumerate((1320.0 * vp, 990.0 * vp)):
            v = dsp.sine(int(0.15 * SR), f, amp=0.45)
            env = dsp.perc_env(len(v), 0.001, 0.028)
            for i in range(len(v)):
                v[i] *= env[i]
            _place(out, v, k * 0.035, 0.8)
        _place(out, dsp.noise_burst(int(0.015 * SR), rng, 0.0002, 0.002,
                                    hp=2500.0 * vp, lp=11000.0), 0.0, 0.25)
    elif kind == "back":
        dur = 0.22
        out = dsp.zeros(dsp.n_samples(dur))
        for k, f in enumerate((990.0, 740.0)):
            v = dsp.sine(int(0.16 * SR), f, amp=0.45)
            env = dsp.perc_env(len(v), 0.001, 0.030)
            for i in range(len(v)):
                v[i] *= env[i]
            _place(out, v, k * 0.040, 0.75)
    elif kind == "confirm":
        dur = 0.48
        n = dsp.n_samples(dur)
        out = dsp.zeros(n)
        for k, f in enumerate((523.25, 783.99, 1046.5)):
            v = dsp.sine(int(0.42 * SR), f, amp=0.30)
            dsp.add(v, dsp.sine(len(v), f * 2.0, amp=0.08))
            env = dsp.adsr(len(v), 0.004, 0.10, 0.35, 0.26)
            for i in range(len(v)):
                v[i] *= env[i]
            _place(out, v, k * 0.045, 0.8)
        dsp.add(out, dsp.reverb(out, wet=0.16, size=1.0, damping=0.4), 0, 1.0)
    else:  # denied
        dur = 0.30
        out = dsp.zeros(dsp.n_samples(dur))
        v = dsp.square(int(0.22 * SR), 116.0, amp=0.35, width=0.35)
        env = dsp.adsr(len(v), 0.004, 0.06, 0.6, 0.12)
        for i in range(len(v)):
            v[i] *= env[i]
        dsp.biquad(v, "lp", 900.0, 0.9)
        _place(out, v, 0.0, 0.9)
        v2 = dsp.square(int(0.18 * SR), 155.0, amp=0.2, width=0.35)
        dsp.biquad(v2, "lp", 800.0, 0.9)
        _place(out, v2, 0.10, 0.4)

    dsp.dc_block(out, 45.0)
    dsp.fade(out, 0.0004, 0.02)
    return out


# --------------------------------------------------------------------------
# Battle events
# --------------------------------------------------------------------------


def base_damage(era: Era, variant: int, rng: dsp.Rng) -> array:
    """A hit landing on the base: low boom, structural crack, falling grit."""
    dur = 1.25 + 0.06 * era.index
    n = dsp.n_samples(dur)
    out = dsp.zeros(n)

    boom = dsp.sine_sweep(n, 96.0 * (1 - 0.03 * variant), 34.0, amp=0.9)
    env = dsp.perc_env(n, 0.004, 0.22)
    for i in range(n):
        boom[i] *= env[i]
    _place(out, boom, 0.0, 0.9)

    crack = dsp.noise_burst(int(0.16 * SR), rng, 0.0006, 0.020,
                            hp=400.0, lp=era.noise_lp * 0.8, color="pink")
    _place(out, crack, 0.0, 0.7)

    body = dsp.modal(n, _modes(era, 0.6 * (1 + 0.02 * variant), 1.1, 0.7),
                     rng, detune=era.detune)
    _place(out, body, 0.0, 0.55)

    creak = _creak(0.55, rng, 320.0, 170.0, 1.6)
    _place(out, creak, 0.10, 0.55)

    for k in range(6):
        _place(out, dsp.noise_burst(int(0.02 * SR), rng, 0.0003, 0.004,
                                    hp=900.0, lp=7000.0),
               0.12 + rng.uniform(0.0, 0.55), 0.10 + 0.08 * rng.random())

    dsp.add(out, dsp.reverb(out, wet=era.space * 1.6 + 0.06, size=1.3,
                            damping=0.4), 0, 1.0)
    dsp.soft_saturate(out, 1.5, makeup=0.94)
    return _finish_impact(out, era, 0.9)


def turret_fire(era: Era, variant: int, rng: dsp.Rng) -> array:
    """The era's defensive structure discharging."""
    vp = (1.0, 0.90)[(variant - 1) % 2]
    if era.id == "stone":
        dur = 0.55
        out = dsp.zeros(dsp.n_samples(dur))
        _place(out, _whoosh(0.34, rng, 260.0 * vp, 720.0 * vp, q=1.5),
               0.0, 0.7)
        thud = dsp.sine_sweep(int(0.16 * SR), 150.0 * vp, 60.0, amp=0.5)
        env = dsp.perc_env(len(thud), 0.002, 0.035)
        for i in range(len(thud)):
            thud[i] *= env[i]
        _place(out, thud, 0.01, 0.5)
        _place(out, dsp.noise_burst(int(0.04 * SR), rng, 0.0002, 0.005,
                                    hp=600.0, lp=4000.0), 0.0, 0.45)
    elif era.id == "classical":
        dur = 0.50
        out = dsp.zeros(dsp.n_samples(dur))
        _place(out, dsp.noise_burst(int(0.03 * SR), rng, 0.0002, 0.004,
                                    hp=700.0, lp=6000.0), 0.0, 0.7)
        latch = dsp.modal(int(0.14 * SR),
                          ((760.0 * vp, 0.025, 0.5), (1240.0 * vp, 0.018, 0.35),
                           (2060.0 * vp, 0.012, 0.2)), rng, detune=0.005)
        _place(out, latch, 0.002, 0.55)
        _place(out, _whoosh(0.28, rng, 480.0 * vp, 1500.0 * vp, q=1.2),
               0.008, 0.35)
        # the bolt leaving a wooden frame: without this the sound is a hiss
        # with no body and sits 6 dB under the rest of the turret family
        thud = dsp.sine_sweep(int(0.18 * SR), 150.0 * vp, 62.0, amp=0.9)
        tenv = dsp.perc_env(len(thud), 0.002, 0.045)
        for i in range(len(thud)):
            thud[i] *= tenv[i]
        _place(out, thud, 0.0, 0.55)
        tok = dsp.modal(int(0.20 * SR),
                        ((320.0 * vp, 0.05, 0.5), (610.0 * vp, 0.03, 0.25)),
                        rng, detune=0.012)
        _place(out, tok, 0.006, 0.35)
    elif era.id == "medieval":
        dur = 0.62
        out = dsp.zeros(dsp.n_samples(dur))
        for k in range(2):
            nd = int(0.36 * SR)
            s = dsp.karplus_strong(nd, (168.0 + 9 * k) * vp, rng, decay=0.996,
                                   brightness=0.6)
            env = dsp.perc_env(nd, 0.0008, 0.07)
            for i in range(nd):
                s[i] *= env[i]
            dsp.biquad(s, "lp", 4500.0, 0.7)
            _place(out, s, k * 0.06, 0.45)
            _place(out, _whoosh(0.25, rng, 550.0 * vp, 1700.0 * vp, q=1.3),
                   k * 0.06, 0.28)
            _place(out, dsp.noise_burst(int(0.02 * SR), rng, 0.0002, 0.0025,
                                        hp=1500.0, lp=8000.0),
                   k * 0.06, 0.3)
    elif era.id == "industrial":
        dur = 0.85
        out = dsp.zeros(dsp.n_samples(dur))
        crack = dsp.noise_burst(int(0.02 * SR), rng, 0.0001, 0.0025,
                                hp=900.0, lp=15000.0)
        _place(out, crack, 0.0, 0.9)
        blast = dsp.noise_burst(int(0.24 * SR), rng, 0.001, 0.028,
                                lp=2000.0, hp=100.0, color="pink")
        _place(out, blast, 0.001, 0.8)
        boom = dsp.sine_sweep(int(0.40 * SR), 130.0 * vp, 38.0, amp=0.9)
        env = dsp.perc_env(len(boom), 0.002, 0.07)
        for i in range(len(boom)):
            boom[i] *= env[i]
        _place(out, boom, 0.0, 0.85)
        mech = dsp.modal(int(0.30 * SR),
                         ((620.0, 0.04, 0.3), (1130.0, 0.03, 0.2),
                          (1780.0, 0.02, 0.12)), rng, detune=0.006)
        _place(out, mech, 0.03, 0.3)
    else:
        dur = 0.62 if variant == 1 else 0.78
        out = dsp.zeros(dsp.n_samples(dur))
        shots = ((0.0, 1.0),) if variant == 1 else ((0.0, 1.0), (0.075, 0.55))
        for off, g in shots:
            pulse = dsp.sine_sweep(int(0.22 * SR), 2800.0 * vp,
                                   480.0 * vp, amp=0.6)
            env = dsp.perc_env(len(pulse), 0.0008, 0.045)
            for i in range(len(pulse)):
                pulse[i] *= env[i]
            _place(out, pulse, off, 0.6 * g)
            _place(out, dsp.noise_burst(int(0.10 * SR), rng, 0.0003, 0.010,
                                        hp=2400.0, lp=13000.0), off, 0.4 * g)
            sub = dsp.sine_sweep(int(0.30 * SR), 150.0 * vp, 44.0, amp=0.7)
            env2 = dsp.perc_env(len(sub), 0.002, 0.06)
            for i in range(len(sub)):
                sub[i] *= env2[i]
            _place(out, sub, off, 0.6 * g)
        hum = dsp.sine(int(0.34 * SR), 740.0 * vp, amp=0.12)
        env3 = dsp.perc_env(len(hum), 0.004, 0.08)
        for i in range(len(hum)):
            hum[i] *= env3[i]
        _place(out, hum, 0.01, 0.4)

    dsp.add(out, dsp.reverb(out, wet=era.space * 1.3 + 0.05, size=1.2,
                            damping=0.38), 0, 1.0)
    dsp.soft_saturate(out, era.drive * 0.8, makeup=0.95)
    return _finish_impact(out, era, 0.85)


def structure_destroy(era: Era, variant: int, rng: dsp.Rng) -> array:
    """A turret coming apart: crack, collapse, debris, settling dust."""
    vp = (1.0, 0.90)[(variant - 1) % 2]
    dur = (2.9 if variant == 1 else 3.15) + 0.1 * era.index
    n = dsp.n_samples(dur)
    out = dsp.zeros(n)

    # 1. the giving-way crack
    crack = dsp.noise_burst(int(0.05 * SR), rng, 0.0002, 0.006,
                            hp=300.0, lp=era.noise_lp)
    _place(out, crack, 0.0, 0.9)
    body = dsp.modal(int(0.9 * SR), _modes(era, 0.8 * vp, 0.8, 0.9),
                     rng, detune=era.detune * 1.2)
    _place(out, body, 0.0, 0.6)

    # 2. the collapse: brown rumble swelling then falling away
    rumble_n = int((1.15 if variant == 1 else 1.5) * SR)
    rumble = dsp.brown(rumble_n, rng)
    dsp.biquad(rumble, "lp", 420.0 * vp, 0.8)
    for i in range(rumble_n):
        t = i / rumble_n
        env = math.sin(math.pi * min(1.0, t * 1.15)) ** 0.7
        rumble[i] *= env * 0.85
    _place(out, rumble, 0.06, 0.9)

    # 3. structural groans while it goes
    for t in (0.12, 0.42, 0.75):
        _place(out, _creak(0.42, rng, 280.0 * vp, 130.0, 1.4), t, 0.5)

    # 4. debris: many grains, denser early
    for k in range(14 if variant == 1 else 19):
        t = 0.20 + (rng.random() ** 1.5) * 1.9
        g = dsp.noise_burst(int(0.03 * SR), rng, 0.0003, 0.004,
                            hp=(700.0 + 500.0 * rng.random()) * vp,
                            lp=7000.0, color="pink")
        _place(out, g, t, 0.22 * (0.4 + rng.random()))

    # 5. the settle
    settle = dsp.sine_sweep(int(0.5 * SR), 78.0 * vp, 32.0, amp=0.7)
    env = dsp.perc_env(len(settle), 0.006, 0.14)
    for i in range(len(settle)):
        settle[i] *= env[i]
    _place(out, settle, 1.45, 0.8)

    # 6. dust tail
    dust = dsp.pink(n, rng)
    dsp.biquad(dust, "bp", 2400.0, 0.8)
    for i in range(n):
        x = i / n
        dust[i] *= max(0.0, (x - 0.25)) ** 1.5 * 0.10
    dsp.add(out, dust)

    dsp.add(out, dsp.reverb(out, wet=era.space * 1.8 + 0.08, size=1.5,
                            damping=0.42), 0, 1.0)
    dsp.dc_block(out, 24.0)
    dsp.soft_saturate(out, 1.5, makeup=0.94)
    dsp.fade(out, 0.0006, 0.25)
    return out


# --------------------------------------------------------------------------
# Outcomes: a unit falling, a base falling, a structure going up
# --------------------------------------------------------------------------


def _rumble(dur: float, rng: dsp.Rng, f0: float, f1: float,
            attack: float = 0.08, release: float = 0.9,
            amp: float = 1.0) -> array:
    """Low noise through a falling low-pass: the sound of mass moving."""
    n = dsp.n_samples(dur)
    src = dsp.brown(n, rng)
    out = dsp.zeros(n)
    y = 0.0
    a = 0.9
    for i in range(n):
        if (i & 63) == 0:
            t = i / max(1, n - 1)
            fc = f0 * (f1 / f0) ** t
            a = math.exp(-TAU * max(20.0, fc) / SR)
        y = (1.0 - a) * src[i] + a * y
        out[i] = y
    for i in range(n):
        t = i / max(1, n - 1)
        if t < attack:
            env = (t / attack) ** 0.6
        else:
            env = max(0.0, 1.0 - (t - attack) / max(0.01, 1.0 - attack)) ** 1.6
        out[i] *= env * amp * 1.8
    return out


def unit_death(era: Era, variant: int, rng: dsp.Rng) -> array:
    """One unit falling: body weight, cloth and gear, and then silence."""
    dur = 0.88 + 0.03 * era.index
    n = dsp.n_samples(dur)
    out = dsp.zeros(n)
    vp = (1.0, 0.93)[(variant - 1) % 2]

    # the body lands, on the frame the unit dies
    thud = dsp.sine_sweep(int(0.30 * SR), 115.0 * vp, 42.0, amp=0.85)
    tenv = dsp.perc_env(len(thud), 0.001, 0.055)
    for i in range(len(thud)):
        thud[i] *= tenv[i]
    _place(out, thud, 0.0, 0.60)
    _place(out, dsp.noise_burst(int(0.06 * SR), rng, 0.0004, 0.010,
                                lp=1400.0, hp=80.0, color="pink"),
           0.0, 0.50)

    # cloth and gear settling
    rustle = dsp.noise_burst(int(0.45 * SR), rng, 0.03, 0.16,
                             hp=700.0 * vp, lp=3600.0, color="pink")
    _place(out, rustle, 0.10, 0.45)

    if era.index >= 1:
        # metal equipment hitting the ground: loud enough to carry the era,
        # and tuned upward as the armour gets harder and thinner
        cs = 1.0 + 0.15 * (era.index - 1)
        clatter = dsp.modal(int(0.60 * SR),
                            ((520.0 * vp * cs, 0.10, 0.36),
                             (980.0 * vp * cs, 0.07, 0.26),
                             (1680.0 * vp * cs, 0.05, 0.18),
                             (2640.0 * vp * cs, 0.03, 0.11),
                             (3820.0 * vp * cs, 0.02, 0.06)),
                            rng, detune=era.detune * 2.0)
        _place(out, clatter, 0.07, 0.85)
        for k in range(3):
            _place(out, dsp.noise_burst(int(0.02 * SR), rng, 0.0002, 0.0025,
                                        hp=1800.0, lp=10000.0),
                   0.10 + rng.uniform(0.0, 0.30), 0.18)
    else:
        # bone and wood, not metal
        knock = dsp.modal(int(0.40 * SR),
                          ((690.0 * vp, 0.045, 0.35),
                           (1180.0 * vp, 0.03, 0.20),
                           (1760.0 * vp, 0.02, 0.10)), rng, detune=0.014)
        _place(out, knock, 0.06, 0.70)

    if era.id == "futuristic":
        power = dsp.square(int(0.40 * SR),
                           lambda t: 900.0 * (0.12 ** (t / 0.40)), amp=0.16)
        penv = dsp.perc_env(len(power), 0.004, 0.12)
        for i in range(len(power)):
            power[i] *= penv[i]
        dsp.biquad(power, "lp", 3200.0, 0.8)
        _place(out, power, 0.05, 0.7)
        _place(out, dsp.noise_burst(int(0.05 * SR), rng, 0.0002, 0.004,
                                    hp=3500.0, lp=13000.0), 0.03, 0.35)

    _place(out, dsp.noise_burst(int(0.10 * SR), rng, 0.002, 0.02,
                                lp=900.0, hp=120.0, color="pink"),
           0.35, 0.12)
    # the last of the gear settling, so the file does not end mid-nothing
    _place(out, dsp.noise_burst(int(0.12 * SR), rng, 0.002, 0.03,
                                lp=1200.0, hp=200.0, color="pink"),
           0.60, 0.10)
    settle = dsp.sine_sweep(int(0.18 * SR), 90.0 * vp, 48.0, amp=0.30)
    senv = dsp.perc_env(len(settle), 0.002, 0.03)
    for i in range(len(settle)):
        settle[i] *= senv[i]
    _place(out, settle, 0.60, 0.30)
    dsp.add(out, dsp.reverb(out, wet=era.space * 1.2 + 0.04, size=1.1,
                            damping=0.5), 0, 1.0)
    dsp.dc_block(out, 26.0)
    dsp.fade(out, 0.0005, 0.12)
    return out


def base_destroy(era: Era, variant: int, rng: dsp.Rng) -> array:
    """The base falls: bigger, longer and lower than a turret collapse."""
    dur = 4.2 + 0.1 * era.index
    n = dsp.n_samples(dur)
    out = dsp.zeros(n)
    vp = (1.0, 0.90)[(variant - 1) % 2]

    # the blow that ends it
    crack = dsp.noise_burst(int(0.06 * SR), rng, 0.0002, 0.008,
                            hp=250.0, lp=era.noise_lp * vp)
    _place(out, crack, 0.0, 0.9)
    body = dsp.modal(int(1.4 * SR), _modes(era, 0.62 * vp, 1.6, 0.8),
                     rng, detune=era.detune * 1.5)
    _place(out, body, 0.0, 0.65)

    # sub drop: the part you feel
    sub = dsp.sine_sweep(int(1.1 * SR), 74.0 * vp, 26.0, amp=1.0)
    senv = dsp.perc_env(len(sub), 0.004, 0.30)
    for i in range(len(sub)):
        sub[i] *= senv[i]
    _place(out, sub, 0.0, 0.95)

    # the collapse itself
    _place(out, _rumble(2.9, rng, 700.0 * vp, 110.0 * vp, attack=0.10,
                        amp=0.9), 0.05, 0.9)
    for t in (0.25, 0.85, 1.45, 2.05):
        _place(out, _creak(0.55, rng, 300.0 * vp, 120.0, 1.5), t, 0.45)
    for k in range(18 if variant == 1 else 24):
        t = 0.30 + (rng.random() ** 1.3) * 2.4
        _place(out, dsp.noise_burst(int(0.04 * SR), rng, 0.0003, 0.005,
                                    hp=(600.0 + 600.0 * rng.random()) * vp,
                                    lp=8000.0, color="pink"),
               t, 0.20 * (0.4 + rng.random()))

    # dust and the last settling crack
    dust = dsp.pink(n, rng)
    dsp.biquad(dust, "bp", 1800.0, 0.8)
    for i in range(n):
        x = i / n
        dust[i] *= max(0.0, (x - 0.2)) ** 1.4 * 0.10
    dsp.add(out, dust)
    _place(out, _rumble(1.2, rng, 260.0, 60.0, attack=0.02, amp=0.6), 2.6, 0.7)

    dsp.add(out, dsp.reverb(out, wet=era.space * 2.0 + 0.08, size=1.7,
                            damping=0.4), 0, 1.0)
    dsp.dc_block(out, 22.0)
    dsp.soft_saturate(out, 1.4, makeup=0.95)
    dsp.fade(out, 0.0008, 0.35)
    return out


def structure_built(era: Era, variant: int, rng: dsp.Rng) -> array:
    """A structure being raised or upgraded: work, then confirmation."""
    dur = 1.45
    n = dsp.n_samples(dur)
    out = dsp.zeros(n)
    vp = (1.0, 0.92)[(variant - 1) % 2]

    # three hammer strokes on the era's material
    for k, t in enumerate((0.0, 0.17, 0.34)):
        _place(out, dsp.noise_burst(int(0.03 * SR), rng, 0.0002, 0.004,
                                    hp=900.0 * vp, lp=7000.0 * vp),
               t, 0.5 + 0.06 * k)
        hit = dsp.modal(int(0.30 * SR),
                        ((410.0 * vp, 0.05, 0.40),
                         (760.0 * vp, 0.035, 0.26),
                         (1310.0 * vp, 0.022, 0.16)),
                        rng, detune=era.detune * 1.5)
        _place(out, hit, t, 0.45)
        _place(out, dsp.sine_sweep(int(0.12 * SR), 120.0 * vp, 60.0,
                                   amp=0.4), t, 0.35)

    # the confirmation: a rising pair over the era's chord
    base = 261.63 if era.index < 3 else 220.0
    for k, mult in enumerate((1.0, 1.5, 2.0)):
        v = dsp.sine(int(0.85 * SR), base * mult * vp, amp=0.22)
        env = dsp.adsr(len(v), 0.01, 0.12, 0.35, 0.45)
        for i in range(len(v)):
            v[i] *= env[i]
        _place(out, v, 0.42 + 0.05 * k, 0.8)

    dsp.add(out, dsp.reverb(out, wet=0.16 + 0.04 * era.index, size=1.1,
                            damping=0.42), 0, 1.0)
    dsp.dc_block(out, 30.0)
    dsp.fade(out, 0.002, 0.10)
    return out


# --------------------------------------------------------------------------
# Progression and results
# --------------------------------------------------------------------------


def era_advance(to_index: int, rng: dsp.Rng) -> array:
    """The moment an age turns over: a swell, an impact, a fanfare."""
    era = era_at(to_index)
    dur = 5.0
    n = dsp.n_samples(dur)
    out = dsp.zeros(n)

    # 0. the world reacts at once: a low swell onset so the event is heard on
    #    the frame it fires, before the build-up becomes audible
    onset = dsp.sine_sweep(int(0.55 * SR), 92.0, 40.0, amp=0.5)
    oenv = dsp.perc_env(len(onset), 0.002, 0.10)
    for i in range(len(onset)):
        onset[i] *= oenv[i]
    _place(out, onset, 0.0, 0.45)
    _place(out, dsp.noise_burst(int(0.06 * SR), rng, 0.0003, 0.007,
                                hp=1100.0, lp=9000.0), 0.0, 0.40)

    # 1. swell: filtered noise + rising fifth, 0 -> 1.55 s
    swell_n = int(1.55 * SR)
    swell = dsp.pink(swell_n, rng)
    swept = dsp.svf_sweep(swell, 180.0, 3400.0, q=1.1, mode="bp")
    for i in range(swell_n):
        x = i / swell_n
        swept[i] *= (x ** 2.0) * 0.55
    _place(out, swept, 0.0, 0.9)
    rise = dsp.sine(swell_n, lambda t: 110.0 * (3.0 ** (t / 1.55)), amp=0.18)
    for i in range(swell_n):
        rise[i] *= (i / swell_n) ** 1.5
    _place(out, rise, 0.0, 0.8)

    # 2. the arrival
    impact = dsp.modal(int(1.6 * SR),
                       _modes(era, 1.0, 1.4, 0.9) + ((92.0, 0.5, 0.5),),
                       rng, detune=era.detune)
    _place(out, impact, 1.55, 0.7)
    boom = dsp.sine_sweep(int(0.7 * SR), 120.0, 34.0, amp=0.8)
    env = dsp.perc_env(len(boom), 0.003, 0.16)
    for i in range(len(boom)):
        boom[i] *= env[i]
    _place(out, boom, 1.55, 0.85)
    crash = dsp.noise_burst(int(0.5 * SR), rng, 0.001, 0.06,
                            hp=200.0, lp=era.noise_lp, color="pink")
    _place(out, crash, 1.55, 0.5)

    # 3. fanfare on the new era's chord
    if to_index <= 2:
        root = 130.81 if to_index == 1 else 174.61
        chord = (1.0, 1.25, 1.5, 2.0)
    elif to_index == 3:
        root = 146.83
        chord = (1.0, 1.2, 1.5, 1.8)
    else:
        root = 155.56
        chord = (1.0, 1.335, 1.5, 2.0, 2.67)

    for k, mult in enumerate(chord):
        f = root * mult
        nd = int((3.0 - 0.25 * k) * SR)
        if era.id in ("stone", "classical"):
            v = dsp.saw(nd, f, amp=0.20)
            dsp.biquad(v, "lp", 1800.0 + 700.0 * to_index, 0.8)
        elif era.id == "medieval":
            v = dsp.saw(nd, f, amp=0.18)
            dsp.add(v, dsp.saw(nd, f * 1.004, amp=0.12))
            dsp.biquad(v, "lp", 3000.0, 0.8)
        elif era.id == "industrial":
            v = dsp.saw(nd, f, amp=0.16)
            dsp.biquad(v, "peak", 1200.0, 1.2, 4.0)
            dsp.biquad(v, "lp", 4200.0, 0.7)
        else:
            v = dsp.saw(nd, f, amp=0.14)
            dsp.add(v, dsp.sine(nd, f * 2.0, amp=0.06))
            dsp.biquad(v, "lp", 5200.0, 0.7)
        env = dsp.adsr(nd, 0.05, 0.5, 0.55, 1.0)
        for i in range(nd):
            v[i] *= env[i]
        _place(out, v, 1.72 + 0.05 * k, 0.85)

    # 4. bell marking the new age
    bell_n = int(2.6 * SR)
    bell = dsp.modal(bell_n,
                     ((root * 2.0, 1.0, 0.30), (root * 3.0, 0.7, 0.18),
                      (root * 4.16, 0.5, 0.12), (root * 5.4, 0.3, 0.08)),
                     rng, detune=0.004)
    _place(out, bell, 1.78, 0.7)

    # 5. a held low fifth that carries the fanfare to the end of the file, so
    #    the event does not stop dead while the next scene is still loading
    hold = dsp.sine(int(3.35 * SR), root * 0.5, amp=0.16)
    dsp.add(hold, dsp.sine(len(hold), root * 0.75, amp=0.07))
    henv = dsp.adsr(len(hold), 0.06, 0.4, 0.85, 1.5)
    for i in range(len(hold)):
        hold[i] *= henv[i]
    _place(out, hold, 1.62, 0.9)

    dsp.add(out, dsp.reverb(out, wet=0.24, size=1.6, damping=0.35), 0, 1.0)
    dsp.dc_block(out, 26.0)
    dsp.fade(out, 0.01, 0.4)
    return out


def jingle(kind: str, variant: int, rng: dsp.Rng) -> array:
    """Victory and defeat: short orchestral-synth statements, not loops."""
    n = dsp.n_samples(5.0 if kind == "victory" else 5.2)
    out = dsp.zeros(n)

    if kind == "victory":
        if variant == 0:
            prog = ((0.0, 261.63, (1.0, 1.26, 1.5)),
                    (0.55, 349.23, (1.0, 1.26, 1.5)),
                    (1.10, 392.0, (1.0, 1.25, 1.5)),
                    (1.65, 523.25, (1.0, 1.26, 1.5, 2.0)))
        else:
            prog = ((0.0, 220.0, (1.0, 1.2, 1.5)),
                    (0.60, 261.63, (1.0, 1.2, 1.5)),
                    (1.20, 329.63, (1.0, 1.25, 1.5)),
                    (1.80, 440.0, (1.0, 1.25, 1.5, 2.0)))
        for start, root, ratios in prog:
            hold = 0.62 if start < 1.7 else 2.6
            for k, r in enumerate(ratios):
                f = root * r
                nd = int((hold + 0.4) * SR)
                v = dsp.saw(nd, f, amp=0.13)
                dsp.add(v, dsp.saw(nd, f * 1.003, amp=0.09))
                dsp.biquad(v, "lp", 2600.0, 0.8)
                env = dsp.adsr(nd, 0.02, 0.15, 0.55, 0.5)
                for i in range(nd):
                    v[i] *= env[i]
                _place(out, v, start, 0.9)
            # timpani
            tb = dsp.sine_sweep(int(0.6 * SR), root * 0.5, root * 0.32, amp=0.5)
            env = dsp.perc_env(len(tb), 0.003, 0.12)
            for i in range(len(tb)):
                tb[i] *= env[i]
            _place(out, tb, start, 0.55)
        bell = dsp.modal(int(3.0 * SR),
                         ((1046.5, 1.2, 0.18), (1568.0, 0.9, 0.12),
                          (2093.0, 0.6, 0.08)), rng, detune=0.003)
        _place(out, bell, 1.65, 0.7)
    else:
        if variant == 0:
            prog = ((0.0, 196.0, (1.0, 1.19, 1.5)),
                    (0.70, 174.61, (1.0, 1.19, 1.5)),
                    (1.40, 146.83, (1.0, 1.19, 1.41)),
                    (2.10, 130.81, (1.0, 1.19, 1.5)))
            tolls = ()
        else:
            # the second defeat is slower and lower, with a tolling bell on each
            # chord: the two stingers must not be the same take at a new pitch
            prog = ((0.0, 174.61, (1.0, 1.19, 1.5)),
                    (0.95, 155.56, (1.0, 1.19, 1.41)),
                    (1.85, 138.59, (1.0, 1.12, 1.41)),
                    (2.85, 116.54, (1.0, 1.06, 1.41)))
            tolls = (0.0, 0.95, 1.85, 2.85)
        for start, root, ratios in prog:
            hold = 0.66 if start < 2.0 else 2.4
            for r in ratios:
                f = root * r
                nd = int((hold + 0.6) * SR)
                v = dsp.saw(nd, f, amp=0.10)
                dsp.add(v, dsp.saw(nd, f * 0.997, amp=0.07))
                dsp.biquad(v, "lp", 1100.0, 0.7)
                env = dsp.adsr(nd, 0.05, 0.2, 0.5, 0.7)
                for i in range(nd):
                    v[i] *= env[i]
                _place(out, v, start, 0.75)
            tb = dsp.sine_sweep(int(0.8 * SR), root * 0.5, root * 0.28, amp=0.5)
            env = dsp.perc_env(len(tb), 0.006, 0.16)
            for i in range(len(tb)):
                tb[i] *= env[i]
            _place(out, tb, start, 0.5)
        # low drone underneath, fading in and out with the progression
        drone = dsp.sine(n, 65.41, amp=0.09)
        for i in range(n):
            drone[i] *= min(1.0, i / (0.4 * SR)) * max(
                0.0, 1.0 - max(0.0, (i / SR - 3.8) / 1.4))
        dsp.add(out, drone)
        # tolling bell on each chord for the slower second take
        toll_f = 98.0
        for start in tolls:
            toll = dsp.modal(int(2.0 * SR),
                             ((toll_f, 0.9, 0.22), (toll_f * 2.02, 0.6, 0.12),
                              (toll_f * 2.97, 0.4, 0.07)), rng, detune=0.003)
            _place(out, toll, start, 0.7)
        # a dissonant shadow over the last chord
        shadow = dsp.modal(int(2.2 * SR),
                           ((155.56, 1.4, 0.10), (164.81, 1.2, 0.07)),
                           rng, detune=0.0)
        _place(out, shadow, 2.6, 0.6)

    dsp.add(out, dsp.reverb(out, wet=0.26, size=1.7, damping=0.35), 0, 1.0)
    dsp.dc_block(out, 24.0)
    dsp.fade(out, 0.004, 0.5)
    return out
