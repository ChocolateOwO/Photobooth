"""The Christmas stickers, drawn like the other built-in stickers (see make_builtin_stickers.py).

Coordinates are in hundredths of the sticker's square (0 to 100), as `_box` and `_points` there.
"""

from __future__ import annotations

import math
from collections.abc import Callable

from PIL import Image, ImageDraw, ImageFont

SS = 2
SIDE = 512 * SS
Drawing = Callable[[ImageDraw.ImageDraw], None]

XRED = (206, 32, 52, 255)
XRED_DARK = (150, 18, 36, 255)
PINE = (34, 120, 62, 255)
PINE_DARK = (20, 84, 44, 255)
LEAF = (64, 160, 84, 255)
SNOW = (250, 250, 255, 255)
SNOW_SHADE = (196, 214, 236, 255)
ICE = (110, 180, 236, 255)
GOLD = (246, 190, 48, 255)
GOLD_DARK = (196, 136, 26, 255)
BROWN = (176, 104, 52, 255)
BROWN_DARK = (120, 66, 30, 255)
INK = (40, 32, 38, 255)
ORANGE = (246, 132, 40, 255)
CLEAR = (0, 0, 0, 0)


def _u(value: float) -> float:
    return value * SIDE / 100


def _box(left: float, top: float, right: float, bottom: float) -> tuple[float, float, float, float]:
    return _u(left), _u(top), _u(right), _u(bottom)


def _points(*points: tuple[float, float]) -> list[tuple[float, float]]:
    return [(_u(x), _u(y)) for x, y in points]


def _dot(draw: ImageDraw.ImageDraw, x: float, y: float, r: float, fill, outline=None, width=0):
    draw.ellipse(_box(x - r, y - r, x + r, y + r), fill=fill, outline=outline, width=width)


def _stroke(draw: ImageDraw.ImageDraw, points, width: float, fill) -> None:
    """A thick line with round ends and joints (`width` in hundredths)."""
    pts = _points(*points)
    w = round(_u(width))
    draw.line(pts, fill=fill, width=w, joint="curve")
    for x, y in pts[:: max(1, len(pts) - 1)]:
        draw.ellipse((x - w / 2, y - w / 2, x + w / 2, y + w / 2), fill=fill)


def _image(draw: ImageDraw.ImageDraw) -> Image.Image:
    return draw._image  # type: ignore[attr-defined]  # the layer this drawing paints on


def _star_points(cx: float, cy: float, outer: float, inner: float, points: int, turn: float = 0):
    result = []
    for i in range(points * 2):
        radius = outer if i % 2 == 0 else inner
        angle = math.pi * i / points - math.pi / 2 + turn
        result.append(
            (
                _u(cx) + _u(radius) * math.cos(angle),
                _u(cy) + _u(radius) * math.sin(angle),
            )
        )
    return result


def _santa_hat(draw: ImageDraw.ImageDraw) -> None:
    # The red cap flops over to the right, its tip ending in a white pompom.
    draw.polygon(
        _points(
            (12, 74),
            (88, 74),
            (80, 50),
            (72, 32),
            (60, 20),
            (44, 18),
            (30, 28),
            (20, 48),
        ),
        fill=XRED,
    )
    draw.polygon(_points((56, 19), (72, 30), (84, 44), (90, 56), (80, 54), (70, 40)), fill=XRED)
    draw.polygon(_points((30, 30), (22, 50), (16, 72), (28, 72), (32, 48)), fill=XRED_DARK)
    _dot(draw, 88, 58, 10, SNOW, SNOW_SHADE, round(_u(1.4)))
    draw.rounded_rectangle(
        _box(6, 66, 94, 88),
        radius=_u(11),
        fill=SNOW,
        outline=SNOW_SHADE,
        width=round(_u(1.4)),
    )
    for x in (16, 30, 44, 58, 72, 86):
        _dot(draw, x, 79, 2.2, SNOW_SHADE)


def _santa_beard(draw: ImageDraw.ImageDraw) -> None:
    # A fluffy beard of overlapping puffs, an open mouth, and a curled moustache on top.
    puffs = [
        (14, 30),
        (12, 46),
        (18, 62),
        (28, 75),
        (40, 84),
        (50, 88),
        (60, 84),
        (72, 75),
        (82, 62),
        (88, 46),
        (86, 30),
    ]
    for x, y in puffs:
        _dot(draw, x, y, 13, SNOW_SHADE)
    for x, y in puffs:
        _dot(draw, x, y, 11.6, SNOW)
    draw.ellipse(_box(18, 26, 82, 82), fill=SNOW)
    draw.ellipse(_box(38, 44, 62, 60), fill=CLEAR)
    for side in (-1, 1):
        cx = 50 + side * 15
        draw.ellipse(_box(cx - 17, 28, cx + 17, 46), fill=SNOW_SHADE)
        draw.ellipse(_box(cx - 16, 29, cx + 16, 44), fill=SNOW)
        _dot(draw, 50 + side * 31, 33, 5, SNOW, SNOW_SHADE, round(_u(1.2)))
    for x in (30, 50, 70):
        draw.arc(_box(x - 8, 62, x + 8, 78), 20, 160, fill=SNOW_SHADE, width=round(_u(1.6)))


def _antler(draw: ImageDraw.ImageDraw, side: int) -> None:
    def x(value: float) -> float:
        return 50 + side * (value - 50)

    _stroke(draw, [(x(38), 78), (x(30), 56), (x(24), 34), (x(22), 10)], 8, BROWN)
    _stroke(draw, [(x(28), 50), (x(12), 40), (x(6), 24)], 6.5, BROWN)
    _stroke(draw, [(x(25), 36), (x(36), 22), (x(38), 10)], 6, BROWN)
    _stroke(draw, [(x(23), 24), (x(12), 12)], 5, BROWN)


def _reindeer_antlers(draw: ImageDraw.ImageDraw) -> None:
    for side in (-1, 1):
        _antler(draw, side)
        cx = 50 + side * 20
        draw.ellipse(_box(cx - 10, 74, cx + 10, 92), fill=BROWN_DARK)
        draw.ellipse(_box(cx - 6, 78, cx + 6, 89), fill=(236, 160, 150, 255))
    draw.rounded_rectangle(_box(14, 82, 86, 90), radius=_u(4), fill=XRED)
    _dot(draw, 50, 86, 6, GOLD, GOLD_DARK, round(_u(1.2)))


def _xmas_tree(draw: ImageDraw.ImageDraw) -> None:
    draw.rectangle(_box(43, 80, 57, 95), fill=BROWN)
    tiers = (
        (84, 20, 8),
        (64, 26, 16),
        (45, 32, 24),
    )  # bottom y, half width at the bottom, top y
    for bottom, half, _top in tiers:
        draw.polygon(
            _points((50 - half - 8, bottom), (50 + half + 8, bottom), (50, bottom - 40)),
            fill=PINE_DARK,
        )
        draw.polygon(
            _points(
                (50 - half - 6, bottom - 2),
                (50 + half + 6, bottom - 2),
                (50, bottom - 38),
            ),
            fill=PINE,
        )
    draw.line(_points((30, 52), (64, 44)), fill=GOLD, width=round(_u(2.4)))
    draw.line(_points((26, 72), (72, 62)), fill=GOLD, width=round(_u(2.4)))
    for (x, y), colour in zip(
        (
            (40, 40),
            (58, 34),
            (36, 60),
            (62, 54),
            (48, 50),
            (30, 78),
            (54, 74),
            (70, 76),
        ),
        (XRED, ICE, GOLD, XRED, ICE, XRED, GOLD, ICE),
        strict=True,
    ):
        _dot(draw, x, y, 3.6, colour)
    draw.polygon(_star_points(50, 12, 10, 4.4, 5), fill=GOLD, outline=GOLD_DARK)


def _snowflake(draw: ImageDraw.ImageDraw) -> None:
    for colour, grow in ((ICE, 1.6), ((210, 236, 255, 255), 0)):
        for k in range(6):
            a = math.radians(60 * k - 90)
            dx, dy = math.cos(a), math.sin(a)
            tip = (50 + 42 * dx, 50 + 42 * dy)
            _stroke(draw, [(50, 50), tip], 6 + grow, colour)
            for along, spread in ((24, 12), (34, 8)):
                base = (50 + along * dx, 50 + along * dy)
                for turn in (-1, 1):
                    b = a + turn * math.radians(50)
                    end = (
                        base[0] + spread * math.cos(b),
                        base[1] + spread * math.sin(b),
                    )
                    _stroke(draw, [base, end], 4.4 + grow, colour)
    _dot(draw, 50, 50, 9, ICE)
    _dot(draw, 50, 50, 5, SNOW)


def _candy_cane(draw: ImageDraw.ImageDraw) -> None:
    # A white cane (a hook and a stem) striped red on the slant, through a mask of its own shape.
    path = [(62, 92), (62, 34)]
    for k in range(0, 181, 10):
        a = math.radians(k)
        path.append((48 + 14 * math.cos(a), 34 - 16 * math.sin(a)))
    path.append((34, 46))
    mask = Image.new("L", (SIDE, SIDE), 0)
    _stroke(ImageDraw.Draw(mask), path, 15, 255)
    shade = Image.new("L", (SIDE, SIDE), 0)
    _stroke(ImageDraw.Draw(shade), path, 17.6, 255)
    stripes = Image.new("RGBA", (SIDE, SIDE), SNOW)
    paint = ImageDraw.Draw(stripes)
    for start in range(-100, 200, 14):
        paint.polygon(
            _points((start, 0), (start + 6, 0), (start + 106, 100), (start + 100, 100)),
            fill=XRED,
        )
    layer = _image(draw)
    layer.paste(Image.new("RGBA", (SIDE, SIDE), XRED_DARK), (0, 0), shade)
    layer.paste(stripes, (0, 0), mask)
    _stroke(draw, [(56, 40), (56, 84)], 2.6, (255, 255, 255, 150))


def _gingerbread(draw: ImageDraw.ImageDraw) -> None:
    _stroke(draw, [(30, 46), (14, 56)], 15, BROWN)  # arms
    _stroke(draw, [(70, 46), (86, 56)], 15, BROWN)
    _stroke(draw, [(42, 70), (32, 90)], 16, BROWN)  # legs
    _stroke(draw, [(58, 70), (68, 90)], 16, BROWN)
    draw.rounded_rectangle(_box(30, 36, 70, 76), radius=_u(14), fill=BROWN)
    _dot(draw, 50, 24, 17, BROWN)
    icing = (255, 255, 255, 255)
    for points in (
        ((10, 52), (14, 60), (18, 52)),
        ((82, 52), (86, 60), (90, 52)),
        ((28, 90), (32, 84), (36, 90)),
        ((64, 90), (68, 84), (72, 90)),
    ):
        draw.line(_points(*points), fill=icing, width=round(_u(2.2)), joint="curve")
    _dot(draw, 43, 21, 2.6, INK)
    _dot(draw, 57, 21, 2.6, INK)
    draw.arc(_box(40, 20, 60, 34), 25, 155, fill=icing, width=round(_u(2.4)))
    for y, colour in ((46, XRED), (56, PINE), (66, XRED)):
        _dot(draw, 50, y, 3.4, colour)
    _dot(draw, 38, 27, 2.6, (236, 120, 110, 255))
    _dot(draw, 62, 27, 2.6, (236, 120, 110, 255))


def _snowman(draw: ImageDraw.ImageDraw) -> None:
    for x, y, r in ((50, 72, 24), (50, 40, 17)):
        _dot(draw, x, y, r + 1.4, SNOW_SHADE)
        _dot(draw, x, y, r, SNOW)
    draw.rounded_rectangle(_box(36, 6, 64, 26), radius=_u(2), fill=INK)
    draw.rounded_rectangle(_box(28, 23, 72, 29), radius=_u(2), fill=INK)
    draw.rectangle(_box(36, 18, 64, 22), fill=XRED)
    _dot(draw, 44, 37, 2.4, INK)
    _dot(draw, 56, 37, 2.4, INK)
    draw.polygon(_points((49, 41), (49, 46), (66, 45)), fill=ORANGE)
    for x in (43, 47, 53, 57):
        _dot(draw, x, 50 + (1.6 if x in (47, 53) else 0), 1.4, INK)
    draw.rounded_rectangle(_box(32, 54, 68, 62), radius=_u(4), fill=XRED)
    draw.polygon(_points((56, 58), (66, 58), (70, 78), (60, 78)), fill=XRED)
    for y in (66, 72):
        draw.line(_points((61, y), (68, y)), fill=SNOW, width=round(_u(1.4)))
    for y in (68, 78, 88):
        _dot(draw, 50, y, 2.8, INK)


def _ornament(draw: ImageDraw.ImageDraw) -> None:
    draw.arc(_box(42, 2, 58, 18), 180, 360, fill=GOLD_DARK, width=round(_u(2.4)))
    draw.rounded_rectangle(_box(40, 10, 60, 24), radius=_u(3), fill=GOLD)
    for x in (44, 50, 56):
        draw.line(_points((x, 12), (x, 22)), fill=GOLD_DARK, width=round(_u(1.2)))
    _dot(draw, 50, 58, 38, XRED)
    zigzag = [(14 + 6 * k, 56 + (5 if k % 2 else -5)) for k in range(13)]
    draw.line(_points(*zigzag), fill=GOLD, width=round(_u(3.4)), joint="curve")
    for x, y in ((30, 72), (50, 78), (70, 72)):
        draw.polygon(_star_points(x, y, 4.4, 1.8, 5), fill=SNOW)
    draw.ellipse(_box(26, 32, 38, 46), fill=(255, 255, 255, 170))


def _jingle_bell(draw: ImageDraw.ImageDraw) -> None:
    bell = _points((26, 76), (30, 50), (36, 34), (50, 26), (64, 34), (70, 50), (74, 76))
    draw.polygon(bell, fill=GOLD, outline=GOLD_DARK, width=round(_u(1.6)))
    draw.rounded_rectangle(_box(18, 72, 82, 82), radius=_u(5), fill=GOLD_DARK)
    _dot(draw, 50, 86, 7, GOLD_DARK)
    draw.line(_points((38, 44), (34, 66)), fill=(255, 236, 160, 255), width=round(_u(3.4)))
    # The bow on top: two loops and two tails.
    draw.polygon(_points((50, 24), (30, 10), (28, 30)), fill=XRED)
    draw.polygon(_points((50, 24), (70, 10), (72, 30)), fill=XRED)
    draw.polygon(_points((48, 26), (38, 44), (44, 46), (50, 30)), fill=XRED_DARK)
    draw.polygon(_points((52, 26), (62, 44), (56, 46), (50, 30)), fill=XRED_DARK)
    _dot(draw, 50, 24, 6, XRED_DARK)


def _holly_leaf(cx: float, cy: float, angle: float, length: float, width: float):
    points = []
    steps = 7
    for side in (1, -1):
        for k in range(steps + 1):
            t = k / steps if side == 1 else 1 - k / steps
            along = (t - 0.5) * length
            out = math.sin(math.pi * t) * width / 2
            if 0 < k < steps:
                out *= 1.25 if k % 2 else 0.8  # the spiky edge
            points.append((along, side * out))
    a = math.radians(angle)
    return [
        (
            _u(cx + x * math.cos(a) - y * math.sin(a)),
            _u(cy + x * math.sin(a) + y * math.cos(a)),
        )
        for x, y in points
    ]


def _holly(draw: ImageDraw.ImageDraw) -> None:
    for cx, cy, angle in ((30, 44, 200), (70, 44, -20), (50, 70, 90)):
        draw.polygon(
            _holly_leaf(cx, cy, angle, 46, 22),
            fill=PINE,
            outline=PINE_DARK,
            width=round(_u(1.2)),
        )
        a = math.radians(angle)
        draw.line(
            [
                (_u(cx - 18 * math.cos(a)), _u(cy - 18 * math.sin(a))),
                (_u(cx + 18 * math.cos(a)), _u(cy + 18 * math.sin(a))),
            ],
            fill=LEAF,
            width=round(_u(1.4)),
        )
    for x, y in ((44, 46), (56, 46), (50, 36)):
        _dot(draw, x, y, 7.4, XRED)
        _dot(draw, x - 2.2, y - 2.4, 2, (255, 170, 170, 255))


def _merry_christmas(draw: ImageDraw.ImageDraw) -> None:
    draw.rounded_rectangle(
        _box(2, 22, 98, 78),
        radius=_u(14),
        fill=XRED,
        outline=XRED_DARK,
        width=round(_u(1.4)),
    )
    draw.rounded_rectangle(_box(6, 26, 94, 74), radius=_u(11), outline=SNOW, width=round(_u(1)))
    for line, y, size in (("Merry", 40, 19), ("Christmas", 61, 15)):
        font = ImageFont.load_default(size=round(_u(size)))
        box = draw.textbbox((0, 0), line, font=font, stroke_width=round(_u(0.6)))
        draw.text(
            (
                _u(50) - (box[2] - box[0]) / 2 - box[0],
                _u(y) - (box[3] - box[1]) / 2 - box[1],
            ),
            line,
            font=font,
            fill=SNOW,
            stroke_width=round(_u(0.6)),
            stroke_fill=SNOW,
        )
    for x, y in ((12, 22), (88, 78)):
        draw.polygon(_holly_leaf(x - 4, y, 200, 14, 7), fill=PINE)
        draw.polygon(_holly_leaf(x + 4, y, -20, 14, 7), fill=PINE)
        _dot(draw, x, y, 3, GOLD)


CHRISTMAS_DRAWINGS: dict[str, Drawing] = {
    "santa_hat": _santa_hat,
    "santa_beard": _santa_beard,
    "reindeer_antlers": _reindeer_antlers,
    "xmas_tree": _xmas_tree,
    "snowflake": _snowflake,
    "candy_cane": _candy_cane,
    "gingerbread": _gingerbread,
    "snowman": _snowman,
    "ornament": _ornament,
    "jingle_bell": _jingle_bell,
    "holly": _holly,
    "merry_christmas": _merry_christmas,
}
