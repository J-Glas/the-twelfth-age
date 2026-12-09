"""Build a single review reel from the finished pack.

The objective gate can prove that nothing clips and that loops close, but only
a person can judge whether the pack sounds right. This reel is the shortest
path to that judgement: ninety seconds that walk through every family, each
file at its intended runtime trim, with a cue sheet so a reviewer can jump to
the part they want.

The reel is mono and 44.1 kHz: it is a review aid, not a shipping asset, and
stereo would double eight megabytes for no diagnostic value.
"""

from __future__ import annotations

import json
import os

from . import dsp, wavio
from .build import ROOT, MANIFEST
from .dsp import SR

PREVIEW_DIR = os.path.join(ROOT, "preview")
REEL = os.path.join(PREVIEW_DIR, "audio_pack_preview.wav")
CUES = os.path.join(PREVIEW_DIR, "audio_pack_preview_cues.json")

# (label, sound id, seconds to keep or 0 for the whole file, gap after)
SEQUENCE = [
    ("interface", "menu_confirm_01", 0, 0.6),
    ("impact - stone sword", "sword_impact_stone_01", 0, 0.45),
    ("impact - stone club", "club_impact_stone_01", 0, 0.45),
    ("impact - medieval sword", "sword_impact_medieval_01", 0, 0.45),
    ("impact - medieval club", "club_impact_medieval_01", 0, 0.45),
    ("impact - industrial sword", "sword_impact_industrial_02", 0, 0.45),
    ("impact - futuristic club", "club_impact_futuristic_01", 0, 0.8),
    ("projectile - sling", "sling_release_stone_01", 0, 0.4),
    ("projectile - longbow", "bow_release_medieval_01", 0, 0.4),
    ("projectile - crossbow", "crossbow_release_medieval_01", 0, 0.4),
    ("projectile - grenade", "grenade_release_industrial_01", 0, 0.4),
    ("weapon - rifle", "rifle_shot_01", 0, 0.5),
    ("weapon - heavy gun", "heavy_gun_shot_01", 0, 0.5),
    ("weapon - pulse carbine", "pulse_carbine_01", 0, 0.4),
    ("weapon - laser", "laser_01", 0, 0.4),
    ("weapon - plasma", "plasma_01", 0, 0.5),
    ("weapon - hardlight shield", "shield_01", 0, 0.5),
    ("impact - arrow", "arrow_impact_medieval_02", 0, 0.4),
    ("impact - energy", "energy_impact_futuristic_01", 0, 0.8),
    ("footstep - stone", "footstep_stone_01", 0, 0.35),
    ("footstep - classical", "footstep_classical_01", 0, 0.35),
    ("footstep - medieval", "footstep_medieval_01", 0, 0.35),
    ("footstep - industrial", "footstep_industrial_02", 0, 0.35),
    ("footstep - futuristic", "footstep_futuristic_02", 0, 0.8),
    ("unit ready - stone", "recruit_stone_01", 0, 0.4),
    ("unit ready - classical", "recruit_classical_01", 0, 0.4),
    ("unit ready - medieval", "recruit_medieval_02", 0, 0.4),
    ("unit ready - industrial", "recruit_industrial_02", 0, 0.4),
    ("unit ready - futuristic", "recruit_futuristic_01", 0, 0.8),
    ("base damage - stone", "base_damage_stone_02", 0, 0.5),
    ("turret - stone", "turret_fire_stone_01", 0, 0.5),
    ("turret - industrial", "turret_fire_industrial_01", 0, 0.5),
    ("turret - futuristic", "turret_fire_futuristic_02", 0, 0.5),
    ("collapse - medieval", "structure_destroy_medieval_01", 0, 0.4),
    ("collapse - futuristic", "structure_destroy_futuristic_02", 0, 0.8),
    ("pickup - pebble", "resource_collect_pebble_stone_01", 0, 0.4),
    ("pickup - coin", "resource_collect_coin_medieval_01", 0, 0.4),
    ("pickup - scrap", "resource_collect_scrap_industrial_01", 0, 0.4),
    ("pickup - credit", "resource_collect_credit_futuristic_01", 0, 0.8),
    ("unit death - medieval", "unit_death_medieval_01", 0, 0.4),
    ("unit death - futuristic", "unit_death_futuristic_01", 0, 0.8),
    ("structure built - stone", "structure_build_stone_01", 0, 0.5),
    ("base destroyed - medieval", "base_destroy_medieval_01", 0, 0.8),
    ("refusal", "menu_denied_01", 0, 0.6),
    ("era advance - medieval", "era_advance_medieval_01", 0, 0.6),
    ("victory", "victory_01", 0, 0.8),
    ("defeat", "defeat_02", 0, 1.0),
    ("music - stone (excerpt)", "music_stone_loop", 7.0, 0.6),
    ("music - medieval (excerpt)", "music_medieval_loop", 7.0, 0.6),
    ("music - industrial (excerpt)", "music_industrial_loop", 7.0, 0.6),
    ("music - futuristic (excerpt)", "music_futuristic_loop", 7.0, 0.6),
    ("ambience - stone (excerpt)", "ambience_stone_loop", 5.0, 0.4),
    ("ambience - medieval (excerpt)", "ambience_medieval_loop", 5.0, 0.4),
    ("ambience - industrial (excerpt)", "ambience_industrial_loop", 5.0, 0.4),
    ("ambience - futuristic (excerpt)", "ambience_futuristic_loop", 5.0, 0.4),
]


def build_preview() -> str:
    with open(MANIFEST, encoding="utf-8") as fh:
        manifest = json.load(fh)
    by_id = {s["id"]: s for s in manifest["sounds"]}
    os.makedirs(PREVIEW_DIR, exist_ok=True)

    total = 0.0
    for _, sid, keep, gap in SEQUENCE:
        s = by_id[sid]
        total += (keep or s["duration_s"]) + gap
    out = dsp.zeros(dsp.n_samples(total) + SR)
    t = 0.0
    cues = []
    for label, sid, keep, gap in SEQUENCE:
        s = by_id[sid]
        mono, sr = wavio.read_mono(os.path.join(ROOT, s["file"]))
        if keep:
            mono = mono[: int(keep * sr)]
            dsp.fade(mono, 0.01, 0.25)
        gain = dsp.db_to_lin(float(s.get("recommended_db", 0.0)))
        cues.append(dict(label=label, id=sid, start_s=round(t, 3),
                         duration_s=round(len(mono) / float(sr), 3),
                         trim_db=float(s.get("recommended_db", 0.0))))
        dsp.add(out, mono, int(t * sr), gain)
        t += len(mono) / float(sr) + gap

    out = out[: int(t * SR) + SR // 2]
    dsp.dc_block(out, 20.0)
    dsp.fade(out, 0.005, 1.0)
    dsp.normalize_peak(out, -1.0)
    wavio.write_wav(REEL, [out], SR, dither_seed=4242)
    with open(CUES, "w", encoding="utf-8", newline="\n") as fh:
        json.dump({"schema": 1, "file": os.path.basename(REEL),
                   "duration_s": round(len(out) / float(SR), 3),
                   "sample_rate": SR, "channels": 1,
                   "about": "Review reel: every family at its intended runtime "
                            "trim, mono summary for size. Times are seconds from "
                            "the start of the file.",
                   "cues": cues}, fh, indent=1)
        fh.write("\n")
    return REEL


def main(argv=None) -> int:
    path = build_preview()
    size = os.path.getsize(path)
    print("preview: %s (%.1f s, %.1f MB)"
          % (os.path.relpath(path, ROOT),
             wavio.parse_wav(path)["duration"], size / (1024.0 * 1024.0)))
    print("cues:    " + os.path.relpath(CUES, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
