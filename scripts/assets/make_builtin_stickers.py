"""Draw the packaged built-in sticker PNGs (offline, deterministic).

Run from the repository root with the backend virtualenv:
    backend\\.venv\\Scripts\\python.exe scripts\\assets\\make_builtin_stickers.py [key ...]

The Christmas stickers are drawn in `christmas_stickers.py` beside this script. Each sticker is
drawn at twice the size and reduced for smooth edges, given a white die-cut outline, trimmed to
its own outline and saved as an sRGB PNG with transparency. The booth shows these exact files
while the guest decorates, and the server pastes the same files into the finished photos.
"""

from __future__ import annotations

import math
import sys
from collections.abc import Callable
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from photobooth.modules.decorations.builtin import BUILTIN_DIRECTORY, BUILTIN_STICKERS

sys.path.insert(0, str(Path(__file__).resolve().parent))
from christmas_stickers import CHRISTMAS_DRAWINGS

SS = 2  # supersampling factor
SIDE = 512 * SS
OUTLINE = 14 * SS
RGBA = tuple[int, int, int, int]
Drawing = Callable[[ImageDraw.ImageDraw], None]

INK = (40, 32, 38, 255)
GOLD = (250, 192, 40, 255)
GOLD_DARK = (205, 140, 20, 255)
RED = (232, 52, 76, 255)
PINK = (250, 120, 170, 255)
BLUE = (60, 140, 240, 255)
YELLOW = (255, 214, 60, 255)
WHITE = (255, 255, 255, 255)


def _star_points(cx: float, cy: float, outer: float, inner: float, points: int, turn: float = 0):
    result = []
    for i in range(points * 2):
        radius = outer if i % 2 == 0 else inner
        angle = math.pi * i / points - math.pi / 2 + turn
        result.append((cx + radius * math.cos(angle), cy + radius * math.sin(angle)))
    return result


def _heart(draw: ImageDraw.ImageDraw) -> None:
    c, s = SIDE / 2, SIDE * 0.42
    points = []
    for i in range(360):
        t = math.radians(i)
        x = 16 * math.sin(t) ** 3
        y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        points.append((c + x * s / 16, c - y * s / 16 + s * 0.08))
    draw.polygon(points, fill=RED)
    draw.ellipse((c - s * 0.62, c - s * 0.55, c - s * 0.32, c - s * 0.3), fill=(255, 150, 160, 255))


def _star(draw: ImageDraw.ImageDraw) -> None:
    c = SIDE / 2
    draw.polygon(_star_points(c, c + SIDE * 0.03, SIDE * 0.46, SIDE * 0.2, 5), fill=GOLD)
    draw.polygon(
        _star_points(c, c + SIDE * 0.03, SIDE * 0.3, SIDE * 0.13, 5), fill=(255, 220, 90, 255)
    )


def _sparkles(draw: ImageDraw.ImageDraw) -> None:
    for cx, cy, r in ((0.42, 0.55, 0.36), (0.78, 0.24, 0.17), (0.8, 0.78, 0.13)):
        draw.polygon(
            _star_points(SIDE * cx, SIDE * cy, SIDE * r, SIDE * r * 0.22, 4),
            fill=(255, 236, 120, 255),
        )


def _crown(draw: ImageDraw.ImageDraw) -> None:
    w, h = SIDE, SIDE
    base_top, base_bottom = h * 0.62, h * 0.8
    spikes = [
        (w * 0.1, base_top),
        (w * 0.08, h * 0.28),
        (w * 0.3, h * 0.46),
        (w * 0.5, h * 0.2),
        (w * 0.7, h * 0.46),
        (w * 0.92, h * 0.28),
        (w * 0.9, base_top),
    ]
    draw.polygon(spikes, fill=GOLD)
    draw.rounded_rectangle(
        (w * 0.08, base_top - 4, w * 0.92, base_bottom), radius=20, fill=GOLD_DARK
    )
    for x, y in ((0.08, 0.28), (0.5, 0.2), (0.92, 0.28)):
        r = w * 0.05
        draw.ellipse((w * x - r, h * y - r, w * x + r, h * y + r), fill=WHITE)
    for x, color in ((0.28, RED), (0.5, BLUE), (0.72, (60, 190, 120, 255))):
        r = w * 0.045
        cy = (base_top + base_bottom) / 2
        draw.ellipse((w * x - r, cy - r, w * x + r, cy + r), fill=color)


def _sunglasses(draw: ImageDraw.ImageDraw) -> None:
    w, h = SIDE, SIDE
    top = h * 0.36
    draw.rounded_rectangle((w * 0.04, top, w * 0.46, top + h * 0.26), radius=60, fill=INK)
    draw.rounded_rectangle((w * 0.54, top, w * 0.96, top + h * 0.26), radius=60, fill=INK)
    draw.rectangle((w * 0.44, top + 20, w * 0.56, top + 56), fill=INK)
    draw.rectangle((w * 0.02, top, w * 0.98, top + 40), fill=INK)
    for x in (0.1, 0.6):
        draw.line(
            (w * x, top + h * 0.08, w * (x + 0.12), top + h * 0.2),
            fill=(120, 120, 140, 255),
            width=18,
        )


def _party_hat(draw: ImageDraw.ImageDraw) -> None:
    w, h = SIDE, SIDE
    apex, left, right = (w * 0.5, h * 0.12), (w * 0.2, h * 0.86), (w * 0.8, h * 0.86)
    draw.polygon((apex, left, right), fill=(140, 90, 230, 255))
    for i, t in enumerate((0.3, 0.52, 0.74)):
        y = apex[1] + (left[1] - apex[1]) * t
        half = (right[0] - left[0]) / 2 * t
        draw.polygon(
            (
                (w * 0.5 - half, y),
                (w * 0.5 + half, y),
                (w * 0.5 + half * 1.12, y + h * 0.07),
                (w * 0.5 - half * 1.12, y + h * 0.07),
            ),
            fill=(YELLOW, PINK, (90, 210, 220, 255))[i],
        )
    r = w * 0.08
    draw.ellipse((apex[0] - r, apex[1] - r, apex[0] + r, apex[1] + r), fill=PINK)


def _wow(draw: ImageDraw.ImageDraw) -> None:
    w, h = SIDE, SIDE
    draw.ellipse((w * 0.04, h * 0.14, w * 0.96, h * 0.74), fill=WHITE, outline=INK, width=22)
    draw.polygon(((w * 0.26, h * 0.64), (w * 0.14, h * 0.92), (w * 0.44, h * 0.7)), fill=WHITE)
    draw.line(
        ((w * 0.26, h * 0.67), (w * 0.14, h * 0.92), (w * 0.44, h * 0.71)), fill=INK, width=22
    )
    font = ImageFont.load_default(size=round(h * 0.24))
    text = "WOW!"
    box = draw.textbbox((0, 0), text, font=font, stroke_width=6)
    draw.text(
        (w / 2 - (box[2] - box[0]) / 2 - box[0], h * 0.44 - (box[3] - box[1]) / 2 - box[1]),
        text,
        font=font,
        fill=RED,
        stroke_width=6,
        stroke_fill=RED,
    )


def _lips(draw: ImageDraw.ImageDraw) -> None:
    w, h = SIDE, SIDE
    cy = h * 0.5
    upper = []
    lower = []
    for i in range(101):
        t = i / 100
        x = w * (0.06 + 0.88 * t)
        bow = math.sin(math.pi * t)
        dip = math.exp(-(((t - 0.5) / 0.08) ** 2)) * 0.07
        upper.append((x, cy - h * (0.2 * bow**0.7 - dip)))
        lower.append((x, cy + h * 0.2 * bow**0.8))
    draw.polygon(upper + lower[::-1], fill=RED)
    draw.line(
        [(x, cy + h * 0.015 * math.sin(math.pi * i / 100)) for i, (x, _) in enumerate(upper)],
        fill=(150, 20, 40, 255),
        width=12,
    )
    draw.ellipse((w * 0.56, cy + h * 0.06, w * 0.7, cy + h * 0.12), fill=(255, 140, 150, 255))


def _mustache(draw: ImageDraw.ImageDraw) -> None:
    w, h = SIDE, SIDE
    color = (70, 44, 30, 255)
    cy = h * 0.5
    for side in (-1, 1):
        points = []
        for i in range(61):
            t = i / 60
            x = w / 2 + side * w * 0.46 * t
            top = cy - h * 0.14 * math.sin(math.pi * min(1.0, t * 1.15)) + h * 0.02
            curl = h * 0.1 * max(0.0, (t - 0.75) / 0.25) ** 2
            points.append((x, top - curl))
        for i in range(60, -1, -1):
            t = i / 60
            x = w / 2 + side * w * 0.46 * t
            bottom = (
                cy
                + h * 0.1 * math.sin(math.pi * t) ** 0.6
                - h * 0.12 * max(0.0, (t - 0.8) / 0.2) ** 2
            )
            points.append((x, bottom))
        draw.polygon(points, fill=color)


def _balloon(draw: ImageDraw.ImageDraw) -> None:
    w, h = SIDE, SIDE
    draw.line(
        [(w * 0.5 + w * 0.04 * math.sin(i / 6), h * (0.72 + 0.26 * i / 40)) for i in range(41)],
        fill=INK,
        width=10,
    )
    draw.ellipse((w * 0.22, h * 0.04, w * 0.78, h * 0.72), fill=BLUE)
    draw.polygon(((w * 0.46, h * 0.76), (w * 0.54, h * 0.76), (w * 0.5, h * 0.7)), fill=BLUE)
    draw.ellipse((w * 0.32, h * 0.14, w * 0.42, h * 0.3), fill=(170, 210, 255, 255))


def _flower(draw: ImageDraw.ImageDraw) -> None:
    c, r = SIDE / 2, SIDE * 0.2
    for i in range(6):
        angle = math.tau * i / 6
        x, y = c + math.cos(angle) * r * 1.15, c + math.sin(angle) * r * 1.15
        draw.ellipse((x - r, y - r, x + r, y + r), fill=PINK)
    draw.ellipse((c - r * 0.8, c - r * 0.8, c + r * 0.8, c + r * 0.8), fill=YELLOW)


def _smiley(draw: ImageDraw.ImageDraw) -> None:
    w, h = SIDE, SIDE
    draw.ellipse((w * 0.06, h * 0.06, w * 0.94, h * 0.94), fill=YELLOW)
    for x in (0.36, 0.64):
        draw.ellipse((w * x - 30, h * 0.34, w * x + 30, h * 0.48), fill=INK)
    draw.arc((w * 0.26, h * 0.3, w * 0.74, h * 0.76), start=25, end=155, fill=INK, width=30)
    for x in (0.24, 0.76):
        draw.ellipse((w * x - 44, h * 0.56, w * x + 44, h * 0.64), fill=(255, 150, 120, 200))


def _box(left: float, top: float, right: float, bottom: float) -> tuple[float, float, float, float]:
    unit = SIDE / 100
    return left * unit, top * unit, right * unit, bottom * unit


def _points(*points: tuple[float, float]) -> list[tuple[float, float]]:
    return [(x * SIDE / 100, y * SIDE / 100) for x, y in points]


def _instant_camera(draw: ImageDraw.ImageDraw) -> None:
    draw.rounded_rectangle(_box(22, 13, 49, 31), radius=48, fill=INK)
    draw.rounded_rectangle(_box(7, 25, 93, 81), radius=82, fill=(200, 237, 215, 255))
    draw.rectangle(_box(9, 59, 91, 68), fill=(100, 181, 151, 255))
    draw.rounded_rectangle(_box(16, 33, 36, 44), radius=22, fill=WHITE)
    draw.ellipse(_box(37, 34, 76, 73), fill=INK)
    draw.ellipse(_box(43, 40, 70, 67), fill=(85, 107, 146, 255))
    draw.ellipse(_box(49, 44, 58, 53), fill=(200, 235, 255, 255))


def _pink_bow(draw: ImageDraw.ImageDraw) -> None:
    pink_shade = (211, 66, 126, 255)
    draw.polygon(
        _points(
            (35, 49), (67, 49), (83, 89), (68, 82), (58, 96), (49, 63), (33, 96), (28, 80), (15, 83)
        ),
        fill=pink_shade,
    )
    for left, right in ((6, 53), (47, 94)):
        draw.ellipse(_box(left, 22, right, 60), fill=PINK, outline=pink_shade, width=19)
    draw.rounded_rectangle(_box(40, 32, 60, 62), radius=49, fill=pink_shade)
    draw.ellipse(_box(44, 35, 56, 49), fill=(255, 157, 198, 255))


def _cat_face(draw: ImageDraw.ImageDraw) -> None:
    fur = (249, 172, 98, 255)
    draw.polygon(_points((15, 47), (14, 12), (35, 33), (65, 33), (86, 12), (85, 47)), fill=fur)
    draw.polygon(_points((19, 21), (21, 43), (31, 36)), fill=PINK)
    draw.polygon(_points((81, 21), (79, 43), (69, 36)), fill=PINK)
    draw.ellipse(_box(12, 30, 88, 87), fill=fur)
    for x in (33, 67):
        draw.ellipse(_box(x - 4, 51, x + 4, 61), fill=INK)
        draw.ellipse(_box(x - 8, 67, x + 8, 73), fill=(244, 126, 113, 255))
    draw.polygon(_points((45, 63), (55, 63), (50, 70)), fill=INK)
    draw.arc(_box(39, 63, 50, 77), 0, 140, fill=INK, width=12)
    draw.arc(_box(50, 63, 61, 77), 30, 180, fill=INK, width=12)


def _bunny(draw: ImageDraw.ImageDraw) -> None:
    ivory = (243, 225, 213, 255)
    for x in (35, 65):
        draw.ellipse(_box(x - 13, 5, x + 13, 64), fill=ivory)
        draw.ellipse(_box(x - 6, 11, x + 6, 54), fill=PINK)
    draw.ellipse(_box(16, 39, 84, 91), fill=ivory)
    for x in (37, 63):
        draw.ellipse(_box(x - 3.5, 60, x + 3.5, 69), fill=INK)
        draw.ellipse(
            _box(x - 13, 70, x - 2, 77) if x == 37 else _box(x + 2, 70, x + 13, 77), fill=PINK
        )
    draw.ellipse(_box(46, 69, 54, 75), fill=INK)


def _butterfly(draw: ImageDraw.ImageDraw) -> None:
    lilac = (173, 142, 243, 255)
    purple = (118, 73, 166, 255)
    for left, right in ((5, 52), (48, 95)):
        draw.ellipse(_box(left, 14, right, 65), fill=lilac, outline=purple, width=16)
        draw.ellipse(_box(left + 6, 47, right - 6, 84), fill=PINK, outline=purple, width=16)
    for x in (26, 74):
        draw.ellipse(_box(x - 7, 32, x + 7, 46), fill=YELLOW)
    draw.rounded_rectangle(_box(47, 35, 53, 80), radius=25, fill=purple)
    draw.line(_points((44, 23), (50, 39), (57, 23)), fill=purple, width=14)


def _rainbow(draw: ImageDraw.ImageDraw) -> None:
    colors = (RED, (247, 160, 98, 255), YELLOW, (108, 206, 158, 255), BLUE, (160, 115, 212, 255))
    for band, color in enumerate(colors):
        inset = band * 6
        draw.arc(
            _box(5 + inset, 15 + inset, 95 - inset, 103 - inset), 180, 360, fill=color, width=67
        )
    cloud = (197, 233, 251, 255)
    for x, y, r in (
        (15, 60, 13),
        (26, 57, 13),
        (33, 67, 10),
        (65, 67, 10),
        (75, 56, 13),
        (86, 62, 12),
    ):
        draw.ellipse(_box(x - r, y - r, x + r, y + r), fill=cloud)


def _comet(draw: ImageDraw.ImageDraw) -> None:
    for start, end, color in (
        ((7, 75), (70, 35), PINK),
        ((16, 86), (76, 44), BLUE),
        ((17, 59), (64, 34), YELLOW),
    ):
        draw.line(_points(start, end), fill=color, width=55)
    draw.polygon(_star_points(SIDE * 0.71, SIDE * 0.35, SIDE * 0.27, SIDE * 0.13, 5), fill=GOLD)
    draw.polygon(_star_points(SIDE * 0.71, SIDE * 0.35, SIDE * 0.19, SIDE * 0.09, 5), fill=YELLOW)


def _cherries(draw: ImageDraw.ImageDraw) -> None:
    green = (89, 153, 89, 255)
    draw.line(_points((29, 64), (46, 40), (55, 13), (67, 17), (67, 62)), fill=green, width=36)
    draw.ellipse(_box(55, 13, 88, 33), fill=(130, 189, 97, 255))
    for x, y in ((31, 67), (67, 72)):
        draw.ellipse(_box(x - 20, y - 19, x + 20, y + 20), fill=RED)
        draw.ellipse(_box(x - 9, y - 12, x + 2, y - 5), fill=(255, 156, 160, 255))


def _strawberry(draw: ImageDraw.ImageDraw) -> None:
    draw.ellipse(_box(13, 25, 87, 76), fill=RED)
    draw.polygon(_points((17, 55), (83, 55), (67, 83), (50, 93), (33, 83)), fill=RED)
    draw.polygon(
        _points((22, 21), (38, 25), (49, 10), (60, 23), (80, 19), (66, 43), (49, 38), (34, 42)),
        fill=(101, 170, 83, 255),
    )
    for x, y in ((27, 51), (44, 52), (66, 49), (35, 66), (56, 65), (72, 64), (48, 78)):
        draw.ellipse(_box(x - 2, y - 3, x + 2, y + 3), fill=YELLOW)


def _iced_coffee(draw: ImageDraw.ImageDraw) -> None:
    caramel = (197, 130, 87, 255)
    draw.line(_points((59, 38), (71, 10), (84, 8)), fill=(81, 174, 148, 255), width=65)
    draw.polygon(_points((20, 31), (80, 31), (68, 90), (31, 90)), fill=caramel)
    draw.polygon(_points((24, 47), (77, 47), (72, 71), (28, 71)), fill=(247, 201, 146, 255))
    draw.rounded_rectangle(_box(15, 26, 85, 37), radius=35, fill=(241, 225, 216, 255))
    for x, y in ((35, 49), (56, 55), (46, 66)):
        draw.rounded_rectangle(_box(x, y, x + 11, y + 11), radius=20, fill=(255, 233, 195, 255))


def _cupcake(draw: ImageDraw.ImageDraw) -> None:
    draw.polygon(_points((20, 53), (80, 53), (68, 91), (32, 91)), fill=(135, 110, 213, 255))
    for x in (34, 46, 58, 70):
        draw.line(_points((x, 59), (x + (50 - x) * 0.3, 85)), fill=(197, 174, 247, 255), width=26)
    for x, y, r in ((32, 51, 17), (65, 50, 20), (49, 39, 23)):
        draw.ellipse(_box(x - r, y - r, x + r, y + r), fill=PINK)
    draw.ellipse(_box(43, 10, 62, 29), fill=RED)
    draw.arc(_box(46, 2, 66, 16), 220, 355, fill=INK, width=13)


def _ice_cream(draw: ImageDraw.ImageDraw) -> None:
    cone = (224, 157, 91, 255)
    draw.polygon(_points((26, 50), (74, 50), (50, 95)), fill=cone)
    for a, b, c, d in ((33, 61, 62, 72), (39, 73, 56, 81), (65, 61, 40, 73), (59, 73, 46, 82)):
        draw.line(_points((a, b), (c, d)), fill=(187, 114, 68, 255), width=22)
    draw.ellipse(_box(22, 9, 78, 60), fill=(145, 220, 186, 255))
    draw.ellipse(_box(23, 36, 78, 58), fill=(163, 235, 202, 255))
    draw.arc(_box(29, 16, 62, 42), 180, 277, fill=WHITE, width=31)


def _boba(draw: ImageDraw.ImageDraw) -> None:
    draw.line(_points((61, 36), (68, 11)), fill=(179, 115, 219, 255), width=78)
    draw.polygon(_points((21, 30), (79, 30), (69, 92), (31, 92)), fill=(219, 180, 240, 255))
    draw.rounded_rectangle(_box(16, 26, 84, 37), radius=36, fill=(154, 105, 197, 255))
    for x, y in ((37, 75), (51, 81), (62, 71), (50, 65), (39, 59), (65, 54)):
        draw.ellipse(_box(x - 4, y - 4, x + 4, y + 4), fill=(86, 60, 114, 255))


def _lightning(draw: ImageDraw.ImageDraw) -> None:
    path = _points((54, 7), (18, 53), (46, 53), (38, 93), (83, 44), (55, 44), (72, 7))
    draw.polygon(path, fill=GOLD, outline=GOLD_DARK, width=27)
    draw.polygon(_points((55, 14), (32, 46), (48, 47), (57, 21)), fill=YELLOW)


def _present(draw: ImageDraw.ImageDraw) -> None:
    ribbon = (255, 210, 116, 255)
    draw.ellipse(_box(21, 11, 54, 44), fill=ribbon)
    draw.ellipse(_box(46, 11, 79, 44), fill=ribbon)
    draw.ellipse(_box(28, 19, 50, 38), fill=(222, 147, 73, 255))
    draw.ellipse(_box(50, 19, 72, 38), fill=(222, 147, 73, 255))
    draw.rounded_rectangle(_box(17, 43, 83, 88), radius=47, fill=(83, 171, 150, 255))
    draw.rounded_rectangle(_box(11, 36, 89, 52), radius=37, fill=(113, 199, 177, 255))
    draw.rectangle(_box(43, 36, 57, 88), fill=ribbon)


def _lucky_clover(draw: ImageDraw.ImageDraw) -> None:
    green = (95, 178, 114, 255)
    draw.line(_points((50, 50), (46, 77), (59, 94)), fill=(62, 143, 95, 255), width=39)
    for x, y in ((33, 32), (65, 32), (33, 62), (65, 62)):
        draw.ellipse(_box(x - 19, y - 19, x + 19, y + 19), fill=green)
        draw.line(_points((x, y), (49, 48)), fill=(166, 220, 132, 255), width=18)


DRAWINGS: dict[str, Drawing] = {
    "heart": _heart,
    "star": _star,
    "sparkles": _sparkles,
    "crown": _crown,
    "sunglasses": _sunglasses,
    "party_hat": _party_hat,
    "wow": _wow,
    "lips": _lips,
    "mustache": _mustache,
    "balloon": _balloon,
    "flower": _flower,
    "smiley": _smiley,
    "instant_camera": _instant_camera,
    "pink_bow": _pink_bow,
    "cat_face": _cat_face,
    "bunny": _bunny,
    "butterfly": _butterfly,
    "rainbow": _rainbow,
    "comet": _comet,
    "cherries": _cherries,
    "strawberry": _strawberry,
    "iced_coffee": _iced_coffee,
    "cupcake": _cupcake,
    "ice_cream": _ice_cream,
    "boba": _boba,
    "lightning": _lightning,
    "present": _present,
    "lucky_clover": _lucky_clover,
    **CHRISTMAS_DRAWINGS,
}


def _die_cut(art: Image.Image) -> Image.Image:
    """A white outline around the drawing, as on a printed sticker."""
    alpha = art.getchannel("A").point(lambda v: 255 if v > 8 else 0)
    grown = alpha
    step = 9  # MaxFilter sizes must be odd; grow in passes for a round outline
    for _ in range(OUTLINE // (step // 2)):
        grown = grown.filter(ImageFilter.MaxFilter(step))
    grown = grown.filter(ImageFilter.GaussianBlur(1.5 * SS))
    outline = Image.new("RGBA", art.size, WHITE)
    outline.putalpha(grown)
    return Image.alpha_composite(outline, art)


def draw_sticker(key: str) -> Image.Image:
    pad = OUTLINE * 2
    art = Image.new("RGBA", (SIDE + pad * 2, SIDE + pad * 2), (0, 0, 0, 0))
    layer = Image.new("RGBA", (SIDE, SIDE), (0, 0, 0, 0))
    DRAWINGS[key](ImageDraw.Draw(layer))
    art.paste(layer, (pad, pad))
    cut = _die_cut(art)
    box = cut.getchannel("A").getbbox()
    assert box is not None
    trimmed = cut.crop(box)
    return trimmed.resize(
        (max(1, trimmed.width // SS), max(1, trimmed.height // SS)), Image.Resampling.LANCZOS
    )


def main() -> int:
    # Name stickers to draw only those (e.g. `... santa_hat holly`); none draws them all.
    only = set(sys.argv[1:])
    BUILTIN_DIRECTORY.mkdir(parents=True, exist_ok=True)
    for sticker in BUILTIN_STICKERS:
        if only and sticker.key not in only:
            continue
        image = draw_sticker(sticker.key)
        image.save(BUILTIN_DIRECTORY / sticker.filename, format="PNG", optimize=True)
        print(f"{sticker.filename}: {image.width}x{image.height}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
