"""Small image builders for the upload tests.

Photos are generated in memory: no binary fixtures in the repository, and every
test states exactly what the camera would have produced (size, format, EXIF).
"""

from __future__ import annotations

from io import BytesIO

from PIL import Image


def _image(size: tuple[int, int], colour: str = "grey") -> Image.Image:
    """Return a plain RGB image of the given size."""
    return Image.new("RGB", size, colour)


def jpeg_bytes(
    size: tuple[int, int] = (320, 240),
    *,
    gps: tuple[float, float] | None = None,
    make: str | None = None,
) -> bytes:
    """Build a JPEG, optionally carrying camera EXIF.

    Args:
        size: Pixel dimensions.
        gps: ``(latitude, longitude)`` in decimal degrees to embed as GPS EXIF.
        make: Camera make to embed in the ordinary EXIF IFD.

    Returns:
        bytes: A complete JPEG file.
    """
    image = _image(size)
    buffer = BytesIO()

    if gps is None and make is None:
        image.save(buffer, format="JPEG", quality=85)
        return buffer.getvalue()

    exif = Image.Exif()
    if make is not None:
        exif[0x010F] = make  # Make
    if gps is not None:
        latitude, longitude = gps
        gps_ifd = exif.get_ifd(0x8825)
        gps_ifd[1] = "N" if latitude >= 0 else "S"
        gps_ifd[2] = (
            float(abs(int(latitude))),
            float(abs(int(latitude * 60) % 60)),
            float(abs(latitude) * 3600 % 60),
        )
        gps_ifd[3] = "E" if longitude >= 0 else "W"
        gps_ifd[4] = (
            float(abs(int(longitude))),
            float(abs(int(longitude * 60) % 60)),
            float(abs(longitude) * 3600 % 60),
        )
    image.save(buffer, format="JPEG", quality=85, exif=exif)
    return buffer.getvalue()


def png_bytes(size: tuple[int, int] = (200, 150)) -> bytes:
    """Build a PNG, the format a screenshot arrives in."""
    buffer = BytesIO()
    _image(size, "white").save(buffer, format="PNG")
    return buffer.getvalue()


def oversized_bytes(limit: int) -> bytes:
    """Return bytes larger than ``limit`` that still start like a JPEG.

    Starts with the JPEG SOI marker, so only the size check can be the reason the
    upload is refused.
    """
    return b"\xff\xd8" + b"\x00" * (limit + 16)


def audio_bytes(content: bytes = b"OggS-fake-audio") -> bytes:
    """Return a stand-in voice note."""
    return content
