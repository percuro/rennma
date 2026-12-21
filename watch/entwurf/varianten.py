#!/usr/bin/env python3
"""Layout I in other typefaces and colours, as the Fenix 6 shows them: its pixels, its 64 colours.

    python3 varianten.py      → schriften.png, farben.png (needs rsvg-convert, Pillow)

Typefaces (all SIL Open Font License) are read from ~/.cache/rennma/fonts; their source is
github.com/google/fonts. All values are made up.
"""

from __future__ import annotations

import io
import os
import re
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from entwurf import BLACK, COBALT, GREY, ICE, MID, WHITE
from kranz import draft_i

FONTS = Path.home() / ".cache/rennma/fonts"
ROBOTO = "/usr/share/fonts/TTF/RobotoCondensed-Medium.ttf"

# name: family, file and weight of the time, file and weight of the text
TYPES = {
    "1 Eigene Ziffern": None,
    "2 Barlow Condensed": ("Barlow Condensed", "BarlowCondensed-SemiBold.ttf", 600, "BarlowCondensed-Medium.ttf", 500),
    "3 Saira Condensed": ("Saira Condensed", "SairaCondensed-SemiBold.ttf", 600, "SairaCondensed-Medium.ttf", 500),
    "4 Oswald": ("Oswald", "Oswald.ttf", 600, "Oswald.ttf", 400),
}
# name: ground, writing, quiet, done, today
COLOURS = {
    "A Kobalt": (BLACK, WHITE, GREY, COBALT, ICE),
    "B Alpenglühen": (BLACK, WHITE, GREY, "#FF5500", "#FFAA00"),
    "C Gletscher": (BLACK, WHITE, GREY, "#00AAAA", "#AAFFFF"),
    "D Wald": (BLACK, WHITE, GREY, "#00AA55", "#AAFF55"),
    "E Nur heute": (BLACK, WHITE, GREY, GREY, "#FFAA00"),
    "F Kalk": (WHITE, BLACK, "#555555", COBALT, "#0000AA"),
}


def height(file: str, weight: int, letter: str) -> float:
    """Height of a letter for a font size of 1."""
    font = ImageFont.truetype(file, 1000)
    if weight and file.endswith("Oswald.ttf"):
        font.set_variation_by_axes([weight])
    box = font.getbbox(letter)
    return (box[3] - box[1]) / 1000


def typeface(choice: tuple | None) -> dict:
    """The two drawing functions draft_i takes, at the same heights as in Roboto and our own digits."""
    if choice is None:
        return {}
    family, bold_file, bold, file, medium = choice
    bold_file, file = str(FONTS / bold_file), str(FONTS / file)
    digit, capital = height(bold_file, bold, "1"), height(file, medium, "H")
    wide = ImageFont.truetype(bold_file, 1000)

    def put(x, y, size, value, colour, anchor, weight):
        return (
            f'<text x="{x}" y="{y:.1f}" font-family="{family}" font-weight="{weight}" font-size="{size:.2f}" '
            f'fill="{colour}" text-anchor="{anchor}">{value}</text>'
        )

    def digits(value, x, y, tall):
        top, size = y - tall / 2, tall / digit
        if tall > 60:  # the hour must leave room for the days on its left
            size = min(size, 110 / (wide.getlength("00") / 1000))
        return put(x, top + size * digit, size, value, WHITE, "middle", bold)

    def write(x, y, size, value, colour=WHITE, anchor="middle"):
        return put(x, y, size * height(ROBOTO, 0, "H") / capital, value, colour, anchor, medium)

    return {"digits": digits, "write": write}


def shot(body: str, colours: tuple) -> Image.Image:
    """The face in the pixels and colours of the watch, doubled, on the grey of its case."""
    table = dict(zip((BLACK, WHITE, GREY, COBALT, ICE), colours, strict=True))
    body = re.sub("|".join(table), lambda m: table[m.group()], body)
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 260 260" width="260" height="260">'
        f'<rect width="260" height="260" fill="{colours[0]}"/>{body}</svg>'
    )
    conf = FONTS / "fonts.conf"
    conf.write_text(
        '<?xml version="1.0"?><fontconfig><include>/etc/fonts/fonts.conf</include>' f"<dir>{FONTS}</dir></fontconfig>"
    )
    png = subprocess.run(
        ["rsvg-convert"], input=svg.encode(), check=True, capture_output=True, env=os.environ | {"FONTCONFIG_FILE": str(conf)}
    ).stdout
    face = Image.open(io.BytesIO(png)).convert("RGB").point(lambda v: round(v / 85) * 85)
    mask = Image.new("L", (260, 260), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, 259, 259), fill=255)
    out = Image.new("RGB", (280, 300), "#777777")
    out.paste(face, (10, 30), mask)
    return out.resize((560, 600), Image.Resampling.NEAREST)


def sheet(name: str, shots: dict[str, Image.Image], across: int) -> None:
    rows = -(-len(shots) // across)
    out = Image.new("RGB", (560 * across, 600 * rows), "#777777")
    for i, (title, image) in enumerate(shots.items()):
        ImageDraw.Draw(image).text((MID * 2 + 20, 28), title, font=ImageFont.truetype(ROBOTO, 30), fill="white", anchor="mm")
        out.paste(image, (i % across * 560, i // across * 600))
    out.save(Path(__file__).parent / name)


def main() -> None:
    sheet("schriften.png", {n: shot(draft_i(**typeface(t)), COLOURS["A Kobalt"]) for n, t in TYPES.items()}, 2)
    body = draft_i(**typeface(TYPES["3 Saira Condensed"]))
    sheet("farben.png", {n: shot(body, c) for n, c in COLOURS.items()}, 3)


if __name__ == "__main__":
    main()
