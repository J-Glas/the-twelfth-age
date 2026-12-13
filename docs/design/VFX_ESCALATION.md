# VFX Escalation per Era - Design Spec (v0.1)

Low priority, scheduled behind the release blockers and the Beta Release
(2026-12-13 18:00 CET, which takes precedence). This is a **design spec only**:
no game code and no asset changes land with this document. It defines one VFX
stage per era, a performance budget, a colourblind-safe palette, and the player
settings that must gate every effect, so the later implementation PRs have a
fixed target.

Scope is locked to the three beta eras and three roles per `AGENTS.md`
(`mythic_dawn`, `arcane_empire`, `orbital` x `Melee`, `Ranged`, `Heavy`, plus a
Turret and an Era Special). Canonical gameplay numbers live only in
`game/data/*.json` (`AGENTS.md`: "Never duplicate numbers in Markdown"); the
numbers below are presentation budgets and targets, not gameplay data, and are
owned by this doc until they move into a config file at implementation time.

## 1. Goal and non-goals

VFX should read louder each era: the first era is sparse (a few arrows, a puff
of dust), the last era is dense (explosions, energy bars, lightning pillars,
shockwaves, metered screenshake). The escalation is the reward for progressing;
it must never cost readability, framerate, or accessibility.

- **Goal:** a per-era VFX tier that escalates intensity, stays inside a fixed
  performance budget, is colourblind-safe, and is fully switchable off.
- **Goal:** every effect is presentation-only and never touches the deterministic
  `step(delta)` simulation (same rule as hitstop in
  `docs/ux/GAME_FEEL_AND_SETTINGS_SPEC.md` UX-12).
- **Non-goal:** new gameplay, new units, or new era specials. The specials are
  already named in `docs/GAME_DESIGN_SPEC.md` section 2; this doc dresses them,
  it does not design them.
- **Non-goal:** audio design. Sound cues are referenced where an effect already
  implies one, but mixing and assets are out of scope here.

## 2. Style constraints (inherited, not re-decided)

VFX is pixel art on the same rules as the sprites (`docs/ART_BIBLE.md` section 2,
`docs/decisions/2026-12-12-pixel-art.md`):

- authored on the **64x64 px reference grid**, integer upscale only;
- Godot texture filter **Nearest**, mipmaps off, so particles stay square-pixel
  and never blur into the sprites;
- flat two-step shading, limited palette per effect, no gradients baked into the
  sprite sheet (a `Gradient`/`Curve` on a `Line2D` trail per UX-11 is fine
  because it is a runtime tint, not an anti-aliased pixel);
- Compatibility renderer, 1280x720, `canvas_items` stretch
  (`docs/ARCHITECTURE.md`): effects run on low-end hardware and the web export,
  so no feature that the Compatibility renderer lacks.

Effects live on the existing `_effect_layer` / `_effect_layer`-style presentation
nodes and reuse the current `FX_*` spawners (`FX_SMOKE`, `FX_SPECIAL`) where they
fit rather than inventing parallel systems.

## 3. Per-era VFX tiers

One tier per era. Each tier is the ceiling for that era: a later era may reuse an
earlier effect, but an earlier era never shows a later era's signature effect.
"Signature" is the one effect a player should associate with that era at a glance.

### Tier 1 - Mythic Dawn (Ancient Gods & Beasts)

Sparse and physical. The battlefield should feel hand-thrown, not powered.

| Channel | Effect |
| --- | --- |
| Melee impact | small dust puff (2-4 pixels of debris), one-frame hit flash |
| Ranged | single arrow/javelin with a short tapered trail (UX-11), dust on landing |
| Heavy | heavier dust kick on footfall and on impact, no projectile |
| Turret | ballista bolt, same trail family as ranged, slightly longer |
| Era Special "Wrath of the Sky" | a few discrete lightning strikes / meteor drops with a short ground scorch; the only "loud" effect in era 1 and the preview of what later eras do per hit |
| Screenshake | off for normal hits; a single small metered shake on the Era Special only |

Signature: **dust**. If a frame has more than a couple of glowing elements, it is
too far ahead of its era.

### Tier 2 - Arcane Empire (Mythic Alchemy & Siege)

Energy appears. Effects gain colour emission and persistent elements (bars,
glows) but stay readable.

| Channel | Effect |
| --- | --- |
| Melee impact | dust plus a short arcane spark burst |
| Ranged | glowing alchemical bolt, brighter trail, small splash on impact |
| Heavy | ground crack decal plus a small shockwave ring on heavy-hit |
| Turret | sunfire obelisk beam tick with a charge glow |
| Era Special "Solar Cataclysm" | a focused beam / firestorm column with a sustained energy bar charge-up and a wider shockwave on detonation |
| Screenshake | metered shake on heavy-hit and on the Era Special, scaled by the intensity setting |

New this tier: **energy bars** (charge-up readouts), **shockwave rings**, ground
decals. Signature: the sustained beam column.

### Tier 3 - Orbital Sci-Fi (Cyberpunk / Starfleet)

Maximum density, still inside the budget in section 4. This is where
"explosions, energy bars, lightning pillars, shockwaves, particles, metered
screenshake" all appear together.

| Channel | Effect |
| --- | --- |
| Melee impact | plasma spark burst plus a brief energy flash |
| Ranged | railgun tracer, bright taper, impact spark shower |
| Heavy | explosion on impact plus a full shockwave ring and screen-space particles |
| Turret | ion pod burst with a lingering muzzle glow |
| Era Special "Orbital Strike" | satellite laser pillar (a tall lightning/energy pillar), EMP ring that expands across the lane, explosion cluster, and the strongest metered shake in the game |
| Screenshake | metered on explosions, heavy-hits, and the Era Special; always subject to the toggle and the intensity scalar |

Signature: the **orbital pillar + EMP ring**. This is the loudest allowed frame
in the whole game and sets the upper bound the budget is measured against.

## 4. Performance budget

The budget is measured in the worst realistic case: Orbital era, both bases near
death, a full lane, an Era Special mid-detonation. If that frame holds the target,
every quieter frame does too.

| Budget | Target | Rationale |
| --- | --- | --- |
| Target FPS, reference hardware | 60 FPS | desktop itch.io build, mid-range |
| Target FPS, weak hardware | >= 30 FPS sustained, no long stalls | low-end laptop / integrated GPU / web export on the Compatibility renderer |
| Max simultaneous particles (whole screen) | <= 400 active particle instances | hard ceiling; new spawns are dropped, not queued, once hit |
| Max particles per single effect | <= 120 | one explosion or pillar cannot alone consume the global budget |
| Max concurrent shockwave rings | <= 6 | rings are cheap but overlap into visual noise before they cost frames |
| Max active projectile trails | reuse the UX-11 trail cap | trails are already budgeted; VFX must not raise that number |
| Effect lifetime ceiling | <= 1.5 s per transient effect | nothing lingers long enough to stack across waves |

Rules that keep the budget honest:

- **Spawns are dropped under pressure, never deferred.** When the global particle
  count is at the ceiling, a new burst spawns fewer particles (or none) rather
  than queuing and causing a later spike. Gameplay never depends on a particle, so
  dropping one is always safe.
- **Pooling, not per-spawn allocation.** Particle and ring nodes come from a fixed
  pool sized to the ceiling, so a heavy frame does not allocate.
- **Budget scales with the intensity setting (section 6).** The ceilings above are
  the "High" setting; "Medium" and "Low" cut them, and "Off" is zero.
- **The budget is a test target, not a wish.** Implementation PRs capture a frame
  on a weak-hardware profile (or a headless frame-time sample) and attach it as the
  evidence that the worst case holds >= 30 FPS; see section 7.

## 5. Colourblind-safe palette

Colour is never the only channel. This follows the team rule already in force
(`docs/ART_BIBLE.md` sections 4 and 8): player **blue** `#2460d6` with a disc
badge, enemy **orange** `#ee7a0e` with a diamond badge, chosen to survive
deuteranopia, protanopia, and tritanopia and to differ strongly in luminance.

- **Friendly vs hostile effects use Blue vs Orange**, matching the team colours,
  so a blue railgun tracer and an orange one read as "mine" vs "theirs" the same
  way the units do.
- **Red/Green is never the distinguishing cue.** Red and green may appear as
  flavour inside a single effect, but the *difference* a player must read (whose
  effect, friendly or hostile, ready or not) is carried by blue/orange plus shape,
  not by a red/green contrast.
- **Shape and symbol differentiate alongside colour.** A friendly impact uses a
  round/disc burst; a hostile impact uses an angular/diamond burst. A ready Era
  Special telegraph (UX-13) and a hostile one are distinguished by shape and the
  existing incoming-alert text, not by tint alone.
- **Luminance and motion are backup channels.** Because the Compatibility build and
  the web export can shift colours, every critical effect stays readable in
  greyscale: the friendly/hostile split is legible by shape and brightness with the
  hue removed.

This keeps VFX consistent with the sprite badges, so the whole screen uses one
accessibility language rather than two.

## 6. Configurability

Every effect in section 3 is gated by player settings. The spec requires three
controls; two already have hooks in the codebase.

| Setting | Values | Default | Effect |
| --- | --- | --- | --- |
| VFX intensity | Off / Low / Medium / High | High | scales particle counts, effect density, and the per-era ceilings in section 4; "Off" disables non-essential VFX |
| Screenshake | On / Off (off disables it entirely) | On | when Off, no effect ever shakes the camera, including every Era Special |
| Reduced motion | On / Off (existing `reduced_motion`) | Off | the existing master switch; when On, VFX falls back to the quietest tier regardless of intensity |

Alignment with existing settings work:

- The pause sheet and main-menu Settings panel already exist
  (`docs/ux/GAME_FEEL_AND_SETTINGS_SPEC.md` UX-05, UX-09, UX-10) and there is a
  `[V] Effects` action button (UX-05). VFX intensity and the screenshake toggle
  belong in that same `PRESENTATION` group and persist through
  `PresentationSettings` like fullscreen (UX-06).
- `reduced_motion`, `flash_enabled`, and `trail_enabled` already gate presentation
  effects in `game/scripts/battle.gd`. New VFX must honour the same flags: a
  disabled trail or a reduced-motion session never spawns the escalated effects.
- **Screenshake is metered and always optional.** "Metered" means amplitude and
  duration scale with the hit's weight and the intensity setting; "optional" means
  the Off toggle removes it completely. Screenshake is never the only feedback for
  an event, so turning it off never hides information.

Defaults are chosen so a fresh install on weak hardware is safe-ish at High but a
player can drop to Low/Off, matching the music-default caution in UX-10.

## 7. Delivery approach

Implementation is **not** one PR. It is cut into small PRs, one era at a time, so
each is reviewable and each carries its own visual evidence.

1. **PR 0 - framework and settings.** Effect pool, the global budget ceiling and
   drop-under-pressure rule, the VFX intensity setting, and the screenshake toggle
   wired into `PresentationSettings`. No era effects yet. Evidence: the settings
   appear and persist; a stress scene stays inside the budget.
2. **PR 1 - Mythic Dawn (Tier 1).** The sparse dust/arrow tier and the era-1
   special dressing.
3. **PR 2 - Arcane Empire (Tier 2).** Energy bars, shockwave rings, the beam
   column.
4. **PR 3 - Orbital Sci-Fi (Tier 3).** Explosions, the orbital pillar, EMP ring,
   particles, strongest metered shake.

Each era PR must attach **screenshot or GIF evidence** of the new tier in action,
plus the weak-hardware frame-time / FPS sample showing the budget holds (section
4). This mirrors the project's Visual Definition of Done
(`docs/GAME_DESIGN_SPEC.md` section 1): no VFX task is done without a real rendered
frame proving layout, readability, and framerate. Every PR targets `master` and is
not self-merged (`AGENTS.md`).

## 8. Acceptance criteria for the implementation (forward-looking)

A later PR series satisfies this spec when:

- each of the three eras shows a distinct VFX tier, escalating from sparse (dust,
  arrows) to dense (explosions, energy bars, lightning pillars, shockwaves,
  particles, metered screenshake);
- the Orbital worst-case frame holds >= 30 FPS on the weak-hardware profile and
  the global particle count never exceeds the section 4 ceiling;
- friendly and hostile effects are distinguishable by blue/orange plus shape, and
  no effect relies on a red/green contrast as its distinguishing cue;
- VFX intensity (Off/Low/Medium/High) and the screenshake toggle exist, persist,
  and take effect, and `reduced_motion` forces the quietest tier;
- no effect modifies the deterministic `step(delta)` simulation;
- every era PR ships with screenshot/GIF evidence and a framerate sample.
