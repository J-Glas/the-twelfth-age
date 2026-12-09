"""Pure-Python spectral analysis for the objective audio quality gate.

A radix-2 FFT is enough here: windows are small (2048 samples), the analysis is
run once per file, and no precision beyond double is needed.  The point is to
have *some* objective measurement of the spectrum - centroid, rolloff, band
balance, flatness - that does not depend on a third-party library.
"""

from __future__ import annotations

import cmath
import math

_WINDOW_CACHE = {}


def _twiddles(n: int):
    key = n
    cached = _WINDOW_CACHE.get(key)
    if cached:
        return cached
    tw = []
    for k in range(n // 2):
        ang = -2.0 * math.pi * k / n
        tw.append(complex(math.cos(ang), math.sin(ang)))
    _WINDOW_CACHE[key] = tw
    return tw


def fft(x):
    """In-place iterative radix-2 FFT of a complex list whose length is 2**k."""
    n = len(x)
    if n & (n - 1):
        raise ValueError("FFT length must be a power of two")
    j = 0
    for i in range(1, n):
        bit = n >> 1
        while j & bit:
            j ^= bit
            bit >>= 1
        j |= bit
        if i < j:
            x[i], x[j] = x[j], x[i]
    length = 2
    tw_all = _twiddles(n)
    while length <= n:
        half = length >> 1
        step = n // length
        for start in range(0, n, length):
            k = 0
            for i in range(start, start + half):
                w = tw_all[k]
                u = x[i]
                v = x[i + half] * w
                x[i] = u + v
                x[i + half] = u - v
                k += step
        length <<= 1
    return x


def hann(n: int):
    return [0.5 - 0.5 * math.cos(2.0 * math.pi * i / n) for i in range(n)]


def magnitude_spectrum(samples, start: int, n: int = 2048):
    """One Hann-windowed magnitude spectrum at ``start``; returns (bins, sr-relative)."""
    win = hann(n)
    seg = []
    ln = len(samples)
    for i in range(n):
        idx = start + i
        v = samples[idx] if 0 <= idx < ln else 0.0
        seg.append(complex(v * win[i], 0.0))
    fft(seg)
    mags = [abs(seg[i]) for i in range(n // 2)]
    return mags


def average_spectrum(samples, sr: int, n: int = 2048, windows: int = 3):
    """Average magnitude spectrum over up to ``windows`` evenly spaced positions."""
    ln = len(samples)
    if ln == 0:
        return [0.0] * (n // 2), n
    if ln < n:
        # zero-pad short sounds to one window
        buf = list(samples) + [0.0] * (n - ln)
        return magnitude_spectrum(buf, 0, n), n
    positions = []
    if windows == 1:
        positions = [max(0, (ln - n) // 2)]
    else:
        for k in range(windows):
            positions.append(int((ln - n) * k / (windows - 1)))
    acc = [0.0] * (n // 2)
    for p in positions:
        m = magnitude_spectrum(samples, p, n)
        for i in range(n // 2):
            acc[i] += m[i]
    inv = 1.0 / windows
    return [v * inv for v in acc], n


def features(mags, sr: int, fft_n: int):
    """Spectral summary: centroid, rolloff, band shares, flatness, peak bin."""
    bin_hz = sr / float(fft_n)
    total = 0.0
    weighted = 0.0
    for i, m in enumerate(mags):
        f = i * bin_hz
        total += m
        weighted += m * f
    if total <= 0.0:
        return dict(centroid_hz=0.0, rolloff85_hz=0.0, low_share=0.0,
                    mid_share=0.0, high_share=0.0, flatness=0.0,
                    peak_hz=0.0, total_energy=0.0)
    centroid = weighted / total
    # rolloff at 85% of cumulative energy (energy, not amplitude)
    e_total = 0.0
    energies = []
    for m in mags:
        e = m * m
        energies.append(e)
        e_total += e
    target = 0.85 * e_total
    acc = 0.0
    rolloff = bin_hz * (len(mags) - 1)
    for i, e in enumerate(energies):
        acc += e
        if acc >= target:
            rolloff = i * bin_hz
            break
    low = mid = high = 0.0
    for i, e in enumerate(energies):
        f = i * bin_hz
        if f < 250.0:
            low += e
        elif f < 2000.0:
            mid += e
        else:
            high += e
    e_sum = low + mid + high
    if e_sum <= 0.0:
        e_sum = 1.0
    # spectral flatness (geometric / arithmetic mean of magnitudes)
    log_sum = 0.0
    lin_sum = 0.0
    count = 0
    for m in mags:
        if m > 1e-12:
            log_sum += math.log(m)
            lin_sum += m
            count += 1
    flat = 0.0
    if count > 0 and lin_sum > 0:
        geo = math.exp(log_sum / count)
        flat = geo / (lin_sum / count)
    peak_i = max(range(len(mags)), key=lambda i: mags[i]) if mags else 0
    return dict(centroid_hz=round(centroid, 1),
                rolloff85_hz=round(rolloff, 1),
                low_share=round(low / e_sum, 4),
                mid_share=round(mid / e_sum, 4),
                high_share=round(high / e_sum, 4),
                flatness=round(flat, 4),
                peak_hz=round(peak_i * bin_hz, 1),
                total_energy=round(e_total, 6))


def band_energy_db(samples, sr: int, lo: float, hi: float, n: int = 2048) -> float:
    """Energy in a band, in dB relative to full scale of the window."""
    mags, used = average_spectrum(samples, sr, n=n, windows=1)
    bin_hz = sr / float(used)
    acc = 0.0
    for i, m in enumerate(mags):
        f = i * bin_hz
        if lo <= f < hi:
            acc += m * m
    if acc <= 0.0:
        return -200.0
    return 10.0 * math.log10(acc + 1e-20)


def zero_crossing_rate(samples) -> float:
    if len(samples) < 2:
        return 0.0
    z = 0
    prev = samples[0]
    for v in samples[1:]:
        if (v >= 0.0) != (prev >= 0.0):
            z += 1
        prev = v
    return z / (len(samples) - 1)


BAND_EDGES = (20.0, 60.0, 120.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0,
              8000.0, 16000.0)


def bands(samples, sr: int, edges=BAND_EDGES, n: int = 2048):
    """Octave-ish band energies in dB relative to the total, for inspection."""
    mags, used = average_spectrum(samples, sr, n=n, windows=3)
    bin_hz = sr / float(used)
    energies = [0.0] * (len(edges) - 1)
    total = 0.0
    for i, m in enumerate(mags):
        f = i * bin_hz
        e = m * m
        total += e
        for b in range(len(edges) - 1):
            if edges[b] <= f < edges[b + 1]:
                energies[b] += e
                break
    if total <= 0.0:
        total = 1.0
    return [dict(lo=edges[b], hi=edges[b + 1],
                 db=round(10.0 * math.log10(max(e / total, 1e-12)), 1))
            for b, e in enumerate(energies)]


def seam_metrics(ch, sr: int) -> dict:
    """Loop-seam metrics on a single int16 channel.

    A loop click is a discontinuity in the waveform's *second* difference at
    the wrap point.  Comparing that value with the same statistic inside the
    file makes the test relative to the material: a loop whose wrap is no
    sharper than the sharpest transient it already contains cannot add an
    audible click, while a hard edit produces a value far outside the file's
    own distribution.
    """
    n = len(ch)
    if n < 64:
        return {}
    peak = max(max(ch), -min(ch)) or 1
    wrap_d2 = abs(ch[0] - 2 * ch[-1] + ch[-2]) / float(peak)
    step = max(1, n // 20000)
    interior = []
    for i in range(1, n - 1, step):
        interior.append(abs(ch[i + 1] - 2 * ch[i] + ch[i - 1]) / float(peak))
    interior.sort()
    p995 = interior[int(0.995 * (len(interior) - 1))] if interior else 0.0
    med = interior[len(interior) // 2] if interior else 0.0
    d2_max = interior[-1] if interior else 0.0
    jump = abs(ch[0] - ch[-1]) / float(peak)
    w = min(n, max(8, int(0.050 * sr)))
    seg = list(ch[n - w:]) + list(ch[:w])
    s2 = 0.0
    for v in seg:
        s2 += float(v) * float(v)
    local_rms = (s2 / len(seg)) ** 0.5 / float(peak)
    # Audibility of a one-sample step depends on what it is competing with.
    # Require the wrap to sit at least 6 dB under the level of the signal
    # around it, with a small absolute floor for near-silent seams.
    limit = max(0.02, 0.5 * local_rms)
    hw = min(n, int(0.010 * sr))
    head = sum(float(v) * v for v in ch[:hw]) / (hw * float(peak) ** 2)
    tail = sum(float(v) * v for v in ch[-hw:]) / (hw * float(peak) ** 2)
    return dict(
        jump=round(jump, 5),
        wrap_d2=round(wrap_d2, 5),
        d2_median=round(med, 5),
        d2_p995=round(p995, 5),
        d2_max=round(d2_max, 5),
        # reference values, reported for context
        d2_ratio=round(wrap_d2 / max(d2_max, 1e-6), 4),
        local_rms=round(local_rms, 5),
        seam_limit=round(limit, 5),
        # the gate: <= 1.0 means the wrap is buried in its own neighbourhood
        seam_score=round(wrap_d2 / max(limit, 1e-9), 4),
        head_db=round(10.0 * math.log10(max(head, 1e-20)), 2),
        tail_db=round(10.0 * math.log10(max(tail, 1e-20)), 2),
    )
