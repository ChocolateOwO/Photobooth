"""Turn the Christmas frame designs into booth frames and their photo templates.

Each design is a picture of a frame whose photo areas are painted black. This script:

1. crops the design to its card (the opaque area) and scales it to the template canvas
   (300 DPI; the canvas keeps the design's shape within a few percent);
2. finds the black photo areas, and erases each one (plus a 3 px margin, so no dark
   edge shows next to the photo) to full transparency;
3. writes `frames_data/builtin/<family>.<template>.png` and the matching
   `templates_data/<template>.v1.json`, whose photo slots are exactly the erased areas.

Run from the repo root (needs Pillow, NumPy and SciPy):

    python scripts/assets/make_christmas_frames.py scripts/assets/christmas_sources
"""

from __future__ import annotations

import io
import json
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[2]
FRAMES_DIR = ROOT / "backend" / "src" / "photobooth" / "frames_data" / "builtin"
TEMPLATES_DIR = ROOT / "backend" / "src" / "photobooth" / "templates_data"
DPI = 300
DARK = 70  # a pixel is part of a photo area when its brightest channel is below this
MARGIN = 3  # erased around each detected photo area, in canvas pixels


@dataclass(frozen=True)
class Design:
    source: str  # file name in the sources folder
    family: str  # frame family id (also the template key)
    width_in: float
    height_in: float
    shots: int


DESIGNS = (
    Design("1.webp", "xmas_santa_peek", 2.5, 6, 2),
    Design("2.webp", "xmas_santa_wave", 3, 7, 4),
    Design("3.png", "xmas_snowy_santa", 3.5, 5, 2),
    Design("4.webp", "xmas_ornaments", 4, 7, 3),
    Design("5.webp", "xmas_gingerbread", 3, 7, 4),
    Design("6.webp", "xmas_jolly_santa", 4, 6, 2),
    Design("7.webp", "xmas_candy_cane", 3, 6, 4),
)


def _crop_to_card(image: Image.Image) -> Image.Image:
    alpha = np.asarray(image.getchannel("A"))
    ys, xs = np.where(alpha > 128)
    return image.crop((int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1))


def _photo_areas(rgba: np.ndarray, count: int) -> list[tuple[int, int, int, int]]:
    """The `count` largest dark areas as (x0, y0, x1, y1), top to bottom.

    Each area is reduced to its solid core: rows and columns that are mostly dark, so a
    decoration touching the area (a mitten, a tree) does not stretch the rectangle.
    """
    dark = (rgba[..., :3].max(axis=2) < DARK) & (rgba[..., 3] > 128)
    labels, n = ndimage.label(dark)
    sizes = ndimage.sum(dark, labels, range(1, n + 1))
    objects = ndimage.find_objects(labels)
    chosen = sorted(np.argsort(-sizes)[:count], key=lambda k: objects[k][0].start)
    areas = []
    for k in chosen:
        region = labels[objects[k]] == k + 1
        rows = region.sum(axis=1)
        cols = region.sum(axis=0)
        solid_rows = np.where(rows >= 0.6 * rows.max())[0]
        solid_cols = np.where(cols >= 0.6 * cols.max())[0]
        y0 = objects[k][0].start + int(solid_rows.min())
        y1 = objects[k][0].start + int(solid_rows.max()) + 1
        x0 = objects[k][1].start + int(solid_cols.min())
        x1 = objects[k][1].start + int(solid_cols.max()) + 1
        areas.append((x0, y0, x1, y1))
    return areas


def _template(design: Design, slots: list[tuple[int, int, int, int]]) -> dict:
    width = round(design.width_in * DPI)
    height = round(design.height_in * DPI)
    title = design.family.removeprefix("xmas_").replace("_", " ").title()
    return {
        "key": design.family,
        "version": 1,
        "name": f"Christmas {title} ({design.shots} shots)",
        "physical": {"width_in": design.width_in, "height_in": design.height_in},
        "dpi": DPI,
        "canvas": {"width": width, "height": height},
        "orientation": "portrait" if height >= width else "landscape",
        "photos_per_output": design.shots,
        "captures_per_session": design.shots,
        "outputs_per_session": 1,
        "output_capture_groups": [list(range(1, design.shots + 1))],
        "slots": [
            {
                "index": i,
                "x": x0,
                "y": y0,
                "w": x1 - x0,
                "h": y1 - y0,
                "fit": "cover",
                "anchor": "center",
            }
            for i, (x0, y0, x1, y1) in enumerate(slots, start=1)
        ],
        "safe_area_inset": 36,
        "bleed": 0,
        "branding_area": None,
        "frame_rules": {
            "format": "PNG",
            "mode": "RGBA",
            "exact_size": True,
            "max_bytes": 10485760,
            "color": "sRGB or untagged",
            "slot_min_transparency": 0.95,
            "animated": False,
        },
    }


def make(design: Design, sources: Path) -> None:
    with Image.open(sources / design.source) as original:
        card = _crop_to_card(original.convert("RGBA"))
    size = (round(design.width_in * DPI), round(design.height_in * DPI))
    canvas = card.resize(size, Image.Resampling.LANCZOS)
    pixels = np.array(canvas)
    slots = []
    for x0, y0, x1, y1 in _photo_areas(pixels, design.shots):
        x0, y0 = max(0, x0 - MARGIN), max(0, y0 - MARGIN)
        x1, y1 = min(size[0], x1 + MARGIN), min(size[1], y1 + MARGIN)
        pixels[y0:y1, x0:x1] = 0  # fully transparent (and black under it)
        slots.append((x0, y0, x1, y1))
    # Areas outside the card stay transparent; clear their colour so no stray RGB is kept.
    pixels[pixels[..., 3] == 0] = 0
    out = io.BytesIO()
    Image.fromarray(pixels, "RGBA").save(out, "PNG", optimize=True)
    (FRAMES_DIR / f"{design.family}.{design.family}.png").write_bytes(out.getvalue())
    template = _template(design, slots)
    (TEMPLATES_DIR / f"{design.family}.v1.json").write_text(
        json.dumps(template, indent=2) + "\n", encoding="utf-8"
    )
    print(design.family, size, [(s[2] - s[0], s[3] - s[1]) for s in slots])


def main() -> None:
    default = Path(__file__).parent / "christmas_sources"
    sources = Path(sys.argv[1]) if len(sys.argv) > 1 else default
    for design in DESIGNS:
        make(design, sources)


if __name__ == "__main__":
    main()
