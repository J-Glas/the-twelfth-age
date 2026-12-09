# Phase 05 generation benchmarks

Every number here was recorded while the work ran: one GPU job at a time, VRAM and
temperature sampled once a second from `nvidia-smi`. The seconds are the wall time
ComfyUI reported for the job that produced the file.

| kind | asset | pixels | seconds | VRAM peak (MB) | GPU peak (C) |
|---|---|---:|---:|---:|---:|
| backdrops | stone_001 | 1536x768 | 1.0 | 4181 | 45 |
| backdrops | classical_001 | 1536x768 | 7.1 | 7508 | 58 |
| backdrops | medieval_001 | 1536x768 | 7.1 | 7253 | 60 |
| backdrops | industrial_001 | 1536x768 | 7.0 | 7401 | 62 |
| backdrops | futuristic_001 | 1536x768 | 7.0 | 7586 | 62 |
| ground | stone_001 | 1024x1024 | 7.0 | 7517 | 62 |
| ground | classical_001 | 1024x1024 | 7.1 | 7336 | 61 |
| ground | medieval_001 | 1024x1024 | 6.2 | 7398 | 62 |
| ground | industrial_001 | 1024x1024 | 6.0 | 7297 | 62 |
| ground | futuristic_001 | 1024x1024 | 6.2 | 7304 | 64 |
| keyart | keyart_001 | 1536x864 | 9.1 | 7499 | 61 |

**Environment takes:** 11 images, 70.8 s of GPU time, peak VRAM
7586 MB of 8192 MB, peak GPU temperature 64 C. Model FLUX.2 Klein 4B
fp8, 4 steps, CFG 1.0, on an RTX 4060 Ti 8 GB. Nothing was generated twice: a take
that already existed was skipped.

**Read one row honestly:** `backdrops/stone_001` shows 1.0 s because ComfyUI served it
from its execution cache in the run that wrote the manifest (the same prompt and seed
had just been used). It is a cache hit, not a generation. A cold 1536x768 take measured
7.0-7.1 s on this card, which is what the other four backdrops show.

## Structures

Sprite Forge's `sprite` profile adds BiRefNet cutout, defringe, crop and centring to the
same graph: two candidates at 1024x1024 per building, best take kept.

| building | wall time (s) | VRAM peak (MB) |
|---|---:|---:|
| base_stone | 22.0 | 7655 |
| base_classical | 16.0 | 7500 |
| base_medieval | 20.0 | 7657 |
| base_industrial | 26.0 | 7631 |
| base_futuristic | 17.9 | 7633 |
| turret_stone | 25.9 | 7631 |
| turret_classical | 15.9 | 7624 |
| turret_medieval | 22.0 | 7642 |
| turret_industrial | 26.1 | 7623 |
| turret_futuristic | 29.9 | 7597 |

**Structure totals:** 10 buildings, 221.7 s, mean 22.2 s each.

## Prepared output

- backdrops: 5 at 1280x720, darkened
  below the ground line at y=580 for readability
- ground bands: 5, mirror-halved so the seam is zero
  rather than small
- structures: 10, fitted to the footprint their era declares
- key art: 1

**Total GPU time for the whole visual pass: 292.5 s** (4.9 minutes) for 21 assets.
