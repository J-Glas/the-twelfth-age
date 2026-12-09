"""Build the pack: synthesise, normalise, write WAV, measure, write manifest.

Usage::

    python -m aeaudio.build --batch impacts
    python -m aeaudio.build --batch all --manifest
    python -m aeaudio.build --manifest --only sword_impact_stone_01

The manifest is always derived from the files that actually exist on disk: it
is measured, never asserted.  Rebuilding from the same catalogue is
byte-identical, which ``docs``/CI can check with the recorded SHA-256 hashes.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys
import time

from . import PACK_ID, __version__, dsp, spectral, voices, wavio, music
from .catalogue import (BATCHES, CATEGORY_MIX, EVENTS, Sound, batch_sounds,
                        all_sounds)
from .dsp import SR
from .voices import ERA_BY_ID, ERAS

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MANIFEST = os.path.join(ROOT, "SOUND_MANIFEST.json")
EVIDENCE = os.path.join(ROOT, "evidence")

BUSES = {
    "Master": dict(parent="", recommended_db=0.0,
                   notes="Limiter at -1 dBFS; the pack leaves headroom."),
    "SFX": dict(parent="Master", recommended_db=0.0,
                notes="Combat, movement and battle events."),
    "UI": dict(parent="Master", recommended_db=-2.0,
               notes="Menu, economy and refusal cues."),
    "Music": dict(parent="Master", recommended_db=-8.0,
                  notes="Looping themes; -18 dBFS RMS files."),
    "Ambience": dict(parent="Master", recommended_db=-10.0,
                     notes="Looping beds; -22 dBFS RMS files."),
    "Stinger": dict(parent="Master", recommended_db=-2.0,
                    notes="Victory and defeat, duck Music while playing."),
}


# --------------------------------------------------------------------------
# Rendering
# --------------------------------------------------------------------------


def render(sound: Sound, rng: dsp.Rng):
    """Return a list of channel buffers for one catalogue entry."""
    g = sound.gen
    a = sound.gen_args
    era = ERA_BY_ID[a["era"]] if "era" in a else None

    if g == "sword_impact":
        return [voices.sword_impact(era, a["variant"], rng)]
    if g == "club_impact":
        return [voices.club_impact(era, a["variant"], rng)]
    if g == "arrow_release":
        return [voices.arrow_release(a["kind"], a["variant"], rng)]
    if g == "arrow_impact":
        return [voices.arrow_impact(a["kind"], ERA_BY_ID[a["era"]],
                                    a["variant"], rng)]
    if g == "gunfire":
        return [voices.gunfire(a["kind"], a["variant"], rng)]
    if g == "energy_weapon":
        return [voices.energy_weapon(a["kind"], a["variant"], rng)]
    if g == "footstep":
        return [voices.footstep(era, a["variant"], rng)]
    if g == "recruit":
        return [voices.recruit(era, a["variant"], rng)]
    if g == "resource_collect":
        return [voices.resource_collect(a["kind"], ERA_BY_ID[a["era"]],
                                        a["variant"], rng)]
    if g == "menu":
        return [voices.menu(a["kind"], a["variant"], rng)]
    if g == "base_damage":
        return [voices.base_damage(era, a["variant"], rng)]
    if g == "turret_fire":
        return [voices.turret_fire(era, a["variant"], rng)]
    if g == "structure_destroy":
        return [voices.structure_destroy(era, a["variant"], rng)]
    if g == "unit_death":
        return [voices.unit_death(era, a["variant"], rng)]
    if g == "base_destroy":
        return [voices.base_destroy(era, a["variant"], rng)]
    if g == "structure_built":
        return [voices.structure_built(era, a["variant"], rng)]
    if g == "era_advance":
        return [voices.era_advance(a["to_index"], rng)]
    if g == "jingle":
        return [voices.jingle(a["kind"], a["variant"], rng)]
    if g == "ambience_loop":
        return [music.ambience_loop(era)]
    if g == "music_loop":
        return music.music_loop(era)
    raise KeyError("unknown generator %r" % g)


def postprocess(sound: Sound, block: list) -> None:
    mix = sound.mix()
    for ch in block:
        dsp.dc_block(ch, 22.0)
    if not sound.loop:
        for ch in block:
            dsp.fade(ch, 0.0004, 0.02)
    dsp.block_normalize(block, mix["target"], ceiling_db=mix["ceiling"],
                        mode=mix["mode"])
    # absolute guard: nothing in this pack may exceed -0.3 dBFS
    if dsp.block_peak(block) > dsp.db_to_lin(-0.3):
        dsp.block_normalize(block, -0.3, ceiling_db=-0.3, mode="peak")


# --------------------------------------------------------------------------
# Measurement
# --------------------------------------------------------------------------


def _silence_edges(chans, threshold_db=-60.0):
    thr = dsp.db_to_lin(threshold_db) * 32768.0
    mono = chans[0] if len(chans) == 1 else chans[0]
    n = len(mono)
    lead = 0
    while lead < n and abs(mono[lead]) <= thr:
        lead += 1
    trail = 0
    while trail < n and abs(mono[n - 1 - trail]) <= thr:
        trail += 1
    return lead / SR * 1000.0, trail / SR * 1000.0


def _seam(chans, sr):
    return spectral.seam_metrics(chans[0], sr)


def measure(sound: Sound, path: str) -> dict:
    info = wavio.parse_wav(path)
    chans = info["channels"]
    fmt = info["fmt"]
    sr = fmt["sample_rate"]
    frames = info["frames"]
    peak_i = 0
    clipped = 0
    dc = 0.0
    sq = 0.0
    count = 0
    dif2 = 0.0
    for ch in chans:
        for v in ch:
            a = v if v >= 0 else -v
            if a > peak_i:
                peak_i = a
            if a >= 32767:
                clipped += 1
            dc += v
            sq += float(v) * float(v)
            count += 1
    dc /= max(1, count)
    rms_i = (sq / max(1, count)) ** 0.5
    # second difference (click detector) on channel 0
    ch0 = chans[0]
    for i in range(1, len(ch0) - 1):
        d = abs(ch0[i + 1] - 2 * ch0[i] + ch0[i - 1])
        if d > dif2:
            dif2 = d
    mono = [v / 32768.0 for v in ch0]
    mags, used = spectral.average_spectrum(mono, sr, 2048, 3)
    feats = spectral.features(mags, sr, used)
    lead_ms, trail_ms = _silence_edges(chans)
    win = max(1, int(0.5 * sr))
    dips = []
    for start in range(0, max(1, frames - win + 1), win):
        seg = ch0[start:start + win]
        if not seg:
            continue
        s2 = 0.0
        for v in seg:
            s2 += float(v) * float(v)
        dips.append((s2 / len(seg)) ** 0.5 / 32768.0)
    min_window_db = (dsp.lin_to_db(min(dips)) if dips else -200.0)
    overall_db = dsp.lin_to_db(rms_i / 32768.0)
    lr_corr = None
    if fmt["channels"] == 2:
        left, right = chans[0], chans[1]
        sa = sb = sab = 0.0
        step = max(1, frames // 20000)
        for i in range(0, frames, step):
            x = left[i] / 32768.0
            y = right[i] / 32768.0
            sa += x * x
            sb += y * y
            sab += x * y
        lr_corr = sab / math.sqrt(max(sa * sb, 1e-12))
    out = {
        "file_bytes": info["file_bytes"],
        "sha256": hashlib.sha256(open(path, "rb").read()).hexdigest(),
        "duration_s": round(frames / float(sr), 4),
        "frames": frames,
        "sample_rate": sr,
        "bit_depth": fmt["bits"],
        "channels": fmt["channels"],
        "peak_dbfs": round(dsp.lin_to_db(peak_i / 32768.0), 2),
        "rms_dbfs": round(dsp.lin_to_db(rms_i / 32768.0), 2),
        "crest_db": round(dsp.lin_to_db(peak_i / max(rms_i, 1e-9)), 2),
        "dc_offset": round(dc / 32768.0, 6),
        "clipped_samples": clipped,
        "leading_silence_ms": round(lead_ms, 2),
        "trailing_silence_ms": round(trail_ms, 2),
        "max_second_difference": round(dif2 / 32768.0, 3),
        "min_window_db": round(min_window_db, 2),
        "window_dip_db": round(overall_db - min_window_db, 2),
        "lr_corr": None if lr_corr is None else round(lr_corr, 4),
        "spectral": feats,
    }
    if sound.loop:
        out["seam"] = _seam(chans, sr)
    return out


# --------------------------------------------------------------------------
# Build one sound
# --------------------------------------------------------------------------


def build_one(sound: Sound, force: bool = False) -> dict:
    path = os.path.join(ROOT, sound.path)
    if os.path.exists(path) and not force:
        return measure(sound, path)
    rng = dsp.Rng(dsp.seed_from(PACK_ID, sound.id, __version__))
    block = render(sound, rng)
    postprocess(sound, block)
    if sound.channels == 2 and len(block) == 1:
        block = dsp.to_stereo(block[0], width=0.4, rng=rng)
    if len(block) != sound.channels:
        raise ValueError("%s: rendered %d channels, catalogue says %d"
                         % (sound.id, len(block), sound.channels))
    n = len(block[0])
    dsp.trim_to(block, n)
    wavio.write_wav(path, block, SR,
                    dither_seed=dsp.seed_from(sound.id, "dither"))
    return measure(sound, path)


# --------------------------------------------------------------------------
# Manifest
# --------------------------------------------------------------------------


def build_manifest(sounds: list, write: bool = True) -> dict:
    present = []
    missing = []
    for s in sounds:
        if os.path.exists(os.path.join(ROOT, s.path)):
            present.append(s)
        else:
            missing.append(s.id)

    entries = []
    for s in present:
        m = measure(s, os.path.join(ROOT, s.path))
        entries.append(s.serialise(m))

    by_id = {e["id"]: e for e in entries}
    events = {}
    for name, meta in EVENTS.items():
        rows = [e for e in entries if e["event"] == name]
        if not rows:
            continue
        selector_map = {}
        for e in rows:
            selector_map.setdefault(e["selector_value"], []).append(e["id"])
        for k in selector_map:
            selector_map[k].sort()
        events[name] = {
            "description": meta["description"],
            "category": meta["category"],
            "bus": meta["bus"],
            "selector": meta["selector"],
            "selector_map": selector_map,
            "pick": "random" if any(len(v) > 1 for v in selector_map.values())
                    else "single",
            "notes": meta["notes"],
        }

    total_bytes = sum(e["file_bytes"] for e in entries)
    total_seconds = sum(e["duration_s"] for e in entries)
    categories = {}
    for e in entries:
        c = categories.setdefault(e["category"], dict(count=0, seconds=0.0,
                                                      bytes=0, peak_db=[]))
        c["count"] += 1
        c["seconds"] = round(c["seconds"] + e["duration_s"], 3)
        c["bytes"] += e["file_bytes"]
        c["peak_db"].append(e["peak_dbfs"])
    for c in categories.values():
        pk = c.pop("peak_db")
        c["peak_db_min"] = min(pk)
        c["peak_db_max"] = max(pk)

    manifest = {
        "schema": 1,
        "pack": PACK_ID,
        "version": __version__,
        "title": "Age Evolution - Original Audio Pack",
        "about": "Original procedural audio for the five-era prototype. Every "
                 "sample is synthesised from parameters in aeaudio/catalogue.py "
                 "by a CPU-only, standard-library Python pipeline. No recordings, "
                 "no third-party samples, no model weights, no network, no GPU.",
        "deterministic": True,
        "determinism": "seed = splitmix64(fnv1a(pack id, sound id, pipeline "
                        "version)); float DSP only; no clock, no OS randomness",
        "sample_rate": SR,
        "format": "RIFF/WAVE PCM 16-bit little-endian",
        "channel_policy": "mono for all sound effects and ambience; stereo for music",
        "licence": "Original work, produced for this project. Project property, "
                   "all rights reserved by the project owner. No third-party "
                   "copyright is embedded. See LICENSES.md.",
        "buses": BUSES,
        "mix_policy": {k: {kk: vv for kk, vv in v.items() if kk != "family"}
                       for k, v in CATEGORY_MIX.items()},
        "events": events,
        "sounds": sorted(entries, key=lambda e: e["id"]),
        "totals": {
            "sounds": len(entries),
            "catalogue_entries": len(sounds),
            "missing_from_disk": missing,
            "seconds": round(total_seconds, 2),
            "bytes": total_bytes,
            "megabytes": round(total_bytes / (1024.0 * 1024.0), 2),
            "by_category": categories,
        },
        "content_hash": hashlib.sha256(
            "".join(e["sha256"] for e in sorted(entries, key=lambda e: e["id"]))
            .encode("ascii")).hexdigest(),
    }
    if write:
        with open(MANIFEST, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(manifest, fh, indent=1, sort_keys=False)
            fh.write("\n")
    return manifest


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------


def check_repro(n: int, sounds: list) -> int:
    """Rebuild n sounds and compare the result with the file on disk."""
    import tempfile
    ok = 0
    bad = []
    if n <= 0:
        return 0
    # spread the sample over the whole catalogue, including the last entries,
    # so loops and music are covered as well as impacts
    if n > 1 and len(sounds) > 1:
        picks = [sounds[int(round(i * (len(sounds) - 1) / (n - 1)))]
                 for i in range(n)]
    else:
        picks = sounds[:n]
    for sound in picks:
        path = os.path.join(ROOT, sound.path)
        if not os.path.exists(path):
            bad.append((sound.id, "missing"))
            continue
        rng = dsp.Rng(dsp.seed_from(PACK_ID, sound.id, __version__))
        block = render(sound, rng)
        postprocess(sound, block)
        if sound.channels == 2 and len(block) == 1:
            block = dsp.to_stereo(block[0], width=0.4, rng=rng)
        n_frames = len(block[0])
        dsp.trim_to(block, n_frames)
        fd, tmp = tempfile.mkstemp(suffix=".wav")
        os.close(fd)
        try:
            wavio.write_wav(tmp, block, SR,
                            dither_seed=dsp.seed_from(sound.id, "dither"))
            a = hashlib.sha256(open(tmp, "rb").read()).hexdigest()
        finally:
            os.unlink(tmp)
        b = hashlib.sha256(open(path, "rb").read()).hexdigest()
        if a == b:
            ok += 1
            print("repro ok   %-38s %s" % (sound.id, a[:16]))
        else:
            bad.append((sound.id, "%s != %s" % (a[:16], b[:16])))
            print("repro BAD  %-38s %s != %s" % (sound.id, a[:16], b[:16]))
    print("\n%d/%d rebuilt byte-identically" % (ok, len(picks)))
    return 0 if not bad else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Build the Age Evolution audio pack")
    ap.add_argument("--batch", default=None,
                    help="impacts|projectiles|weapons|footsteps|battle|ui|loops|all")
    ap.add_argument("--only", default=None, help="one sound id")
    ap.add_argument("--force", action="store_true", help="rebuild existing files")
    ap.add_argument("--manifest", action="store_true",
                    help="(re)write SOUND_MANIFEST.json after building")
    ap.add_argument("--list", action="store_true", help="list batches and exit")
    ap.add_argument("--check-repro", type=int, default=0, metavar="N",
                    help="rebuild N sounds and verify byte-identical output")
    args = ap.parse_args(argv)

    if args.list:
        for name, (title, fn) in BATCHES.items():
            if name == "footsteps":
                count = len(batch_sounds(name))
            else:
                count = len(fn()) if fn else len(batch_sounds(name))
            print("%-12s %3d sounds  %s" % (name, count, title))
        print("%-12s %3d sounds  %s" % ("all", len(all_sounds()), "everything"))
        return 0

    if not args.batch and not args.only and not args.manifest and not args.check_repro:
        ap.print_help()
        return 2

    if args.check_repro:
        return check_repro(args.check_repro, all_sounds())

    todo = []
    if args.only:
        todo = [s for s in all_sounds() if s.id == args.only]
        if not todo:
            print("unknown sound id %r" % args.only, file=sys.stderr)
            return 2
    elif args.batch:
        todo = batch_sounds(args.batch)

    t0 = time.time()
    done = 0
    failures = []
    for sound in todo:
        t1 = time.time()
        try:
            m = build_one(sound, force=args.force)
        except Exception as exc:  # noqa: BLE001 - reported, then re-raised below
            failures.append((sound.id, repr(exc)))
            print("FAIL %-38s %s" % (sound.id, exc))
            continue
        done += 1
        dt = time.time() - t1
        print("ok   %-38s %6.2fs  %5.2fs  peak %6.2f dBFS  rms %6.2f dBFS"
              % (sound.id, m["duration_s"], dt, m["peak_dbfs"],
                 m["rms_dbfs"]))
    elapsed = time.time() - t0

    if todo:
        print("\n%d/%d sounds in %.1fs" % (done, len(todo), elapsed))
    if failures:
        for sid, err in failures:
            print("FAILED %s: %s" % (sid, err), file=sys.stderr)
        return 1

    if args.manifest or args.batch == "all":
        man = build_manifest(all_sounds())
        t = man["totals"]
        print("manifest: %d sounds, %.1fs, %.1f MB, content %s"
              % (t["sounds"], t["seconds"], t["megabytes"],
                 man["content_hash"][:16]))
        if t["missing_from_disk"]:
            print("missing from disk: %d" % len(t["missing_from_disk"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
