"""Built-in frame library: finished transparent PNGs packaged with the app (read-only).

The PNGs live in `photobooth/frames_data/builtin/<family>.<layout>.png`. They were drawn offline by
`scripts/assets/make_builtin_frames.py` (never by an in-browser editor) and are checked against the
Phase 2 template rules by the same validator as uploaded frames. Their ids are fixed, so every
installation and every migration refers to the same rows.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from pathlib import Path

BUILTIN_DIRECTORY = Path(__file__).resolve().parents[2] / "frames_data" / "builtin"
BUILTIN_NAMESPACE = uuid.UUID("6f1c2d3e-4b5a-4c6d-8e7f-90a1b2c3d4e5")
BUILTIN_TEMPLATE_VERSION = 1
LAYOUTS = ("strip_2x6", "print_3x4", "print_4x6")
SINGLE_STRIP = "strip_2x6_single"


@dataclass(frozen=True)
class BuiltinFamily:
    id: str
    name: str
    description: str


FAMILIES: tuple[BuiltinFamily, ...] = (
    BuiltinFamily("minimal_light", "Minimal Light", "Warm white paper with fine grey lines."),
    BuiltinFamily("midnight", "Midnight", "Deep blue night sky with stars and a crescent moon."),
    BuiltinFamily(
        "celebration_gold", "Celebration Gold", "Dark espresso with gold borders and confetti."
    ),
)
NEW_FAMILIES: tuple[BuiltinFamily, ...] = (
    BuiltinFamily("rose_letter", "Rose Letter", "Blush stationery with a heart-sealed letter."),
    BuiltinFamily("garden_tea", "Garden Tea", "Soft sage with small flowers and pressed leaves."),
    BuiltinFamily("retro_film", "Retro Film", "Black film stock with warm amber edges."),
    BuiltinFamily("disco_pop", "Disco Pop", "Lavender checks with pink and lime sparkles."),
    BuiltinFamily("coastal_club", "Coastal Club", "Turquoise waves and a gold sun."),
    BuiltinFamily("golden_hour", "Golden Hour", "Peach skies with a coral sunset."),
)
COUPLE_FAMILIES: tuple[BuiltinFamily, ...] = (
    BuiltinFamily("i_love_u", "I LOVE U", "Small red hearts around a love note."),
    BuiltinFamily("you_and_me", "You & Me", "A gold rose engraving on burgundy paper."),
    BuiltinFamily("love_bloom", "Love Bloom", "A floral heart on lilac paper."),
)
# Christmas frames: each design has its own photo layout, so each family is offered in exactly one
# template whose key is the family id (`templates_data/<family>.v1.json`). The PNGs and templates
# are made from the source designs by `scripts/assets/make_christmas_frames.py`.
CHRISTMAS_FAMILIES: tuple[BuiltinFamily, ...] = (
    BuiltinFamily(
        "xmas_santa_peek", "Christmas Santa Peek", "Santa peeks over the title; 2 photos."
    ),
    BuiltinFamily(
        "xmas_santa_wave", "Christmas Santa Wave", "Santa waves by pine trees; 4 photos."
    ),
    BuiltinFamily("xmas_snowy_santa", "Christmas Snowy Santa", "A snowy red card; 2 photos."),
    BuiltinFamily("xmas_ornaments", "Christmas Ornaments", "Ornaments, Santa, a tree; 3 photos."),
    BuiltinFamily("xmas_gingerbread", "Christmas Gingerbread", "Gingerbread and Snap; 4 photos."),
    BuiltinFamily("xmas_jolly_santa", "Christmas Jolly Santa", "Santa with a gift; 2 photos."),
    BuiltinFamily("xmas_candy_cane", "Christmas Candy Cane", "Candy canes and holly; 4 photos."),
)
ANNIVERSARY_FAMILIES: tuple[BuiltinFamily, ...] = (
    BuiltinFamily("xmas_anniversary_duo", "Christmas Anniversary Duo", "2 stacked photos."),
    BuiltinFamily("xmas_anniversary_grid", "Christmas Anniversary Grid", "A 4-photo grid."),
    BuiltinFamily("xmas_anniversary_strip_four", "Christmas Anniversary Strip Four", "4 photos."),
    BuiltinFamily("xmas_anniversary_strip_three", "Christmas Anniversary Strip Three", "3 photos."),
    BuiltinFamily("xmas_anniversary_strip_two", "Christmas Anniversary Strip Two", "2 photos."),
    BuiltinFamily(
        "xmas_anniversary_trio", "Christmas Anniversary Trio", "3 photos in two columns."
    ),
)
# The corrected Christmas designs. They replaced the first seven (removed by migration 0018), so
# they carry the plain names.
CHRISTMAS_VARIANTS = tuple(
    BuiltinFamily(f"{family.id}_new", family.name, family.description)
    for family in CHRISTMAS_FAMILIES
)
ALL_FAMILIES = (
    FAMILIES
    + NEW_FAMILIES
    + COUPLE_FAMILIES
    + CHRISTMAS_FAMILIES
    + ANNIVERSARY_FAMILIES
    + CHRISTMAS_VARIANTS
)
DEFAULT_FAMILY = "midnight"
FAMILY_IDS = tuple(family.id for family in ALL_FAMILIES)


@dataclass(frozen=True)
class BuiltinFrame:
    family: BuiltinFamily
    template_key: str

    @property
    def id(self) -> str:
        return str(uuid.uuid5(BUILTIN_NAMESPACE, f"{self.family.id}/{self.template_key}"))

    @property
    def name(self) -> str:
        return self.family.name

    @property
    def filename(self) -> str:
        # Both strips have the same canvas and slots, so their artwork is shared.
        key = "strip_2x6" if self.template_key == SINGLE_STRIP else self.template_key
        return f"{self.family.id}.{key}.png"

    def read(self, directory: Path = BUILTIN_DIRECTORY) -> bytes:
        return (directory / self.filename).read_bytes()


def original_builtin_frames() -> tuple[BuiltinFrame, ...]:
    return tuple(BuiltinFrame(family, key) for family in FAMILIES for key in LAYOUTS)


def additional_builtin_frames() -> tuple[BuiltinFrame, ...]:
    """The frame rows added after Midnight became available on three-shot strips."""
    old_single_strips = tuple(
        BuiltinFrame(family, SINGLE_STRIP) for family in FAMILIES if family.id != DEFAULT_FAMILY
    )
    return old_single_strips + tuple(
        BuiltinFrame(family, key) for family in NEW_FAMILIES for key in (*LAYOUTS, SINGLE_STRIP)
    )


def couple_builtin_frames() -> tuple[BuiltinFrame, ...]:
    return tuple(
        BuiltinFrame(family, key) for family in COUPLE_FAMILIES for key in (*LAYOUTS, SINGLE_STRIP)
    )


def christmas_builtin_frames() -> tuple[BuiltinFrame, ...]:
    return tuple(BuiltinFrame(family, family.id) for family in CHRISTMAS_FAMILIES)


def christmas_anniversary_frames() -> tuple[BuiltinFrame, ...]:
    return (
        *(BuiltinFrame(family, family.id) for family in ANNIVERSARY_FAMILIES),
        *(
            BuiltinFrame(variant, original.id)
            for variant, original in zip(CHRISTMAS_VARIANTS, CHRISTMAS_FAMILIES, strict=True)
        ),
    )


def builtin_frames() -> tuple[BuiltinFrame, ...]:
    midnight = next(family for family in FAMILIES if family.id == DEFAULT_FAMILY)
    return (
        *original_builtin_frames(),
        BuiltinFrame(midnight, SINGLE_STRIP),
        *additional_builtin_frames(),
        *couple_builtin_frames(),
        *christmas_builtin_frames(),
        *christmas_anniversary_frames(),
    )


def library_frames() -> tuple[BuiltinFrame, ...]:
    """The frames that stay built-in: everything packaged except the Christmas frames (event
    frames the admin manages, migration 0018) and the first Christmas designs (removed)."""
    return tuple(f for f in builtin_frames() if not f.template_key.startswith("xmas_"))


def builtin_frame_id(family_id: str, template_key: str) -> str:
    family = next(f for f in ALL_FAMILIES if f.id == family_id)
    return BuiltinFrame(family, template_key).id
