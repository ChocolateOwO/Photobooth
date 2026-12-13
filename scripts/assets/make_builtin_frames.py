"""Draw the packaged built-in frame PNGs (offline, deterministic).

Run from the repository root with the backend virtualenv:
    backend\\.venv\\Scripts\\python.exe scripts\\assets\\make_builtin_frames.py

Each frame is drawn at twice the size and reduced for smooth edges, then every photo slot is cleared
to full transparency, saved without a colour profile and checked with the same validator that
checks uploaded frames. The web app never draws or edits frames.
"""

from __future__ import annotations

import math
import random
import sys
from collections.abc import Callable
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

from photobooth.modules.frames.builtin import (
    BUILTIN_DIRECTORY,
    BUILTIN_TEMPLATE_VERSION,
    CHRISTMAS_FAMILIES,
    COUPLE_FAMILIES,
    SINGLE_STRIP,
    builtin_frames,
)
from photobooth.modules.frames.validator import PillowFrameValidator
from photobooth.modules.templates.domain import PhotoTemplate, Rect
from photobooth.modules.templates.repository import JsonTemplateRepository

SS = 2  # supersampling factor
RGBA = tuple[int, int, int, int]


def _scaled(rect: Rect, grow: int = 0) -> tuple[int, int, int, int]:
    return (
        (rect.x - grow) * SS,
        (rect.y - grow) * SS,
        (rect.x + rect.w + grow) * SS - 1,
        (rect.y + rect.h + grow) * SS - 1,
    )


def _vertical_gradient(size: tuple[int, int], top: RGBA, bottom: RGBA) -> Image.Image:
    width, height = size
    column = Image.new("RGBA", (1, height))
    for y in range(height):
        t = y / max(1, height - 1)
        column.putpixel(
            (0, y), tuple(round(a + (b - a) * t) for a, b in zip(top, bottom, strict=True))
        )
    return column.resize((width, height))


def _footer_band(template: PhotoTemplate) -> tuple[int, int]:
    """(top, bottom) of the free band under the last slot, at 1x."""
    last = max(slot.rect.y + slot.rect.h for slot in template.slots)
    return last, template.height_px


def _in_margin(template: PhotoTemplate, x: float, y: float, pad: int) -> bool:
    return not any(
        slot.rect.x - pad <= x <= slot.rect.x + slot.rect.w + pad
        and slot.rect.y - pad <= y <= slot.rect.y + slot.rect.h + pad
        for slot in template.slots
    )


def draw_minimal_light(template: PhotoTemplate) -> Image.Image:
    w, h = template.width_px * SS, template.height_px * SS
    image = Image.new("RGBA", (w, h), (250, 249, 246, 255))
    draw = ImageDraw.Draw(image)
    inset = 12 * SS
    draw.rectangle(
        (inset, inset, w - inset - 1, h - inset - 1), outline=(226, 222, 214, 255), width=SS
    )
    for slot in template.slots:
        draw.rectangle(_scaled(slot.rect, 4), outline=(196, 190, 180, 255), width=2 * SS)
    top, bottom = _footer_band(template)
    band = bottom - top
    cy = (top + bottom) / 2 * SS
    cx = w / 2
    line = min(w * 0.3, 240 * SS)
    ink = (168, 160, 148, 255)
    if band >= 80:
        ring = min(band * 0.17, 64) * SS
        draw.ellipse((cx - ring, cy - ring, cx + ring, cy + ring), outline=ink, width=2 * SS)
        inner = ring * 0.78
        draw.ellipse((cx - inner, cy - inner, cx + inner, cy + inner), outline=ink, width=SS)
        draw.line((cx - line, cy, cx - ring - 10 * SS, cy), fill=ink, width=2 * SS)
        draw.line((cx + ring + 10 * SS, cy, cx + line, cy), fill=ink, width=2 * SS)
        for dx, r in ((-0.32, 0.06), (0, 0.1), (0.32, 0.06)):
            x, rr = cx + dx * ring, r * ring
            draw.ellipse((x - rr, cy - rr, x + rr, cy + rr), fill=ink)
    else:
        draw.line((cx - line, cy, cx + line, cy), fill=(200, 194, 184, 255), width=SS)
    return image


def draw_midnight(template: PhotoTemplate) -> Image.Image:
    w, h = template.width_px * SS, template.height_px * SS
    image = _vertical_gradient((w, h), (9, 16, 34, 255), (30, 44, 82, 255))
    rng = random.Random(f"midnight/{template.key}")  # noqa: S311 - repeatable art, not security
    stars = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(stars)
    count = template.width_px * template.height_px // 2600
    for _ in range(count):
        x, y = rng.uniform(0, template.width_px), rng.uniform(0, template.height_px)
        if not _in_margin(template, x, y, 8):
            continue
        r = rng.choice((0.8, 1.0, 1.2, 1.6, 2.2))
        alpha = rng.randint(120, 235)
        sdraw.ellipse(
            ((x - r) * SS, (y - r) * SS, (x + r) * SS, (y + r) * SS), fill=(255, 255, 255, alpha)
        )
    image.alpha_composite(stars)
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(glow)
    for slot in template.slots:
        gdraw.rectangle(_scaled(slot.rect, 5), outline=(120, 160, 255, 150), width=6 * SS)
    image.alpha_composite(glow.filter(ImageFilter.GaussianBlur(6 * SS)))
    draw = ImageDraw.Draw(image)
    for slot in template.slots:
        draw.rectangle(_scaled(slot.rect, 3), outline=(170, 192, 240, 255), width=2 * SS)
    top, bottom = _footer_band(template)
    band = bottom - top
    if band >= 80:
        cx, cy = w / 2, (top + bottom) / 2 * SS
        r = min(band * 0.26, 96) * SS
        moon = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        mdraw = ImageDraw.Draw(moon)
        mdraw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(246, 234, 186, 255))
        mdraw.ellipse(
            (cx - r * 0.55, cy - r * 1.05, cx + r * 1.45, cy + r * 0.95), fill=(0, 0, 0, 0)
        )
        image.alpha_composite(moon)
        spread = min(r, w / 2 / 4.2)  # keep the stars on narrow strips
        for dx, dy, s in ((-2.6, -0.5, 9), (2.4, 0.4, 7), (3.4, -0.9, 5), (-3.6, 0.7, 5)):
            _star(draw, cx + dx * spread, cy + dy * r, s * SS, (246, 234, 186, 255))
    return image


def _star(draw: ImageDraw.ImageDraw, x: float, y: float, size: float, fill: RGBA) -> None:
    points = []
    for i in range(8):
        angle = math.pi / 4 * i - math.pi / 2
        radius = size if i % 2 == 0 else size * 0.32
        points.append((x + math.cos(angle) * radius, y + math.sin(angle) * radius))
    draw.polygon(points, fill=fill)


def draw_celebration_gold(template: PhotoTemplate) -> Image.Image:
    w, h = template.width_px * SS, template.height_px * SS
    image = _vertical_gradient((w, h), (34, 25, 19, 255), (22, 16, 12, 255))
    gold, light_gold = (212, 160, 23, 255), (245, 215, 122, 255)
    rng = random.Random(f"gold/{template.key}")  # noqa: S311 - repeatable art, not security
    confetti = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    colours = ((212, 160, 23), (245, 230, 200), (232, 160, 180), (245, 215, 122))
    count = template.width_px * template.height_px // 4200
    for _ in range(count):
        x, y = rng.uniform(0, template.width_px), rng.uniform(0, template.height_px)
        if not _in_margin(template, x, y, 10):
            continue
        colour = (*rng.choice(colours), rng.randint(170, 255))
        piece = Image.new("RGBA", (16 * SS, 16 * SS), (0, 0, 0, 0))
        pdraw = ImageDraw.Draw(piece)
        if rng.random() < 0.5:
            pdraw.rectangle((5 * SS, 2 * SS, 10 * SS, 13 * SS), fill=colour)
        else:
            pdraw.ellipse((4 * SS, 4 * SS, 11 * SS, 11 * SS), fill=colour)
        piece = piece.rotate(rng.uniform(0, 180), resample=Image.Resampling.BICUBIC)
        confetti.alpha_composite(piece, (round((x - 8) * SS), round((y - 8) * SS)))
    image.alpha_composite(confetti)
    draw = ImageDraw.Draw(image)
    for inset, colour, width in ((10, gold, 3), (17, light_gold, 1)):
        i = inset * SS
        draw.rectangle((i, i, w - i - 1, h - i - 1), outline=colour, width=width * SS)
    for slot in template.slots:
        draw.rectangle(_scaled(slot.rect, 6), outline=gold, width=3 * SS)
        draw.rectangle(_scaled(slot.rect, 2), outline=light_gold, width=SS)
    top, bottom = _footer_band(template)
    band = bottom - top
    if band >= 80:
        cx, cy = w / 2, (top + bottom) / 2 * SS
        size = min(band * 0.16, 44) * SS
        for dx, scale in ((-3.2, 0.6), (0, 1.0), (3.2, 0.6)):
            x, s = cx + dx * size, size * scale
            draw.polygon(
                ((x, cy - s), (x + s * 0.7, cy), (x, cy + s), (x - s * 0.7, cy)), fill=light_gold
            )
        reach = min(size * 9, w / 2 - 40 * SS)  # inside the gold border on narrow strips
        draw.line((cx - reach, cy, cx - size * 4.4, cy), fill=gold, width=2 * SS)
        draw.line((cx + size * 4.4, cy, cx + reach, cy), fill=gold, width=2 * SS)
    return image


def _print_border(
    template: PhotoTemplate, top: RGBA, bottom: RGBA, trim: RGBA, edge: RGBA
) -> Image.Image:
    size = (template.width_px * SS, template.height_px * SS)
    image = _vertical_gradient(size, top, bottom)
    draw = ImageDraw.Draw(image)
    w, h = size
    draw.rectangle((9 * SS, 9 * SS, w - 9 * SS, h - 9 * SS), outline=edge, width=2 * SS)
    for slot in template.slots:
        draw.rectangle(_scaled(slot.rect, 7), outline=trim, width=4 * SS)
        draw.rectangle(_scaled(slot.rect, 2), outline=edge, width=2 * SS)
    return image


def _footer_center(template: PhotoTemplate) -> tuple[float, float, float]:
    top, bottom = _footer_band(template)
    w = template.width_px
    return w * SS / 2, (top + bottom) * SS / 2, min((bottom - top) * 0.23, w * 0.12) * SS


def _disc(draw: ImageDraw.ImageDraw, x: float, y: float, r: float, fill: RGBA) -> None:
    draw.ellipse((x - r, y - r, x + r, y + r), fill=fill)


def _heart_badge(draw: ImageDraw.ImageDraw, x: float, y: float, r: float, fill: RGBA) -> None:
    points = []
    for i in range(72):
        t = math.tau * i / 72
        height = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        points.append((x + r * math.sin(t) ** 3, y - r * height / 16))
    draw.polygon(points, fill=fill)


def draw_rose_letter(template: PhotoTemplate) -> Image.Image:
    rose = (188, 68, 107, 255)
    blush = (246, 149, 173, 255)
    paper = (255, 238, 229, 255)
    image = _print_border(template, paper, (247, 198, 210, 255), blush, rose)
    draw = ImageDraw.Draw(image)
    x, y, r = _footer_center(template)
    envelope = (x - 1.6 * r, y - r, x + 1.6 * r, y + r)
    draw.rounded_rectangle(
        envelope, radius=max(2, int(r * 0.13)), fill=paper, outline=rose, width=4
    )
    draw.polygon(
        [(x - 1.55 * r, y - 0.9 * r), (x + 1.55 * r, y - 0.9 * r), (x, y + 0.35 * r)],
        fill=(249, 177, 192, 255),
    )
    draw.line(((x - 1.55 * r, y + 0.9 * r), (x - 0.2 * r, y)), fill=blush, width=3)
    draw.line(((x + 1.55 * r, y + 0.9 * r), (x + 0.2 * r, y)), fill=blush, width=3)
    _disc(draw, x, y + 0.25 * r, 0.44 * r, rose)
    _heart_badge(draw, x, y + 0.25 * r, 0.25 * r, paper)
    for dx, dy in ((-2.7, -0.4), (-2.2, 0.6), (2.4, 0.2), (2.8, -0.75)):
        _heart_badge(draw, x + dx * r, y + dy * r, r * 0.19, rose if dy > 0 else blush)
    return image


def draw_garden_tea(template: PhotoTemplate) -> Image.Image:
    green = (76, 126, 79, 255)
    leaf = (143, 174, 113, 255)
    butter = (242, 190, 89, 255)
    milk = (255, 252, 226, 255)
    image = _print_border(template, (243, 251, 221, 255), (198, 221, 172, 255), leaf, green)
    draw = ImageDraw.Draw(image)
    x, y, r = _footer_center(template)
    for dx, dy, size in (
        (-2.2, 0.25, 0.37),
        (-1.15, -0.6, 0.54),
        (0, -1, 0.65),
        (1.1, -0.35, 0.52),
        (2.15, 0.3, 0.39),
    ):
        cx, cy = x + dx * r, y + dy * r
        draw.line(((x, y + 1.13 * r), (cx, cy)), fill=green, width=max(2, int(r * 0.045)))
        for step in range(6):
            angle = math.tau * step / 6
            _disc(
                draw,
                cx + math.cos(angle) * size * r * 0.78,
                cy + math.sin(angle) * size * r * 0.78,
                size * r * 0.44,
                milk,
            )
        _disc(draw, cx, cy, size * r * 0.34, butter)
    for dx, dy in ((-2.6, 0.8), (-2.4, -0.8), (2.5, -0.52), (2.5, 0.9)):
        cx, cy = x + dx * r, y + dy * r
        draw.ellipse((cx - 0.18 * r, cy - 0.36 * r, cx + 0.18 * r, cy + 0.36 * r), fill=leaf)
    return image


def draw_retro_film(template: PhotoTemplate) -> Image.Image:
    amber = (226, 152, 72, 255)
    cream = (253, 210, 134, 255)
    image = _print_border(template, (43, 42, 49, 255), (25, 23, 28, 255), (113, 83, 67, 255), amber)
    draw = ImageDraw.Draw(image)
    w = template.width_px * SS
    for y in range(26, template.height_px * SS - 44, 46):
        for x in (31, w - 41):
            draw.rounded_rectangle((x, y, x + 11, y + 24), radius=3, fill=cream)
    x, y, r = _footer_center(template)
    _disc(draw, x, y, r * 1.22, amber)
    _disc(draw, x, y, r * 1.07, (45, 40, 45, 255))
    for step in range(5):
        angle = math.tau * step / 5
        _disc(draw, x + math.cos(angle) * r * 0.62, y + math.sin(angle) * r * 0.62, r * 0.31, amber)
    _disc(draw, x, y, r * 0.16, cream)
    for direction in (-1, 1):
        for shift in (0, 0.23, 0.46):
            draw.line(
                (
                    (x + direction * r * 1.55, y + shift * r),
                    (x + direction * r * 2.85, y + shift * r),
                ),
                fill=cream,
                width=max(2, int(r * 0.035)),
            )
    return image


def draw_disco_pop(template: PhotoTemplate) -> Image.Image:
    purple = (117, 81, 181, 255)
    light = (240, 229, 255, 255)
    pink = (237, 97, 184, 255)
    lime = (204, 242, 100, 255)
    image = _print_border(template, (245, 231, 255, 255), (199, 174, 255, 255), pink, purple)
    draw = ImageDraw.Draw(image)
    x, y, r = _footer_center(template)
    cell = max(6, round(r * 0.39))
    w = template.width_px * SS
    for column in range(22, w - 22, cell):
        for row in range(2):
            if ((column - 22) // cell + row) % 2:
                top = y + r * 1.3 + row * cell
                if top + cell < template.height_px * SS - 19:
                    draw.rectangle(
                        (column, top, min(column + cell, w - 22), top + cell), fill=light
                    )
    _disc(draw, x, y, r * 1.12, purple)
    _disc(draw, x, y, r, (173, 140, 233, 255))
    for offset in (-0.72, -0.42, -0.12, 0.18, 0.48, 0.78):
        reach = math.sqrt(1 - offset * offset) * r
        draw.line(((x - reach, y + offset * r), (x + reach, y + offset * r)), fill=light, width=3)
        draw.arc(
            (x - r, y - r, x + r, y + r),
            round(90 + offset * 90),
            round(270 - offset * 90),
            fill=purple,
            width=2,
        )
    for dx, dy, size, color in (
        (-2.05, -0.45, 0.42, pink),
        (1.9, -0.6, 0.45, lime),
        (2.55, 0.5, 0.25, pink),
    ):
        _star(draw, x + dx * r, y + dy * r, r * size, color)
    return image


def draw_coastal_club(template: PhotoTemplate) -> Image.Image:
    teal = (42, 129, 134, 255)
    mint = (126, 215, 194, 255)
    foam = (239, 255, 243, 255)
    image = _print_border(template, (224, 251, 232, 255), (101, 205, 190, 255), mint, teal)
    draw = ImageDraw.Draw(image)
    x, y, r = _footer_center(template)
    _disc(draw, x + 0.72 * r, y - 0.47 * r, 0.69 * r, (253, 209, 109, 255))
    width = max(3, int(r * 0.1))
    for row, color in enumerate((teal, foam, teal)):
        points = [
            (x + (i / 16 - 3) * r, y + (row * 0.35 + 0.09 * math.sin(i / 8)) * r) for i in range(97)
        ]
        draw.line(points, fill=color, width=width, joint="curve")
    for offset in (-2.25, -1.78, 2.24):
        _star(draw, x + offset * r, y - 0.7 * r, 0.12 * r, foam)
    return image


def draw_golden_hour(template: PhotoTemplate) -> Image.Image:
    coral = (212, 107, 98, 255)
    peach = (249, 166, 121, 255)
    gold = (254, 220, 147, 255)
    image = _print_border(template, (255, 233, 192, 255), (246, 174, 154, 255), peach, coral)
    draw = ImageDraw.Draw(image)
    x, y, r = _footer_center(template)
    _disc(draw, x, y - 0.27 * r, 1.14 * r, gold)
    _disc(draw, x, y - 0.26 * r, 0.9 * r, peach)
    draw.polygon(
        [
            (x + dx * r, y + dy * r)
            for dx, dy in (
                (-3.2, 0.93),
                (-2.15, -0.18),
                (-1.52, 0.42),
                (-0.74, -0.14),
                (0.06, 0.6),
                (1.16, -0.18),
                (2.62, 0.93),
            )
        ],
        fill=coral,
    )
    draw.polygon(
        [
            (x + dx * r, y + dy * r)
            for dx, dy in ((-2.9, 1.12), (-1.2, 0.42), (-0.2, 0.87), (1.86, 0.28), (3.15, 1.12))
        ],
        fill=(147, 75, 90, 255),
    )
    for dx, dy in ((-2.4, -0.72), (-1.55, -0.91), (2.05, -0.75)):
        _star(draw, x + dx * r, y + dy * r, 0.17 * r, gold)
    return image


DRAWERS: dict[str, Callable[[PhotoTemplate], Image.Image]] = {
    "minimal_light": draw_minimal_light,
    "midnight": draw_midnight,
    "celebration_gold": draw_celebration_gold,
    "rose_letter": draw_rose_letter,
    "garden_tea": draw_garden_tea,
    "retro_film": draw_retro_film,
    "disco_pop": draw_disco_pop,
    "coastal_club": draw_coastal_club,
    "golden_hour": draw_golden_hour,
}


def render(family_id: str, template: PhotoTemplate) -> Image.Image:
    big = DRAWERS[family_id](template)
    image = big.resize((template.width_px, template.height_px), Image.Resampling.LANCZOS)
    clear = Image.new("RGBA", (1, 1), (0, 0, 0, 0))
    for slot in template.slots:
        r = slot.rect
        image.paste(clear.resize((r.w, r.h)), (r.x, r.y))
    return image


def main(out: Path = BUILTIN_DIRECTORY) -> int:
    templates = {t.key: t for t in JsonTemplateRepository().latest()}
    out.mkdir(parents=True, exist_ok=True)
    validator = PillowFrameValidator()
    for frame in builtin_frames():
        sourced = COUPLE_FAMILIES + CHRISTMAS_FAMILIES
        if frame.template_key == SINGLE_STRIP or frame.family in sourced:
            continue  # shared strip artwork or sourced artwork already packaged with the app
        template = templates[frame.template_key]
        if template.version != BUILTIN_TEMPLATE_VERSION:
            raise SystemExit(f"{template.key} is version {template.version}; update the catalogue")
        path = out / frame.filename
        render(frame.family.id, template).save(path, format="PNG", optimize=True)
        report = validator.validate(path.read_bytes(), template)
        print(f"{frame.filename}: {path.stat().st_size} bytes, slots {report.slot_transparency}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
