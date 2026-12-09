# Age Evolution — Original Audio Pack

A complete, original audio pack for the five-era prototype, generated from
scratch by a CPU-only, standard-library Python pipeline in this directory.

There are **no recordings, no sample libraries, no model weights, no downloads,
no paid services and no GPU involvement** anywhere in this pack. Every sample
is arithmetic: oscillators, noise, filters and envelopes, synthesised at
44.1 kHz and written as 16-bit PCM WAV.

## What is here

| Path | What it is |
|---|---|
| `aeaudio/` | The generation engine (DSP, voices, music, catalogue, build, verify) |
| `aeaudio/catalogue.py` | The single source of truth: what exists, how it is made, how loud |
| `sfx/` | One-shot sound effects, grouped by category |
| `ambience/` | Seamless environmental beds, one per era |
| `music/` | Seamless original music themes, one per era |
| `SOUND_MANIFEST.json` | Machine-readable manifest: events, mappings, levels, loops, hashes |
| `preview/` | One review reel plus a cue sheet, for a human listen-through |
| `evidence/` | Objective quality report and inspection images |
| `GODOT_INTEGRATION.md` | How to wire this into the game without editing the game now |
| `godot/AudioDirector.gd` | Drop-in autoload that reads the manifest (Godot 4.x) |
| `tools/sync_audio.ps1` | Opt-in, copy-only sync into a Godot project; refuses an unsafe path |
| `VERIFICATION.md` | Requirement-by-requirement trace: what was measured, with what command |
| `LICENSES.md` | Rights position of the audio |
| `AUDIO_REPORT.md` | What was produced, how it was measured, what it sounds like |

## Reproducing the pack

```powershell
cd research/opencode/audio
python -m aeaudio.build --list              # batches and counts
python -m aeaudio.build --batch all         # synthesise everything
python -m aeaudio.build --check-repro 8     # prove byte-identical rebuilds
python -m aeaudio.verify                    # run the objective quality gate
python -m aeaudio.report                    # regenerate AUDIO_REPORT.md + figures
python -m aeaudio.preview                   # regenerate the review reel
python -m aeaudio.selftest                  # unit tests for the DSP and gates
```

To hear the whole pack in one pass, play `preview/audio_pack_preview.wav` and
follow `preview/audio_pack_preview_cues.json`: 50 cues, every family at its
intended runtime trim. It is mono on purpose (a review aid, not a shipping
asset).

Python 3.11+ is the only requirement. No `pip install`, no virtualenv, no
network access. The pipeline uses `math`, `array`, `wave`, `zlib`, `json`,
`hashlib` and `argparse` and nothing else.

Building is deterministic: the seed for each sound is
`splitmix64(fnv1a(pack_id, sound_id, version))`, the DSP uses only IEEE double
arithmetic, and nothing reads the clock. Re-running the pipeline reproduces
each file byte for byte, which the manifest's per-file SHA-256 makes checkable.

## Sound set

| Family | Sounds | What it covers |
|---|---|---|
| Impacts | 30 | Sword/flint/bayonet and club/hammer, five eras × three variants |
| Projectiles | 26 | Sling, longbow, crossbow, grenade launch, energy bolt; arrow and energy impacts |
| Weapons | 14 | Rifle, emplacement gun, pulse carbine, laser, plasma, hardlight shield, charge-up |
| Movement | 15 | One footstep per era, three variants (heel, toe, soft) |
| Economy | 20 | Recruit signatures and supply pickups per era |
| Battle | 30 | Base damage, turret fire and structure collapse, five eras × two variants |
| Outcomes | 30 | Unit death, base destruction and construction/upgrade, five eras × two variants |
| Interface | 15 | Hover, click, back, confirm, denied, four era-advance fanfares, victory and defeat |
| Ambience | 5 | One seamless bed per era |
| Music | 5 | One seamless original theme per era |

190 files, see `SOUND_MANIFEST.json` for the measured totals of the current
build.

## The manifest

`SOUND_MANIFEST.json` is built from the files on disk, never written by hand.
Top level: `pack`, `version`, `sample_rate`, `format`, `buses`, `mix_policy`,
`events`, `sounds`, `totals`, `content_hash`.

Each entry in `sounds` carries:

| Field | Meaning |
|---|---|
| `id`, `file` | stable id and path relative to this directory |
| `event`, `category`, `bus` | what it is for and where it should play |
| `era`, `selector_value`, `variant` | which selector key resolves to it |
| `loop`, `loop_mode` | whether and how it repeats |
| `duration_s`, `channels`, `sample_rate` | measured from the file |
| `peak_dbfs`, `rms_dbfs`, `crest_db` | measured levels |
| `recommended_db` | runtime trim on top of the file's normalisation |
| `polyphony`, `pitch_jitter`, `cooldown_ms` | how to schedule repeats |
| `spectral`, `seam`, `min_window_db` | the measurements the gate uses |
| `sha256` | content hash, so a rebuild can be proven identical |

Each entry in `events` carries a `selector` (`era`, `kind`, `resource` or
`none`), a `selector_map` from selector value to sound ids, and a `pick` policy
(`random` when an event has variants).

## Design rules that were followed

- **Era first.** A Stone Age club and an Industrial Age club are the same event
  with a different material table: bone/hide, bronze, steel, gunmetal, hard
  light. The material table carries the modal frequencies, decay times, filter
  corners, saturation and reverb send.
- **Five ingredients per event.** Transient (what the ear localises), modal
  body (what it is made of), weight (low-frequency mass), surface noise (what
  it hit), and space (where it happened). Nothing is a single oscillator.
- **Variants are real variants.** Each of the three variants changes pitch,
  decay, grit and layered detail, and is verified to have a different SHA-256.
- **Headroom by policy.** One-shots peak at −4 or −5 dBFS, UI at −14; footsteps
  and ambience are RMS-normalised (−28 and −22 dBFS) so a sparse footfall stays
  audible without being peak-hot. The pack can play eight impacts at once
  without clipping the bus.
- **Loops close.** Music and ambience are exact whole numbers of bars; note
  and reverb tails are folded back onto the start; slow modulations complete
  whole cycles per loop. The gate verifies the seam numerically.
- **No harshness by accident.** Every file passes a second-difference click
  detector, a DC-offset check, a silence check and a spectral sanity check.
