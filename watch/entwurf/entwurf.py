#!/usr/bin/env python3
"""Draw the watch face drafts as the Fenix 6 would show them: 260 × 260, round, its 64 colours.

    python3 entwurf.py      → entwurf-a.png to entwurf-e.png next to this file (needs rsvg-convert, Pillow)

All values are made up.
"""

from __future__ import annotations

import math
import subprocess
from pathlib import Path

from PIL import ImageFont

BLACK, WHITE, GREY, DARK, COBALT, ICE = "#000000", "#FFFFFF", "#AAAAAA", "#555555", "#0055FF", "#55AAFF"
MID = 130


def text(x: float, y: float, size: int, value: str, colour: str = WHITE, anchor: str = "middle", bold=False) -> str:
    weight = "bold" if bold else "500"
    return (
        f'<text x="{x}" y="{y}" font-family="Roboto Condensed" font-weight="{weight}" font-size="{size}" '
        f'fill="{colour}" text-anchor="{anchor}">{value}</text>'
    )


def arc(radius: float, start: float, sweep: float, colour: str, width: int) -> str:
    """Degrees clockwise from twelve o'clock."""
    a, b = (math.radians(d - 90) for d in (start, start + sweep))
    x1, y1, x2, y2 = (MID + radius * f(v) for v in (a, b) for f in (math.cos, math.sin))
    return (
        f'<path d="M{x1:.1f} {y1:.1f}A{radius} {radius} 0 {int(sweep > 180)} 1 {x2:.1f} {y2:.1f}" '
        f'fill="none" stroke="{colour}" stroke-width="{width}"/>'
    )


def sun(x: float, y: float, up: bool) -> str:
    tip = -5 if up else 5
    return (
        f'<path d="M{x - 6} {y}a6 6 0 0 1 12 0z" fill="{ICE}"/>'
        f'<path d="M{x - 4} {y - 11 - tip / 2}l4 {tip}l4 {-tip}" fill="none" stroke="{ICE}" stroke-width="2"/>'
    )


def heart(x: float, y: float) -> str:
    return f'<path d="M{x} {y + 6}l-7 -7a4 4 0 0 1 7 -5a4 4 0 0 1 7 5z" fill="{ICE}"/>'


def shoe(x: float, y: float) -> str:
    return f'<path d="M{x - 8} {y - 5}h5l4 5l7 2v4h-16z" fill="{ICE}"/>'


def draft_a() -> str:
    """The week as an arc around the edge, the session of the day under the time."""
    done = 0.62
    return "".join(
        [
            arc(124, 0, 359.9, DARK, 5),
            arc(124, 0, 360 * done, COBALT, 9),
            sun(66, 52, True), text(77, 53, 19, "7:42", anchor="start"),
            text(MID, 37, 20, "−3°", ICE, bold=True),
            text(171, 53, 19, "16:07", anchor="end"), sun(184, 52, False),
            text(MID, 81, 20, "Mo 21. Dez", GREY),
            text(MID, 148, 82, "18:42", bold=True),
            f'<rect x="28" y="160" width="204" height="34" rx="8" fill="{COBALT}"/>',
            text(MID, 184, 21, "Rad 3 × 10 min · 1:00", bold=True),
            heart(74, 210), text(86, 217, 20, "58", anchor="start"),
            shoe(134, 209), text(147, 217, 20, "8.240", anchor="start"),
            text(MID, 241, 18, "202 Tage", ICE),
        ]
    )  # fmt: skip


def draft_b() -> str:
    """Hours and minutes one above the other on the left, everything else as a column on the right."""
    rows = [(74, "Mo 21. Dez", GREY), (102, "−3°  ↓ 16:07", WHITE)]
    days = "".join(
        f'<rect x="{57 + i * 21}" y="{212 - h}" width="15" height="{h}" fill="{c}"/>'
        for i, (h, c) in enumerate(
            [(14, COBALT), (22, COBALT), (10, COBALT), (20, DARK), (4, DARK), (30, DARK), (16, DARK)]
        )
    )
    return "".join(
        [
            text(86, 104, 88, "18", bold=True), text(86, 175, 88, "42", ICE, bold=True),
            f'<rect x="138" y="40" width="3" height="136" fill="{COBALT}"/>',
            *[text(150, y, 19, v, c, "start") for y, v, c in rows],
            text(150, 131, 21, "Rad 3 × 10", WHITE, "start", True),
            text(150, 151, 18, "min · 1:00 h", ICE, "start"),
            heart(157, 169), text(170, 175, 19, "58", anchor="start"),
            days,
            text(MID, 236, 18, "202 Tage", ICE),
            shoe(108, 18), text(121, 27, 18, "8.240", GREY, "start"),
        ]
    )  # fmt: skip


def ticks(done: float) -> str:
    """Sixty fine marks around the edge, a longer one every five; the done part of the week in cobalt."""
    out = []
    for i in range(60):
        angle = math.radians(i * 6 - 90)
        inner, width = (115, 3) if i % 5 == 0 else (121, 2)
        (x1, y1), (x2, y2) = ((MID + r * math.cos(angle), MID + r * math.sin(angle)) for r in (inner, 128))
        colour = COBALT if i < 60 * done else DARK
        out.append(f'<path d="M{x1:.1f} {y1:.1f}L{x2:.1f} {y2:.1f}" stroke="{colour}" stroke-width="{width}"/>')
    return "".join(out)


def draft_c() -> str:
    """Plain: the marks, the time, two lines above and two below. The only colour is the week."""
    return "".join(
        [
            ticks(0.62),
            text(MID, 50, 18, "-3°  ·  16:07", GREY),
            text(MID, 80, 22, "Mo 21. Dez"),
            text(MID, 154, 84, "18:42", bold=True),
            text(MID, 186, 22, "Rad 3 × 10 min"),
            text(100, 214, 20, "58", GREY), text(153, 214, 20, "8.240", GREY),
            f'<rect x="{MID - 8}" y="201" width="1" height="14" fill="{GREY}"/>',
        ]
    )  # fmt: skip


def draft_d() -> str:
    """The same with small labelled fields, as sports watches have them."""
    fields = [(74, "PULS", "58"), (MID, "SCHRITTE", "8.240"), (186, "SONNE", "16:07")]
    return "".join(
        [
            ticks(0.62),
            text(MID, 52, 20, "Mo 21. Dez"),
            text(MID, 125, 84, "18:42", bold=True),
            text(MID, 153, 21, "Rad 3 × 10 min"),
            f'<rect x="38" y="164" width="184" height="1" fill="{DARK}"/>',
            *[text(x, 181, 13, label, GREY) for x, label, _ in fields],
            *[text(x, 203, 21, value) for x, _, value in fields],
            text(MID, 231, 18, "-3°", GREY),
        ]
    )  # fmt: skip


def curved(centre: float, size: int, parts: list[tuple[str, str]], radius: float = 113) -> str:
    """Text along the edge, letter by letter, around an angle clockwise from twelve; upright below too."""
    font = ImageFont.truetype("/usr/share/fonts/TTF/RobotoCondensed-Medium.ttf", 100)
    letters = [(c, colour, font.getlength(c) * size / 100 + 0.8) for value, colour in parts for c in value]
    below = 90 < centre % 360 < 270
    # The middle of the letters runs on the same circle above and below
    base = radius + size * 0.36 if below else radius - size * 0.36
    turn = -1 if below else 1
    at = centre - turn * math.degrees(sum(w for *_, w in letters) / radius) / 2
    out = []
    for c, colour, width in letters:
        step = math.degrees(width / radius)
        angle = at + turn * step / 2
        x, y = MID + base * math.sin(math.radians(angle)), MID - base * math.cos(math.radians(angle))
        out.append(f'<g transform="translate({x:.1f} {y:.1f}) rotate({angle + (180 if below else 0):.1f})">')
        out.append(text(0, 0, size, c, colour) + "</g>")
        at += turn * step
    return "".join(out)


def draft_e() -> str:
    """After the watch's own face: the time in the middle, short fields along the edge, small marks between."""
    fields = [
        (0, [("MO 21. DEZ", WHITE)]),
        (60, [("JETZT ", GREY), ("-3°", WHITE)]),
        (120, [("SONNE ", GREY), ("16:07", WHITE)]),
        (180, [("NOCH ", GREY), ("202 T", WHITE)]),
        (240, [("SCHR ", GREY), ("8240", WHITE)]),
        (300, [("PULS ", GREY), ("58", WHITE)]),
    ]
    marks = "".join(
        f'<rect x="{MID - 1.5}" y="7" width="3" height="10" fill="{COBALT}" transform="rotate({a} {MID} {MID})"/>'
        for a in range(30, 360, 60)
    )
    return "".join(
        [
            marks,
            *[curved(a, 19, parts) for a, parts in fields],
            text(MID, 146, 80, "18:42", bold=True),
            text(MID, 176, 20, "Rad 3 × 10 min"),
            f'<rect x="85" y="187" width="90" height="2" fill="{DARK}"/>',
            f'<rect x="85" y="187" width="56" height="2" fill="{COBALT}"/>',
        ]
    )  # fmt: skip


def main() -> None:
    here = Path(__file__).parent
    for name, body in (("a", draft_a()), ("b", draft_b()), ("c", draft_c()), ("d", draft_d()), ("e", draft_e())):
        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-10 -10 280 280" width="560" height="560">'
            f'<circle cx="{MID}" cy="{MID}" r="138" fill="#777777"/><circle cx="{MID}" cy="{MID}" r="130" fill="{BLACK}"/>'
            f"{body}</svg>"
        )
        out = here / f"entwurf-{name}.png"
        subprocess.run(["rsvg-convert", "-o", str(out)], input=svg.encode(), check=True)
        print(out)


if __name__ == "__main__":
    main()
