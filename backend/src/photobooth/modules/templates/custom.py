"""Photo sizes made from an uploaded frame of any size: its transparent holes are the photos.

A frame drawn at any pixel size is accepted as it is. Each clear hole big enough for a photo
becomes one photo area (its bounding box: the photo fills the hole and the frame's own pixels stay
on top, so rounded or shaped holes look as drawn), numbered in reading order. The layout is kept
in the database (`custom_templates`, migration 0018) and served like any packaged layout.
"""

from __future__ import annotations

import hashlib
import io
import json
import threading
import warnings
from collections import deque
from dataclasses import asdict, replace
from datetime import UTC, datetime
from typing import Any

import numpy as np
from PIL import Image
from sqlalchemy import Engine, Integer, String, Text, select
from sqlalchemy.orm import Mapped, mapped_column, sessionmaker

from photobooth.core.db import Base, UtcDateTime
from photobooth.modules.templates.domain import (
    FrameRules,
    PhotoTemplate,
    TemplateError,
    TemplateRepository,
)
from photobooth.modules.templates.repository import parse_template

CUSTOM_PREFIX = "custom_"
DPI = 300
TRANSPARENT_ALPHA = 8
MAX_PHOTOS = 12
MIN_AREA = 0.01  # a photo hole covers at least this share of the picture
MIN_FILL = 0.5  # and at least this share of its own box (a thin transparent margin is not one)
LABEL_SIDE = 500  # holes are found on a copy at most this many pixels a side, then measured
MAX_BYTES = 25 * 1024 * 1024
RULES = FrameRules(
    format="PNG",
    mode="RGBA",
    exact_size=True,
    max_bytes=MAX_BYTES,
    color="sRGB or untagged",
    # Only the hole is clear; whatever the frame draws over the photo's box stays on top.
    slot_min_transparency=MIN_FILL,
    animated=False,
)


class NoPhotoAreaError(ValueError):
    """The picture has no clear hole a photo could show through."""


def is_custom(key: str) -> bool:
    return key.startswith(CUSTOM_PREFIX)


def _alpha(data: bytes) -> np.ndarray:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data), formats=("PNG",)) as image:
                image.load()
                if "A" not in image.getbands() and "transparency" not in image.info:
                    raise NoPhotoAreaError(
                        "The frame has no transparency: erase the photo areas and save it as a "
                        "PNG with an alpha channel (RGBA)."
                    )
                return np.asarray(image.convert("RGBA").getchannel("A"))
    except NoPhotoAreaError:
        raise
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombWarning) as exc:
        raise NoPhotoAreaError("The frame must be a valid PNG file.") from exc


def _components(mask: np.ndarray) -> list[list[tuple[int, int]]]:
    """4-connected groups of True cells (the mask is small: at most LABEL_SIDE a side)."""
    height, width = mask.shape
    seen = np.zeros_like(mask, dtype=bool)
    groups: list[list[tuple[int, int]]] = []
    for y, x in zip(*np.nonzero(mask), strict=True):
        if seen[y, x]:
            continue
        seen[y, x] = True
        cells = [(int(y), int(x))]
        queue = deque(cells)
        while queue:
            cy, cx = queue.popleft()
            for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
                if 0 <= ny < height and 0 <= nx < width and mask[ny, nx] and not seen[ny, nx]:
                    seen[ny, nx] = True
                    cells.append((ny, nx))
                    queue.append((ny, nx))
        groups.append(cells)
    return groups


def find_photo_areas(data: bytes) -> tuple[int, int, list[tuple[int, int, int, int]]]:
    """The picture's size and its photo holes as (x, y, w, h), in reading order."""
    alpha = _alpha(data)
    height, width = alpha.shape
    clear = alpha <= TRANSPARENT_ALPHA
    step = max(1, -(-max(width, height) // LABEL_SIDE))
    small = clear[::step, ::step]
    areas: list[tuple[int, int, int, int]] = []
    for cells in _components(small):
        ys = [y for y, _ in cells]
        xs = [x for _, x in cells]
        # Measure the hole exactly on the full picture, inside the coarse box found above.
        x0, y0 = max(0, (min(xs) - 1) * step), max(0, (min(ys) - 1) * step)
        x1, y1 = min(width, (max(xs) + 2) * step), min(height, (max(ys) + 2) * step)
        window = clear[y0:y1, x0:x1]
        rows = np.nonzero(window.any(axis=1))[0]
        cols = np.nonzero(window.any(axis=0))[0]
        if rows.size == 0:
            continue
        top, bottom = y0 + int(rows[0]), y0 + int(rows[-1]) + 1
        left, right = x0 + int(cols[0]), x0 + int(cols[-1]) + 1
        w, h = right - left, bottom - top
        count = int(clear[top:bottom, left:right].sum())
        if count < MIN_AREA * width * height or count < MIN_FILL * w * h:
            continue
        areas.append((left, top, w, h))
    if not areas:
        raise NoPhotoAreaError(
            "No photo area was found: erase each place a photo should show so it is fully "
            "transparent."
        )
    if len(areas) > MAX_PHOTOS:
        raise NoPhotoAreaError(
            f"The frame has {len(areas)} transparent areas; at most {MAX_PHOTOS} photos fit "
            "one frame."
        )
    return width, height, _reading_order(areas)


def _reading_order(areas: list[tuple[int, int, int, int]]) -> list[tuple[int, int, int, int]]:
    """Top to bottom; areas side by side (middles at about the same height) left to right."""
    rows: list[list[tuple[int, int, int, int]]] = []
    for area in sorted(areas, key=lambda a: a[1] + a[3] / 2):
        middle = area[1] + area[3] / 2
        if rows:
            last = rows[-1]
            reach = min(a[3] for a in last) / 2
            if abs(middle - (last[0][1] + last[0][3] / 2)) <= reach:
                last.append(area)
                continue
        rows.append([area])
    return [area for row in rows for area in sorted(row)]


def _shots(count: int) -> str:
    return "1 shot" if count == 1 else f"{count} shots"


def custom_layout(data: bytes, name: str) -> PhotoTemplate:
    """The layout an uploaded frame describes; the same picture always gets the same key."""
    width, height, areas = find_photo_areas(data)
    count = len(areas)
    raw: dict[str, Any] = {
        "key": CUSTOM_PREFIX + hashlib.sha256(data).hexdigest()[:16],
        "version": 1,
        "name": f"{name} ({_shots(count)})",
        # Inches only label the size; 4 decimals keep inches x DPI equal to the pixel size.
        "physical": {"width_in": round(width / DPI, 4), "height_in": round(height / DPI, 4)},
        "dpi": DPI,
        "canvas": {"width": width, "height": height},
        "orientation": "portrait" if height >= width else "landscape",
        "photos_per_output": count,
        "captures_per_session": count,
        "outputs_per_session": 1,
        "output_capture_groups": [list(range(1, count + 1))],
        "slots": [
            {"index": i, "x": x, "y": y, "w": w, "h": h, "fit": "cover", "anchor": "center"}
            for i, (x, y, w, h) in enumerate(areas, start=1)
        ],
        "safe_area_inset": min(36, (min(width, height) - 1) // 2),
        "bleed": 0,
        "branding_area": None,
        "frame_rules": asdict(RULES),
    }
    try:
        return parse_template(raw)
    except TemplateError as exc:
        raise NoPhotoAreaError(
            "The transparent areas of this frame can not be used as photo areas (two of them "
            "overlap): keep each photo area a separate hole."
        ) from exc


def template_json(template: PhotoTemplate) -> str:
    return json.dumps(
        {
            "key": template.key,
            "version": template.version,
            "name": template.name,
            "physical": {"width_in": template.width_in, "height_in": template.height_in},
            "dpi": template.dpi,
            "canvas": {"width": template.width_px, "height": template.height_px},
            "orientation": template.orientation.value,
            "photos_per_output": template.photos_per_output,
            "captures_per_session": template.captures_per_session,
            "outputs_per_session": template.outputs_per_session,
            "output_capture_groups": [list(g) for g in template.output_capture_groups],
            "slots": [
                {
                    "index": s.index,
                    "x": s.rect.x,
                    "y": s.rect.y,
                    "w": s.rect.w,
                    "h": s.rect.h,
                    "fit": s.fit,
                    "anchor": s.anchor,
                }
                for s in template.slots
            ],
            "safe_area_inset": template.safe_area_inset,
            "bleed": template.bleed,
            "branding_area": None,
            "frame_rules": asdict(template.frame_rules),
        }
    )


class CustomTemplateRow(Base):
    __tablename__ = "custom_templates"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    version: Mapped[int] = mapped_column(Integer, primary_key=True)
    definition: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime(), nullable=False)


class LayeredTemplateRepository(TemplateRepository):
    """The packaged layouts plus those made from uploaded frames (kept in the database)."""

    def __init__(self, packaged: TemplateRepository, engine: Engine) -> None:
        self._packaged = tuple(packaged.all())
        self._sessions = sessionmaker(engine, expire_on_commit=False)
        self._lock = threading.Lock()
        self._custom: tuple[PhotoTemplate, ...] | None = None

    def _load(self) -> tuple[PhotoTemplate, ...]:
        if self._custom is None:
            with self._sessions() as session:
                rows = session.scalars(select(CustomTemplateRow)).all()
            self._custom = tuple(parse_template(json.loads(row.definition)) for row in rows)
        return self._custom

    def all(self) -> list[PhotoTemplate]:
        with self._lock:
            return [*self._packaged, *self._load()]

    def make(self, data: bytes, name: str) -> PhotoTemplate:
        """The layout an uploaded frame describes (NoPhotoAreaError, a ValueError, if none)."""
        return custom_layout(data, name)

    def owns(self, key: str) -> bool:
        return is_custom(key)

    def add(self, template: PhotoTemplate) -> PhotoTemplate:
        """Keep a layout made from an upload; the same picture again gets the layout it has."""
        with self._lock:
            custom = self._load()
            for existing in custom:
                if (existing.key, existing.version) == (template.key, template.version):
                    return existing
            with self._sessions.begin() as session:
                session.add(
                    CustomTemplateRow(
                        key=template.key,
                        version=template.version,
                        definition=template_json(template),
                        created_at=datetime.now(UTC),
                    )
                )
            self._custom = (*custom, template)
            return template

    def rename(self, key: str, name: str) -> None:
        """A custom layout is named after its frame: it follows the frame's new name."""
        with self._lock:
            custom = self._load()
            for index, existing in enumerate(custom):
                if existing.key != key:
                    continue
                renamed = replace(existing, name=f"{name} ({_shots(len(existing.slots))})")
                with self._sessions.begin() as session:
                    row = session.get(CustomTemplateRow, (existing.key, existing.version))
                    if row is not None:
                        row.definition = template_json(renamed)
                self._custom = (*custom[:index], renamed, *custom[index + 1 :])
