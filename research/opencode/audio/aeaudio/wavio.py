"""WAV writing and strict WAV inspection (16-bit PCM, RIFF only).

Writing goes through the stdlib ``wave`` module.  Reading does not: the quality
gate parses the RIFF chunks itself so that a malformed header is reported as a
defect rather than silently accepted by a tolerant reader.
"""

from __future__ import annotations

import os
import struct
import wave
from array import array

from . import dsp


def _quantize(samples, rng: dsp.Rng) -> array:
    """Float [-1,1] -> int16 with TPDF dither at 1 LSB."""
    out = array("h", bytes(2 * len(samples)))
    for i, v in enumerate(samples):
        # triangular dither, +/- 0.5 LSB
        d = (rng.random() - rng.random()) * (1.0 / 32768.0)
        x = (v + d) * 32767.0
        if x > 32767.0:
            x = 32767.0
        elif x < -32768.0:
            x = -32768.0
        out[i] = int(round(x))
    return out


def write_wav(path: str, channels, sr: int = dsp.SR, dither_seed: int = 0) -> dict:
    """Write mono or stereo float buffers as 16-bit PCM WAV.

    Returns a small dict of what was written, for the manifest.
    """
    if not channels:
        raise ValueError("no channels")
    n = len(channels[0])
    for ch in channels:
        if len(ch) != n:
            raise ValueError("channel length mismatch")
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    rng = dsp.Rng(dither_seed)
    interleaved = array("h", bytes(2 * n * len(channels)))
    k = 0
    if len(channels) == 1:
        q = _quantize(channels[0], rng)
        for i in range(n):
            interleaved[i] = q[i]
    else:
        qs = [_quantize(ch, rng) for ch in channels]
        for i in range(n):
            for ch in qs:
                interleaved[k] = ch[i]
                k += 1
    with wave.open(path, "wb") as w:
        w.setnchannels(len(channels))
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(interleaved.tobytes())
    return {
        "frames": n,
        "channels": len(channels),
        "sample_rate": sr,
        "bytes": 44 + 2 * n * len(channels),
    }


def parse_wav(path: str) -> dict:
    """Strict RIFF/WAVE parser for the quality gate.

    Raises ``ValueError`` on anything that is not a canonical 16-bit PCM file.
    """
    size = os.path.getsize(path)
    with open(path, "rb") as fh:
        data = fh.read()
    if len(data) < 44:
        raise ValueError("file shorter than a RIFF header")
    if data[0:4] != b"RIFF" or data[8:12] != b"WAVE":
        raise ValueError("not a RIFF/WAVE file")
    riff_size = struct.unpack("<I", data[4:8])[0]
    pos = 12
    fmt = None
    audio = None
    chunks = []
    while pos + 8 <= len(data):
        cid = data[pos:pos + 4]
        csize = struct.unpack("<I", data[pos + 4:pos + 8])[0]
        body = data[pos + 8:pos + 8 + csize]
        chunks.append((cid.decode("latin-1"), csize))
        if cid == b"fmt ":
            if csize < 16:
                raise ValueError("fmt chunk too small")
            afmt, ch, sr, byte_rate, block_align, bits = struct.unpack(
                "<HHIIHH", body[:16])
            fmt = dict(audio_format=afmt, channels=ch, sample_rate=sr,
                       byte_rate=byte_rate, block_align=block_align,
                       bits=bits)
        elif cid == b"data":
            audio = body
        pos += 8 + csize + (csize & 1)
    if fmt is None or audio is None:
        raise ValueError("missing fmt or data chunk")
    if fmt["audio_format"] != 1:
        raise ValueError("not PCM (audio_format=%d)" % fmt["audio_format"])
    if fmt["bits"] != 16:
        raise ValueError("not 16-bit (bits=%d)" % fmt["bits"])
    if fmt["channels"] not in (1, 2):
        raise ValueError("channel count %d" % fmt["channels"])
    if fmt["byte_rate"] != fmt["sample_rate"] * fmt["channels"] * 2:
        raise ValueError("byte_rate inconsistent with sample_rate/channels")
    if fmt["block_align"] != fmt["channels"] * 2:
        raise ValueError("block_align inconsistent")
    n = len(audio) // 2
    flat = array("h")
    flat.frombytes(audio[:n * 2])
    if struct.pack("=h", 1) != struct.pack("<h", 1):
        flat.byteswap()
    nch = fmt["channels"]
    if n % nch:
        raise ValueError("data chunk is not a whole number of frames")
    per = n // nch
    chans = []
    for c in range(nch):
        chans.append(array("h", flat[c::nch])) if nch > 1 else \
            chans.append(array("h", flat))
    return dict(path=path, file_bytes=size, riff_size=riff_size, chunks=chunks,
                fmt=fmt, channels=chans, frames=per,
                duration=per / float(fmt["sample_rate"]))


def read_mono(path: str):
    """Return (float samples, sample_rate) for analysis."""
    info = parse_wav(path)
    sr = info["fmt"]["sample_rate"]
    chans = info["channels"]
    n = info["frames"]
    out = array("d", bytes(8 * n))
    if len(chans) == 1:
        for i in range(n):
            out[i] = chans[0][i] / 32768.0
    else:
        for i in range(n):
            out[i] = (chans[0][i] + chans[1][i]) / 65536.0
    return out, sr
