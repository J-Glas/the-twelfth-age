"""Build the ages 7-12 crunch contact sheet, animation GIF and size-delta report."""

import json
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
DATA = json.loads((ROOT / "game/data/ambient.json").read_text(encoding="utf-8"))
OUT = ROOT / "game/assets/battlefield/ambient"
CRUNCH = ROOT / "docs/crunch"
BASELINE = CRUNCH / "bgfx_baseline_hashes.json"
SCOPED_ERAS = ("world_war", "modern_age", "near_future", "cyberpunk", "orbital", "cosmic_age")
BACKGROUND = "#121120"
LABEL = "#d8d6ed"


def rows():
    return [
        (era, key, spec)
        for era in SCOPED_ERAS
        for key, spec in DATA[era].items()
    ]


def sheet_frame(spec: dict, index: int) -> Image.Image:
    sheet = Image.open(OUT / spec["file"]).convert("RGBA")
    size = int(spec["size"])
    return sheet.crop((index * size, 0, (index + 1) * size, size))


def fit(tile: Image.Image, box: int) -> Image.Image:
    fitted = tile.copy()
    fitted.thumbnail((box, box), Image.Resampling.NEAREST)
    return fitted


def representative_index(spec: dict) -> int:
    frames = int(spec["frames"])
    if spec["file"] == "bgfx_orbital_orbital_laser_sheet.png":
        return 4
    return min(frames - 2, max(1, frames // 2))


def contact_sheet(path: Path) -> None:
    cell_w, cell_h, box = 256, 276, 224
    entries = rows()
    sheet = Image.new("RGB", (cell_w * 4, cell_h * ((len(entries) + 3) // 4)), BACKGROUND)
    draw = ImageDraw.Draw(sheet)
    for index, (era, key, spec) in enumerate(entries):
        tile = fit(sheet_frame(spec, representative_index(spec)), box)
        x, y = index % 4 * cell_w, index // 4 * cell_h
        sheet.paste(tile, (x + (cell_w - tile.width) // 2, y + 8 + (box - tile.height) // 2), tile)
        draw.text((x + 12, y + box + 18), f"{era} / {key}", fill=LABEL)
        draw.text((x + 12, y + box + 34), f"frame {representative_index(spec) + 1}/{spec['frames']}", fill="#8f8aa8")
    sheet.save(path, optimize=True)


def animation_gif(path: Path) -> None:
    entries = rows()
    cell_w, cell_h, box, label_h = 160, 176, 142, 18
    frame_count = 12
    output_size = (cell_w * 4, cell_h * 4)
    frames = []
    for step in range(frame_count):
        canvas = Image.new("RGB", output_size, BACKGROUND)
        draw = ImageDraw.Draw(canvas)
        for index, (era, key, spec) in enumerate(entries):
            total = int(spec["frames"])
            if int(spec["copies"]):
                frame_index = step % total
            else:
                frame_index = round(step * (total - 1) / (frame_count - 1))
            tile = fit(sheet_frame(spec, frame_index), box)
            x, y = index % 4 * cell_w, index // 4 * cell_h
            canvas.paste(tile, (x + (cell_w - tile.width) // 2, y + 3 + (box - tile.height) // 2), tile)
            draw.text((x + 7, y + box + 8), f"{era}/{key}", fill=LABEL)
        frames.append(canvas.quantize(256, dither=Image.Dither.NONE))
    frames[0].save(
        path,
        save_all=True,
        append_images=frames[1:],
        duration=90,
        loop=0,
        optimize=True,
        disposal=1,
    )


def size_report(json_path: Path, markdown_path: Path) -> dict:
    baseline = json.loads(BASELINE.read_text(encoding="utf-8"))
    rows_out = []
    for era, key, spec in rows():
        path = OUT / spec["file"]
        before = int(baseline[spec["file"]]["bytes"])
        after = path.stat().st_size
        rows_out.append(
            {
                "era": era,
                "key": key,
                "file": spec["file"],
                "before_bytes": before,
                "after_bytes": after,
                "delta_bytes": after - before,
            }
        )
    totals = {
        "before_bytes": sum(row["before_bytes"] for row in rows_out),
        "after_bytes": sum(row["after_bytes"] for row in rows_out),
    }
    totals["delta_bytes"] = totals["after_bytes"] - totals["before_bytes"]
    payload = {"scoped_eras": list(SCOPED_ERAS), "totals": totals, "sheets": rows_out}
    json_path.write_text(json.dumps(payload, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    lines = [
        "# Ages 7-12 ambient detail/animation crunch evidence",
        "",
        "Order in both evidence images: world_war, modern_age, near_future, cyberpunk, orbital, cosmic_age; effects follow `game/data/ambient.json` within each era.",
        "",
        "- Contact sheet: `bgfx_ages7-12_contact_sheet.png`",
        "- Animation GIF: `bgfx_ages7-12_animation.gif`",
        "- Machine-readable size delta: `bgfx_ages7-12_size_delta.json`",
        "",
        "| Sheet | Before bytes | After bytes | Delta |",
        "|---|---:|---:|---:|",
    ]
    for row in rows_out:
        lines.append(
            f"| `{row['era']}/{row['key']}` | {row['before_bytes']} | {row['after_bytes']} | {row['delta_bytes']:+d} |"
        )
    lines.extend(
        [
            f"| **Total** | **{totals['before_bytes']}** | **{totals['after_bytes']}** | **{totals['delta_bytes']:+d}** |",
            "",
            "Ages 1-6 are guarded bit-exactly by `tests/test_bgfx_crunch_detail.py` against `bgfx_baseline_hashes.json`.",
            "",
        ]
    )
    markdown_path.write_text("\n".join(lines), encoding="utf-8")
    return payload


def main():
    CRUNCH.mkdir(parents=True, exist_ok=True)
    contact_sheet(CRUNCH / "bgfx_ages7-12_contact_sheet.png")
    animation_gif(CRUNCH / "bgfx_ages7-12_animation.gif")
    payload = size_report(
        CRUNCH / "bgfx_ages7-12_size_delta.json",
        CRUNCH / "bgfx_ages7-12_report.md",
    )
    print(json.dumps(payload["totals"], sort_keys=True))


if __name__ == "__main__":
    main()
