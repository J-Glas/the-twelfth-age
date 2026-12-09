"""The pack catalogue: what exists, how it is generated, how loud it should be.

This module is the single source of truth for the sound pack.  It is Python
(not JSON) because every entry names a synthesis recipe with parameters; the
machine-readable projection of it is ``SOUND_MANIFEST.json``, written by
``build.py``.  Changing a parameter here and re-running the pipeline is the
only supported way to change an asset.

Naming convention, applied without exception::

    sfx/<category>/<event>_<selector>_<variant:02d>.wav

``selector`` is the era id, the weapon kind, or ``all`` when the sound is
era-agnostic.  The id in the manifest is the file name without extension.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .voices import ERAS


# --------------------------------------------------------------------------
# Category mix policy
# --------------------------------------------------------------------------

#: mode: "peak" normalises the highest sample, "rms" the average level.
#: rec_db is the runtime trim suggested on top of that normalisation.
CATEGORY_MIX = {
    "impact": dict(bus="SFX", mode="peak", target=-4.0, ceiling=-1.0,
                   rec_db=0.0, polyphony=8, jitter=0.07, cooldown_ms=25,
                   family="combat"),
    "projectile": dict(bus="SFX", mode="peak", target=-5.0, ceiling=-1.0,
                       rec_db=-1.0, polyphony=8, jitter=0.06, cooldown_ms=20,
                       family="combat"),
    "weapon": dict(bus="SFX", mode="peak", target=-5.0, ceiling=-1.0,
                   rec_db=0.0, polyphony=6, jitter=0.04, cooldown_ms=40,
                   family="combat"),
    "footstep": dict(bus="SFX", mode="rms", target=-28.0, ceiling=-3.0,
                     rec_db=-6.0, polyphony=6, jitter=0.10, cooldown_ms=90,
                     family="world"),
    "recruit": dict(bus="SFX", mode="peak", target=-6.0, ceiling=-1.0,
                    rec_db=-3.0, polyphony=3, jitter=0.02, cooldown_ms=250,
                    family="economy"),
    "death": dict(bus="SFX", mode="peak", target=-8.0, ceiling=-2.0,
                  rec_db=-2.0, polyphony=6, jitter=0.08, cooldown_ms=60,
                  family="combat"),
    "basedeath": dict(bus="SFX", mode="peak", target=-4.0, ceiling=-1.0,
                      rec_db=0.0, polyphony=2, jitter=0.02, cooldown_ms=500,
                      family="battle"),
    "build": dict(bus="SFX", mode="peak", target=-8.0, ceiling=-2.0,
                  rec_db=-4.0, polyphony=3, jitter=0.04, cooldown_ms=200,
                  family="economy"),
    "economy": dict(bus="UI", mode="peak", target=-9.0, ceiling=-2.0,
                    rec_db=-4.0, polyphony=4, jitter=0.05, cooldown_ms=40,
                    family="economy"),
    "battle": dict(bus="SFX", mode="peak", target=-4.0, ceiling=-1.0,
                   rec_db=0.0, polyphony=4, jitter=0.04, cooldown_ms=120,
                   family="battle"),
    "progression": dict(bus="SFX", mode="peak", target=-5.0, ceiling=-1.0,
                        rec_db=0.0, polyphony=1, jitter=0.0, cooldown_ms=500,
                        family="progression"),
    "ui": dict(bus="UI", mode="peak", target=-14.0, ceiling=-4.0,
               rec_db=-8.0, polyphony=3, jitter=0.03, cooldown_ms=40,
               family="ui"),
    "result": dict(bus="Stinger", mode="peak", target=-5.0, ceiling=-1.0,
                   rec_db=-2.0, polyphony=1, jitter=0.0, cooldown_ms=1000,
                   family="ui"),
    "ambience": dict(bus="Ambience", mode="rms", target=-22.0, ceiling=-8.0,
                     rec_db=-10.0, polyphony=1, jitter=0.0, cooldown_ms=0,
                     family="music"),
    "music": dict(bus="Music", mode="rms", target=-18.0, ceiling=-3.5,
                  rec_db=-8.0, polyphony=1, jitter=0.0, cooldown_ms=0,
                  family="music"),
}


# --------------------------------------------------------------------------
# Event metadata (what the game calls)
# --------------------------------------------------------------------------

EVENTS = {
    "combat.melee_hit": dict(
        selector="era", category="impact", bus="SFX",
        description="An edged weapon strikes flesh, shield or armour.",
        notes="Pick a variant at random; the three variants differ in pitch, "
              "ring length and grit so repeated hits do not sound copied."),
    "combat.blunt_hit": dict(
        selector="era", category="impact", bus="SFX",
        description="A club or hammer connects: low mass, little ring.",
        notes="Heavier than melee_hit; use for club, mace and unarmed strikes."),
    "combat.projectile_loose": dict(
        selector="era", category="projectile", bus="SFX",
        description="A ranged weapon releases its projectile.",
        notes="Stone Age: sling. Classical: sling. Medieval: longbow and "
              "crossbow. Industrial: grenade launcher. Futuristic: energy bolt."),
    "combat.projectile_hit": dict(
        selector="era", category="projectile", bus="SFX",
        description="A projectile arrives: arrow thunk or energy discharge.",
        notes="Era 0-3 use the arrow/bolt thunk, era 4 the energy impact."),
    "combat.gunshot": dict(
        selector="era", category="weapon", bus="SFX",
        description="Small-arms fire, industrial rifle or futuristic carbine.",
        notes="Only eras 3 and 4 have firearms; the selector returns an empty "
              "list for earlier eras on purpose."),
    "combat.energy_weapon": dict(
        selector="kind", category="weapon", bus="SFX",
        description="Laser, plasma, shield deflection and charge-up.",
        notes="Futuristic Age only."),
    "unit.footstep": dict(
        selector="era", category="footstep", bus="SFX",
        description="One footfall, era-appropriate ground and footwear.",
        notes="Pitch jitter at runtime is expected; the three variants are "
              "heel, toe and a softer step."),
    "unit.trained": dict(
        selector="era", category="recruit", bus="SFX",
        description="A unit finishes training and is ready.",
        notes="Horn, fanfare, whistle or chime depending on era."),
    "unit.died": dict(
        selector="era", category="death", bus="SFX",
        description="A unit falls: body weight, cloth and gear settling.",
        notes="Quieter than an impact on purpose; many of these fire at once."),
    "base.destroyed": dict(
        selector="era", category="basedeath", bus="SFX",
        description="A base falls: sub drop, collapse rumble, debris, dust.",
        notes="About 4 s. Play on base health reaching zero, before the "
              "result stinger."),
    "structure.built": dict(
        selector="era", category="build", bus="SFX",
        description="A structure is raised or upgraded: hammer work, then a "
                    "confirmation chord.",
        notes="Also usable for a turret purchase; the era picks the material."),
    "base.damage": dict(
        selector="era", category="battle", bus="SFX",
        description="The base takes a hit: boom, structural crack, falling grit.",
        notes="Fires on health loss, not on death."),
    "turret.fire": dict(
        selector="era", category="battle", bus="SFX",
        description="The era's defensive turret discharges.",
        notes="Paired with the matching projectile sound."),
    "structure.destroyed": dict(
        selector="era", category="battle", bus="SFX",
        description="A turret is destroyed: crack, collapse, debris, settle.",
        notes="Long (about 3 s). Do not interrupt with another destruction "
              "sound on the same bus unless polyphony allows it."),
    "economy.collect": dict(
        selector="resource", category="economy", bus="UI",
        description="Supplies are collected: pebble, coin, scrap or credit.",
        notes="Selector values: stone, coin, scrap, credit."),
    "progression.era_advanced": dict(
        selector="era", category="progression", bus="SFX",
        description="The player enters a new age.",
        notes="Selector value is the *destination* era id. About 5 s; duck "
              "music by 4 dB while it plays."),
    "ui.hover": dict(selector="none", category="ui", bus="UI",
                     description="Pointer enters a control.",
                     notes="Very quiet by design; two variants."),
    "ui.click": dict(selector="none", category="ui", bus="UI",
                     description="A control is activated.",
                     notes="Two variants."),
    "ui.back": dict(selector="none", category="ui", bus="UI",
                    description="A menu is dismissed or stepped back.",
                    notes=""),
    "ui.confirm": dict(selector="none", category="ui", bus="UI",
                       description="A committed choice: start match, apply.",
                       notes=""),
    "ui.denied": dict(selector="none", category="ui", bus="UI",
                      description="An action is refused, e.g. unaffordable recruit.",
                      notes="Matches the refusal-reason UI in REQ-B02."),
    "result.victory": dict(selector="none", category="result", bus="Stinger",
                           description="Match won.",
                           notes="Two variants with different cadences."),
    "result.defeat": dict(selector="none", category="result", bus="Stinger",
                          description="Match lost.",
                          notes="Two variants; both end unresolved, not silent."),
    "ambience.bed": dict(selector="era", category="ambience", bus="Ambience",
                         description="Seamless environmental bed for the era.",
                         notes="Loop forward. One per era."),
    "music.theme": dict(selector="era", category="music", bus="Music",
                        description="Original background music loop for the era.",
                        notes="Loop forward, exact loop length in the manifest."),
}


# --------------------------------------------------------------------------
# Sound definition
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class Sound:
    id: str
    event: str
    category: str
    gen: str
    era: str | None = None
    selector_value: str = "none"
    variant: int = 1
    gen_args: dict = field(default_factory=dict)
    description: str = ""
    tags: tuple = ()
    min_duration: float = 0.05
    max_duration: float = 8.0
    channels: int = 1
    loop: bool = False
    loop_mode: str = "none"
    peak_db: float | None = None      # explicit override
    rms_db: float | None = None
    bus: str | None = None
    recommended_db: float | None = None
    polyphony: int | None = None
    pitch_jitter: float | None = None
    cooldown_ms: int | None = None

    @property
    def path(self) -> str:
        if self.category == "music":
            return "music/%s.wav" % self.id
        if self.category == "ambience":
            return "ambience/%s.wav" % self.id
        return "sfx/%s/%s.wav" % (self.category, self.id)

    def mix(self) -> dict:
        base = dict(CATEGORY_MIX[self.category])
        if self.bus is not None:
            base["bus"] = self.bus
        if self.recommended_db is not None:
            base["rec_db"] = self.recommended_db
        if self.polyphony is not None:
            base["polyphony"] = self.polyphony
        if self.pitch_jitter is not None:
            base["jitter"] = self.pitch_jitter
        if self.cooldown_ms is not None:
            base["cooldown_ms"] = self.cooldown_ms
        return base

    def serialise(self, measured: dict) -> dict:
        mix = self.mix()
        out = {
            "id": self.id,
            "file": self.path,
            "event": self.event,
            "category": self.category,
            "bus": mix["bus"],
            "family": mix["family"],
            "era": self.era,
            "selector_value": self.selector_value,
            "variant": self.variant,
            "description": self.description,
            "tags": list(self.tags),
            "channels": self.channels,
            "loop": self.loop,
            "loop_mode": self.loop_mode,
            "recommended_db": mix["rec_db"],
            "polyphony": mix["polyphony"],
            "pitch_jitter": mix["jitter"],
            "cooldown_ms": mix["cooldown_ms"],
        }
        out.update(measured)
        return out


# --------------------------------------------------------------------------
# Builders
# --------------------------------------------------------------------------

_VARIANT_DESC = ("first", "second", "third", "fourth")

_WEAPON_BY_ERA = {
    "stone": ["sling"],
    "classical": ["sling"],
    "medieval": ["bow", "crossbow"],
    "industrial": ["grenade"],
    "futuristic": ["energy_bolt"],
}
_PROJECTILE_HIT_ERA = {
    "stone": "arrow", "classical": "arrow", "medieval": "arrow",
    "industrial": "arrow", "futuristic": "energy",
}
_RESOURCE_KIND = {
    "stone": "stone", "classical": "coin", "medieval": "coin",
    "industrial": "industrial", "futuristic": "futuristic",
}


def _sword_era_name(era_id: str) -> str:
    # A stone-age "sword" is a flint blade; the name is still the event name so
    # the game can call one event for every era.
    return {"stone": "flint edge", "classical": "bronze blade",
            "medieval": "steel blade", "industrial": "bayonet",
            "futuristic": "hardlight edge"}[era_id]


def build_impacts() -> list:
    out = []
    for era in ERAS:
        for v in (1, 2, 3):
            out.append(Sound(
                id="sword_impact_%s_%02d" % (era.id, v),
                event="combat.melee_hit", category="impact", gen="sword_impact",
                era=era.id, selector_value=era.id, variant=v,
                gen_args=dict(era=era.id, variant=v),
                description="%s landing, %s variant (%s)." % (
                    _sword_era_name(era.id).capitalize(),
                    _VARIANT_DESC[v - 1], era.tag),
                tags=("melee", "edged", era.id),
                min_duration=0.45, max_duration=1.2,
            ))
            out.append(Sound(
                id="club_impact_%s_%02d" % (era.id, v),
                event="combat.blunt_hit", category="impact", gen="club_impact",
                era=era.id, selector_value=era.id, variant=v,
                gen_args=dict(era=era.id, variant=v),
                description="Club impact, %s variant (%s)." % (
                    _VARIANT_DESC[v - 1], era.tag),
                tags=("melee", "blunt", era.id),
                min_duration=0.55, max_duration=1.4,
            ))
    return out


def build_projectiles() -> list:
    out = []
    for era_id, kinds in _WEAPON_BY_ERA.items():
        for kind in kinds:
            for v in (1, 2):
                out.append(Sound(
                    id="%s_release_%s_%02d" % (kind, era_id, v),
                    event="combat.projectile_loose", category="projectile",
                    gen="arrow_release", era=era_id, selector_value=era_id,
                    variant=v, gen_args=dict(kind=kind, variant=v, era=era_id),
                    description="%s release, variant %d." % (
                        kind.capitalize(), v),
                    tags=("ranged", kind, era_id),
                    min_duration=0.2, max_duration=1.0,
                ))
    for kind, eras in (("arrow", ("stone", "classical", "medieval",
                                  "industrial")), ("energy", ("futuristic",))):
        for era_id in eras:
            for v in ((1, 2, 3) if kind == "arrow" else (1, 2)):
                out.append(Sound(
                    id="%s_impact_%s_%02d" % (kind, era_id, v),
                    event="combat.projectile_hit", category="projectile",
                    gen="arrow_impact", era=era_id, selector_value=era_id,
                    variant=v, gen_args=dict(kind=kind, variant=v, era=era_id),
                    description="%s impact, variant %d." % (
                        kind.capitalize(), v),
                    tags=("ranged", "impact", kind, era_id),
                    min_duration=0.2, max_duration=0.9,
                ))
    return out


def build_weapons() -> list:
    out = []
    for v in (1, 2, 3):
        out.append(Sound(
            id="rifle_shot_%02d" % v, event="combat.gunshot",
            category="weapon", gen="gunfire", era="industrial",
            selector_value="industrial", variant=v,
            gen_args=dict(kind="rifle", variant=v),
            description="Rifled small arm, variant %d." % v,
            tags=("gunfire", "ballistic", "industrial"),
            min_duration=0.4, max_duration=1.2,
        ))
    for v in (1, 2):
        out.append(Sound(
            id="heavy_gun_shot_%02d" % v, event="combat.gunshot",
            category="weapon", gen="gunfire", era="industrial",
            selector_value="industrial", variant=v,
            gen_args=dict(kind="heavy", variant=v),
            description="Emplacement gun, variant %d." % v,
            tags=("gunfire", "heavy", "industrial"),
            min_duration=0.6, max_duration=1.6,
        ))
        out.append(Sound(
            id="pulse_carbine_%02d" % v, event="combat.gunshot",
            category="weapon", gen="gunfire", era="futuristic",
            selector_value="futuristic", variant=v,
            gen_args=dict(kind="pulse", variant=v),
            description="Pulse carbine, variant %d." % v,
            tags=("gunfire", "energy", "futuristic"),
            min_duration=0.25, max_duration=0.8,
        ))
    for kind, n in (("laser", 2), ("plasma", 2), ("shield", 2), ("charge", 1)):
        for v in range(1, n + 1):
            out.append(Sound(
                id="%s_%02d" % (kind, v), event="combat.energy_weapon",
                category="weapon", gen="energy_weapon", era="futuristic",
                selector_value=kind, variant=v,
                gen_args=dict(kind=kind, variant=v),
                description={
                    "laser": "Beam discharge.",
                    "plasma": "Plasma impact.",
                    "shield": "Hardlight shield deflecting a hit.",
                    "charge": "Weapon charging up.",
                }[kind] + " Variant %d." % v,
                tags=("energy", kind, "futuristic"),
                min_duration=0.25, max_duration=1.5,
            ))
    return out


def build_footsteps() -> list:
    out = []
    for era in ERAS:
        for v in (1, 2, 3):
            out.append(Sound(
                id="footstep_%s_%02d" % (era.id, v),
                event="unit.footstep", category="footstep", gen="footstep",
                era=era.id, selector_value=era.id, variant=v,
                gen_args=dict(era=era.id, variant=v),
                description="%s footfall, variant %d (%s)." % (
                    era.name, v, era.tag),
                tags=("movement", era.id),
                min_duration=0.15, max_duration=0.55,
            ))
    return out


def build_economy() -> list:
    out = []
    for era in ERAS:
        for v in (1, 2):
            out.append(Sound(
                id="recruit_%s_%02d" % (era.id, v),
                event="unit.trained", category="recruit", gen="recruit",
                era=era.id, selector_value=era.id, variant=v,
                gen_args=dict(era=era.id, variant=v),
                description="%s unit-ready signature, variant %d." % (
                    era.name, v),
                tags=("ui", "economy", era.id),
                min_duration=1.0, max_duration=2.6,
            ))
    for era in ERAS:
        kind = _RESOURCE_KIND[era.id]
        for v in (1, 2):
            out.append(Sound(
                id="resource_collect_%s_%s_%02d" % (kind, era.id, v),
                event="economy.collect", category="economy",
                gen="resource_collect", era=era.id,
                selector_value=kind, variant=v,
                gen_args=dict(kind=kind, variant=v, era=era.id),
                description="Supply pickup, %s flavour, variant %d." % (
                    kind, v),
                tags=("economy", kind, era.id),
                min_duration=0.3, max_duration=0.8,
            ))
    return out


def build_battle() -> list:
    out = []
    for era in ERAS:
        for v in (1, 2):
            out.append(Sound(
                id="base_damage_%s_%02d" % (era.id, v),
                event="base.damage", category="battle", gen="base_damage",
                era=era.id, selector_value=era.id, variant=v,
                gen_args=dict(era=era.id, variant=v),
                description="Base hit, %s variant (%s)." % (
                    _VARIANT_DESC[v - 1], era.tag),
                tags=("base", "damage", era.id),
                min_duration=0.9, max_duration=2.0,
            ))
            out.append(Sound(
                id="turret_fire_%s_%02d" % (era.id, v),
                event="turret.fire", category="battle", gen="turret_fire",
                era=era.id, selector_value=era.id, variant=v,
                gen_args=dict(era=era.id, variant=v),
                description="Turret discharge, %s variant." % _VARIANT_DESC[v - 1],
                tags=("turret", "fire", era.id),
                min_duration=0.35, max_duration=1.2,
            ))
            out.append(Sound(
                id="structure_destroy_%s_%02d" % (era.id, v),
                event="structure.destroyed", category="battle",
                gen="structure_destroy", era=era.id, selector_value=era.id,
                variant=v, gen_args=dict(era=era.id, variant=v),
                description="Turret collapse, %s variant (%s)." % (
                    _VARIANT_DESC[v - 1], era.tag),
                tags=("destruction", "collapse", era.id),
                min_duration=2.2, max_duration=4.5,
            ))
    return out


def build_ui() -> list:
    out = []
    for kind, n in (("hover", 2), ("click", 2), ("back", 1), ("confirm", 1),
                    ("denied", 1)):
        for v in range(1, n + 1):
            out.append(Sound(
                id="menu_%s_%02d" % (kind, v), event="ui.%s" % kind,
                category="ui", gen="menu", era=None, selector_value="none",
                variant=v, gen_args=dict(kind=kind, variant=v),
                description="Menu %s, variant %d." % (kind, v),
                tags=("ui", kind), min_duration=0.05, max_duration=0.7,
            ))
    for to_index in (1, 2, 3, 4):
        era = ERAS[to_index]
        out.append(Sound(
            id="era_advance_%s_01" % era.id, event="progression.era_advanced",
            category="progression", gen="era_advance", era=era.id,
            selector_value=era.id, variant=1,
            gen_args=dict(to_index=to_index),
            description="Advance into the %s." % era.name,
            tags=("progression", "fanfare", era.id),
            min_duration=4.0, max_duration=6.0,
        ))
    for kind, n in (("victory", 2), ("defeat", 2)):
        for v in range(1, n + 1):
            out.append(Sound(
                id="%s_%02d" % (kind, v), event="result.%s" % kind,
                category="result", gen="jingle", era=None,
                selector_value="none", variant=v,
                gen_args=dict(kind=kind, variant=v),
                description="%s stinger, variant %d." % (kind.capitalize(), v),
                tags=("result", kind), min_duration=4.0, max_duration=6.5,
            ))
    return out


def build_outcomes() -> list:
    """Unit death, base destruction and construction, per era."""
    out = []
    for era in ERAS:
        for v in (1, 2):
            out.append(Sound(
                id="unit_death_%s_%02d" % (era.id, v),
                event="unit.died", category="death", gen="unit_death",
                era=era.id, selector_value=era.id, variant=v,
                gen_args=dict(era=era.id, variant=v),
                description="Unit falling, %s variant (%s)." % (
                    _VARIANT_DESC[v - 1], era.tag),
                tags=("death", "unit", era.id),
                min_duration=0.7, max_duration=1.5,
            ))
            out.append(Sound(
                id="base_destroy_%s_%02d" % (era.id, v),
                event="base.destroyed", category="basedeath",
                gen="base_destroy", era=era.id, selector_value=era.id,
                variant=v, gen_args=dict(era=era.id, variant=v),
                description="Base collapse, %s variant (%s)." % (
                    _VARIANT_DESC[v - 1], era.tag),
                tags=("base", "collapse", era.id),
                min_duration=3.6, max_duration=5.2,
            ))
            out.append(Sound(
                id="structure_build_%s_%02d" % (era.id, v),
                event="structure.built", category="build", gen="structure_built",
                era=era.id, selector_value=era.id, variant=v,
                gen_args=dict(era=era.id, variant=v),
                description="Construction / upgrade confirmation, %s variant."
                            % _VARIANT_DESC[v - 1],
                tags=("build", "economy", era.id),
                min_duration=1.2, max_duration=1.8,
            ))
    return out


def build_loops() -> list:
    out = []
    for era in ERAS:
        out.append(Sound(
            id="ambience_%s_loop" % era.id, event="ambience.bed",
            category="ambience", gen="ambience_loop", era=era.id,
            selector_value=era.id, variant=1,
            gen_args=dict(era=era.id),
            description="Seamless %s ambience bed (%s)." % (era.name, era.tag),
            tags=("ambience", "loop", era.id),
            min_duration=28.0, max_duration=44.0, loop=True,
            loop_mode="forward", channels=1,
        ))
        out.append(Sound(
            id="music_%s_loop" % era.id, event="music.theme",
            category="music", gen="music_loop", era=era.id,
            selector_value=era.id, variant=1,
            gen_args=dict(era=era.id),
            description="Original %s music loop, %d BPM." % (era.name, era.tempo),
            tags=("music", "loop", era.id),
            min_duration=15.0, max_duration=32.0, loop=True,
            loop_mode="forward", channels=2,
        ))
    return out


#: Which batch produced each event; used by the report and the figures.
EVENT_BATCH = {
    "combat.melee_hit": "impacts",
    "combat.blunt_hit": "impacts",
    "combat.projectile_loose": "projectiles",
    "combat.projectile_hit": "projectiles",
    "combat.gunshot": "weapons",
    "combat.energy_weapon": "weapons",
    "unit.footstep": "movement",
    "unit.trained": "economy",
    "unit.died": "outcomes",
    "base.destroyed": "outcomes",
    "structure.built": "outcomes",
    "economy.collect": "economy",
    "base.damage": "battle",
    "turret.fire": "battle",
    "structure.destroyed": "battle",
    "ui.hover": "interface",
    "ui.click": "interface",
    "ui.back": "interface",
    "ui.confirm": "interface",
    "ui.denied": "interface",
    "progression.era_advanced": "interface",
    "result.victory": "interface",
    "result.defeat": "interface",
    "ambience.bed": "loops",
    "music.theme": "loops",
}


#: Events that must cover every era (or every era after the first).  A missing
#: row would leave the game silent for that era, which no per-file check can
#: see, so the gate compares the manifest against this table.
ERA_COMPLETE = {
    "combat.melee_hit": 5,
    "combat.blunt_hit": 5,
    "combat.projectile_loose": 5,
    "combat.projectile_hit": 5,
    "unit.footstep": 5,
    "unit.trained": 5,
    "unit.died": 5,
    "base.destroyed": 5,
    "structure.built": 5,
    "base.damage": 5,
    "turret.fire": 5,
    "structure.destroyed": 5,
    "ambience.bed": 5,
    "music.theme": 5,
    "progression.era_advanced": 4,   # era 0 is the starting era
}


BATCHES = {
    "impacts": ("Core synthesis, sword and club impacts", build_impacts),
    "projectiles": ("Projectiles, gunfire and energy weapons", build_projectiles),
    "weapons": ("Firearms and futuristic weapons", build_weapons),
    "footsteps": ("Footsteps, recruitment and supply pickups", None),
    "battle": ("Base damage, turret fire and structure destruction", build_battle),
    "outcomes": ("Unit death, base destruction and construction", build_outcomes),
    "ui": ("Menu interactions, era advance and match results", build_ui),
    "loops": ("Ambience beds and music loops", build_loops),
}


def all_sounds() -> list:
    sounds = []
    sounds += build_impacts()
    sounds += build_projectiles()
    sounds += build_weapons()
    # footsteps + economy share a batch but are separate builders
    sounds += build_footsteps()
    sounds += build_economy()
    sounds += build_battle()
    sounds += build_outcomes()
    sounds += build_ui()
    sounds += build_loops()
    ids = [s.id for s in sounds]
    if len(set(ids)) != len(ids):
        dupes = sorted({i for i in ids if ids.count(i) > 1})
        raise ValueError("duplicate sound ids: %s" % dupes)
    return sounds


def batch_sounds(name: str) -> list:
    if name == "impacts":
        return build_impacts()
    if name == "projectiles":
        return build_projectiles()
    if name == "weapons":
        return build_weapons()
    if name == "footsteps":
        return build_footsteps() + build_economy()
    if name == "battle":
        return build_battle()
    if name == "outcomes":
        return build_outcomes()
    if name == "ui":
        return build_ui()
    if name == "loops":
        return build_loops()
    if name == "all":
        return all_sounds()
    raise KeyError(name)
