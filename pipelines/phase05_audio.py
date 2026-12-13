#!/usr/bin/env python3
"""Compatibility entry point for the issue #169 fallback cue rebuild."""

from regenerate_audio import regenerate_legacy


def main() -> int:
    return regenerate_legacy()


if __name__ == "__main__":
    raise SystemExit(main())
