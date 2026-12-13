"""Check the score masters without Godot or third-party audio libraries."""

import json
import wave
from array import array
from pathlib import Path
from sys import byteorder

ROOT = Path(__file__).resolve().parents[1]
GAME = ROOT / "game"


def main():
    score = json.loads((GAME / "data/music.json").read_text(encoding="utf-8"))
    ages = json.loads((GAME / "data/ages.json").read_text(encoding="utf-8"))
    licences = (ROOT / "docs/LICENSES.md").read_text(encoding="utf-8")
    assert len(score["progression"]) == 12
    tracks = {score["eras"][era["id"]] for era in ages["eras"]}
    assert len(tracks) == len(ages["eras"])
    endings = {score["victory"], score["defeat"]}
    tracks.update([score["menu"], *endings])
    assert len(tracks) == len(ages["eras"]) + 3
    for name in sorted(tracks.union(score["progression"])):
        path = GAME / "score" / f"{name}.wav"
        assert path.name in licences, path
        with wave.open(str(path)) as stream:
            assert stream.getnchannels() == stream.getsampwidth() == 2, path
            frames = stream.getnframes()
            samples = array("h", stream.readframes(frames))
            if byteorder == "big":
                samples.byteswap()
            assert len(samples) == frames * 2 and frames > stream.getframerate(), path
            assert 1000 < max(map(abs, samples)) < 32767, path
            for channel in (0, 1):
                first, last = samples[channel], samples[channel - 2]
                if name in endings:
                    assert first == last == 0, path
                else:
                    # Limit the jump across the loop to under a tenth of full scale.
                    assert abs(first - last) < 3000, path
            print(f"PASS {path.name} ({frames / stream.getframerate():.2f}s)")


if __name__ == "__main__":
    main()
