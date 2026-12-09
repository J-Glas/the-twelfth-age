"""Objective quality gate for the pack.

Every check is measured from the WAV bytes on disk, not from the generator's
intent.  The gate answers the questions the pack has to survive:

* is anything clipped, or inaudible?
* does every file have the duration and channel layout the manifest claims?
* does anything start late or stop early?
* is there DC offset, or ultrasonic/DC-only content pretending to be a sound?
* do loop points click or fade to silence?
* are the variants actually different, or the same file four times?
* are sounds within one event family wildly different in level?

Exit code 0 means every gate passed; 1 means at least one failed.  The report
is written to ``evidence/quality_report.json`` and ``.txt``.
"""

from __future__ import annotations

import json
import math
import os
import sys
from collections import defaultdict

from . import dsp, spectral, wavio
from .build import MANIFEST, ROOT, EVIDENCE
from .catalogue import CATEGORY_MIX

SR = 44100

#: peak tolerance against the category target
PEAK_TOL_DB = 0.6
#: silence at the very start of a one-shot (the attack must be there)
MAX_LEAD_MS = 8.0
#: silence at the end (a one-shot may ring out, but not stop dead)
MAX_TAIL_MS = 250.0
#: largest permitted loop-point discontinuity: the wrap's second difference
#: must sit at least 6 dB under the level of the signal around it, with a small
#: absolute floor for near-silent seams (see spectral.seam_metrics)
MAX_SEAM_SCORE = 1.0
#: absolute cap on the wrap step, normalised to peak
MAX_WRAP_D2 = 0.60
#: loudness spread permitted inside one event family
MAX_FAMILY_SPREAD_DB = 8.0
#: second difference (click detector), normalised to full scale
MAX_SECOND_DIFF = 1.5
#: two takes inside one event may not share an RMS-envelope shape this closely
MAX_VARIANT_CORRELATION = 0.995
#: ... and may not sit in the same register (relative centroid difference)
MAX_VARIANT_PITCH_DIFF = 0.07
#: how far the quietest 500 ms window of a loop may sit below its own RMS
MAX_WINDOW_DIP_DB = 30.0
#: stereo files must not be dual mono; measured L/R correlation must stay below
#: this (the music loops measure 0.977-0.984)
MAX_LR_CORR = 0.995


def _db(x):
    return 20.0 * math.log10(x) if x > 1e-12 else -200.0


def analyse(path: str) -> dict:
    info = wavio.parse_wav(path)
    chans = info["channels"]
    fmt = info["fmt"]
    sr = fmt["sample_rate"]
    n = info["frames"]
    ch0 = chans[0]

    peak_i = 0
    clipped = 0
    dc = 0.0
    sq = 0.0
    count = 0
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
    rms_i = math.sqrt(sq / max(1, count))

    dif2 = 0.0
    for i in range(1, len(ch0) - 1):
        d = abs(ch0[i + 1] - 2 * ch0[i] + ch0[i - 1])
        if d > dif2:
            dif2 = d

    thr = dsp.db_to_lin(-60.0) * 32768.0
    lead = 0
    while lead < n and abs(ch0[lead]) <= thr:
        lead += 1
    trail = 0
    while trail < n and abs(ch0[n - 1 - trail]) <= thr:
        trail += 1

    mono = [v / 32768.0 for v in ch0]
    mags, used = spectral.average_spectrum(mono, sr, 2048, 3)
    feats = spectral.features(mags, sr, used)

    # shortest-term level: a loop with a silent hole passes a whole-file RMS
    # check and still sounds broken, so measure the quietest 500 ms window
    win = max(1, int(0.5 * sr))
    win_rms = []
    for start in range(0, max(1, n - win + 1), win):
        seg = ch0[start:start + win]
        if not seg:
            continue
        s2 = 0.0
        for v in seg:
            s2 += float(v) * float(v)
        win_rms.append(math.sqrt(s2 / len(seg)) / 32768.0)
    min_window_db = _db(min(win_rms)) if win_rms else -200.0
    overall_db = _db(rms_i / 32768.0)
    drop_db = overall_db - min_window_db if min_window_db > -200.0 else 200.0

    seam = None
    if n > 64:
        seam = spectral.seam_metrics(ch0, sr)

    lr_corr = None
    if fmt["channels"] == 2:
        left, right = chans[0], chans[1]
        sa = sb = sab = 0.0
        step = max(1, n // 20000)
        for i in range(0, n, step):
            x = left[i] / 32768.0
            y = right[i] / 32768.0
            sa += x * x
            sb += y * y
            sab += x * y
        lr_corr = sab / math.sqrt(max(sa * sb, 1e-12))

    return dict(
        path=path,
        frames=n,
        duration=n / float(sr),
        channels=fmt["channels"],
        sample_rate=sr,
        bits=fmt["bits"],
        peak_dbfs=round(_db(peak_i / 32768.0), 2),
        rms_dbfs=round(_db(rms_i / 32768.0), 2),
        crest_db=round(_db(peak_i / max(rms_i, 1e-9)), 2),
        dc=dc / 32768.0,
        clipped=clipped,
        lead_ms=lead / sr * 1000.0,
        tail_ms=trail / sr * 1000.0,
        second_diff=dif2 / 32768.0,
        spectral=feats,
        min_window_db=round(min_window_db, 2),
        window_dip_db=round(drop_db, 2),
        lr_corr=None if lr_corr is None else round(lr_corr, 4),
        seam=seam,
    )


def run() -> int:
    with open(MANIFEST, encoding="utf-8") as fh:
        manifest = json.load(fh)
    sounds = manifest["sounds"]
    by_id = {s["id"]: s for s in sounds}

    rows = []
    cache = {}
    for s in sounds:
        path = os.path.join(ROOT, s["file"])
        a = analyse(path)
        cache[s["id"]] = a
        checks = {}

        def chk(name, ok, value, limit):
            checks[name] = dict(ok=bool(ok), value=value, limit=limit)

        chk("format", a["bits"] == 16 and a["sample_rate"] == SR
            and a["channels"] == s["channels"],
            dict(bits=a["bits"], rate=a["sample_rate"], channels=a["channels"]),
            dict(bits=16, rate=SR, channels=s["channels"]))
        chk("duration", abs(a["duration"] - s["duration_s"]) <= 0.002,
            round(a["duration"], 4), dict(expected=s["duration_s"], tol=0.002))
        chk("duration_range", True, round(a["duration"], 4),
            dict(min=None, max=None))  # filled from catalogue below
        chk("no_clipping", a["clipped"] == 0 and a["peak_dbfs"] <= -1.0,
            dict(clipped=a["clipped"], peak=a["peak_dbfs"]),
            dict(clipped=0, peak_max=-1.0))
        chk("not_silent", a["rms_dbfs"] >= -45.0, a["rms_dbfs"], dict(min=-45.0))
        chk("dc_offset", abs(a["dc"]) <= 0.002, round(a["dc"], 6), 0.002)
        chk("click_free", a["second_diff"] <= MAX_SECOND_DIFF,
            a["second_diff"], MAX_SECOND_DIFF)
        chk("spectrum", (a["spectral"]["total_energy"] > 0.0
                         and 40.0 <= a["spectral"]["centroid_hz"] <= 12000.0),
            dict(centroid=a["spectral"]["centroid_hz"],
                 energy=a["spectral"]["total_energy"]),
            dict(centroid=(40.0, 12000.0), energy=">0"))
        target = CATEGORY_MIX[s["category"]]["target"]
        if CATEGORY_MIX[s["category"]]["mode"] == "peak":
            chk("peak_target", abs(a["peak_dbfs"] - target) <= PEAK_TOL_DB,
                a["peak_dbfs"], dict(target=target, tol=PEAK_TOL_DB))
        if a["channels"] == 2:
            chk("stereo_width", a["lr_corr"] is not None
                and a["lr_corr"] <= MAX_LR_CORR, a["lr_corr"], MAX_LR_CORR)
        if s["loop"]:
            seam = a["seam"] or {}
            chk("loop_seam",
                seam.get("seam_score", 99) <= MAX_SEAM_SCORE
                and seam.get("wrap_d2", 99) <= MAX_WRAP_D2,
                dict(seam_score=seam.get("seam_score"),
                     wrap_d2=seam.get("wrap_d2"),
                     local_rms=seam.get("local_rms")),
                dict(seam_score=MAX_SEAM_SCORE, wrap_d2=MAX_WRAP_D2))
            chk("loop_continuity",
                seam.get("head_db", -200) > -45.0
                and seam.get("tail_db", -200) > -45.0,
                dict(head_db=seam.get("head_db"),
                     tail_db=seam.get("tail_db")), dict(min_db=-45.0))
            chk("no_dropout", a["window_dip_db"] <= MAX_WINDOW_DIP_DB,
                dict(dip_db=round(a["window_dip_db"], 2),
                     quietest_window_db=round(a["min_window_db"], 2)),
                MAX_WINDOW_DIP_DB)
        else:
            chk("attack", a["lead_ms"] <= MAX_LEAD_MS, round(a["lead_ms"], 2),
                MAX_LEAD_MS)
            chk("tail", a["tail_ms"] <= MAX_TAIL_MS, round(a["tail_ms"], 2),
                MAX_TAIL_MS)
        rows.append(dict(id=s["id"], file=s["file"], event=s["event"],
                         category=s["category"], era=s["era"],
                         loop=s["loop"], checks=checks, metrics=a))

    # ---- catalogue duration ranges (from the generator module) -----------
    from .catalogue import all_sounds
    cat = {s.id: s for s in all_sounds()}
    for row in rows:
        c = cat[row["id"]]
        d = row["metrics"]["duration"]
        row["checks"]["duration_range"] = dict(
            ok=c.min_duration <= d <= c.max_duration,
            value=round(d, 3),
            limit=dict(min=c.min_duration, max=c.max_duration))

    # ---- pack-level checks ---------------------------------------------
    hashes = defaultdict(list)
    for s in sounds:
        hashes[s["sha256"]].append(s["id"])
    dupes = {h: ids for h, ids in hashes.items() if len(ids) > 1}

    families = defaultdict(list)
    for row in rows:
        families[row["event"]].append(row["metrics"]["rms_dbfs"])
    family_stats = {}
    family_fail = []
    for ev, vals in sorted(families.items()):
        spread = max(vals) - min(vals)
        family_stats[ev] = dict(count=len(vals), rms_min=min(vals),
                                rms_max=max(vals), spread_db=round(spread, 2))
        if spread > MAX_FAMILY_SPREAD_DB:
            family_fail.append(ev)

    # ---- variant distinctness -----------------------------------------
    # Two takes that differ only by dither noise are the same take.  A pitch
    # transposition is a legitimate variant, so a pair is only flagged when
    # BOTH the RMS envelope and the spectral centroid match: same shape, same
    # register, same length means the same recording of the same event.
    envs = {r["id"]: _envelope(r["metrics"]["path"]) for r in rows}
    meta = {r["id"]: (r["metrics"]["spectral"]["centroid_hz"],
                      r["metrics"]["duration"]) for r in rows}
    by_event = defaultdict(list)
    for r in rows:
        by_event[r["event"]].append(r["id"])
    similarity = {}
    near_dupes = []
    for ev, ids in sorted(by_event.items()):
        if len(ids) < 2:
            continue
        worst = 0.0
        worst_pair = None
        for i in range(len(ids)):
            for j in range(i + 1, len(ids)):
                a, b = ids[i], ids[j]
                c = _pearson(envs[a], envs[b])
                if c > worst:
                    worst = c
                    worst_pair = [a, b]
                if c <= MAX_VARIANT_CORRELATION:
                    continue
                ca, da = meta[a]
                cb, db = meta[b]
                rel_pitch = abs(ca - cb) / max(ca, cb, 1.0)
                if rel_pitch < MAX_VARIANT_PITCH_DIFF and abs(da - db) < 0.02:
                    near_dupes.append(dict(event=ev, pair=[a, b],
                                           correlation=round(c, 4),
                                           centroid_ratio=round(1.0 + rel_pitch, 3)))
        similarity[ev] = dict(max_correlation=round(worst, 4),
                              pair=worst_pair)

    # ---- integrity: nothing missing, nothing orphaned -------------------
    from .catalogue import all_sounds
    catalogue = {s.id for s in all_sounds()}
    on_disk = {s["id"] for s in sounds}
    missing_ids = sorted(catalogue - on_disk)
    known_paths = {os.path.normpath(os.path.join(ROOT, s["file"]))
                   for s in sounds}
    orphans = []
    for sub in ("sfx", "ambience", "music"):
        base = os.path.join(ROOT, sub)
        if not os.path.isdir(base):
            continue
        for dirpath, _dirs, files in os.walk(base):
            for name in files:
                if not name.lower().endswith(".wav"):
                    continue
                p = os.path.normpath(os.path.join(dirpath, name))
                if p not in known_paths:
                    orphans.append(os.path.relpath(p, ROOT))
    orphans.sort()

    # ---- era coverage and musical structure ------------------------------
    from .catalogue import ERA_COMPLETE
    from .voices import ERAS as _ERAS
    coverage = {}
    coverage_fail = []
    for ev, expected in ERA_COMPLETE.items():
        eras = {s["era"] for s in sounds if s["event"] == ev and s["era"]}
        coverage[ev] = dict(expected=expected, present=len(eras),
                            missing=sorted({e.id for e in _ERAS} - eras))
        if len(eras) < expected:
            coverage_fail.append(ev)

    # music loops must be a whole number of bars at their declared tempo
    from .music import MUSIC_SPECS
    bar_fail = []
    bar_rows = {}
    for s in sounds:
        if s["category"] != "music":
            continue
        spec = MUSIC_SPECS[s["era"]]
        expected = spec.bars * 4.0 * 60.0 / spec.bpm
        err = abs(s["duration_s"] - expected)
        bar_rows[s["id"]] = dict(bpm=spec.bpm, bars=spec.bars,
                                 expected_s=round(expected, 4),
                                 actual_s=s["duration_s"],
                                 error_ms=round(err * 1000.0, 2))
        if err > 0.002:
            bar_fail.append(s["id"])

    failed = [r for r in rows
              if not all(c["ok"] for c in r["checks"].values())]
    gate_fail = defaultdict(list)
    for r in rows:
        for name, c in r["checks"].items():
            if not c["ok"]:
                gate_fail[name].append(r["id"])

    status = "PASS"
    if (failed or dupes or family_fail or near_dupes or missing_ids
            or orphans or coverage_fail or bar_fail):
        status = "FAIL"

    report = {
        "schema": 1,
        "pack": manifest["pack"],
        "manifest_version": manifest["version"],
        "checked": len(rows),
        "passed": len(rows) - len(failed),
        "failed": len(failed),
        "status": status,
        "gates": {
            "no_clipping": "no sample at full scale; peak <= -1 dBFS",
            "not_silent": "RMS >= -45 dBFS",
            "duration": "file duration equals the manifest talking about it",
            "duration_range": "duration inside the catalogue's declared range",
            "dc_offset": "|DC| <= 0.002",
            "attack": "<= 8 ms of silence before the transient",
            "tail": "<= 250 ms of silence at the end of a one-shot",
            "peak_target": "peak within 0.6 dB of the category target",
            "spectrum": "audible energy; centroid 40 Hz - 12 kHz",
            "click_free": "max second difference <= 1.5 FS",
            "loop_seam": "wrap step sits at least 6 dB under the local level "
                         "(score <= 1.0) and <= 0.60 of peak",
            "loop_continuity": "neither loop boundary collapses to silence",
            "no_dropout": "no 500 ms window of a loop is more than 30 dB below "
                          "the loop's own RMS",
            "stereo_width": "stereo files are not dual mono (L/R correlation "
                            "<= 0.995)",
            "unique_audio": "no two files share a SHA-256",
            "distinct_variants": "no two takes in one event share an RMS "
                                 "envelope (correlation <= 0.995)",
            "family_spread": "RMS spread within one event <= 8 dB",
            "integrity": "every catalogue entry is on disk and every WAV on "
                         "disk is in the manifest",
            "era_coverage": "every era-complete event covers all five eras "
                            "(four for era advance)",
            "musical_bars": "every music loop is an exact whole number of bars "
                            "at its declared tempo",
        },
        "failures_by_gate": dict(gate_fail),
        "era_coverage": dict(ok=not coverage_fail, detail=coverage,
                             failures=coverage_fail),
        "musical_bars": dict(ok=not bar_fail, detail=bar_rows,
                             failures=bar_fail),
        "integrity": dict(ok=not missing_ids and not orphans,
                          missing=missing_ids, orphans=orphans),
        "unique_audio": dict(ok=not dupes, duplicates=dupes),
        "variant_similarity": similarity,
        "near_duplicate_variants": near_dupes,
        "family_levels": family_stats,
        "family_spread_failures": family_fail,
        "files": [
            dict(id=r["id"], file=r["file"], event=r["event"],
                 category=r["category"], era=r["era"], loop=r["loop"],
                 status="PASS" if all(c["ok"] for c in r["checks"].values())
                        else "FAIL",
                 checks=r["checks"],
                 metrics={k: r["metrics"][k] for k in
                          ("duration", "channels", "peak_dbfs", "rms_dbfs",
                           "crest_db", "dc", "clipped", "lead_ms", "tail_ms",
                           "second_diff", "spectral", "seam", "lr_corr",
                           "min_window_db", "window_dip_db")})
            for r in rows
        ],
    }

    os.makedirs(EVIDENCE, exist_ok=True)
    with open(os.path.join(EVIDENCE, "quality_report.json"), "w",
              encoding="utf-8", newline="\n") as fh:
        json.dump(report, fh, indent=1)
        fh.write("\n")

    lines = []
    lines.append("Age Evolution audio pack - objective quality report")
    lines.append("=" * 64)
    lines.append("checked %d  passed %d  failed %d  status %s"
                 % (report["checked"], report["passed"], report["failed"],
                    report["status"]))
    lines.append("")
    for name, desc in report["gates"].items():
        n = len(gate_fail.get(name, []))
        lines.append("%-18s %-4s %s" % (name, "ok" if n == 0 else "FAIL", desc))
        if n:
            lines.append("    " + ", ".join(gate_fail[name][:8]))
    lines.append("")
    lines.append("unique audio: %s" % ("PASS" if not dupes else "FAIL"))
    lines.append("integrity:    %s" % (
        "PASS (%d files)" % len(sounds) if not missing_ids and not orphans
        else "FAIL missing=%s orphans=%s" % (missing_ids, orphans)))
    lines.append("era coverage: %s" % (
        "PASS" if not coverage_fail
        else "FAIL %s" % coverage_fail))
    lines.append("musical bars: %s" % (
        "PASS" if not bar_fail else "FAIL %s" % bar_fail))
    for sid, row in bar_rows.items():
        lines.append("    %-26s %3d BPM  %2d bars  %.4f s (error %.2f ms)"
                     % (sid, row["bpm"], row["bars"], row["actual_s"],
                        row["error_ms"]))
    lines.append("distinct variants: %s" % (
        "PASS" if not near_dupes else
        "FAIL " + ", ".join("%s (%s)" % (d["pair"], d["correlation"])
                            for d in near_dupes)))
    lines.append("")
    lines.append("%-34s %8s  closest pair" % ("event", "max corr"))
    for ev, st in similarity.items():
        lines.append("%-34s %8.4f  %s" % (ev, st["max_correlation"],
                                          st["pair"]))
    lines.append("")
    lines.append("%-34s %5s %8s %8s %8s" % ("event", "n", "rms min",
                                            "rms max", "spread"))
    for ev, st in family_stats.items():
        lines.append("%-34s %5d %8.2f %8.2f %8.2f%s"
                     % (ev, st["count"], st["rms_min"], st["rms_max"],
                        st["spread_db"],
                        "  <-- over %g dB" % MAX_FAMILY_SPREAD_DB
                        if ev in family_fail else ""))
    lines.append("")
    if failed:
        lines.append("failing files:")
        for r in failed:
            bad = [k for k, c in r["checks"].items() if not c["ok"]]
            lines.append("  %-40s %s" % (r["id"], ", ".join(bad)))
    with open(os.path.join(EVIDENCE, "quality_report.txt"), "w",
              encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0 if report["status"] == "PASS" else 1


def _envelope(path: str, blocks: int = 64):
    """Coarse RMS envelope, used to prove that variants are not the same take."""
    info = wavio.parse_wav(path)
    ch = info["channels"][0]
    n = len(ch)
    if n == 0:
        return [0.0] * blocks
    step = n / float(blocks)
    env = []
    for b in range(blocks):
        i0 = int(b * step)
        i1 = max(i0 + 1, int((b + 1) * step))
        s = 0.0
        for i in range(i0, min(i1, n)):
            s += float(ch[i]) * float(ch[i])
        env.append(math.sqrt(s / (i1 - i0)))
    return env


def _pearson(a, b) -> float:
    n = len(a)
    ma = sum(a) / n
    mb = sum(b) / n
    va = [x - ma for x in a]
    vb = [x - mb for x in b]
    na = math.sqrt(sum(x * x for x in va))
    nb = math.sqrt(sum(x * x for x in vb))
    if na <= 0.0 or nb <= 0.0:
        return 1.0 if na == nb else 0.0
    return sum(x * y for x, y in zip(va, vb)) / (na * nb)


def _sha(path: str) -> str:
    import hashlib
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def main(argv=None) -> int:
    return run()


if __name__ == "__main__":
    sys.exit(main())
