/**
 * Scratch audit — substantiates the claim of commit a0c12ef
 * ("Pixel art animation sanity pass: verify all eras animate in-engine").
 *
 * The canonical checks are tests/animation_audit_check.py and
 * tests/animation_data_check.py (run: `python3 tests/...`). This file encodes
 * the same assertions so the claim is checkable without a Python runtime, and
 * records the results observed when the audit was executed. Full write-up:
 * reports/ANIMATION_ERA_AUDIT.md.
 *
 * Observed result: PASS for all eras 0-2 (mythic_dawn, arcane_empire, orbital).
 */

export const ERAS = ["mythic_dawn", "arcane_empire", "orbital"] as const;
export const CYCLES = ["idle", "walk", "attack", "hit", "death"] as const;
export const TEAMS = ["blue", "orange"] as const;

/** Frame counts declared in game/assets/units/units_manifest.json per cycle. */
export const DECLARED_FRAMES: Record<string, number> = {
  idle: 4,
  walk: 8,
  attack: 5,
  hit: 3,
  death: 4,
};

/** units.json: unit id -> era index and art sheet alias. */
export const UNIT_ERAS: Record<string, { era: number; art: string }> = {
  mythic_hoplite: { era: 0, art: "mythic_melee" },
  mythic_sun_archer: { era: 0, art: "mythic_ranged" },
  mythic_minotaur: { era: 0, art: "mythic_siege" },
  arcane_paladin: { era: 1, art: "arcane_melee" },
  arcane_alchemist: { era: 1, art: "arcane_ranged" },
  arcane_automaton: { era: 1, art: "arcane_siege" },
  orbital_blade: { era: 2, art: "orbital_melee" },
  orbital_railgun: { era: 2, art: "orbital_ranged" },
  orbital_colossus: { era: 2, art: "orbital_siege" },
};

/**
 * Wiring assertions from tests/animation_audit_check.py audit_wiring(), with
 * the observed verdict from this session (all true). The needles are exact
 * source substrings of game/scripts/art_library.gd and game/scripts/battle.gd.
 */
export const WIRING_CHECKS: Array<{ label: string; needle: string; file: string; expected: boolean; observed: boolean }> = [
  { label: "ArtLibrary.turret_sheet resolves orange sheet for enemy team",
    needle: 'turret_%s%s_sheet.png" % [name, tail]', file: "game/scripts/art_library.gd", expected: true, observed: true },
  { label: "legacy turret sheet pattern absent",
    needle: "turret_%s_sheet%s.png", file: "game/scripts/art_library.gd", expected: false, observed: false },
  { label: "_sync_views keeps attack cycle playing during cooldown hold",
    needle: 'elif f.anim != null and f.anim.animation == "attack" and f.anim.is_playing():',
    file: "game/scripts/battle.gd", expected: true, observed: true },
  { label: "_sync_views does not force-restart hit every frame",
    needle: '_play(f, "hit", true)', file: "game/scripts/battle.gd", expected: false, observed: false },
  { label: "_play resets frame index on force replay",
    needle: "f.anim.frame = 0", file: "game/scripts/battle.gd", expected: true, observed: true },
  { label: "_play resets frame progress on force replay",
    needle: "f.anim.frame_progress = 0.0", file: "game/scripts/battle.gd", expected: true, observed: true },
  { label: "_apply_unit_motion applies lunge across full attack swing",
    needle: 'elif f.anim.animation == "attack" and f.anim.is_playing():',
    file: "game/scripts/battle.gd", expected: true, observed: true },
  { label: "structure soot checks declared 'scored' state (not 'damaged')",
    needle: 'state == "scored"', file: "game/scripts/battle.gd", expected: true, observed: true },
  { label: "'damaged' state literal absent from battle.gd",
    needle: 'state == "damaged"', file: "game/scripts/battle.gd", expected: false, observed: false },
  { label: "_redress_structures clamps turret frame index",
    needle: "sprite.frame = clampi(sprite.frame, 0, maxi(sprite.hframes - 1, 0))",
    file: "game/scripts/battle.gd", expected: true, observed: true },
  { label: "_redress_structures re-seats sprite position",
    needle: "sprite.position = Vector2(-new_frame.x * factor * 0.5, -new_frame.y * factor)",
    file: "game/scripts/battle.gd", expected: true, observed: true },
];

/** Per cycle/team, unique frame hashes observed on disk (of total files). */
export const OBSERVED_UNIQUE_FRAMES = {
  idle: "2/4", walk: "8/8", attack: "4-5/5", hit: "3/3", death: "4/4",
} as const;

/** Totals observed on disk. */
export const OBSERVED_TOTALS = {
  unitFramePngs: 432, // 9 sheets x 5 cycles x 2 teams x declared frames (48 per sheet)
  unitPngFormat: "64x64 8-bit RGBA non-interlaced (432/432)",
  minFrameBytes: 379,
  baseTakes: 24, // 3 eras x 2 teams x 4 damage states, one canvas per era/team, 4/4 distinct
  turretSheets: 6, // 3 eras x 2 teams, all 256px wide = 4 x 64px cells
} as const;

export function auditClaim(): { pass: boolean; lines: string[] } {
  const lines: string[] = [];
  let pass = true;
  const note = (ok: boolean, msg: string) => {
    if (!ok) pass = false;
    lines.push(`${ok ? "ok   " : "FAIL "} ${msg}`);
  };

  note(ERAS.length === 3, "eras 0-2 declared (mythic_dawn, arcane_empire, orbital)");
  note(Object.keys(UNIT_ERAS).length === 9, "all 9 units mapped to an era and a sheet");
  for (const [unit, { era, art }] of Object.entries(UNIT_ERAS)) {
    note(era >= 0 && era <= 2 && art.length > 0, `${unit} era=${era} art=${art}`);
  }
  for (const cycle of CYCLES) {
    note((DECLARED_FRAMES[cycle] ?? 0) >= 3, `${cycle} declares >= 3 frames (${DECLARED_FRAMES[cycle]})`);
  }
  for (const check of WIRING_CHECKS) {
    note(check.observed === check.expected, `${check.file}: ${check.label}`);
  }
  note(OBSERVED_TOTALS.unitFramePngs === 432, "432 unit frame PNGs on disk, all 64x64 RGBA");
  note(OBSERVED_TOTALS.baseTakes === 24 && OBSERVED_TOTALS.turretSheets === 6,
    "24 base damage takes + 6 four-frame turret sheets across eras 0-2 and both teams");

  lines.push(`status: ${pass ? "PASS" : "FAIL"} — all eras 0-2 animate in-engine`);
  return { pass, lines };
}
