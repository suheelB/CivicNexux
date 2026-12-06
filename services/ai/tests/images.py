"""Synthetic photos for the AI tests.

No binary fixtures: each helper paints a scene whose measurable properties are
stated in its docstring, so a failing test says what the model was looking at. The
images are crude on purpose - they exercise the heuristic model's features (dark
coverage, bright clutter, green, water colour), not photography.
"""

from __future__ import annotations

import random
from io import BytesIO

from PIL import Image, ImageDraw

CANVAS = (240, 240)
#: Mid-grey asphalt: HSV value 0.55, saturation 0 - no category signal by itself.
ASPHALT = (140, 140, 140)
DARK_HOLE = (30, 28, 26)
WATER = (40, 90, 180)
VEGETATION = (40, 140, 40)
LITTER = (250, 250, 250)


def _canvas() -> Image.Image:
    """Return a plain asphalt-coloured canvas."""
    return Image.new("RGB", CANVAS, ASPHALT)


def pothole_photo() -> Image.Image:
    """Paint a dark hole covering roughly a quarter of the frame.

    Measured: dark coverage ~0.26, sharp edge around it - the shape a pothole
    makes in a photo taken looking down.
    """
    image = _canvas()
    draw = ImageDraw.Draw(image)
    draw.ellipse((50, 50, 190, 190), fill=DARK_HOLE)
    # A lighter rim so the edge is sharp, which the depth cue reads.
    draw.ellipse((46, 46, 194, 194), outline=(200, 200, 200), width=3)
    return image


def garbage_photo() -> Image.Image:
    """Bright litter and vegetation spread over a fifth of the frame each."""
    image = _canvas()
    draw = ImageDraw.Draw(image)
    rng = random.Random(7)
    for _ in range(70):
        left = rng.randint(0, CANVAS[0] - 14)
        top = rng.randint(0, CANVAS[1] - 14)
        draw.rectangle((left, top, left + 12, top + 12), fill=LITTER)
    for _ in range(40):
        left = rng.randint(0, CANVAS[0] - 16)
        top = rng.randint(0, CANVAS[1] - 16)
        draw.rectangle((left, top, left + 15, top + 15), fill=VEGETATION)
    return image


def water_photo() -> Image.Image:
    """Standing water covering the lower half of the frame."""
    image = _canvas()
    ImageDraw.Draw(image).rectangle((0, 120, 240, 240), fill=WATER)
    return image


def wall_photo() -> Image.Image:
    """Paint a plain wall with nothing to analyse."""
    return Image.new("RGB", CANVAS, (150, 150, 150))


def encode(image: Image.Image, fmt: str = "JPEG") -> bytes:
    """Encode an image the way the phone would upload it."""
    buffer = BytesIO()
    image.save(buffer, format=fmt, quality=92)
    return buffer.getvalue()


def image_bytes(kind: str) -> bytes:
    """Return one named sample as upload bytes.

    Args:
        kind: ``pothole``, ``garbage``, ``water`` or ``wall``.

    Returns:
        bytes: A JPEG file.

    Raises:
        KeyError: The name is not a known sample.
    """
    builders = {
        "pothole": pothole_photo,
        "garbage": garbage_photo,
        "water": water_photo,
        "wall": wall_photo,
    }
    return encode(builders[kind]())
