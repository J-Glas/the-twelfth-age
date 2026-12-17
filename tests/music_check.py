"""Check the twelve-era score, seamless loops and owner listening previews."""

import hashlib
import json
import wave
from array import array
from pathlib import Path
from sys import byteorder

ROOT = Path(__file__).resolve().parents[1]
GAME = ROOT / "game"
REVIEW = ROOT / "assets/audio_review"


def samples(path: Path) -> tuple[array, int, int, int]:
    with wave.open(str(path), "rb") as stream:
        channels = stream.getnchannels()
        width = stream.getsampwidth()
        rate = stream.getframerate()
        pcm = array("h", stream.readframes(stream.getnframes()))
    if byteorder == "big":
        pcm.byteswap()
    return pcm, channels, width, rate


def main():
    score = json.loads((GAME / "data/music.json").read_text(encoding="utf-8"))
    ages = json.loads((GAME / "data/ages.json").read_text(encoding="utf-8"))
    report = json.loads((REVIEW / "report.json").read_text(encoding="utf-8"))
    licences = (ROOT / "docs/LICENSES.md").read_text(encoding="utf-8")
    readme = (REVIEW / "README.txt").read_text(encoding="utf-8")
    era_ids = [era["id"] for era in ages["eras"]]
    assert len(era_ids) == 12
    assert set(score["eras"]) == set(era_ids), "music.json era keys must match ages.json"
    track_names = [score["eras"][era] for era in era_ids]
    assert len(set(track_names)) == 12, "every era must resolve to a distinct track"
    assert score["progression"] == track_names, "progression must follow the era ladder"
    assert report["status"] == "PENDING_OWNER_APPROVAL"
    assert "PENDING OWNER APPROVAL" in readme

    hashes = set()
    preview_hashes = set()
    bpms = []
    for era, name in zip(era_ids, track_names):
        path = GAME / "score" / f"{name}.wav"
        assert path.is_file(), path
        assert path.name in licences, path
        pcm, channels, width, rate = samples(path)
        assert (channels, width, rate) == (2, 2, 44100), path
        assert len(pcm) == (len(pcm) // channels) * channels and len(pcm) > rate * 20 * channels, path
        assert 1000 < max(map(abs, pcm)) < 32767, path
        for channel in (0, 1):
            assert abs(pcm[channel] - pcm[-channels + channel]) < 3000, (path, channel)
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        assert digest not in hashes, f"duplicate era master: {name}"
        hashes.add(digest)

        row = report["score"][name]
        assert row["listening_kind"] == "preview", name
        bpms.append(row["bpm"])
        assert row["seam_jump"] < 0.02, name
        preview = REVIEW / "eras" / f"{era}_preview.wav"
        assert row["listening_file"] == f"assets/audio_review/eras/{era}_preview.wav", name
        assert preview.is_file(), preview
        assert f"assets/audio_review/eras/{era}_preview.wav" in readme, preview
        preview_pcm, preview_channels, preview_width, preview_rate = samples(preview)
        assert (preview_channels, preview_width, preview_rate) == (2, 2, 44100), preview
        assert abs(len(preview_pcm) / preview_channels / preview_rate - 30.0) < 0.01, preview
        assert 1000 < max(map(abs, preview_pcm)) < 32767, preview
        preview_digest = hashlib.sha256(preview.read_bytes()).hexdigest()
        assert preview_digest not in preview_hashes, f"duplicate era preview: {era}"
        preview_hashes.add(preview_digest)
        print(f"PASS {era}: {name}.wav + 30s preview")

    assert bpms == sorted(bpms) and len(set(bpms)) == 12, "tempo must rise every era"

    endings = {score["victory"], score["defeat"]}
    assert len({score["menu"], *endings}) == 3
    for name in [score["menu"], *endings]:
        path = GAME / "score" / f"{name}.wav"
        assert path.is_file() and path.name in licences, path
        pcm, channels, width, rate = samples(path)
        assert (channels, width, rate) == (2, 2, 44100), path
        assert 1000 < max(map(abs, pcm)) < 32767, path
        if name in endings:
            assert pcm[0] == pcm[-channels] == 0, path
        else:
            for channel in (0, 1):
                assert abs(pcm[channel] - pcm[-channels + channel]) < 3000, (path, channel)
        print(f"PASS {path.name} ({len(pcm) / channels / rate:.2f}s)")

    assert all(report["checks"].values()), report["checks"]
    print("PASS 12 eras -> 12 distinct seamless masters and 12 listening previews")


if __name__ == "__main__":
    main()
