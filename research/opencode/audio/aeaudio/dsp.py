"""Deterministic, dependency-free DSP primitives.

Everything here is pure Python + the standard library.  There is no numpy, no
scipy, no soundfile, no external binary.  Nothing reads the clock or the
network, and no random source is used that is not explicitly seeded, so two
runs of the pipeline from the same catalogue produce byte-identical WAV files.

Conventions
-----------
* A "buffer" is an ``array('d')`` of mono float samples in roughly [-1, 1].
* A "block" is a ``list`` of buffers (one per channel).
* Frequencies are in Hz, times in seconds, gains linear (1.0 == unity).
* Every generator takes an explicit sample count so the caller owns duration.
"""

from __future__ import annotations

import math
from array import array

SR = 44100
TAU = 2.0 * math.pi

# --------------------------------------------------------------------------
# Deterministic randomness (splitmix64)
# --------------------------------------------------------------------------

_MASK64 = (1 << 64) - 1
_GOLDEN = 0x9E3779B97F4A7C15


class Rng:
    """splitmix64 - small, fast and identical on every Python version.

    ``random.Random`` is not used on purpose: its stream is an implementation
    detail that may change, while this generator is defined by integer
    arithmetic alone.
    """

    __slots__ = ("state", "_spare")

    def __init__(self, seed: int) -> None:
        self.state = int(seed) & _MASK64
        self._spare = None

    def u64(self) -> int:
        self.state = (self.state + _GOLDEN) & _MASK64
        z = self.state
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & _MASK64
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & _MASK64
        return z ^ (z >> 31)

    def random(self) -> float:
        """Uniform in [0, 1)."""
        return (self.u64() >> 11) * (1.0 / 9007199254740992.0)

    def uniform(self, a: float, b: float) -> float:
        return a + (b - a) * self.random()

    def signed(self) -> float:
        """Uniform in [-1, 1)."""
        return 2.0 * self.random() - 1.0

    def gauss(self) -> float:
        """Standard normal, Box-Muller with a cached spare."""
        if self._spare is not None:
            v = self._spare
            self._spare = None
            return v
        while True:
            u = 2.0 * self.random() - 1.0
            v = 2.0 * self.random() - 1.0
            s = u * u + v * v
            if 0.0 < s < 1.0:
                break
        m = math.sqrt(-2.0 * math.log(s) / s)
        self._spare = v * m
        return u * m

    def below(self, n: int) -> int:
        return self.u64() % n

    def pick(self, seq):
        return seq[self.u64() % len(seq)]

    def fork(self, *labels) -> "Rng":
        """A child generator whose seed depends only on labels + current state."""
        h = 0xCBF29CE484222325
        for part in (self.state,) + labels:
            text = str(part)
            for ch in text.encode("utf-8"):
                h = ((h ^ ch) * 0x100000001B3) & _MASK64
        return Rng(h ^ self.u64())


def seed_from(*parts) -> int:
    """Stable seed from arbitrary labels (FNV-1a, no reliance on hash())."""
    h = 0xCBF29CE484222325
    for part in parts:
        for ch in str(part).encode("utf-8"):
            h = ((h ^ ch) * 0x100000001B3) & _MASK64
    return h


# --------------------------------------------------------------------------
# Buffer helpers
# --------------------------------------------------------------------------


def zeros(n: int) -> array:
    return array("d", bytes(8 * max(0, n)))


def n_samples(seconds: float) -> int:
    return int(round(seconds * SR))


def add(dst: array, src, offset: int = 0, gain: float = 1.0) -> None:
    """Add ``src`` into ``dst`` at ``offset``, clipped to the destination."""
    if offset < 0:
        src = src[-offset:]
        offset = 0
    n = len(dst)
    end = min(n, offset + len(src))
    if gain == 1.0:
        for i in range(offset, end):
            dst[i] += src[i - offset]
    else:
        for i in range(offset, end):
            dst[i] += src[i - offset] * gain


def gain(buf: array, g: float) -> array:
    for i in range(len(buf)):
        buf[i] *= g
    return buf


def peak(buf) -> float:
    p = 0.0
    for v in buf:
        a = -v if v < 0.0 else v
        if a > p:
            p = a
    return p


def rms(buf) -> float:
    if not len(buf):
        return 0.0
    s = 0.0
    for v in buf:
        s += v * v
    return math.sqrt(s / len(buf))


def db_to_lin(db: float) -> float:
    return 10.0 ** (db / 20.0)


def lin_to_db(x: float) -> float:
    return -200.0 if x <= 1e-10 else 20.0 * math.log10(x)


def normalize_peak(buf: array, target_db: float = -1.0) -> float:
    """Scale so the absolute peak sits at ``target_db``. Returns applied gain."""
    p = peak(buf)
    if p <= 0.0:
        return 0.0
    g = db_to_lin(target_db) / p
    gain(buf, g)
    return g


def normalize_rms(buf: array, target_db: float, ceiling_db: float = -1.0) -> float:
    """Scale to an RMS target but never let the peak exceed ``ceiling_db``."""
    r = rms(buf)
    if r <= 0.0:
        return 0.0
    g = db_to_lin(target_db) / r
    p = peak(buf)
    if p * g > db_to_lin(ceiling_db):
        g = db_to_lin(ceiling_db) / p
    gain(buf, g)
    return g


def fade(buf: array, fade_in: float = 0.0, fade_out: float = 0.0,
         curve: str = "cos") -> array:
    """Raised-cosine fade in/out.  A tiny fade prevents boundary clicks."""
    n = len(buf)
    fi = min(n, max(0, int(fade_in * SR)))
    fo = min(n, max(0, int(fade_out * SR)))
    for i in range(fi):
        x = i / fi
        w = 0.5 - 0.5 * math.cos(math.pi * x) if curve == "cos" else x
        buf[i] *= w
    for i in range(fo):
        x = i / fo
        # i counts back from the final sample, so the weight must be 0 at the
        # last sample and rise to 1 at the start of the fade region
        w = 0.5 - 0.5 * math.cos(math.pi * x) if curve == "cos" else x
        buf[n - 1 - i] *= w
    return buf


def dc_block(buf: array, cutoff: float = 18.0) -> array:
    """One-pole high-pass; removes DC and sub-audible rumble."""
    a = math.exp(-TAU * cutoff / SR)
    x1 = 0.0
    y1 = 0.0
    for i in range(len(buf)):
        x = buf[i]
        y = x - x1 + a * y1
        x1 = x
        y1 = y
        buf[i] = y
    return buf


def soft_saturate(buf: array, drive: float = 2.0, makeup: float = 1.0) -> array:
    """tanh saturation, normalised so unity input stays near unity."""
    inv = 1.0 / math.tanh(drive)
    for i in range(len(buf)):
        buf[i] = math.tanh(buf[i] * drive) * inv * makeup
    return buf


# --------------------------------------------------------------------------
# Envelopes
# --------------------------------------------------------------------------


def perc_env(n: int, attack: float = 0.001, tau: float = 0.15,
             curve: float = 1.0) -> array:
    """Exponential percussive envelope: linear attack, exp decay."""
    out = zeros(n)
    a = max(1, int(attack * SR))
    d = math.exp(-1.0 / max(1e-6, tau * SR))
    g = 0.0
    for i in range(n):
        if i < a:
            g = i / a
        else:
            g *= d
            if curve != 1.0:
                gv = g ** curve
            else:
                gv = g
            out[i] = gv
            continue
        out[i] = g
    return out


def adsr(n: int, attack: float, decay: float, sustain: float,
         release: float) -> array:
    """Classic four-stage envelope over exactly ``n`` samples."""
    out = zeros(n)
    a = max(1, int(attack * SR))
    d = max(1, int(decay * SR))
    r = max(1, int(release * SR))
    s = max(0, n - a - d - r)
    i = 0
    for k in range(min(a, n)):
        out[i] = k / a
        i += 1
    for k in range(min(d, n - i)):
        out[i] = 1.0 + (sustain - 1.0) * (k / d)
        i += 1
    for _ in range(min(s, n - i)):
        out[i] = sustain
        i += 1
    for k in range(min(r, n - i)):
        out[i] = sustain * (1.0 - k / r)
        i += 1
    while i < n:
        out[i] = 0.0
        i += 1
    return out


def shape_curve(buf: array, curve: float) -> array:
    """Raise an envelope-shaped buffer to a power (curve > 1 == tighter)."""
    for i in range(len(buf)):
        v = buf[i]
        if v < 0.0:
            v = 0.0
        buf[i] = v ** curve
    return buf


# --------------------------------------------------------------------------
# Filters
# --------------------------------------------------------------------------


def one_pole_lp(buf: array, fc: float) -> array:
    a = math.exp(-TAU * max(1.0, fc) / SR)
    y = 0.0
    for i in range(len(buf)):
        y = (1.0 - a) * buf[i] + a * y
        buf[i] = y
    return buf


def one_pole_hp(buf: array, fc: float) -> array:
    a = math.exp(-TAU * max(1.0, fc) / SR)
    x1 = 0.0
    y = 0.0
    for i in range(len(buf)):
        x = buf[i]
        y = a * (y + x - x1)
        x1 = x
        buf[i] = y
    return buf


def biquad_coeffs(kind: str, fc: float, q: float = 0.707,
                  gain_db: float = 0.0) -> tuple:
    """RBJ audio-EQ-cookbook coefficients, normalised by a0."""
    fc = min(max(fc, 8.0), SR * 0.49)
    w0 = TAU * fc / SR
    cw = math.cos(w0)
    sw = math.sin(w0)
    alpha = sw / (2.0 * max(0.05, q))
    if kind == "lp":
        b0 = (1.0 - cw) * 0.5
        b1 = 1.0 - cw
        b2 = b0
        a0 = 1.0 + alpha
        a1 = -2.0 * cw
        a2 = 1.0 - alpha
    elif kind == "hp":
        b0 = (1.0 + cw) * 0.5
        b1 = -(1.0 + cw)
        b2 = b0
        a0 = 1.0 + alpha
        a1 = -2.0 * cw
        a2 = 1.0 - alpha
    elif kind == "bp":
        b0 = alpha
        b1 = 0.0
        b2 = -alpha
        a0 = 1.0 + alpha
        a1 = -2.0 * cw
        a2 = 1.0 - alpha
    elif kind == "notch":
        b0 = 1.0
        b1 = -2.0 * cw
        b2 = 1.0
        a0 = 1.0 + alpha
        a1 = -2.0 * cw
        a2 = 1.0 - alpha
    elif kind == "peak":
        A = 10.0 ** (gain_db / 40.0)
        b0 = 1.0 + alpha * A
        b1 = -2.0 * cw
        b2 = 1.0 - alpha * A
        a0 = 1.0 + alpha / A
        a1 = -2.0 * cw
        a2 = 1.0 - alpha / A
    elif kind == "lowshelf":
        A = 10.0 ** (gain_db / 40.0)
        sq = 2.0 * math.sqrt(A) * alpha
        b0 = A * ((A + 1) - (A - 1) * cw + sq)
        b1 = 2 * A * ((A - 1) - (A + 1) * cw)
        b2 = A * ((A + 1) - (A - 1) * cw - sq)
        a0 = (A + 1) + (A - 1) * cw + sq
        a1 = -2 * ((A - 1) + (A + 1) * cw)
        a2 = (A + 1) + (A - 1) * cw - sq
    elif kind == "highshelf":
        A = 10.0 ** (gain_db / 40.0)
        sq = 2.0 * math.sqrt(A) * alpha
        b0 = A * ((A + 1) + (A - 1) * cw + sq)
        b1 = -2 * A * ((A - 1) + (A + 1) * cw)
        b2 = A * ((A + 1) + (A - 1) * cw - sq)
        a0 = (A + 1) - (A - 1) * cw + sq
        a1 = 2 * ((A - 1) - (A + 1) * cw)
        a2 = (A + 1) - (A - 1) * cw - sq
    else:
        raise ValueError(kind)
    return (b0 / a0, b1 / a0, b2 / a0, a1 / a0, a2 / a0)


def biquad(buf: array, kind: str, fc: float, q: float = 0.707,
           gain_db: float = 0.0) -> array:
    b0, b1, b2, a1, a2 = biquad_coeffs(kind, fc, q, gain_db)
    z1 = 0.0
    z2 = 0.0
    for i in range(len(buf)):
        x = buf[i]
        y = b0 * x + z1
        z1 = b1 * x - a1 * y + z2
        z2 = b2 * x - a2 * y
        buf[i] = y
    return buf


def svf_sweep(buf: array, fc_start: float, fc_end: float, q: float = 1.0,
              mode: str = "bp", curve: str = "exp") -> array:
    """Chamberlin state-variable filter with a swept cutoff.

    Cutoff is clamped to SR/6 for stability, which is far above any musically
    relevant sweep point for these sounds.
    """
    n = len(buf)
    if n == 0:
        return buf
    out = zeros(n)
    low = 0.0
    band = 0.0
    damp = 1.0 / max(0.5, q)
    fmax = SR / 6.0
    fc0 = min(max(fc_start, 20.0), fmax)
    fc1 = min(max(fc_end, 20.0), fmax)
    for i in range(n):
        t = i / (n - 1) if n > 1 else 0.0
        if curve == "exp":
            fc = fc0 * (fc1 / fc0) ** t
        elif curve == "lin":
            fc = fc0 + (fc1 - fc0) * t
        else:  # 'down' - exponential on the way down, quick at first
            fc = fc1 + (fc0 - fc1) * (1.0 - t) ** 2
        f = 2.0 * math.sin(math.pi * min(fc, fmax) / SR)
        x = buf[i]
        high = x - low - damp * band
        band += f * high
        low += f * band
        if mode == "bp":
            out[i] = band
        elif mode == "lp":
            out[i] = low
        else:
            out[i] = high
    return out


# --------------------------------------------------------------------------
# Effects
# --------------------------------------------------------------------------


def comb(buf: array, delay_s: float, feedback: float = 0.5,
         wet: float = 0.4, damp: float = 0.2) -> array:
    """Feedback comb with a one-pole damper in the loop (metallic/resonant)."""
    d = max(1, int(delay_s * SR))
    out = zeros(len(buf))
    line = zeros(d)
    idx = 0
    lp = 0.0
    for i in range(len(buf)):
        y = line[idx]
        lp = y * (1.0 - damp) + lp * damp
        out[i] = buf[i] + wet * lp
        line[idx] = buf[i] + lp * feedback
        idx += 1
        if idx == d:
            idx = 0
    return out


def allpass(buf: array, delay_s: float, feedback: float = 0.5) -> array:
    d = max(1, int(delay_s * SR))
    out = zeros(len(buf))
    line = zeros(d)
    idx = 0
    for i in range(len(buf)):
        delayed = line[idx]
        y = -buf[i] + delayed
        line[idx] = buf[i] + delayed * feedback
        out[i] = y
        idx += 1
        if idx == d:
            idx = 0
    return out


_COMB_T = (0.0297, 0.0371, 0.0411, 0.0437)
_AP_T = (0.0050, 0.0017)


def reverb(buf: array, wet: float = 0.25, size: float = 1.0,
           damping: float = 0.35, predelay: float = 0.008) -> array:
    """Small Schroeder reverb, returned as a wet-only signal.

    ``size`` scales the comb delays (rooms, halls).  This is deliberately a
    modest algorithm: it adds space to impacts without smearing transients.
    """
    src = zeros(len(buf) + int(predelay * SR) + int(0.25 * SR * size))
    add(src, buf, int(predelay * SR))
    acc = zeros(len(src))
    for t in _COMB_T:
        c = comb(src, t * size, feedback=0.74, wet=1.0, damp=damping)
        add(acc, c, 0, 1.0 / len(_COMB_T))
    for t in _AP_T:
        acc = allpass(acc, t * size, feedback=0.5)
    out = zeros(len(buf))
    add(out, acc, 0, wet)
    return out


def early_reflections(buf: array, taps, tail: float = 0.0) -> array:
    """Add discrete reflections. ``taps`` = [(delay_s, gain), ...]."""
    total = len(buf) + int((tail or 0.0) * SR)
    out = zeros(total)
    add(out, buf, 0)
    for delay, g in taps:
        add(out, buf, int(delay * SR), g)
    return out


def ping_pong(block, delay_s: float, feedback: float = 0.3,
              wet: float = 0.25):
    """Simple stereo delay; ``block`` must have two channels."""
    left, right = block[0], block[1]
    n = len(left)
    d = max(1, int(delay_s * SR))
    dline_l = zeros(d)
    dline_r = zeros(d)
    il = 0
    for i in range(n):
        dl = dline_l[il]
        dr = dline_r[il]
        dline_l[il] = left[i] + dr * feedback
        dline_r[il] = right[i] + dl * feedback
        left[i] += dr * wet
        right[i] += dl * wet
        il += 1
        if il == d:
            il = 0
    return block


# --------------------------------------------------------------------------
# Oscillators and noise
# --------------------------------------------------------------------------


def _phase_inc(freq: float) -> float:
    return TAU * freq / SR


def sine(n: int, freq, amp: float = 1.0, phase: float = 0.0) -> array:
    """Sine with a constant or callable frequency (glide support)."""
    out = zeros(n)
    ph = phase
    if callable(freq):
        for i in range(n):
            out[i] = math.sin(ph) * amp
            ph += _phase_inc(freq(i / SR))
    else:
        w = _phase_inc(freq)
        for i in range(n):
            out[i] = math.sin(ph) * amp
            ph += w
    return out


def sine_sweep(n: int, f0: float, f1: float, amp: float = 1.0,
               curve: str = "exp") -> array:
    """Glide from f0 to f1; 'exp' is the natural pitch-drop shape."""
    out = zeros(n)
    ph = 0.0
    if n <= 1:
        return out
    if curve == "exp":
        ratio = f1 / f0
        for i in range(n):
            t = i / (n - 1)
            out[i] = math.sin(ph) * amp
            ph += _phase_inc(f0 * ratio ** t)
    else:
        for i in range(n):
            t = i / (n - 1)
            out[i] = math.sin(ph) * amp
            ph += _phase_inc(f0 + (f1 - f0) * t)
    return out


def _polyblep(t: float, dt: float) -> float:
    if t < dt:
        x = t / dt
        return x + x - x * x - 1.0
    if t > 1.0 - dt:
        x = (t - 1.0) / dt
        return x * x + x + x + 1.0
    return 0.0


def saw(n: int, freq, amp: float = 1.0) -> array:
    """Band-limited (polyBLEP) sawtooth; callable freq supported."""
    out = zeros(n)
    ph = 0.0
    for i in range(n):
        f = freq(i / SR) if callable(freq) else freq
        dt = min(0.49, f / SR)
        out[i] = (2.0 * ph - 1.0 - _polyblep(ph, dt)) * amp
        ph += dt
        if ph >= 1.0:
            ph -= 1.0
    return out


def square(n: int, freq, amp: float = 1.0, width: float = 0.5) -> array:
    out = zeros(n)
    ph = 0.0
    for i in range(n):
        f = freq(i / SR) if callable(freq) else freq
        dt = min(0.49, f / SR)
        v = 1.0 if ph < width else -1.0
        v += _polyblep(ph, dt)
        ph2 = ph - width
        if ph2 < 0:
            ph2 += 1.0
        v -= _polyblep(ph2, dt)
        out[i] = v * amp
        ph += dt
        if ph >= 1.0:
            ph -= 1.0
    return out


def white(n: int, rng: Rng, amp: float = 1.0) -> array:
    out = zeros(n)
    for i in range(n):
        out[i] = rng.signed() * amp
    return out


def pink(n: int, rng: Rng, amp: float = 1.0) -> array:
    """Paul Kellet's economical pink filter; flat-ish -3 dB/octave."""
    out = zeros(n)
    b0 = b1 = b2 = b3 = b4 = b5 = b6 = 0.0
    for i in range(n):
        w = rng.signed()
        b0 = 0.99886 * b0 + w * 0.0555179
        b1 = 0.99332 * b1 + w * 0.0750759
        b2 = 0.96900 * b2 + w * 0.1538520
        b3 = 0.86650 * b3 + w * 0.3104856
        b4 = 0.55000 * b4 + w * 0.5329522
        b5 = -0.7616 * b5 - w * 0.0168980
        out[i] = (b0 + b1 + b2 + b3 + b4 + b5 + b6 + w * 0.5362) * 0.11 * amp
        b6 = w * 0.115926
    return out


def brown(n: int, rng: Rng, amp: float = 1.0) -> array:
    out = zeros(n)
    v = 0.0
    for i in range(n):
        v = (v + 0.02 * rng.signed()) * 0.998
        out[i] = v * 3.5 * amp
    return out


def modal(n: int, modes, rng: Rng | None = None, detune: float = 0.0,
          attack: float = 0.0004) -> array:
    """Bank of exponentially decaying sinusoids.

    Each mode is ``(freq_hz, decay_tau_s, amplitude)``.  ``detune`` renders
    every partial twice, slightly apart, which produces the slow beating that
    makes struck metal and wood sound alive rather than synthetic.
    """
    rng = rng or Rng(1)
    out = zeros(n)
    a_att = max(1, int(attack * SR))
    for freq, tau, amp in modes:
        if amp <= 0.0 or freq <= 0.0 or freq >= SR * 0.47:
            continue
        n_modes = 2 if detune > 0.0 else 1
        for _ in range(n_modes):
            f = freq * (1.0 + rng.uniform(-detune, detune))
            ph = rng.uniform(0.0, TAU)
            a = math.sin(ph)
            b = math.cos(ph)
            cw = math.cos(_phase_inc(f))
            sw = math.sin(_phase_inc(f))
            dec = math.exp(-1.0 / max(1e-5, tau * SR))
            g = amp / n_modes
            for i in range(n):
                if i < a_att:
                    out[i] += g * a * (i / a_att)
                else:
                    out[i] += g * a
                a, b = a * cw - b * sw, a * sw + b * cw
                g *= dec
                if not (i & 2047):
                    m = 1.0 / math.sqrt(a * a + b * b)
                    a *= m
                    b *= m
    return out


def karplus_strong(n: int, freq: float, rng: Rng, decay: float = 0.996,
                   brightness: float = 0.5, attack_noise: float = 1.0) -> array:
    """Plucked string.  Delay line of noise, averaged feedback."""
    d = max(2, int(SR / freq))
    line = zeros(d)
    for i in range(d):
        line[i] = rng.signed() * attack_noise
    # pre-filter the excitation to control brightness
    if brightness < 1.0:
        y = 0.0
        for i in range(d):
            y = line[i] * brightness + y * (1.0 - brightness)
            line[i] = y
    out = zeros(n)
    idx = 0
    prev = line[-1]
    for i in range(n):
        cur = line[idx]
        out[i] = cur
        line[idx] = (cur + prev) * 0.5 * decay
        prev = cur
        idx += 1
        if idx == d:
            idx = 0
    return out


def noise_burst(n: int, rng: Rng, attack: float = 0.0008, tau: float = 0.02,
                lp: float = 0.0, hp: float = 0.0, color: str = "white") -> array:
    """Shaped noise: the backbone of clicks, crunches and footsteps."""
    if color == "white":
        buf = white(n, rng)
    elif color == "pink":
        buf = pink(n, rng)
    else:
        buf = brown(n, rng)
    env = perc_env(n, attack=attack, tau=tau)
    for i in range(n):
        buf[i] *= env[i]
    if hp > 0:
        biquad(buf, "hp", hp, 0.707)
    if lp > 0:
        biquad(buf, "lp", lp, 0.707)
    return buf


# --------------------------------------------------------------------------
# Channel helpers
# --------------------------------------------------------------------------


def to_stereo(mono: array, width: float = 0.0, delay: float = 0.0,
              rng: Rng | None = None):
    """Mono -> [L, R].  ``width`` comb-detunes the sides for cheap space."""
    if width <= 0.0 and delay <= 0.0:
        return [array("d", mono), array("d", mono)]
    left = array("d", mono)
    right = array("d", mono)
    if delay > 0.0:
        d = int(delay * SR)
        right = zeros(len(mono) + d)
        add(right, mono, d)
        left = zeros(len(mono) + d)
        add(left, mono, 0)
    if width > 0.0 and rng is not None:
        # very short opposite-polarity noise-free decorrelation via allpass
        left = allpass(left, 0.0007 * (1.0 + width), 0.4)
        right = allpass(right, 0.0011 * (1.0 + width), 0.4)
    return [left, right]


def block_peak(block) -> float:
    return max(peak(ch) for ch in block) if block else 0.0


def block_rms(block) -> float:
    if not block:
        return 0.0
    s = 0.0
    n = 0
    for ch in block:
        s += sum(v * v for v in ch)
        n += len(ch)
    return math.sqrt(s / n) if n else 0.0


def block_normalize(block, target_db: float, ceiling_db: float = -0.3,
                    mode: str = "peak"):
    """Normalise every channel by the same gain so the stereo image holds."""
    if mode == "peak":
        ref = block_peak(block)
    else:
        ref = block_rms(block)
    if ref <= 1e-12:
        return 0.0
    g = db_to_lin(target_db) / ref
    p = block_peak(block)
    if p * g > db_to_lin(ceiling_db):
        g = db_to_lin(ceiling_db) / p
    for ch in block:
        gain(ch, g)
    return g


def block_fade(block, fade_in: float, fade_out: float):
    for ch in block:
        fade(ch, fade_in, fade_out)
    return block


def trim_to(block, n: int):
    """Trim or zero-pad every channel to exactly n samples."""
    out = []
    for ch in block:
        if len(ch) > n:
            out.append(array("d", ch[:n]))
        elif len(ch) < n:
            b = zeros(n)
            add(b, ch)
            out.append(b)
        else:
            out.append(ch)
    return out


def wrap_tail(block, loop_n: int):
    """Fold everything past ``loop_n`` back onto the start of the loop.

    This is what makes a generated loop seamless by construction: a note that
    would be cut at the loop point is allowed to ring, and its tail is added
    to the beginning where the ear expects it.
    """
    out = []
    for ch in block:
        b = zeros(loop_n)
        add(b, ch[:loop_n])
        if len(ch) > loop_n:
            add(b, ch[loop_n:])
        out.append(b)
    return out


def crossfade_head(block, loop_n: int, fade_n: int):
    """Make a continuous (noise) bed loopable by crossfading the head.

    Folding a tail onto the head only works when the content decays.  A wind
    bed does not decay, so instead the first ``fade_n`` samples are replaced by
    an equal-power blend from the *continuation* of the signal (at ``loop_n``)
    to the original head.  At the wrap point the last sample is then followed
    by the sample that naturally comes next, and the loop is seamless without
    a level dip.
    """
    if fade_n <= 1 or len(block[0]) < loop_n + fade_n:
        return wrap_tail(block, loop_n)
    out = []
    for ch in block:
        b = array("d", ch[:loop_n])
        for i in range(fade_n):
            w = i / (fade_n - 1.0)
            a = math.cos(w * 0.5 * math.pi)   # weight of the continuation
            c = math.sin(w * 0.5 * math.pi)   # weight of the original head
            b[i] = ch[loop_n + i] * a + ch[i] * c
        out.append(b)
    return out
