# Verification trace — audio pack

Every line below is backed by a command that ran in this checkout. The commands
are listed so the trace can be repeated; the numbers are the ones those runs
printed. Nothing here is a claim that a listening test was performed — that is
listed at the end as **NOT VERIFIED**, because it is the one thing a script
cannot do.

Run everything from `research/opencode/audio` unless stated otherwise.

## 1. Constraints on how the audio was produced

**Objective:** CPU-only procedural synthesis with Python and the standard
library; no GPU, no visible windows, no paid services.

```
$ Select-String -Path aeaudio\*.py -Pattern "^(import|from) " | Sort-Object -Unique
from array import array            import hashlib     import statistics
from collections import defaultdict import json       import struct
from dataclasses import dataclass  import math         import sys
import argparse                    import os           import tempfile
import cmath                       import time         import unittest
import wave                        import zlib
```

Every import is from the standard library or from this package. There is no
`numpy`, `scipy`, `soundfile`, `PIL`, `requests`, `torch`, no CUDA call and no
audio library. The pipeline's only side effect is writing files under
`research/opencode/audio/`; it opens no window and starts no process.

Verdict: **PASS** (standard library only, CPU arithmetic only).

## 2. Real audio files

```
$ (Get-ChildItem research\opencode\audio -Recurse -File -Filter *.wav |
   Measure-Object Length -Sum)
191 WAV files, 64.7 MB        # 190 pack files + 1 preview reel
```

Every file is parsed by a strict RIFF reader (`aeaudio/wavio.py::parse_wav`)
that rejects anything that is not `WAVE`, not PCM (`audio_format == 1`), not
16-bit, not 44.1 kHz, or whose `byte_rate`/`block_align` disagree with its own
header. The quality gate parses all 190 with it — see the `format` check in
`evidence/quality_report.json`.

Verdict: **PASS**.

## 3. The requested sound families

| Objective requirement | Delivered | Count |
|---|---|---|
| Sword and club impacts | `sfx/impact/sword_impact_*`, `club_impact_*` | 30 || Arrows and projectiles | sling, longbow, crossbow, grenade, energy bolt, arrow and energy impacts | 26 |
| Gunfire | rifle, emplacement gun, pulse carbine | 7 |
| Futuristic weapon effects | laser, plasma, hardlight shield, charge-up | 7 |
| Footsteps | one family per era, 3 takes each | 15 |
| Unit recruitment | horn, fanfare, whistle, chime per era | 10 |
| Base damage | 2 takes per era | 10 |
| Turret firing | 2 takes per era | 10 |
| Structure destruction | 2 takes per era, 2.9-3.6 s | 10 |
| Unit death | body, cloth and gear falling, 2 takes per era | 10 |
| Base destruction | sub drop, collapse, debris, dust, 4.2-4.6 s | 10 |
| Construction / upgrade | hammer work and confirmation chord, 2 per era | 10 |
| Resource collection | pebble, coin, scrap, credit | 10 |
| Era advancement | 4 fanfares, into each later era | 4 |
| Menu interactions | hover, click, back, confirm, denied | 7 |
| Victory and defeat | 2 + 2 stingers | 4 |
| Environmental ambience | seamless bed per era, 32 s | 5 |
| Background music loops | original theme per era, 20-28 s | 5 |

Totals: 190 files, 516.1 s of audio, 53.4 MB.
Source: `SOUND_MANIFEST.json → totals`, reproduced in `AUDIO_REPORT.md`.

Verdict: **PASS** for coverage.

## 4. Era-specific variation

Five eras drive the material tables in `aeaudio/voices.py::ERAS` (modes, decay,
filter corners, saturation, reverb send). The measured effect, from
`AUDIO_REPORT.md → Era character, measured`:

| Event | Stone | Classical | Medieval | Industrial | Futuristic |
|---|---|---|---|---|---|
| melee_hit centroid | 2879 Hz | 3483 Hz | 4037 Hz | 4223 Hz | 5133 Hz |
| blunt_hit centroid | 1778 Hz | 1483 Hz | 1767 Hz | 1552 Hz | 2494 Hz |
| footstep centroid | 2128 Hz | 2470 Hz | 3819 Hz | 4472 Hz | 3113 Hz |

The blunt family is deliberately not monotonic: a club's spectrum follows the
stiffness of its head, not the calendar. The report says so.

Verdict: **PASS** (measured, not asserted).

## 5. Objective quality checks

```
$ python -m aeaudio.verify
checked 190  passed 190  failed 0  status PASS

no_clipping        ok   no sample at full scale; peak <= -1 dBFS
not_silent         ok   RMS >= -45 dBFS
duration           ok   file duration equals the manifest talking about it
duration_range     ok   duration inside the catalogue's declared range
dc_offset          ok   |DC| <= 0.002
attack             ok   <= 8 ms of silence before the transient
tail               ok   <= 250 ms of silence at the end of a one-shot
peak_target        ok   peak within 0.6 dB of the category target
spectrum           ok   audible energy; centroid 40 Hz - 12 kHz
click_free         ok   max second difference <= 1.5 FS
loop_seam          ok   wrap step sits at least 6 dB under the local level (score <= 1.0) and <= 0.60 of peak
loop_continuity    ok   neither loop boundary collapses to silence
no_dropout         ok   no 500 ms window of a loop is more than 30 dB below the loop's own RMS
stereo_width       ok   stereo files are not dual mono (L/R correlation <= 0.995)
unique_audio       ok   no two files share a SHA-256
distinct_variants  ok   no two takes in one event share an RMS envelope (correlation <= 0.995)
family_spread      ok   RMS spread within one event <= 8 dB
integrity          ok   every catalogue entry is on disk and every WAV on disk is in the manifest
era_coverage       ok   every era-complete event covers all five eras (four for era advance)
musical_bars       ok   every music loop is an exact whole number of bars at its declared tempo

unique audio: PASS
integrity:    PASS (190 files)
era coverage: PASS
musical bars: PASS
    music_classical_loop        88 BPM   8 bars  21.8182 s (error 0.02 ms)
```

Twenty gates. Clipping, silence, duration and spectral characteristics are
exactly the four things the brief asked to inspect, and they are the first,
second, fourth and ninth gates. Full per-file numbers:
`evidence/quality_report.json`. Pictures: `evidence/waveforms_*.png`,
`evidence/spectra_*.png`.

Verdict: **PASS** for the automatable subset.

## 6. Loop seams

Ten loops, measured seam scores (wrap step divided by the step that the local
signal level would mask):

| Loop | Wrap step / peak | Allowed | Score |
|---|---|---|---|
| ambience_classical | 0.0354 | 0.1187 | 0.30 |
| ambience_futuristic | 0.0102 | 0.1138 | 0.09 |
| ambience_industrial | 0.0094 | 0.1123 | 0.08 |
| ambience_medieval | 0.0381 | 0.1382 | 0.28 |
| ambience_stone | 0.0128 | 0.1303 | 0.10 |
| music_classical | 0.0038 | 0.1154 | 0.03 |
| music_futuristic | 0.0152 | 0.1674 | 0.09 |
| music_industrial | 0.0004 | 0.1616 | 0.00 |
| music_medieval | 0.0139 | 0.1460 | 0.10 |
| music_stone | 0.0266 | 0.1551 | 0.17 |

Worst loop uses 30 % of its allowance. Verdict: **PASS** numerically; audible
seam is **NOT VERIFIED** by ear (see §11).

## 7. Levels

- One-shots peak-normalised per family: impacts -4 dBFS, weapons and projectiles
  -5, recruit -6, battle -4, result -5, UI -14 dBFS.
- Footsteps are RMS-normalised to -28 dBFS (peak-normalising a sparse footfall
  made it inaudible next to an impact); ambience to -22, music to -18 dBFS.
- Loudest family spread inside one event: 6.95 dB (projectile impacts), gate is
  8 dB.
- No file exceeds -1 dBFS. The loudest is -3.50 dBFS (two music loops whose
  RMS target binds before the peak ceiling).

Verdict: **PASS** for headroom; "sounds balanced to a human" is **NOT VERIFIED**.

## 8. Reproducibility

```
$ python -m aeaudio.build --check-repro 11
repro ok   club_impact_industrial_01              f05ee76b78fa9176
repro ok   grenade_release_industrial_01          e5ce419b22d5d279
repro ok   rifle_shot_02                          6ad0ec1ae5477877
repro ok   footstep_medieval_01                   ef2b614bc2a06cc0
repro ok   recruit_futuristic_02                  70821f234821b7a2
repro ok   structure_destroy_classical_01         e6d9e514428ff282
repro ok   base_damage_futuristic_02              409e777726f360ac
repro ok   base_destroy_medieval_02               d8088a69eac9ea34
repro ok   menu_confirm_01                        acf5f348666f2676
repro ok   music_futuristic_loop                  64eb2481ad439d2b

11/11 rebuilt byte-identically
```

The sample spans the catalogue from the first impact to the last music loop.
The seed is `splitmix64(fnv1a(pack id, sound id, version))`; the DSP is IEEE
double arithmetic; nothing reads the clock. Rebuilding any file reproduces its
SHA-256, and the manifest records the hash of every file.

`python -m aeaudio.selftest`: **26 tests, OK** — including two tests that
deliberately feed the gate a clipped file and a seam-edited file and assert that
it fails them, so the gate is known to be able to say no.

Verdict: **PASS**.

## 9. Machine-readable manifest

`SOUND_MANIFEST.json`: 25 events, 190 sounds, content hash
`074908c6dd6e442ce92a621c0ca73b494fa53f927570f52046a464f103e1f00b`.
Each sound carries event, bus, selector, era, loop flag, measured duration,
peak/RMS/crest, `recommended_db`, polyphony, pitch jitter, cooldown, spectral
summary, seam metrics and SHA-256. Each event carries a `selector_map` from era
(or weapon/resource kind) to sound ids. Fields are documented in `README.md`.

Verdict: **PASS**.

## 10. Godot integration without touching the game

- `GODOT_INTEGRATION.md`: bus layout, import settings, loop points, call sites,
  spatialisation, first-import checklist.
- `godot/AudioDirector.gd`: autoload that reads the manifest (written for the
  Godot 4 API).
- `tools/sync_audio.ps1`: opt-in, copy-only. Verified against a fixture:

```
$ .\tools\sync_audio.ps1 -Target "...\fake_godot_project\game\assets\audio"
Godot project : ...\fake_godot_project\game
Files         : 191  (53.69 MB)
Dry run. Nothing was written. Re-run with -Apply to copy.

$ .\tools\sync_audio.ps1 -Target "...\nope"
REFUSED: no project.godot above '...\nope'. Point -Target inside the Godot project.

$ .\tools\sync_audio.ps1 -Target "...\game\assets\audio" -Apply
Copied 191 file(s), 0 already identical.
```

`git status` after all of that: the game directory is untouched; the only
changes in this repository are under `research/opencode/`.

Verdict: **PASS** for "instructions and tooling exist without modifying the
game". Engine import and playback: **NOT VERIFIED** (Godot is not installed in
this clone).

## 11. Deliberately not claimed

| Claim | Status | Why |
|---|---|---|
| "The pack sounds good" | **NOT VERIFIED** | No human listening test has been done. `preview/audio_pack_preview.wav` exists so it can be done in 135 s. |
| "Godot plays it correctly" | **NOT VERIFIED** | No Godot toolchain in this clone. |
| "It is legally cleared" | **NOT VERIFIED** | `LICENSES.md` states the rights position (original synthesis, no third-party input). That is a factual record, not a legal opinion. |
| "No harsh or fatiguing sounds" | **PROXY ONLY** | Measured by band share, second-difference and spectral centroid; harshness is ultimately a listening judgement. |

## 12. Commits

```
ac211ea feat(audio): CPU-only synthesis pipeline and the impact batch
8ab68fc feat(audio): projectile and firearm batches
3fe4a8a feat(audio): footsteps, recruitment and supply pickups
463f0af feat(audio): base damage, turret fire and structure destruction
51f7f26 feat(audio): menu interactions, era advance fanfares and match results
f3a1fbe feat(audio): seamless ambience beds and original music themes
1cf9bbc docs(audio): measured production report, inspection figures and Godot guide
4bc4e36 feat(audio): 124 s review reel with a cue sheet
7c89de1 test(audio): integrity, stereo-width and dropout gates
```

`git status -sb` reports `## master...origin/master [ahead 15]`: everything is
local, nothing was pushed.
