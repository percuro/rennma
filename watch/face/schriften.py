#!/usr/bin/env python3
"""Turn the typeface of the watch face into the bitmap fonts Connect IQ needs (.fnt and .png).

    python3 schriften.py      → resources/fonts/ (needs Pillow)

Source: Saira Condensed, github.com/google/fonts, SIL Open Font License, read from ~/.cache/rennma/fonts.
"Saira" is a reserved name, so the results are called something else; the licence lies next to them.
"""

from __future__ import annotations

import shutil
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

SOURCE = Path.home() / ".cache/rennma/fonts"
TARGET = Path(__file__).parent / "resources/fonts"
DIGITS = "0123456789"
LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyzÄÖÜäöüß" + DIGITS + " .,:;+-−×·/()'°%?!"
# name: file, characters, which character has which height in pixels
FONTS = {
    "hour": ("SairaCondensed-SemiBold.ttf", DIGITS, "1", 80.4),
    "minute": ("SairaCondensed-SemiBold.ttf", DIGITS, "1", 36),
    "text": ("SairaCondensed-Medium.ttf", LETTERS, "H", 15.6),
    "small": ("SairaCondensed-Medium.ttf", LETTERS, "H", 12.8),
}


def make(name: str, file: str, characters: str, letter: str, height: float) -> None:
    box = ImageFont.truetype(SOURCE / file, 1000).getbbox(letter)
    size = 1000 * height / (box[3] - box[1])
    font = ImageFont.truetype(SOURCE / file, size)
    glyphs = []
    for c in characters:
        left, top, right, bottom = font.getbbox(c, anchor="ls")
        glyphs.append((c, int(left // 1), int(top // 1), int(-(-right // 1)), int(-(-bottom // 1))))
    base = max(-top for _, _, top, *_ in glyphs)
    line = base + max(bottom for *_, bottom in glyphs)
    width, x, y, row, places = 256, 1, 1, 0, []
    for _, left, top, right, bottom in glyphs:
        w, h = right - left, bottom - top
        if x + w + 1 > width:
            x, y, row = 1, y + row + 1, 0
        places.append((x, y))
        x, row = x + w + 1, max(row, h)
    page = Image.new("L", (width, y + row + 1), 0)
    draw = ImageDraw.Draw(page)
    rows = []
    for (c, left, top, right, bottom), (px, py) in zip(glyphs, places, strict=True):
        if c != " ":
            draw.text((px - left, py - top), c, font=font, fill=255, anchor="ls")
        rows.append(
            f"char id={ord(c)} x={px} y={py} width={right - left} height={bottom - top} xoffset={left} "
            f"yoffset={base + top} xadvance={round(font.getlength(c))} page=0 chnl=15"
        )
    page.save(TARGET / f"{name}.png")
    head = [
        f'info face="{name}" size={round(size)} bold=0 italic=0 charset="" unicode=1 stretchH=100 smooth=1 aa=1 '
        "padding=0,0,0,0 spacing=1,1 outline=0",
        f"common lineHeight={line} base={base} scaleW={width} scaleH={page.height} pages=1 packed=0 "
        "alphaChnl=0 redChnl=4 greenChnl=4 blueChnl=4",
        f'page id=0 file="{name}.png"',
        f"chars count={len(rows)}",
    ]
    (TARGET / f"{name}.fnt").write_text("\n".join(head + rows) + "\n")
    print(name, f"{page.width} × {page.height}, etwa {page.width * page.height // 2 // 1024 + 1} KB auf der Uhr")


if __name__ == "__main__":
    TARGET.mkdir(parents=True, exist_ok=True)
    for name, choice in FONTS.items():
        make(name, *choice)
    shutil.copy(SOURCE / "OFL-sairacondensed.txt", TARGET / "OFL.txt")
