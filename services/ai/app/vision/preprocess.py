"""Turning uploaded bytes into a decodable RGB image.

The API service strips EXIF before a photo ever reaches this service, so nothing
here reads metadata: the bytes are decoded, bounded and handed to a model. Every
refusal carries a stable ``code`` the caller can branch on, mirroring the error
convention the API already uses (``{"code": ...}``, never prose).
"""

from __future__ import annotations

from io import BytesIO

from PIL import Image, UnidentifiedImageError


class ImageRejected(ValueError):
    """A photo that cannot be analysed.

    Attributes:
        code: Stable machine-readable reason, for example ``"image_too_large"``.
    """

    def __init__(self, code: str, message: str) -> None:
        """Store the code and a human-readable message for logs.

        Args:
            code: Machine-readable reason.
            message: Developer-facing explanation, never sent to a citizen.
        """
        super().__init__(message)
        self.code = code


def decode_image(data: bytes, *, max_bytes: int) -> Image.Image:
    """Decode one uploaded photo into an RGB image.

    Args:
        data: Raw upload bytes (JPEG, PNG or WebP).
        max_bytes: Largest accepted upload.

    Returns:
        Image.Image: A fully decoded, upright RGB image.

    Raises:
        ImageRejected: The upload is empty, too large, or not a decodable image.
    """
    if not data:
        raise ImageRejected("image_empty", "uploaded photo is empty")
    if len(data) > max_bytes:
        raise ImageRejected("image_too_large", f"uploaded photo exceeds {max_bytes} bytes")

    # ``verify()`` checks the container without decoding pixels, which rejects a
    # truncated or spoofed file before it costs memory; it invalidates the object,
    # so the image is opened a second time to read it.
    try:
        with Image.open(BytesIO(data)) as probe:
            probe.verify()
    except (UnidentifiedImageError, OSError, SyntaxError, Image.DecompressionBombError) as exc:
        raise ImageRejected("image_unreadable", "uploaded file is not a readable image") from exc

    try:
        with Image.open(BytesIO(data)) as image:
            return image.convert("RGB")
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise ImageRejected("image_unreadable", "uploaded image could not be decoded") from exc
