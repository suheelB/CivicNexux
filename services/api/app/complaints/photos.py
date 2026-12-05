"""Validate, re-encode and EXIF-strip complaint photos.

What happens to an uploaded photo:

1. Its size is checked against ``MAX_PHOTO_BYTES`` *before* anything is decoded, so
   a 100 MB upload costs one read and no memory blow-up.
2. Pillow decodes it, and the GPS IFD is read out and kept in memory.
3. The image is scaled to at most ``MAX_PHOTO_EDGE`` on the long edge and saved as
   a fresh JPEG. Re-encoding drops **all** metadata, which is the point: camera
   serial numbers, owner names, timestamps and phone model are removed.
4. The GPS coordinate that was read in step 2 travels back to the caller and is
   stored in the database (``complaints.photo_meta``), never in the stored file.

So the object in MinIO carries no EXIF at all, and the one useful field survives
where it belongs: next to the complaint, covered by the same deletion rules.
"""

from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO
from typing import Any

from PIL import Image, UnidentifiedImageError

from app.complaints.errors import (
    PhotoTooLarge,
    PhotoUnreadable,
    PhotoUnsupportedType,
    VoiceNoteRejected,
)

# JPEG, PNG and WebP are what Android and iOS produce; anything else is refused.
ALLOWED_IMAGE_TYPES: dict[str, str] = {
    "image/jpeg": "JPEG",
    "image/jpg": "JPEG",
    "image/png": "PNG",
    "image/webp": "WEBP",
}
ALLOWED_PILLOW_FORMATS = frozenset(ALLOWED_IMAGE_TYPES.values())

# Voice notes: Android records 3gp/amr/aac, the web recorder produces webm/ogg.
ALLOWED_AUDIO_PREFIXES = ("audio/",)
ALLOWED_AUDIO_TYPES = frozenset(
    {
        "audio/aac",
        "audio/amr",
        "audio/3gpp",
        "audio/m4a",
        "audio/mp4",
        "audio/mpeg",
        "audio/ogg",
        "audio/wav",
        "audio/webm",
    }
)

# A 50 MP ceiling. Real phone cameras are far below it; anything above is either a
# scan or a decompression bomb, and Pillow refuses to decode it.
Image.MAX_IMAGE_PIXELS = 50_000_000


@dataclass(frozen=True, slots=True)
class ProcessedPhoto:
    """A ready-to-store JPEG plus the metadata worth keeping in the database.

    Attributes:
        data: Encoded JPEG bytes with no EXIF.
        content_type: Always ``image/jpeg``.
        width: Stored pixel width.
        height: Stored pixel height.
        gps: ``(latitude, longitude)`` read from the original EXIF, if present.
    """

    data: bytes
    content_type: str
    width: int
    height: int
    gps: tuple[float, float] | None


@dataclass(frozen=True, slots=True)
class ProcessedVoiceNote:
    """An accepted voice note, stored as uploaded.

    Attributes:
        data: The audio bytes.
        content_type: Normalised media type, for example ``audio/3gpp``.
    """

    data: bytes
    content_type: str


def _rational(value: Any) -> float:
    """Return a GPS EXIF value (rational, tuple or number) as a float."""
    if isinstance(value, tuple) and len(value) == 2:
        numerator, denominator = value
        return float(numerator) / float(denominator) if denominator else 0.0
    return float(value)


def _dms_to_degrees(values: Any) -> float:
    """Convert an EXIF ``(degrees, minutes, seconds)`` triple to decimal degrees."""
    if not isinstance(values, (tuple, list)) or len(values) != 3:
        raise ValueError("GPS coordinate is not a DMS triple")
    degrees, minutes, seconds = (_rational(part) for part in values)
    return degrees + minutes / 60.0 + seconds / 3600.0


def gps_from_exif(image: Image.Image) -> tuple[float, float] | None:
    """Read the GPS coordinate from an image's EXIF, if it has a usable one.

    Args:
        image: Decoded Pillow image, decoded *before* re-encoding.

    Returns:
        tuple[float, float] | None: ``(latitude, longitude)`` or ``None`` when the
        photo has no GPS block or the block is malformed. A malformed GPS block is
        common (screenshots, edited photos) and must never fail an upload.
    """
    try:
        exif = image.getexif()
        gps = exif.get_ifd(0x8825)  # 0x8825 is the GPS IFD pointer
    except (AttributeError, OSError, ValueError):
        return None
    if not gps:
        return None

    try:
        latitude = _dms_to_degrees(gps.get(2))
        longitude = _dms_to_degrees(gps.get(4))
        if gps.get(1) == "S":
            latitude = -latitude
        if gps.get(3) == "W":
            longitude = -longitude
    except (TypeError, ValueError, ZeroDivisionError):
        return None

    if not (-90.0 <= latitude <= 90.0) or not (-180.0 <= longitude <= 180.0):
        return None
    return round(latitude, 6), round(longitude, 6)


def _to_rgb(image: Image.Image) -> Image.Image:
    """Flatten transparency onto white and return an RGB image.

    Args:
        image: Any decoded Pillow image.

    Returns:
        Image: A mode ``RGB`` copy; JPEG has no alpha channel.
    """
    if image.mode == "RGB":
        return image
    if image.mode in {"RGBA", "LA"} or (image.mode == "P" and "transparency" in image.info):
        rgba = image.convert("RGBA")
        flattened = Image.new("RGB", rgba.size, (255, 255, 255))
        flattened.paste(rgba, mask=rgba.split()[-1])
        return flattened
    return image.convert("RGB")


def prepare_photo(
    raw: bytes,
    *,
    declared_content_type: str | None,
    max_bytes: int,
    max_edge: int,
    jpeg_quality: int,
) -> ProcessedPhoto:
    """Validate, downscale and re-encode one uploaded photo.

    Args:
        raw: The uploaded bytes.
        declared_content_type: ``Content-Type`` the client sent. ``None`` and
            ``application/octet-stream`` are accepted and judged by content.
        max_bytes: Largest accepted upload, in bytes.
        max_edge: Longest stored edge, in pixels.
        jpeg_quality: JPEG quality for the stored file, 1-95.

    Returns:
        ProcessedPhoto: JPEG bytes, dimensions and the extracted GPS coordinate.

    Raises:
        PhotoTooLarge: The upload exceeds ``max_bytes``.
        PhotoUnsupportedType: The declared type is not an allowed image type.
        PhotoUnreadable: The bytes are not a decodable image, or the image is too
            large to decode safely.
    """
    if not raw:
        raise PhotoUnreadable()
    if len(raw) > max_bytes:
        raise PhotoTooLarge()

    declared = (declared_content_type or "").split(";")[0].strip().lower()
    if declared and declared != "application/octet-stream" and declared not in ALLOWED_IMAGE_TYPES:
        raise PhotoUnsupportedType()

    try:
        with Image.open(BytesIO(raw)) as opened:
            if opened.format not in ALLOWED_PILLOW_FORMATS:
                raise PhotoUnsupportedType()
            gps = gps_from_exif(opened)
            opened.load()
            rgb = _to_rgb(opened)
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError, Image.DecompressionBombError):
        raise PhotoUnreadable() from None

    rgb.thumbnail((max_edge, max_edge), Image.Resampling.LANCZOS)

    buffer = BytesIO()
    # No ``exif=`` argument: the stored file keeps only pixels.
    rgb.save(buffer, format="JPEG", quality=jpeg_quality, optimize=True, progressive=True)
    return ProcessedPhoto(
        data=buffer.getvalue(),
        content_type="image/jpeg",
        width=rgb.width,
        height=rgb.height,
        gps=gps,
    )


def prepare_voice_note(
    raw: bytes, *, declared_content_type: str | None, max_bytes: int
) -> ProcessedVoiceNote:
    """Validate an optional voice note; audio is stored as recorded.

    Args:
        raw: Uploaded audio bytes.
        declared_content_type: ``Content-Type`` from the client.
        max_bytes: Largest accepted recording, in bytes.

    Returns:
        ProcessedVoiceNote: The bytes and a normalised media type.

    Raises:
        VoiceNoteRejected: The recording is empty, too large, or not audio.
    """
    if not raw:
        raise VoiceNoteRejected("voice_note_empty")
    if len(raw) > max_bytes:
        raise VoiceNoteRejected("voice_note_too_large")

    declared = (declared_content_type or "").split(";")[0].strip().lower()
    if not declared.startswith(ALLOWED_AUDIO_PREFIXES) and declared not in ALLOWED_AUDIO_TYPES:
        raise VoiceNoteRejected("voice_note_not_audio")
    return ProcessedVoiceNote(data=raw, content_type=declared)
