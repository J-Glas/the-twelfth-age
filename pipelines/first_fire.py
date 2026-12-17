#!/usr/bin/env python3
"""Compatibility entry point for the issue #169 deterministic score rebuild."""

from pathlib import Path

from regenerate_audio import TRACKS, render_track


def main() -> int:
    output = Path(__file__).resolve().parents[1] / "game" / "score"
    output.mkdir(parents=True, exist_ok=True)
    for row in TRACKS:
        name, (payload, metrics) = render_track(row)
        (output / f"{name}.wav").write_bytes(payload)
        print(f"PASS {name}.wav ({metrics['duration_s']:.2f}s, "
              f"peak {metrics['peak_dbfs']:.2f} dBFS)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
