"""Unit tests for photo and voice-note processing: no database, no network."""

from __future__ import annotations

from io import BytesIO

import pytest
from app.complaints.errors import (
    PhotoTooLarge,
    PhotoUnreadable,
    PhotoUnsupportedType,
    VoiceNoteRejected,
)
from app.complaints.photos import gps_from_exif, prepare_photo, prepare_voice_note
from PIL import Image

from tests.images import audio_bytes, jpeg_bytes, oversized_bytes, png_bytes

MAX_BYTES = 8 * 1024 * 1024
LIMITS = {"max_bytes": MAX_BYTES, "max_edge": 1600, "jpeg_quality": 82}


def test_photo_keeps_gps_but_drops_every_exif_tag() -> None:
    raw = jpeg_bytes(gps=(14.46, 75.92), make="TestCam")

    processed = prepare_photo(raw, declared_content_type="image/jpeg", **LIMITS)

    assert processed.gps == (14.46, 75.92)
    stored = Image.open(BytesIO(processed.data))
    assert dict(stored.getexif()) == {}
    assert stored.format == "JPEG"
    assert processed.data != raw


def test_photo_without_gps_reports_no_coordinate() -> None:
    raw = jpeg_bytes(make="TestCam")

    processed = prepare_photo(raw, declared_content_type="image/jpeg", **LIMITS)

    assert processed.gps is None
    assert gps_from_exif(Image.open(BytesIO(raw))) is None


def test_large_photo_is_downscaled_to_the_long_edge() -> None:
    raw = jpeg_bytes(size=(2400, 1200))

    processed = prepare_photo(raw, declared_content_type="image/jpeg", **LIMITS)

    assert (processed.width, processed.height) == (1600, 800)
    assert len(processed.data) > 0


def test_small_photo_keeps_its_size() -> None:
    raw = jpeg_bytes(size=(320, 240))

    processed = prepare_photo(raw, declared_content_type="image/jpeg", **LIMITS)

    assert (processed.width, processed.height) == (320, 240)


def test_png_is_converted_to_jpeg() -> None:
    processed = prepare_photo(png_bytes(), declared_content_type="image/png", **LIMITS)

    assert processed.content_type == "image/jpeg"
    assert Image.open(BytesIO(processed.data)).format == "JPEG"


def test_oversized_upload_is_refused_before_decoding() -> None:
    with pytest.raises(PhotoTooLarge) as excinfo:
        prepare_photo(oversized_bytes(MAX_BYTES), declared_content_type="image/jpeg", **LIMITS)

    assert excinfo.value.code == "photo_too_large"
    assert excinfo.value.status_code == 413


def test_bytes_that_are_not_an_image_are_refused() -> None:
    with pytest.raises(PhotoUnreadable):
        prepare_photo(b"not an image at all", declared_content_type="image/jpeg", **LIMITS)


def test_empty_upload_is_refused() -> None:
    with pytest.raises(PhotoUnreadable):
        prepare_photo(b"", declared_content_type="image/jpeg", **LIMITS)


def test_declared_non_image_type_is_refused() -> None:
    with pytest.raises(PhotoUnsupportedType) as excinfo:
        prepare_photo(jpeg_bytes(), declared_content_type="application/pdf", **LIMITS)

    assert excinfo.value.code == "photo_unsupported_type"


def test_octet_stream_is_judged_by_content_not_header() -> None:
    processed = prepare_photo(
        jpeg_bytes(), declared_content_type="application/octet-stream", **LIMITS
    )

    assert processed.content_type == "image/jpeg"


def test_voice_note_is_accepted_when_declared_as_audio() -> None:
    note = prepare_voice_note(
        audio_bytes(), declared_content_type="audio/ogg; codecs=opus", max_bytes=1024
    )

    assert note.content_type == "audio/ogg"
    assert note.data == audio_bytes()


def test_voice_note_must_be_audio() -> None:
    with pytest.raises(VoiceNoteRejected):
        prepare_voice_note(b"text", declared_content_type="text/plain", max_bytes=1024)


def test_voice_note_size_is_bounded() -> None:
    with pytest.raises(VoiceNoteRejected) as excinfo:
        prepare_voice_note(
            audio_bytes(b"x" * 2048), declared_content_type="audio/ogg", max_bytes=1024
        )

    assert excinfo.value.code == "voice_note_too_large"
