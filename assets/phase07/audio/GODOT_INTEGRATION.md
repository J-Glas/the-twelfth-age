# Godot integration guide

This pack is delivered **outside** the game project. Nothing in `game/` has been
edited, renamed or regenerated. This document is the procedure to wire the audio
in when the owner decides to; it is written so that the change is a copy, one
autoload and a handful of call sites.

> Status: **not executed.** Godot is not installed in this clone, so no sound in
> this pack has been imported or played by the engine. Everything below is a
> procedure, not a test result. The first import is the real integration test.

## 0. What you get

```
research/opencode/audio/
  SOUND_MANIFEST.json        machine-readable, the authority on events and levels
  sfx/<category>/*.wav       one-shots, mono, 44.1 kHz, 16-bit
  ambience/*.wav             loop beds, mono, 32 s
  music/*.wav                loops, stereo, 20-28 s
  godot/AudioDirector.gd     drop-in autoload (Godot 4.x)
  tools/sync_audio.ps1       copy-only sync into the game, opt-in
```

193 files, 26 events. `SOUND_MANIFEST.json` gives, per file: path, event,
bus, era/selector, loop flag, duration, peak/RMS, suggested trim, polyphony,
pitch jitter and cooldown. Read it rather than hard-coding filenames.

## 1. Copy the files

Run this from the audio directory, with the game path supplied explicitly so
nothing is guessed:

```powershell
# dry run first: prints what would be copied and where
.\tools\sync_audio.ps1 -Target "C:\Users\jensg\agentic-coding\age-evolution\game\assets\audio"

# then actually copy
.\tools\sync_audio.ps1 -Target "...\game\assets\audio" -Apply
```

The script only creates directories and copies `sfx/`, `ambience/`, `music/` and
`SOUND_MANIFEST.json`. It never deletes, never renames and never touches another
file. It also refuses a target that is not inside a directory containing
`project.godot`, so a typo cannot scatter WAVs somewhere else.

Godot will import the WAVs on the next editor open (or on `godot --headless
--import`).

## 2. Bus layout

Create these buses in `Audio` (the project's default bus layout):

| Bus | Parent | Suggested volume | Content |
|---|---|---|---|
| Master | — | 0 dB | limiter optional; the pack leaves 1-4 dB of headroom |
| SFX | Master | 0 dB | combat, movement, battle |
| UI | Master | -2 dB | menus, economy, refusal |
| Music | Master | -8 dB | music loops (-18 dBFS RMS files) |
| Ambience | Master | -10 dB | beds (-22 dBFS RMS files) |
| Stinger | Master | -2 dB | victory and defeat |

The files are already normalised per family, so these are only bus trims. The
per-sound `recommended_db` in the manifest is a further trim: footsteps carry
-6 dB, menu cues -8 dB. Apply both.

## 3. WAV loop points

Godot imports a WAV as an `AudioStreamWAV`. Loop settings live on the stream, not
in the file:

```gdscript
var stream: AudioStreamWAV = load("res://assets/audio/music/music_medieval_loop.wav")
stream.loop_mode = AudioStreamWAV.LOOP_FORWARD
stream.loop_begin = 0
stream.loop_end = int(round(duration_seconds * stream.mix_rate))
```

`AudioDirector.gd` does this for every sound whose manifest entry has
`"loop": true`, using the manifest's measured `duration_s`. The loop point is
sample-exact at the file length, which is exactly where the pack's seam was
measured. Do not let the importer trim silence on these files.

For the import preset, in the `.import` file set **Trim > Enabled = false** for
`ambience/` and `music/`. Trimming would move the loop point.

## 4. The autoload

Copy `godot/AudioDirector.gd` to `res://autoload/AudioDirector.gd` and register
it as a singleton named `AudioDirector`.

It reads `res://assets/audio/SOUND_MANIFEST.json`, loads every stream lazily,
keeps a pool of `AudioStreamPlayer`s per bus, and exposes:

```gdscript
AudioDirector.play("combat.melee_hit", era_id)          # selector = era
AudioDirector.play("combat.projectile_loose", era_id)
AudioDirector.play("unit.footstep", era_id, {"pitch_jitter": 0.12})
AudioDirector.play("ui.click")
AudioDirector.set_music(era_id)                          # crossfaded loop
AudioDirector.set_ambience(era_id)
AudioDirector.duck("Music", -6.0, 0.4)                   # e.g. during era advance
```

`play()` is safe to call every frame: it enforces the manifest's `cooldown_ms`
per sound and `polyphony` per event, picks a variant at random, and applies pitch
jitter.

## 5. Suggested call sites

| Game event | Call |
|---|---|
| melee damage applied | `play("combat.melee_hit", current_era_id)` |
| club / blunt damage | `play("combat.blunt_hit", current_era_id)` |
| projectile spawned | `play("combat.projectile_loose", current_era_id)` |
| projectile arrived | `play("combat.projectile_hit", current_era_id)` |
| rifle fired | `play("combat.gunshot", "industrial")` |
| laser / plasma / shield | `play("combat.energy_weapon", "laser")` etc. |
| unit walks (per step) | `play("unit.footstep", unit.era_id)` |
| unit finished training | `play("unit.trained", unit.era_id)` |
| base health decreased | `play("base.damage", base.era_id)` |
| turret fires | `play("turret.fire", turret.era_id)` |
| turret health reaches 0 | `play("structure.destroyed", turret.era_id)` |
| unit health reaches 0 | `play("unit.died", unit.era_id)` |
| base health reaches 0 | `play("base.destroyed", base.era_id)` before the result stinger |
| turret built or base upgraded | `play("structure.built", era_id)` |
| supply tick / pickup | `play("economy.collect", "coin")` |
| era advanced | `duck("Music", -4, 0.5)` then `play("progression.era_advanced", new_era_id)`, then `set_music(new_era_id)` and `set_ambience(new_era_id)` |
| era special fired | `play("special.era_special", current_era_id)` |
| menu hover / click / back | `play("ui.hover")`, `play("ui.click")`, `play("ui.back")` |
| cannot afford a unit | `play("ui.denied")` |
| match won / lost | `play("result.victory")` / `play("result.defeat")` |
| match starts | `set_music(era_id)`, `set_ambience(era_id)` |

Footsteps are the one place where a per-unit timer matters: fire on the unit's
own animation step, not on a global timer, or twenty units will march in
lockstep.

## 6. Spatialisation

Every one-shot is mono, so it can be played as `AudioStreamPlayer2D` for
positional falloff. The manifest does not prescribe attenuation; a starting point
that suits this side-view game:

| Event | Unit size | Max distance | Attenuation |
|---|---|---|---|
| impacts, gunfire, turrets | 400 | 1600 | inverse |
| footsteps | 120 | 500 | inverse square |
| base damage, destruction | 800 | 2600 | inverse |
| UI, stingers | — | — | non-positional |

Music and ambience are non-positional `AudioStreamPlayer`s. Ambience is mono on
purpose: the game can widen it by sending it through a stereo reverb or by
playing two copies with a few milliseconds of offset, without shipping a stereo
file that doubles the download.

## 7. What to check on first import

1. `godot --headless --import` finishes without an import error for any WAV.
2. In the editor, select a music stream: `Loop Mode` is `Forward`, `Loop End`
   equals the sample count in the manifest.
3. Play `music_medieval_loop.wav` on loop for a minute: no click and no gap at
   the seam.
4. Play `ambience_stone_loop.wav` on loop: the bed should not pulse at 32 s.
5. Trigger eight impacts in one frame on the SFX bus: the master meter must stay
   below 0 dBFS.
6. Trigger `progression.era_advanced`: music ducks, the fanfare is audible, and
   the new theme starts afterwards.

If any of these fails, the file is the suspect, not the engine: re-run
`python -m aeaudio.verify` and compare with `evidence/quality_report.json`.

## 8. Honest notes

- The pack has not been listened to by a human. Levels are measured, not
  judged. Expect to adjust `recommended_db` per event after the first playtest;
  the manifest is the place to record the result of that judgement, not this
  document.
- Godot's WAV importer may apply its own loudness handling depending on project
  settings; if the imported streams measure differently from the manifest, that
  is an import-setting question, not a pack defect.
- Nothing here requires the pack to be copied into `game/`: the game can also
  load the directory directly during development with
  `ProjectSettings.globalize_path()` if the owner prefers a symlink.
