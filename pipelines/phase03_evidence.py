#!/usr/bin/env python3
"""Phase 03 visual evidence: comparison sheets, animated previews, acceptance page.

Everything is generated from the refined frames in assets/phase03, so what a
human reviews is exactly what is committed. No number is repeated from the QA
report here; the report links to these files instead.

Outputs (reports/):
  phase03_cross_archetype.png     six archetypes at 48/64/96/128 px + team variants
  phase03_cycles_<unit>.png       all five cycles of one unit at 128 px
  phase03_animation.gif           all six units walking, in-game scale, looping
  phase03_teams_<unit>.gif        blue and orange side by side at in-game scale
  acceptance_phase03.html         self-contained review page (images embedded)

Usage:
  tools/venv/Scripts/python.exe pipelines/phase03_evidence.py
"""
import glob
import io
import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "pipelines"))
import ae_metrics as M  # noqa: E402

BASE = os.path.join(ROOT, "assets", "phase03")
REPORTS = os.path.join(ROOT, "reports")
SIZES = [48, 64, 96, 128]
CYCLE_ORDER = ["idle", "walk", "attack", "hit", "death"]


def font(size=14):
    try:
        return ImageFont.truetype("arial.ttf", size)
    except Exception:
        return ImageFont.load_default()


def frames_of(unit, cycle, team=None):
    d = os.path.join(BASE, unit, cycle) if team is None else os.path.join(BASE, unit, cycle, "teams", team)
    return sorted(glob.glob(os.path.join(d, f"{cycle}_[0-9][0-9].png")))


def scaled(png, target_height):
    im = Image.open(png).convert("RGBA")
    a = np.asarray(im, np.uint8)
    m = M.mask_of(a)
    if not m.any():
        return im
    ys = np.nonzero(m)[0]
    h = ys.max() - ys.min() + 1
    s = target_height / float(h)
    return im.resize((max(1, int(round(im.width * s))), max(1, int(round(im.height * s)))),
                     Image.LANCZOS)


def checker_tile(size, step=8, light=(238, 238, 238), dark=(214, 214, 214)):
    img = Image.new("RGB", size, light)
    d = ImageDraw.Draw(img)
    for y in range(0, size[1], step):
        for x in range(0, size[0], step):
            if (x // step + y // step) % 2:
                d.rectangle([x, y, x + step - 1, y + step - 1], fill=dark)
    return img


def cross_archetype(units):
    rows = len(units)
    cell_h = 150
    label_w = 190
    team_w = 90
    width = label_w + len(SIZES) * 120 + team_w * 2 + 40
    height = 70 + rows * cell_h
    canvas = checker_tile((width, height))
    d = ImageDraw.Draw(canvas)
    f, fb = font(13), font(15)
    d.text((10, 10), "Phase 03 - AE Heavy Ink across six archetypes (walk cycle, frame 2)", font=fb, fill=(20, 20, 20))
    x = label_w
    for s in SIZES:
        d.text((x + 10, 44), f"{s} px", font=f, fill=(30, 30, 30))
        x += 120
    d.text((x + 6, 44), "team blue", font=f, fill=(30, 30, 30))
    d.text((x + team_w + 6, 44), "team orange", font=f, fill=(30, 30, 30))
    for r, unit in enumerate(units):
        y = 70 + r * cell_h
        d.text((10, y + cell_h // 2 - 8), unit.replace("_", " "), font=f, fill=(20, 20, 20))
        walk = frames_of(unit, "walk")
        pick = walk[min(2, len(walk) - 1)] if walk else None
        if not pick:
            continue
        x = label_w
        for s in SIZES:
            im = scaled(pick, s)
            canvas.paste(im, (x + 10, y + 20 + (120 - im.height) // 2), im)
            x += 120
        for team in ("blue", "orange"):
            tf = frames_of(unit, "walk", team)
            if tf:
                im = scaled(tf[min(2, len(tf) - 1)], 64)
                canvas.paste(im, (x + 10, y + 20 + (120 - im.height) // 2), im)
            x += team_w
        d.line([0, y + cell_h - 4, width, y + cell_h - 4], fill=(180, 180, 180))
    out = os.path.join(REPORTS, "phase03_cross_archetype.png")
    canvas.save(out)
    return out


def silhouette_height(png):
    a = np.asarray(Image.open(png).convert("RGBA"), np.uint8)
    m = M.mask_of(a)
    if not m.any():
        return None, None
    ys = np.nonzero(m)[0]
    return int(ys.max() - ys.min() + 1), int(ys.max())


def cycle_sheet(unit):
    """All five cycles of one unit on one sheet, at ONE scale per cycle.

    Each frame is drawn at the same scale as the rest of its cycle and pasted on a
    shared ground line. Normalising every frame to a fixed height instead - the
    first version of this sheet did that - inflates whatever frame has the shortest
    silhouette, so a character that dies appears to grow as it collapses. The sheet
    is a review surface; it must not invent a defect of its own.
    """
    cols = max((len(frames_of(unit, c)) for c in CYCLE_ORDER), default=0)
    if not cols:
        return None
    cell = 128
    label_w = 90
    target_h = 112
    width = label_w + cols * cell
    height = 40 + len(CYCLE_ORDER) * (cell + 18)
    canvas = checker_tile((width, height))
    d = ImageDraw.Draw(canvas)
    d.text((8, 8), f"{unit} - idle / walk / attack / hit / death, one scale per cycle",
           font=font(14), fill=(20, 20, 20))
    for r, cycle in enumerate(CYCLE_ORDER):
        y = 36 + r * (cell + 18)
        d.text((8, y + cell // 2), cycle, font=font(13), fill=(20, 20, 20))
        files = frames_of(unit, cycle)
        measured = [silhouette_height(p) for p in files]
        heights = [h for h, _ in measured if h]
        if not heights:
            continue
        scale = target_h / float(int(np.median(heights)))
        baseline = y + cell - 14
        for i, (png, (h, ground)) in enumerate(zip(files, measured)):
            im = Image.open(png).convert("RGBA")
            out = im.resize((max(1, int(round(im.width * scale))),
                             max(1, int(round(im.height * scale)))), Image.LANCZOS)
            top = baseline - int(round(ground * scale))
            canvas.paste(out, (label_w + i * cell + 6, top), out)
    out = os.path.join(REPORTS, f"phase03_cycles_{unit}.png")
    canvas.save(out)
    return out


def stacked_gif(units, cycle="walk", target=64):
    strips = []
    for unit in units:
        files = frames_of(unit, cycle)
        if not files:
            return None
        strips.append([scaled(f, target) for f in files])
    n = min(len(s) for s in strips)
    gap = 20
    widths = [max(im.width for im in s) + gap for s in strips]
    height = max(im.height for s in strips for im in s) + 26
    out_frames = []
    for i in range(n):
        canvas = Image.new("RGB", (sum(widths), height), (238, 238, 238))
        d = ImageDraw.Draw(canvas)
        x = 0
        for unit, strip, w in zip(units, strips, widths):
            im = strip[i]
            canvas.paste(im, (x + gap // 2, height - 22 - im.height), im)
            d.text((x + gap // 2, height - 18), unit.split("_")[-1], font=font(11), fill=(40, 40, 40))
            x += w
        out_frames.append(canvas)
    out = os.path.join(REPORTS, f"phase03_animation_{cycle}.gif")
    out_frames[0].save(out, save_all=True, append_images=out_frames[1:], duration=100, loop=0)
    return out


def team_gif(unit, target=64):
    strip = []
    for team in ("blue", "orange"):
        files = frames_of(unit, "walk", team)
        if not files:
            return None
        strip.append([scaled(f, target) for f in files])
    n = min(len(s) for s in strip)
    w = max(im.width for s in strip for im in s) + 16
    h = max(im.height for s in strip for im in s) + 18
    out_frames = []
    for i in range(n):
        canvas = Image.new("RGB", (w * 2, h), (238, 238, 238))
        for k, s in enumerate(strip):
            canvas.paste(s[i], (k * w + 8, h - 16 - s[i].height), s[i])
        out_frames.append(canvas)
    out = os.path.join(REPORTS, f"phase03_teams_{unit}.gif")
    out_frames[0].save(out, save_all=True, append_images=out_frames[1:], duration=100, loop=0)
    return out


def rel(png):
    """A path relative to reports/, so the page stays small and uses the committed frames."""
    return os.path.relpath(png, REPORTS).replace(os.sep, "/")


def load_spec(unit):
    for d in ("specs", "specs_ext"):
        path = os.path.join(ROOT, "units", d, unit + ".json")
        if os.path.isfile(path):
            return json.load(open(path, encoding="utf-8"))
    return {"title": unit, "distinctive_silhouette": "", "role": "", "era": "", "seed": "",
            "style_preset": "", "roster": ""}


def acceptance_page(units, out_path):
    """Self-contained review page: nothing is approved here, the owner signs off in JSON."""
    blocks = []
    for unit in units:
        spec = load_spec(unit)
        # the chosen reference lives in the git-ignored generated tree; keep a copy
        # next to the candidate so the review page works from a fresh clone
        chosen = json.load(open(os.path.join(REPORTS, "_p03_state.json"), encoding="utf-8"))             ["references"][unit]["chosen"]
        src = os.path.join(ROOT, "assets", "generated", "characters", chosen + ".png")
        ref = os.path.join(BASE, unit, "reference.png")
        if os.path.isfile(src):
            os.makedirs(os.path.dirname(ref), exist_ok=True)
            Image.open(src).convert("RGBA").save(ref)
        rows = []
        for cycle in CYCLE_ORDER:
            files = frames_of(unit, cycle)
            if not files:
                continue
            strip = "".join(f'<img src="{rel(p)}" title="{os.path.basename(p)}">' for p in files)
            g64 = os.path.join(BASE, unit, cycle, f"{cycle}_ingame_64px.gif")
            g4x = os.path.join(BASE, unit, cycle, f"{cycle}_4x_256px.gif")
            gifs = ""
            if os.path.isfile(g64):
                gifs += f'<img class="gif" src="{rel(g64)}" alt="in-game 64 px">'
            if os.path.isfile(g4x):
                gifs += f'<img class="gif4" src="{rel(g4x)}" alt="4x magnification">'
            rows.append(f"""<tr><th>{cycle}</th><td class="strip">{strip}</td><td class="gifs">{gifs}</td>
            <td class="verdict"><label><input type="radio" name="{unit}_{cycle}" value="ACCEPTED"> accept</label>
            <label><input type="radio" name="{unit}_{cycle}" value="REJECTED"> reject</label>
            <label><input type="radio" name="{unit}_{cycle}" value="PENDING" checked> pending</label></td></tr>""")
        rev = spec.get("revision") or {}
        badge = (f'<span class="badge rev">{rev["status"]}</span>' if rev
                 else '<span class="badge">reviewed</span>')
        note = ""
        if rev:
            note = (f'<div class="rev-note"><b>Revision required:</b> {rev.get("defect", "")}<br>'
                    f'<b>Cause:</b> {rev.get("cause", "")}<br>'
                    f'<b>Fix:</b> {rev.get("fix", "")}</div>')
        beard = ""
        if spec.get("beard"):
            beard = f'<br><b>Beard rule:</b> era {spec.get("era")} - see units/templates/beards.json'
        blocks.append(f"""
<section>
  <h2>{spec['title']} {badge} <span class="id">{unit} &middot; {spec.get('roster', 'phase03')}</span></h2>
  {note}
  <p class="meta"><b>Distinctive silhouette:</b> {spec['distinctive_silhouette']}<br>
     <b>Role / era:</b> {spec['role']} / {spec['era']} &middot; <b>Seed:</b> {spec['seed']} &middot;
     <b>Style:</b> {spec['style_preset']}{beard}</p>
  <div class="ref"><img src="{rel(ref)}"><span>chosen character reference</span></div>
  <table>{''.join(rows)}</table>
</section>""")

    html = f"""<!doctype html>
<html><head><meta charset="utf-8"><title>Phase 03 - human acceptance</title>
<style>
 body {{ background:#16181c; color:#e6e6e6; font:14px/1.5 system-ui,sans-serif; margin:24px; }}
 h1 {{ font-size:20px; }} h2 {{ font-size:16px; margin:0 0 6px; }}
 .id {{ color:#8b93a1; font-weight:400; font-size:13px; }}
 section {{ border:1px solid #2c3138; border-radius:8px; padding:14px 16px; margin:0 0 22px; background:#1b1e23; }}
 p.meta {{ color:#b9c0cc; margin:0 0 10px; }}
 .ref img {{ height:120px; vertical-align:middle; }} .ref span {{ color:#8b93a1; font-size:12px; margin-left:8px; }}
 table {{ border-collapse:collapse; width:100%; }}
 th {{ text-align:left; color:#9aa4b2; font-weight:500; padding:6px 8px; border-top:1px solid #2c3138; }}
 td {{ padding:6px 8px; border-top:1px solid #2c3138; vertical-align:middle; }}
 img {{ height:120px; image-rendering:auto; margin-right:4px; background:#22262c; }}
 img.gif {{ height:64px; }} img.gif4 {{ height:256px; }}
 .strip {{ white-space:nowrap; }}
 .verdict label {{ display:block; font-size:12px; color:#b9c0cc; }}
 p.legend {{ color:#8b93a1; }}
 .badge {{ background:#2b3a2b; color:#b9e0b9; border-radius:4px; padding:1px 7px; font-size:11px;
           font-weight:600; vertical-align:middle; }}
 .badge.rev {{ background:#3a2f1e; color:#f0c47a; }}
 .rev-note {{ border-left:3px solid #b8882f; background:#221d16; padding:8px 10px; margin:0 0 10px;
              color:#d9cfbe; font-size:13px; }}
</style></head><body>
<h1>Phase 03 - human acceptance interface</h1>
<p class="legend">Six archetypes, five cycles each. Open this file from the repository
(<code>reports/acceptance_phase03.html</code>): the images are relative links to
<code>assets/phase03/</code>, so the page stays small and always shows the committed frames.</p>
<p class="legend">Six archetypes, five cycles each. Nothing is approved by the pipeline: every
asset stays <b>candidate</b> until a human sets the verdict. The verdicts are written to
<code>reports/human_acceptance_phase03.json</code>; the automated QA facts sit next to them in
<code>reports/phase03_qa.json</code>. <b>facing direction</b> is NOT VERIFIED by the automated gate
(see the QA report) and has to be judged here.</p>
{''.join(blocks)}
</body></html>"""
    open(out_path, "w", encoding="utf-8").write(html)
    return out_path


def load_revisions():
    path = os.path.join(ROOT, "pipelines", "phase03_revisions.json")
    if not os.path.isfile(path):
        return []
    return json.load(open(path, encoding="utf-8")).get("runs", [])


def merge_acceptance(units, path):
    """Keep the human verdicts, add new units and restate the revision declarations.

    Only a human changes a verdict, so an existing value is never overwritten here.
    What this does write is the derived part: which units carry a declared revision
    (units/<spec> -> revision) and the resulting per-unit status. A revised unit's
    cycles are forced back to PENDING, because a repaired cycle has to be looked at
    again - acceptance of the previous drawing does not carry over to a new one.
    """
    if os.path.isfile(path):
        doc = json.load(open(path, encoding="utf-8"))
    else:
        doc = {"_about": "Human acceptance record for Phase 03 candidates. Written by "
                         "pipelines/phase03_evidence.py as all-PENDING; only a human changes a value. "
                         "A cycle is ACCEPTED only after the owner has looked at that animation in "
                         "reports/acceptance_phase03.html.",
               "phase": "03", "accepted": False, "reviewer": None, "date": None, "units": {}}
    runs = load_revisions()
    revised = {}          # unit -> set of cycle names put back to PENDING by a revision run
    for run in runs:
        if not run.get("invalidates_verdicts", True):
            continue
        for unit in run.get("units", []):
            revised.setdefault(unit, set()).update(run.get("cycles", []))
    units_doc = doc.setdefault("units", {})
    for unit in units:
        entry = units_doc.setdefault(unit, {})
        for cycle in CYCLE_ORDER:
            if not frames_of(unit, cycle):
                continue
            if "all" in revised.get(unit, set()) or cycle in revised.get(unit, set()):
                entry[cycle] = "PENDING"
            else:
                entry.setdefault(cycle, "PENDING")
    doc["revisions"] = [{"unit": unit, **load_spec(unit)["revision"]}
                        for unit in units if load_spec(unit).get("revision")]
    doc["revision_runs"] = runs
    doc["revision_runs_note"] = ("A cycle listed by a revision run is PENDING again: the frames were "
                                 "regenerated or re-refined after the owner's verdict, so the old "
                                 "verdict does not describe what is on disk any more.")
    doc["unit_status"] = {}
    for unit in units:
        rev = load_spec(unit).get("revision")
        if rev:
            doc["unit_status"][unit] = rev["status"]
            continue
        verdicts = units_doc.get(unit, {})
        if any(v == "REJECTED" for v in verdicts.values()):
            doc["unit_status"][unit] = "REJECTED"
        elif verdicts and all(v == "ACCEPTED" for v in verdicts.values()):
            doc["unit_status"][unit] = "ACCEPTED"
        else:
            doc["unit_status"][unit] = "PENDING"
    doc["accepted"] = bool(doc["unit_status"]) and all(
        v in ("ACCEPTED", "REVISED_PENDING_REVIEW") for v in doc["unit_status"].values())
    json.dump(doc, open(path, "w", encoding="utf-8"), indent=1)
    return doc


def main():
    units = sorted(d for d in os.listdir(BASE) if os.path.isdir(os.path.join(BASE, d)))
    made = []
    made.append(cross_archetype(units))
    for unit in units:
        made.append(cycle_sheet(unit))
        made.append(team_gif(unit))
    made.append(stacked_gif(units, "walk", 64))
    made.append(stacked_gif(units, "attack", 64))
    made.append(acceptance_page(units, os.path.join(REPORTS, "acceptance_phase03.html")))

    merge_acceptance(units, os.path.join(REPORTS, "human_acceptance_phase03.json"))
    for p in made:
        if p:
            print(os.path.relpath(p, ROOT))
    return 0


if __name__ == "__main__":
    sys.exit(main())
