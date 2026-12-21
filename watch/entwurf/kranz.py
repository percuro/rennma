#!/usr/bin/env python3
"""Drafts F to I: the time as on the Fenix 6X (large hour, small minutes), rings of our own.

    python3 kranz.py      → entwurf-f.png to entwurf-i.png (needs rsvg-convert, Pillow)

The digits are drawn here, not taken from Garmin's font. All values are made up.
"""

from __future__ import annotations

import math
import subprocess
from pathlib import Path

from entwurf import (
    BLACK,
    COBALT,
    DARK,
    GREY,
    ICE,
    MID,
    WHITE,
    arc,
    curved,
    heart,
    shoe,
    sun,
    text,
)

# Where the date breaks the ring, in degrees clockwise from twelve
GAP = (49, 69)

# Each digit in a box of 40 × 72, as the middle line of a stroke 13 wide; "1" is an outline
_SIX = (
    "M33.5 19V15.5a9 9 0 0 0-9-9H15.5a9 9 0 0 0-9 9V56.5a9 9 0 0 0 9 9H24.5a9 9 0 0 0 9-9V40"
    "a9 9 0 0 0-9-9H6.5"
)
DIGITS = {
    "0": "M15.5 6.5H24.5a9 9 0 0 1 9 9V56.5a9 9 0 0 1-9 9H15.5a9 9 0 0 1-9-9V15.5a9 9 0 0 1 9-9z",
    "1": "M20 0H33V72H20V16L8 24V9z",
    "2": "M6.5 21V15.5a9 9 0 0 1 9-9H24.5a9 9 0 0 1 9 9V24C33.5 38 6.5 44 6.5 60V65.5H40",
    "3": "M6.5 19V15.5a9 9 0 0 1 9-9H24.5a9 9 0 0 1 9 9V26a9 9 0 0 1-9 9H14M24.5 35a9 9 0 0 1 9 9V56.5"
    "a9 9 0 0 1-9 9H15.5a9 9 0 0 1-9-9V53",
    "4": "M18 0L6.5 44V51H40M28 28V72",
    "5": "M37 6.5H6.5V32H24.5a9 9 0 0 1 9 9V56.5a9 9 0 0 1-9 9H15.5a9 9 0 0 1-9-9V53",
    "6": _SIX,
    "7": "M2 6.5H33.5V14L17 72",
    "8": "M15.5 6.5H24.5a9 9 0 0 1 9 9V26a9 9 0 0 1-9 9H15.5a9 9 0 0 1-9-9V15.5a9 9 0 0 1 9-9z"
    "M15.5 35H24.5a9 9 0 0 1 9 9V56.5a9 9 0 0 1-9 9H15.5a9 9 0 0 1-9-9V44a9 9 0 0 1 9-9z",
    "9": _SIX,
}


def number(value: str, x: float, y: float, height: float) -> str:
    """Two digits around a middle."""
    k = height / 72
    left = x - (40 * len(value) + 8 * (len(value) - 1)) * k / 2
    out = []
    for i, c in enumerate(value):
        look = f'fill="{WHITE}"' if c == "1" else f'fill="none" stroke="{WHITE}" stroke-width="13"'
        turn = ' transform="rotate(180 20 36)"' if c == "9" else ""
        place = f"translate({left + i * 48 * k:.1f} {y - height / 2:.1f}) scale({k:.3f})"
        out.append(f'<g transform="{place}"><path d="{DIGITS[c]}" {look}{turn}/></g>')
    return "".join(out)


def time(hour: str, minute: str, date: str, y: float = 122) -> str:
    """The hour, its lower left hatched; the minutes level with its top, the date above breaking the ring."""
    top, bottom, left, right = y - 38, y + 38, MID - 48, MID + 48
    stripes = "".join(
        f'<path d="M{left} {top + n}L{right} {top + n + (right - left)}" stroke="{BLACK}" stroke-width="2"/>'
        for n in range(-6, 90, 6)
    )
    return "".join(
        [
            number(hour, MID, y, 74),
            f'<clipPath id="c"><rect x="{left}" y="{top}" width="{right - left}" height="{bottom - top}"/></clipPath>',
            f'<g clip-path="url(#c)">{stripes}</g>',
            text(214, top - 9, 18, date),
            f'<rect x="192" y="{top - 5}" width="44" height="2" fill="{COBALT}"/>',
            number(minute, 214, y - 37 + 17, 34),
        ]
    )


def week_ring(radius: float, width: int) -> str:
    """Seven pieces, Monday first after twelve: done cobalt, today light, to come grey, a rest day thin."""
    days = ["done", "done", "rest", "today", "plan", "plan", "plan"]
    look = {"done": (COBALT, width), "today": (ICE, width), "plan": (DARK, width), "rest": (DARK, 2)}
    out = []
    for i, day in enumerate(days):
        start, end = i * 360 / 7 + 2.5, (i + 1) * 360 / 7 - 2.5
        if GAP[0] < end and start < GAP[1]:  # Tuesday starts after the date
            start = GAP[1]
        out.append(arc(radius, start, end - start, *look[day]))
    return "".join(out)


def lines(top: str) -> str:
    """The values as straight text within a ring."""
    return "".join(
        [
            text(MID, 54, 18, top, GREY),
            text(MID, 189, 21, "Rad 3 × 10 min"),
            heart(84, 207), text(95, 214, 18, "58", GREY, "start"),
            shoe(133, 206), text(146, 214, 18, "8240", GREY, "start"),
            text(MID, 237, 16, "202 Tage", GREY),
        ]
    )  # fmt: skip


def draft_f() -> str:
    """The ring is the training week."""
    return week_ring(124, 8) + time("18", "42", "DO 24") + lines("-3°  ·  16:07")


def draft_g() -> str:
    """The ring is the day: 24 hours, noon on top, the hours with sun light, now in cobalt."""
    out = []
    for i in range(96):
        hour = i / 4
        if GAP[0] < (hour * 15 + 180) % 360 < GAP[1]:
            continue
        angle = math.radians(hour * 15 + 90)
        inner = 113 if i % 24 == 0 else 117 if i % 4 == 0 else 121
        (x1, y1), (x2, y2) = ((MID + r * math.cos(angle), MID + r * math.sin(angle)) for r in (inner, 128))
        colour = WHITE if 7.7 <= hour <= 16.1 else DARK
        out.append(f'<path d="M{x1:.1f} {y1:.1f}L{x2:.1f} {y2:.1f}" stroke="{colour}" stroke-width="2"/>')
    now = 18.7 * 15 + 180
    out.append(f'<path d="M{MID} 21L{MID - 7} 3H{MID + 7}z" fill="{COBALT}" transform="rotate({now} {MID} {MID})"/>')
    return "".join(out) + time("18", "42", "DO 24") + lines("-3°")


def draft_h() -> str:
    """The training week outside, four curved fields inside it."""
    fields = [(0, "-3°  ·  16:07"), (180, "202 TAGE"), (238, "8240"), (302, "PULS 58")]
    return "".join(
        [
            week_ring(126, 5),
            *[curved(a, 18, [(value, GREY)], radius=108) for a, value in fields],
            time("18", "42", "DO 24", y=126),
            text(MID, 192, 21, "Rad 3 × 10 min"),
        ]
    )


def flag(x: float, y: float) -> str:
    """The race: a small flag, its pole at x."""
    return f'<path d="M{x} {y + 8}V{y - 8}H{x + 13}L{x + 9} {y - 3.5}L{x + 13} {y + 1}H{x + 2}V{y + 8}z" fill="{GREY}"/>'


def draft_i(hour: str = "18", minute: str = "42", days: str = "202", digits=number, write=text) -> str:
    """F after the review (21.12.2026): seven equal days from date to date, blue only for training, two text sizes."""
    left, y = 122, 122
    day = (360 - GAP[1] + GAP[0]) / 7
    ring = []
    for i, state in enumerate(["done", "done", "rest", "today", "plan", "plan", "plan"]):
        start = GAP[1] + i * day
        if state == "rest":
            angle = math.radians(start + day / 2 - 90)
            ring.append(f'<circle cx="{MID + 124 * math.cos(angle)}" cy="{MID + 124 * math.sin(angle)}" r="2.5" fill="{GREY}"/>')
        else:
            colour, width = {"done": (COBALT, 9), "today": (ICE, 9), "plan": (GREY, 2)}[state]
            ring.append(arc(124, start + 2, day - 4, colour, width))
    stripes = "".join(
        f'<path d="M{left - 54} {y - 42 + n}l108 108" stroke="{BLACK}" stroke-width="1.4"/>' for n in range(0, 90, 6)
    )
    return "".join(
        [
            *ring,
            digits(hour, left, y, 84),
            f'<clipPath id="c"><rect x="{left - 54}" y="{y - 42}" width="108" height="84"/></clipPath>',
            f'<g clip-path="url(#c)">{stripes}</g>',
            write(212, y - 52, 18, "DO 24"),
            f'<rect x="190" y="{y - 47}" width="44" height="2" fill="{COBALT}"/>',
            digits(minute, 212, y - 24, 36),
            # The days until the race, level with the foot of the hour: opposite the minutes
            flag(38, y - 7), write(44, y + 24, 22, days), write(44, y + 42, 18, "Tage", GREY),
            write(96, 54, 18, "−3°", GREY),
            sun(127, 53, False).replace(ICE, GREY), write(138, 54, 18, "16:07", GREY, "start"),
            write(MID, 194, 22, "Rad 3 × 10 min"),
            heart(84, 213).replace(ICE, GREY), write(95, 221, 18, "58", anchor="start"),
            shoe(131, 212).replace(ICE, GREY), write(144, 221, 18, "8.240", anchor="start"),
        ]
    )  # fmt: skip


def main() -> None:
    here = Path(__file__).parent
    for name, body in (("f", draft_f()), ("g", draft_g()), ("h", draft_h()), ("i", draft_i()), ("i-breit", draft_i("20", "08", "202"))):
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
