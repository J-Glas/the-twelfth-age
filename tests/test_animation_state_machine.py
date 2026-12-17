"""Headless animation state-machine tests for the twelve playable eras.

Drives a reference Python model of the animation wiring in `game/scripts/battle.gd`
(`_unit_think`, `_fire`, `_apply_damage`, `_kill`, `_play`, `_sync_views`,
`_tick_turret_frames`) against the real data in `game/data/*.json` and
`game/assets/units/units_manifest.json`, and asserts the expected states and
transitions for one representative unit per era plus the per-era turret frame
machine. Stdlib only, like the other tests/ gates; runs under pytest
(`python -m pytest tests/ -k animation`) or directly (`python3 tests/test_animation_state_machine.py`).

The model checks the delivered frame sets. The engine playback suite exercises
distance-based poses, release timing, interrupted blends and corpse removal.
"""

from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

from animation_audit_check import _era_art, _resolve_turret_still, decode_png

ROOT = Path(__file__).resolve().parents[1]
GAME = ROOT / "game"
DATA = GAME / "data"
UNITS_DIR = GAME / "assets" / "units"
STRUCTURES_DIR = GAME / "assets" / "structures"
BATTLE_SCRIPT = (GAME / "scripts" / "battle.gd").read_text(encoding="utf-8")
ART_LIBRARY = (GAME / "scripts" / "art_library.gd").read_text(encoding="utf-8")

CYCLES = ("idle", "walk", "attack", "hit", "death")
TEAMS = {0: "blue", 1: "orange"}  # Battle.SIDE_PLAYER / SIDE_ENEMY -> TeamBadge.TEAM_NAMES
TURRET_FIRE_SECONDS = 0.24  # Battle.TURRET_FIRE_SECONDS
TURRET_FRAME_COUNT = 4  # ArtLibrary.TURRET_FRAMES: idle, aim, fire, recoil

# All six delivered sheets must remain intact. Other eras use the declared stills.
SHEET_ERAS = {"mythic_dawn", "arcane_empire", "orbital"}
ERA_ART = _era_art()


def turret_asset(era_id: str, suffix: str) -> Path:
    if era_id in SHEET_ERAS:
        return STRUCTURES_DIR / f"turret_{era_id}{suffix}_sheet.png"
    still = _resolve_turret_still(era_id, suffix, ERA_ART)
    if still is None:
        raise AssertionError(f"missing turret still for {era_id}{suffix}")
    return still


def load_data(name: str):
    return json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))


UNITS = {row["id"]: row for row in load_data("units")["units"]}
ERAS = load_data("ages")["eras"]
BALANCE = load_data("balance")
STRUCTURES = load_data("structures")["structures"]
MANIFEST = json.loads((UNITS_DIR / "units_manifest.json").read_text(encoding="utf-8"))
# Every unit of every working era, as (era index, unit id): the audit covers all 36, not a sample.
ALL_UNITS = [(era["index"], unit_id) for era in ERAS for unit_id in era["units"]]


def function_body(script: str, name: str) -> str:
    """The text of one GDScript function, from its `func` line to the next one."""
    match = re.search(rf"^func {re.escape(name)}\b.*?(?=^func |\Z)", script, re.M | re.S)
    return match.group(0) if match else ""


# --- headless model of the battle.gd animation wiring --------------------------------


class AnimSprite:
    """AnimatedSprite2D as battle.gd drives it: one cycle at a time, loop only where declared."""

    def __init__(self, cycles: dict[str, dict]):
        self.cycles = cycles  # cycle -> {"frames": int, "loop": bool, "speed": float}
        self.animation = ""
        self.frame = 0
        self.frame_progress = 0.0
        self.playing = False

    def play(self, name: str) -> None:
        self.animation = name
        self.frame = 0
        self.frame_progress = 0.0
        self.playing = True

    def advance(self, delta: float) -> None:
        """One engine frame of playback at the cycle's declared speed."""
        if not self.playing or self.animation == "":
            return
        cycle = self.cycles[self.animation]
        pos = self.frame + self.frame_progress + delta * cycle["speed"]
        count = cycle["frames"]
        if cycle["loop"]:
            self.frame = int(pos) % count
            self.frame_progress = pos - int(pos)
        elif pos >= count:
            self.frame = count - 1
            self.frame_progress = 0.0
            self.playing = False
        else:
            self.frame = int(pos)
            self.frame_progress = pos - int(pos)


def frames_model(unit_id: str, side: int) -> dict[str, dict]:
    """`Battle.frames_for` + `Battle._cycle_speed` over the real manifest and balance data."""
    art = str(UNITS[unit_id].get("art", "") or unit_id)
    cycles = MANIFEST["units"][art]["cycles"]
    base_fps = float(MANIFEST["frames_per_second"])
    interval = float(UNITS[unit_id]["attack_interval"])
    move_speed = float(UNITS[unit_id]["move_speed"])
    stride_length = float(UNITS[unit_id].get(
        "stride_length", BALANCE["animation"]["walk_stride_length"]))
    anim_balance = BALANCE.get("animation", {})
    out = {}
    for cycle in CYCLES:
        count = int(cycles[cycle]["frames"])
        if cycle == "attack":
            speed = count / interval  # REQ-G05: the swing lasts exactly one attack interval
        elif cycle == "walk":
            speed = count * move_speed / stride_length
        else:
            speed = max(base_fps * float(anim_balance.get(f"{cycle}_speed_scale", 1.0)), 0.001)
        out[cycle] = {"frames": count, "loop": cycle in ("idle", "walk"), "speed": speed}
    return out


class Fighter:
    """The animation-relevant subset of `Battle.Fighter`."""

    def __init__(self, unit_id: str, side: int, x: float):
        row = UNITS[unit_id]
        self.kind = "unit"
        self.unit_id = unit_id
        self.side = side
        self.x = x
        self.radius = 34.0
        self.max_health = float(row["health"])
        self.health = self.max_health
        self.damage = float(row["damage"])
        self.attack_range = float(row["attack_range"])
        self.attack_interval = float(row["attack_interval"])
        self.move_speed = float(row["move_speed"])
        self.projectile = bool(row.get("projectile", False))
        self.kite_radius = float(row.get("kite_radius", 0.0))
        self.preferred_target = str(row.get("preferred_target", ""))
        self.armor_class = str(row.get("armor_class", ""))
        self.state = "advance"
        self.cooldown = 0.0
        self.hurt_timer = 0.0
        self.death_timer = 0.0
        self.alive = True
        self.target = None
        self.turret_fire = 0.0
        self.anim = AnimSprite(frames_model(unit_id, side))
        self.anim.play("walk")  # _build_unit_view plays "walk" at spawn


def _play(f: Fighter, animation: str, force: bool = False) -> None:
    """`Battle._play`: force restarts from frame 0, otherwise only a change switches cycle."""
    if force or f.anim.animation != animation:
        if force:
            f.anim.frame = 0
            f.anim.frame_progress = 0.0
        f.anim.play(animation)


def _gap(a: Fighter, b: Fighter) -> float:
    return abs(a.x - b.x) - (a.radius + b.radius)


def _acquire_target(f: Fighter, enemies: list[Fighter]):
    best, best_gap = None, float("inf")
    fallback_base = None
    bonus = float(BALANCE["combat"]["target_preference_bonus"])
    for e in enemies:
        if not e.alive or e is f:
            continue
        gap = _gap(f, e)
        if gap > f.attack_range:
            continue
        if e.kind == "base":
            fallback_base = e
            continue
        score = gap
        if f.preferred_target and e.armor_class == f.preferred_target:
            score -= bonus
        if score < best_gap:
            best, best_gap = e, score
    return best if best is not None else fallback_base


def _kite_threat(f: Fighter, enemies: list[Fighter]):
    if f.kite_radius <= 0.0:
        return None
    threat, best_gap = None, float("inf")
    for e in enemies:
        if e.kind != "unit" or not e.alive or e is f:
            continue
        gap = _gap(f, e)
        if gap <= f.kite_radius and gap < best_gap:
            threat, best_gap = e, gap
    return threat


def _fire(attacker: Fighter, target: Fighter) -> None:
    attacker.cooldown = attacker.attack_interval
    if not attacker.projectile:
        _apply_damage(target, attacker.damage)
    if attacker.kind == "unit":
        _play(attacker, "attack", True)
    if attacker.kind == "turret":
        attacker.turret_fire = TURRET_FIRE_SECONDS


def _apply_damage(target: Fighter, amount: float) -> None:
    if not target.alive:
        return
    target.health -= amount
    if target.kind == "unit":
        target.hurt_timer = 0.28
        if target.health > 0.0 and not (target.anim.animation == "attack" and target.anim.playing):
            _play(target, "hit", True)
    if target.health <= 0.0:
        _kill(target)


def _kill(target: Fighter) -> None:
    if not target.alive:
        return
    target.alive = False
    target.health = 0.0
    if target.kind == "unit":
        _play(target, "death", True)
        target.death_timer = 0.0


def _unit_think(f: Fighter, delta: float, enemies: list[Fighter]) -> None:
    target = _acquire_target(f, enemies)
    f.target = target
    threat = _kite_threat(f, enemies)
    if threat is not None:
        f.state = "advance"
        f.x += (-1.0 if threat.x > f.x else 1.0) * f.move_speed * delta
    elif target is None:
        f.state = "advance"
        f.x += (1.0 if f.side == 0 else -1.0) * f.move_speed * delta
        return
    if target is not None and f.cooldown <= 0.0:
        f.state = "attack"
        _fire(f, target)
    elif threat is None:
        f.state = "hold"


def _sync_views(f: Fighter) -> None:
    """The exact branch chain of `Battle._sync_views` for a unit."""
    if not f.alive:
        _play(f, "death")
    elif f.state == "attack":
        _play(f, "attack")
    elif f.state == "advance" and f.target is None:
        if f.hurt_timer > 0.0:
            _play(f, "hit")
        else:
            _play(f, "walk")
    elif f.anim.animation == "attack" and f.anim.playing:
        pass  # the swing keeps playing through the cooldown hold
    elif f.hurt_timer > 0.0:
        _play(f, "hit")
    elif f.state == "advance":
        _play(f, "walk")
    else:
        _play(f, "idle")


def step(f: Fighter, delta: float, enemies: list[Fighter]) -> None:
    """One `_process`: simulation step, sprite advance, then the view sync."""
    if not f.alive:
        f.death_timer += delta
    else:
        f.cooldown = max(0.0, f.cooldown - delta)
        f.hurt_timer = max(0.0, f.hurt_timer - delta)
        _unit_think(f, delta, enemies)
    f.anim.advance(delta)
    _sync_views(f)


def turret_frame(turret: Fighter, delta: float) -> int:
    """`Battle._tick_turret_frames`: 0 idle, 1 aim, 2 fire, 3 recoil."""
    turret.turret_fire = max(0.0, turret.turret_fire - delta)
    frame = 0
    if turret.turret_fire > 0.0:
        frame = 2 if turret.turret_fire > TURRET_FIRE_SECONDS * 0.5 else 3
    elif turret.target is not None and turret.target.alive:
        frame = 1
    return frame


# --- tests -----------------------------------------------------------------------------


class AnimationDataWiringTest(unittest.TestCase):
    """The data and source wiring every era's animations depend on."""

    def test_eras_cover_all_units(self):
        rostered = [u for era in ERAS for u in era["units"]]
        self.assertEqual(len(ERAS), 12)
        self.assertEqual(set(ERA_ART), {era["id"] for era in ERAS})
        self.assertTrue(SHEET_ERAS.issubset(ERA_ART))
        for era in ERAS:
            # Crunch 2026-12-16: four units per era; turret choices remain three.
            self.assertEqual(len(set(era["units"])), 4)
            self.assertEqual(len(set(era["turrets"])), 3)
        self.assertEqual(sorted(rostered), sorted(UNITS.keys()))
        for era in ERAS:
            for unit_id in era["units"]:
                self.assertEqual(UNITS[unit_id]["era_index"], era["index"])

    def test_representative_units_declare_every_cycle_with_frames_on_disk(self):
        self.assertGreater(float(MANIFEST["frames_per_second"]), 0.0)
        for era_index, unit_id in ALL_UNITS:
            with self.subTest(era=era_index, unit=unit_id):
                art = str(UNITS[unit_id].get("art", "") or unit_id)
                cycles = MANIFEST["units"][art]["cycles"]
                for cycle in CYCLES:
                    declared = cycles[cycle]
                    self.assertGreaterEqual(int(declared["frames"]), 3)
                    self.assertIn("blue", declared["teams"])
                    self.assertIn("orange", declared["teams"])
                    for team in ("blue", "orange"):
                        for i in range(int(declared["frames"])):
                            path = UNITS_DIR / art / cycle / team / f"{cycle}_{i:02d}.png"
                            self.assertTrue(path.is_file(), f"missing {path}")

    def test_game_registers_exactly_the_declared_cycles_and_loops_only_idle_walk(self):
        self.assertIn('const CYCLES := ["idle", "walk", "attack", "hit", "death"]', BATTLE_SCRIPT)
        frames_for = function_body(BATTLE_SCRIPT, "frames_for")
        self.assertIn('frames.set_animation_loop(cycle, cycle in ["idle", "walk"])', frames_for)

    def test_walk_cycle_speed_tracks_ground_speed_and_stride(self):
        cycle_speed = function_body(BATTLE_SCRIPT, "_cycle_speed")
        self.assertIn('elif cycle == "walk":', cycle_speed)
        self.assertIn("move_speed", cycle_speed)
        self.assertIn("stride_length", cycle_speed)
        sync_views = function_body(BATTLE_SCRIPT, "_sync_views")
        self.assertIn("forward / f.stride_length", sync_views)
        for unit_id in ("cyber_brute", "orbital_colossus", "titan_walker"):
            with self.subTest(unit=unit_id):
                row = UNITS[unit_id]
                stride = float(row.get(
                    "stride_length", BALANCE["animation"]["walk_stride_length"]))
                walk = frames_model(unit_id, 0)["walk"]
                expected = walk["frames"] * float(row["move_speed"]) / stride
                self.assertAlmostEqual(walk["speed"], expected)
                original_speed = row["move_speed"]
                try:
                    row["move_speed"] = original_speed / 2.0
                    self.assertAlmostEqual(
                        frames_model(unit_id, 0)["walk"]["speed"], walk["speed"] / 2.0)
                finally:
                    row["move_speed"] = original_speed

    def test_attack_cycle_speed_is_one_attack_interval(self):
        cycle_speed = function_body(BATTLE_SCRIPT, "_cycle_speed")
        self.assertIn('if cycle == "attack":', cycle_speed)
        self.assertIn("return float(frame_count) / interval", cycle_speed)
        for _era_index, unit_id in ALL_UNITS:
            model = frames_model(unit_id, 0)
            attack = model["attack"]
            self.assertAlmostEqual(attack["frames"] / attack["speed"],
                                   UNITS[unit_id]["attack_interval"])

    def test_game_events_fire_the_cycles(self):
        fire = function_body(BATTLE_SCRIPT, "_fire")
        self.assertIn('_play(attacker, "attack", true)', fire)
        release = function_body(BATTLE_SCRIPT, "_release_attack")
        self.assertNotIn("attacker.turret_fire = TURRET_FIRE_SECONDS", fire)
        self.assertIn("attacker.turret_fire = TURRET_FIRE_SECONDS", release)
        self.assertIn("attacker.anim.frame = attacker.impact_frame", release)
        damage = function_body(BATTLE_SCRIPT, "_apply_damage")
        self.assertIn('_play(target, "hit", true)', damage)
        self.assertIn('not (target.anim.animation == "attack" and target.anim.is_playing())', damage)
        kill = function_body(BATTLE_SCRIPT, "_kill")
        self.assertIn('_play(target, "death", true)', kill)

    def test_sync_views_keeps_attack_then_returns_to_idle(self):
        sync = function_body(BATTLE_SCRIPT, "_sync_views")
        self.assertIn('elif f.anim != null and f.anim.animation == "attack" and f.anim.is_playing():',
                      sync)
        self.assertNotIn('_play(f, "hit", true)', BATTLE_SCRIPT)
        self.assertIn("_play(f, \"idle\")", sync)
        play = function_body(BATTLE_SCRIPT, "_play")
        self.assertIn("f.anim.frame = 0", play)
        self.assertIn("f.anim.frame_progress = 0.0", play)

    def test_turret_sheet_path_and_frame_order(self):
        self.assertIn('turret_%s%s_sheet.png" % [name, tail]', ART_LIBRARY)
        self.assertNotIn('turret_%s_sheet%s.png', ART_LIBRARY)
        self.assertIn('const TURRET_FRAMES := ["idle", "aim", "fire", "recoil"]', ART_LIBRARY)
        tick = function_body(BATTLE_SCRIPT, "_tick_turret_frames")
        self.assertIn("frame = 2 if turret.turret_fire > TURRET_FIRE_SECONDS * 0.5 else 3", tick)

    def test_turret_modules_clip_tower_shafts_without_shadow_boxes(self):
        visuals = load_data("visuals")["eras"]
        for era in ERAS:
            profile = visuals[era["id"]]["turret"]
            boundary = int(profile["module_height"])
            self.assertGreater(boundary, 0)
            self.assertLess(boundary, int(profile["height"]))
            for team_suffix in ("", "_orange"):
                sheet = turret_asset(era["id"], team_suffix)
                width, height, color_type, bpp, pixels = decode_png(sheet)
                self.assertEqual(color_type, 6)
                self.assertLess(boundary, height)
                if era["id"] not in SHEET_ERAS:
                    # Stills can have a continuous shaft across the crop. Both the
                    # visible module and the clipped portion must contain artwork.
                    cut = boundary * width * bpp
                    self.assertTrue(any(pixels[3:cut:bpp]))
                    self.assertTrue(any(pixels[cut + 3::bpp]))
                    continue
                frame_width = width // TURRET_FRAME_COUNT
                for frame in range(TURRET_FRAME_COUNT):
                    rows = []
                    for y in (boundary - 1, boundary):
                        start = (y * width + frame * frame_width) * bpp + 3
                        rows.append(pixels[start:start + frame_width * 4:4])
                    self.assertNotEqual(
                        rows[0], rows[1],
                        f"{era['id']}{team_suffix} frame {frame} cuts through a uniform drawn feature",
                    )
        region = function_body(BATTLE_SCRIPT, "_set_turret_module_region")
        self.assertIn("sprite.region_enabled = true", region)
        self.assertIn("sprite.region_filter_clip_enabled = true", region)
        self.assertIn("sprite.region_rect = Rect2", region)
        self.assertIn("sprite.region_rect.size if sprite.region_enabled",
                      function_body(BATTLE_SCRIPT, "_art_frame_size"))
        for name in ("_add_structure_art", "_redress_structures", "_apply_worn_art"):
            self.assertIn("_set_turret_module_region", function_body(BATTLE_SCRIPT, name))
        self.assertNotIn("_add_slot_seat", BATTLE_SCRIPT)
        self.assertNotIn('"Seat"', BATTLE_SCRIPT)
        self.assertNotIn('"Sill"', BATTLE_SCRIPT)


class UnitStateMachineTest(unittest.TestCase):
    """One representative unit per era, driven through the modelled state machine."""

    def _duel(self, unit_id: str):
        left = Fighter(unit_id, 0, 900.0)
        right = Fighter(unit_id, 1, 1600.0)
        return left, right

    def test_defender_before_closer_base_in_either_order(self):
        attacker, defender = self._duel("mythic_hoplite")
        base = Fighter(attacker.unit_id, 1, attacker.x + attacker.radius)
        base.kind = "base"
        defender.x = attacker.x + attacker.radius + defender.radius
        for enemies in ([base, defender], [defender, base]):
            self.assertIs(_acquire_target(attacker, enemies), defender)
        defender.x += attacker.attack_range + 1
        self.assertIs(_acquire_target(attacker, [defender, base]), base)
        acquire = function_body(BATTLE_SCRIPT, "_acquire_target")
        self.assertIn("return best if best != null else fallback_base", acquire)

    def test_archer_kites_units_only(self):
        archer, enemy = self._duel("mythic_sun_archer")
        enemy.x = archer.x + archer.radius + enemy.radius
        for kind in ("base", "turret"):
            enemy.kind = kind
            self.assertIsNone(_kite_threat(archer, [enemy]))
            self.assertIs(_acquire_target(archer, [enemy]), enemy)
        enemy.kind = "unit"
        self.assertIs(_kite_threat(archer, [enemy]), enemy)
        self.assertIn('e.kind != "unit"', function_body(BATTLE_SCRIPT, "_kite_threat"))

    def test_spawn_walks(self):
        for era_index, unit_id in ALL_UNITS:
            with self.subTest(era=era_index, unit=unit_id):
                left, right = self._duel(unit_id)
                step(left, 0.01, [right])
                self.assertEqual(left.anim.animation, "walk")
                self.assertTrue(left.anim.playing)
                for _ in range(60):  # walk loops and keeps advancing, still out of range
                    step(left, 0.05, [right])
                self.assertEqual(left.anim.animation, "walk")
                self.assertTrue(left.anim.playing)
                self.assertGreater(left.x, 900.0)  # it advanced down the lane

    def test_attack_fires_in_range_and_loops_back_to_idle(self):
        for era_index, unit_id in ALL_UNITS:
            with self.subTest(era=era_index, unit=unit_id):
                left, right = self._duel(unit_id)
                right.health = right.max_health = 1e9  # survive the exchange
                right.x = left.x + left.radius + right.radius  # in melee range
                left.cooldown = 0.0
                step(left, 0.01, [right])
                self.assertEqual(left.state, "attack")
                self.assertEqual(left.anim.animation, "attack")
                self.assertTrue(left.anim.playing)
                self.assertEqual(left.anim.frame, 0)  # forced restart
                # Hold the cooldown up so no second swing interrupts the wind-down: the
                # first swing must keep playing through the hold, last one attack
                # interval (REQ-G05), and then the unit settles back to idle.
                left.cooldown = 999.0
                held = 0.0
                while left.anim.animation == "attack" and left.anim.playing:
                    step(left, 0.02, [right])
                    held += 0.02
                    self.assertLess(held, 10.0)
                self.assertLessEqual(held, left.attack_interval + 0.05)
                self.assertEqual(left.anim.animation, "idle")
                self.assertTrue(left.anim.playing)  # idle loops

    def test_hit_plays_on_damage_then_recovers(self):
        for era_index, unit_id in ALL_UNITS:
            with self.subTest(era=era_index, unit=unit_id):
                left, right = self._duel(unit_id)
                left.cooldown = left.attack_interval  # hold so no attack interrupts the hit
                _apply_damage(left, 1.0)
                step(left, 0.01, [right])
                self.assertEqual(left.anim.animation, "hit")
                self.assertTrue(left.anim.playing)
                hit = frames_model(unit_id, 0)["hit"]
                for _ in range(int(hit["frames"] / hit["speed"] / 0.02) + 5):
                    step(left, 0.02, [right])
                self.assertNotEqual(left.anim.animation, "hit")
                self.assertIn(left.anim.animation, ("idle", "walk"))

    def test_death_plays_once_and_stays(self):
        for era_index, unit_id in ALL_UNITS:
            with self.subTest(era=era_index, unit=unit_id):
                left, right = self._duel(unit_id)
                _apply_damage(left, left.max_health * 2.0)
                step(left, 0.01, [right])
                self.assertFalse(left.alive)
                self.assertEqual(left.anim.animation, "death")
                death = frames_model(unit_id, 0)["death"]
                self.assertFalse(death["loop"])  # a corpse does not loop
                for _ in range(int(death["frames"] / death["speed"] / 0.02) + 5):
                    step(left, 0.02, [right])
                self.assertEqual(left.anim.animation, "death")  # settled, not restarted
                self.assertFalse(left.anim.playing)


class FullLifecycleSequenceTest(unittest.TestCase):
    """A scripted frame-sequence check: every unit of every era, on both teams, plays all of
    its declared states in order - walk, hit, idle, attack, death - and each one actually
    advances through its frames rather than sitting on frame 0."""

    def _observe(
        self, f: Fighter, enemies: list[Fighter], seconds: float, cycle: str
    ) -> dict[str, set[int]]:
        seen: dict[str, set[int]] = {}
        elapsed = 0.0
        while elapsed < seconds:
            step(f, 0.02, enemies)
            seen.setdefault(f.anim.animation, set()).add(f.anim.frame)
            elapsed += 0.02
        self.assertEqual(f.anim.animation, cycle)
        return seen

    def test_every_unit_plays_every_declared_state(self):
        for era_index, unit_id in ALL_UNITS:
            for side in (0, 1):
                with self.subTest(era=era_index, unit=unit_id, side=side):
                    model = frames_model(unit_id, side)
                    phases: dict[str, dict[str, set[int]]] = {}
                    enemy = Fighter(unit_id, 1 - side, 5000.0)  # out of range: nothing to fight
                    enemy.health = enemy.max_health = 1e9
                    f = Fighter(unit_id, side, 900.0 if side == 0 else 1600.0)
                    # Walk: down the lane towards an enemy that is out of range. Observe a
                    # complete ground-speed-derived cycle, not a fixed wall-clock window.
                    walk_seconds = model["walk"]["frames"] / model["walk"]["speed"] + 0.05
                    phases["walk"] = self._observe(f, [enemy], walk_seconds, "walk")
                    # Hit: a blow while the weapon is cooling down.
                    f.cooldown = 999.0
                    _apply_damage(f, 1.0)
                    phases["hit"] = self._observe(f, [enemy], 0.24, "hit")
                    # Idle: in range of nothing and holding (cooling down beside a target).
                    enemy.x = f.x + (f.radius + enemy.radius + 5.0) * (1 if side == 0 else -1)
                    f.kite_radius = 0.0  # judge the idle pose, not the archer's retreat
                    for _ in range(5):
                        if f.anim.animation == "idle":
                            break
                        step(f, 0.02, [enemy])
                    phases["idle"] = self._observe(f, [enemy], 1.5, "idle")
                    # Attack: a ready weapon in range swings through the whole cycle.
                    f.cooldown = 0.0
                    f.attack_range = max(f.attack_range, 12.0)
                    phases["attack"] = self._observe(
                        f, [enemy], f.attack_interval - 0.02, "attack"
                    )
                    # Death: the last blow plays the death cycle to its final frame.
                    _apply_damage(f, f.max_health * 2.0)
                    phases["death"] = self._observe(f, [enemy], 1.2, "death")
                    for cycle in CYCLES:
                        self.assertEqual(
                            phases[cycle],
                            {cycle: set(range(model[cycle]["frames"]))},
                            f"{unit_id}/{side}: {cycle} did not play its exact frame set",
                        )
                    self.assertEqual(f.anim.animation, "death")
                    self.assertEqual(f.anim.frame, model["death"]["frames"] - 1)
                    self.assertFalse(f.anim.playing)

    def test_cycle_speeds_are_positive_and_one_shots_finish_before_removal(self):
        # A corpse is removed after 1.4 s (`_tick_fighters`); the death cycle must be over by then.
        for _era_index, unit_id in ALL_UNITS:
            with self.subTest(unit=unit_id):
                model = frames_model(unit_id, 0)
                for cycle, row in model.items():
                    self.assertGreater(row["speed"], 0.0, cycle)
                    self.assertGreater(row["frames"], 1, cycle)
                self.assertLess(model["death"]["frames"] / model["death"]["speed"], 1.4)
                self.assertIn("death_timer > 1.4", BATTLE_SCRIPT)


class TurretFrameMachineTest(unittest.TestCase):
    """The per-era mounted turret: idle -> aim -> fire -> recoil -> idle."""

    def test_turret_assets_exist_per_era_and_team(self):
        for era in ERAS:
            era_id = era["id"]
            for suffix in ("", "_orange"):
                path = turret_asset(era_id, suffix)
                self.assertTrue(path.is_file(), f"missing {path}")

    def test_frame_machine_sequence(self):
        for era in ERAS:
            with self.subTest(era=era["id"]):
                turret = Fighter(era["units"][0], 0, 200.0)
                turret.kind = "turret"
                enemy = Fighter(era["units"][0], 1, 200.0 + turret.attack_range)
                self.assertEqual(turret_frame(turret, 0.01), 0)  # nothing in range: idle
                turret.target = enemy
                self.assertEqual(turret_frame(turret, 0.01), 1)  # target held: aim
                turret.cooldown = 0.0
                turret.target = enemy
                _fire(turret, enemy)  # the shot
                self.assertEqual(turret_frame(turret, 0.01), 2)  # flash
                self.assertEqual(turret_frame(turret, TURRET_FIRE_SECONDS * 0.5), 3)  # recoil
                self.assertEqual(turret_frame(turret, TURRET_FIRE_SECONDS * 0.5), 1)  # aim again
                _kill(enemy)
                self.assertEqual(turret_frame(turret, 0.01), 0)  # target gone: idle


if __name__ == "__main__":
    unittest.main()
