"""Static art review composites, using ArtLibrary's plate fallbacks at camera home."""

from PIL import Image, ImageDraw

from generate_bgfx import DATA, FIELD, OUT, ROOT

PREVIEW = ROOT / "preview"
BORROW = {"world_war": "industrial", "cyberpunk": "futuristic", "cosmic_age": "futuristic"}
CENTERS = {
    "cyberpunk": [(0, 0), (557, 188), (925, 305)],
    "orbital": [(610, 202), (964, 220), (360, 115)],
    "cosmic_age": [(710, 230), (331, 236), (942, 140)],
    "arcane_empire": [(365, 260), (707, 313), (1040, 268)],
    "world_war": [(680, 177)],
    "mythic_dawn": [(635, 147)],
}


def main():
    PREVIEW.mkdir(exist_ok=True)
    contact = Image.new("RGB", (1152, 4 * 418), "#121120")
    draw = ImageDraw.Draw(contact)
    index = 0
    for era, effects in DATA.items():
        art = BORROW.get(era, era)
        scene = Image.open(FIELD / f"field_{art}.png").convert("RGBA")
        for j, (key, spec) in enumerate(effects.items()):
            strip = Image.open(OUT / spec["file"])
            s = spec["size"]
            i = spec["frames"] // 2 - 1
            tile = strip.crop((i * s, 0, (i + 1) * s, s))
            x, y = index % 3 * 384, index // 3 * 418
            thumb = tile.copy()
            thumb.thumbnail((384, 384), Image.Resampling.NEAREST)
            contact.paste(
                thumb, (x + (384 - thumb.width) // 2, y + (384 - thumb.height) // 2), thumb
            )
            draw.text((x + 15, y + 390), f"{era} / {key}", fill="#d8d6ed", font_size=16)
            index += 1
            tile.putalpha(tile.getchannel("A").point(lambda a: round(a * spec["alpha"])))
            if spec.get("tile"):
                for left in range(0, 1280, s):
                    scene.alpha_composite(tile, (left, 0))
                    scene.alpha_composite(tile.crop((0, 0, s, 580 - s)), (left, s))
            else:
                for x, y in CENTERS[era] if key == "runes" else [CENTERS[era][j]]:
                    scene.alpha_composite(tile, (x - s // 2, y - s // 2))
        mid = Image.open(FIELD / f"mid_{art}.png").convert("RGBA")
        scene.alpha_composite(mid.transpose(Image.Transpose.FLIP_LEFT_RIGHT), (-845, 340))
        scene.alpha_composite(mid, (435, 340))
        ground = Image.open(FIELD / f"ground_{art}.png").convert("RGBA")
        for x in range(-256, 1280, 512):
            scene.alpha_composite(ground, (x, 552))
        scene.convert("RGB").quantize(96, dither=Image.Dither.NONE).save(
            PREVIEW / f"bgfx_{era}.png", optimize=True
        )
    contact.save(PREVIEW / "bgfx_contact_sheet.png", optimize=True)


if __name__ == "__main__":
    main()
