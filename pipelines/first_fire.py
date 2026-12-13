#!/usr/bin/env python3
"""Compatibility entry point for the issue #169 deterministic score rebuild."""

from pathlib import Path

from regenerate_audio import TRACKS, render_music


def main() -> int:
    output = Path(__file__).resolve().parents[1] / "game" / "score"
    output.mkdir(parents=True, exist_ok=True)
    for name, bpm, level, bars, ending in TRACKS:
        payload, metrics = render_music(name, bpm, level, bars, ending)
        (output / f"{name}.wav").write_bytes(payload)
        print(f"PASS {name}.wav ({metrics['duration_s']:.2f}s, "
              f"peak {metrics['peak_dbfs']:.2f} dBFS)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
