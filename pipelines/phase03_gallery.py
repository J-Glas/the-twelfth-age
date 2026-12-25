#!/usr/bin/env python3
"""Phase 03/04 visual gallery - one page for every candidate produced so far.

Separate from the acceptance interface on purpose: the acceptance page is the
sign-off form (one verdict per cycle, nothing else), this gallery is the review
surface (everything, with the numbers next to it). Both use relative paths, so
both work from a fresh clone.

Usage:
  tools/venv/Scripts/python.exe pipelines/phase03_gallery.py
"""
import glob
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPORTS = os.path.join(ROOT, "reports")
UNITS = os.path.join(ROOT, "assets", "phase03")
PROPS = os.path.join(ROOT, "assets", "phase04")
CYCLES = ["idle", "walk", "attack", "hit", "death"]


def rel(path):
    return os.path.relpath(path, REPORTS).replace(os.sep, "/")


def unit_section(unit):
    spec_path = os.path.join(ROOT, "units", "specs", unit + ".json")
    if not os.path.isfile(spec_path):
        spec_path = os.path.join(ROOT, "units", "specs_ext", unit + ".json")
    spec = json.load(open(spec_path, encoding="utf-8")) if os.path.isfile(spec_path) else {}
    rows = []
    for cycle in CYCLES:
        frames = sorted(glob.glob(os.path.join(UNITS, unit, cycle, f"{cycle}_[0-9][0-9].png")))
        if not frames:
            continue
        strip = "".join(f'<img class="f" src="{rel(f)}" title="{os.path.basename(f)}">' for f in frames)
        gif64 = os.path.join(UNITS, unit, cycle, f"{cycle}_ingame_64px.gif")
        gif4x = os.path.join(UNITS, unit, cycle, f"{cycle}_4x_256px.gif")
        teams = ""
        for team in ("blue", "orange"):
            t = os.path.join(UNITS, unit, cycle, "teams", team, f"{cycle}_ingame_64px.gif")
            if os.path.isfile(t):
                teams += f'<figure><img class="g64" src="{rel(t)}"><figcaption>{team}</figcaption></figure>'
        gifs = ""
        if os.path.isfile(gif64):
            gifs += f'<figure><img class="g64" src="{rel(gif64)}"><figcaption>64 px</figcaption></figure>'
        if os.path.isfile(gif4x):
            gifs += f'<figure><img class="g4x" src="{rel(gif4x)}"><figcaption>4x</figcaption></figure>'
        rows.append(f"<tr><th>{cycle}</th><td class='strip'>{strip}</td>"
                    f"<td class='gifs'>{gifs}{teams}</td></tr>")
    ref = os.path.join(UNITS, unit, "reference.png")
    ref_img = f'<img class="ref" src="{rel(ref)}">' if os.path.isfile(ref) else ""
    return f"""
<section>
  <h2>{spec.get('title', unit)} <span class="tag">{spec.get('roster', 'phase03')} &middot; {unit}</span></h2>
  <p class="meta"><b>Silhouette:</b> {spec.get('distinctive_silhouette', '')}<br>
     <b>Weapon:</b> {spec.get('tokens', {}).get('weapon', '')} &middot;
     <b>Seed:</b> {spec.get('seed', '')}</p>
  {ref_img}
  <table>{''.join(rows)}</table>
</section>"""


def prop_section():
    files = sorted(glob.glob(os.path.join(PROPS, "**", "*.png"), recursive=True))
    if not files:
        return ""
    cells = "".join(
        f'<figure><img class="prop" src="{rel(f)}"><figcaption>{os.path.basename(f)[:-4]}</figcaption></figure>'
        for f in files if not os.path.basename(f).startswith(("_", ".")))
    return f"<section><h2>Candidate props <span class='tag'>phase 03 extras</span></h2><div class='grid'>{cells}</div></section>"


def report_section(qa):
    rows = []
    for name, counts in (qa.get("summary", {}).get("gate_totals") or {}).items():
        rows.append(f"<tr><td>{name}</td><td>{counts.get('PASS', 0)}</td><td>{counts.get('FAIL', 0)}</td>"
                    f"<td>{counts.get('NOT VERIFIED', 0)}</td><td>{counts.get('NOT APPLICABLE', 0)}</td></tr>")
    cost = qa.get("cost", {})
    sheets = "".join(f'<figure><img class="sheet" src="{rel(p)}"><figcaption>{os.path.basename(p)}</figcaption></figure>'
                     for p in sorted(glob.glob(os.path.join(REPORTS, "phase03_*.png"))))
    gifs = "".join(f'<figure><img class="sheet" src="{rel(p)}"><figcaption>{os.path.basename(p)}</figcaption></figure>'
                   for p in sorted(glob.glob(os.path.join(REPORTS, "phase03_*.gif"))))
    return f"""
<section>
  <h2>Automated QA <span class="tag">reports/phase03_qa.json</span></h2>
  <table class="gates">
    <tr><th>gate</th><th>PASS</th><th>FAIL</th><th>NOT VERIFIED</th><th>N/A</th></tr>
    {''.join(rows)}
  </table>
  <p class="meta">{cost.get('jobs', '?')} GPU jobs &middot; {cost.get('gpu_hours', '?')} GPU hours &middot;
     peak {cost.get('peak_vram_mb', '?')} MB &middot; rejection rate {cost.get('rejection_rate', '?')} &middot;
     {cost.get('accepted_frames', '?')} accepted frames &middot;
     {cost.get('accepted_frames_per_gpu_hour', '?')} useful frames per GPU hour</p>
  <div class="grid">{sheets}{gifs}</div>
</section>"""


def main():
    qa = json.load(open(os.path.join(REPORTS, "phase03_qa.json"), encoding="utf-8")) \
        if os.path.isfile(os.path.join(REPORTS, "phase03_qa.json")) else {}
    units = sorted(d for d in os.listdir(UNITS) if os.path.isdir(os.path.join(UNITS, d)))
    core = [u for u in units if os.path.isfile(os.path.join(ROOT, "units", "specs", u + ".json"))]
    ext = [u for u in units if u not in core]
    html = f"""<!doctype html><html><head><meta charset="utf-8"><title>The Twelfth Age - candidate gallery</title>
<style>
 body {{ background:#15171b; color:#e8e8e8; font:14px/1.55 system-ui,sans-serif; margin:26px 30px; }}
 h1 {{ font-size:21px; margin:0 0 4px; }} h2 {{ font-size:16px; margin:0 0 8px; }}
 .tag {{ color:#8b93a1; font-size:12px; font-weight:400; }}
 section {{ border:1px solid #2b3037; border-radius:9px; padding:14px 16px; margin:0 0 20px; background:#1a1d22; }}
 p.meta {{ color:#b3bac6; margin:0 0 10px; }}
 table {{ border-collapse:collapse; width:100%; }}
 th {{ text-align:left; color:#9aa4b2; font-weight:500; padding:5px 8px; border-top:1px solid #2b3037; vertical-align:top; }}
 td {{ padding:5px 8px; border-top:1px solid #2b3037; vertical-align:middle; }}
 img.f {{ height:96px; margin-right:3px; background:#22262c; }}
 img.ref {{ height:130px; background:#22262c; margin-bottom:8px; }}
 img.g64 {{ height:64px; }} img.g4x {{ height:200px; }}
 img.prop {{ height:120px; }} img.sheet {{ max-width:100%; height:150px; }}
 figure {{ margin:0 10px 8px 0; display:inline-block; text-align:center; }}
 figcaption {{ color:#8b93a1; font-size:11px; }}
 .strip {{ white-space:nowrap; }}
 .gifs {{ width:1%; white-space:nowrap; }}
 .grid {{ display:flex; flex-wrap:wrap; }}
 table.gates {{ width:auto; margin-bottom:10px; }}
</style></head><body>
<h1>The Twelfth Age - candidate gallery</h1>
<p class="meta">Everything the asset pipeline has produced so far. None of it is approved art:
sign-off happens in <a href="acceptance_phase03.html">acceptance_phase03.html</a>, and the numbers
behind it are in <a href="phase03_qa.json">phase03_qa.json</a>. Facing direction has no automated
verdict and has to be judged here.</p>
<h2 style="margin-top:18px">Core roster (phase 03)</h2>
{''.join(unit_section(u) for u in core)}
{"<h2 style='margin-top:22px'>Extension roster (scalability check)</h2>" + ''.join(unit_section(u) for u in ext) if ext else ''}
{prop_section()}
{report_section(qa)}
</body></html>"""
    out = os.path.join(REPORTS, "gallery.html")
    open(out, "w", encoding="utf-8").write(html)
    print(os.path.relpath(out, ROOT), f"({len(html) // 1024} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
