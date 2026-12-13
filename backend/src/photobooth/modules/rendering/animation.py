"""A small looping GIF of the accepted shots, in capture order."""

from __future__ import annotations

import io
from collections.abc import Iterable

from PIL import Image, ImageOps


def photo_animation(shots: Iterable[bytes]) -> bytes:
    frames: list[Image.Image] = []
    for jpeg in shots:
        with Image.open(io.BytesIO(jpeg)) as photo:
            # A 4K JPEG decodes at 1/4 or 1/8 for a 640-pixel GIF: much faster, same result.
            photo.draft("RGB", (640, 640))
            if frames:
                image = ImageOps.fit(photo, frames[0].size, Image.Resampling.LANCZOS)
            else:
                photo.thumbnail((640, 640), Image.Resampling.LANCZOS)
                image = photo.copy()
            frames.append(image.convert("RGB").quantize(colors=128))
    if not frames:
        raise ValueError("No photos are available for the animation")
    with io.BytesIO() as buffer:
        frames[0].save(
            buffer,
            format="GIF",
            save_all=True,
            append_images=frames[1:],
            duration=700,
            loop=0,
            disposal=2,
        )
        return buffer.getvalue()
