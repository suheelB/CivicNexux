"""Signed media URLs: which host they are signed for.

A SigV4 signature covers the ``Host`` header, so a URL signed for ``minio:9000``
cannot simply have its host swapped: the phone would get a 403. boto3 signs
locally, so these tests need no network and no MinIO.
"""

from __future__ import annotations

from app.complaints.storage import S3MediaStorage, photo_key, voice_key
from app.core.config import Settings

KEY = photo_key(42, 1)


def _settings(**overrides: object) -> Settings:
    """Return settings for a local MinIO without touching a real environment file."""
    values: dict[str, object] = {
        "s3_endpoint_url": "http://minio:9000",
        "s3_public_endpoint_url": "",
        "s3_bucket_media": "civic-nexus-media",
        "s3_access_key": "civic_minio",
        "s3_secret_key": "civic_minio_local_dev",
        "s3_region": "us-east-1",
    }
    values.update(overrides)
    return Settings(**values)  # type: ignore[arg-type]


def test_urls_are_signed_for_the_internal_endpoint_by_default() -> None:
    url = S3MediaStorage(_settings()).presigned_url(KEY)

    assert url is not None
    assert url.startswith("http://minio:9000/civic-nexus-media/")
    assert "X-Amz-Signature=" in url


def test_urls_are_signed_for_the_public_endpoint_when_one_is_configured() -> None:
    storage = S3MediaStorage(_settings(s3_public_endpoint_url="http://localhost:9000/"))

    url = storage.presigned_url(KEY)

    assert url is not None
    assert url.startswith("http://localhost:9000/civic-nexus-media/complaints/42/photo/01.jpg")
    assert "X-Amz-Signature=" in url


def test_expiry_is_part_of_the_signature() -> None:
    storage = S3MediaStorage(_settings())

    short = storage.presigned_url(KEY, expires_in=60)
    long = storage.presigned_url(KEY, expires_in=3600)

    assert short is not None and long is not None
    assert short != long
    assert "X-Amz-Expires=60" in short
    assert "X-Amz-Expires=3600" in long


def test_photo_and_voice_keys_carry_no_personal_data() -> None:
    assert photo_key(7, 0) == "complaints/7/photo/00.jpg"
    assert voice_key(7, "audio/webm") == "complaints/7/voice.webm"
    assert voice_key(7, "audio/x-unknown") == "complaints/7/voice.bin"
