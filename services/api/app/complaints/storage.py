"""Object storage for complaint media, behind a two-method interface.

The API only ever needs to *put* bytes and *sign* a read URL, so the interface is
that small. MinIO in development and any S3-compatible store in production differ
only in endpoint and credentials, both of which come from the environment.

Photos live at ``complaints/<id>/photo/00.jpg`` and voice notes at
``complaints/<id>/voice.webm``: keys are derived from database ids, so a key in a
database dump cannot be guessed from a phone number.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Protocol

from app.complaints.errors import StorageUnavailable
from app.core.config import Settings

if TYPE_CHECKING:  # pragma: no cover - typing only
    from mypy_boto3_s3.client import S3Client

logger = logging.getLogger(__name__)

SIGNED_URL_TTL_SECONDS = 3600


class MediaStorage(Protocol):
    """Where complaint media goes."""

    def put(self, key: str, data: bytes, content_type: str) -> None:
        """Store ``data`` under ``key``, overwriting any previous object."""
        ...

    def get(self, key: str) -> bytes | None:
        """Return an object's bytes, or ``None`` when it is missing or unreadable."""
        ...

    def presigned_url(self, key: str, expires_in: int = SIGNED_URL_TTL_SECONDS) -> str | None:
        """Return a time-limited read URL for ``key``, or ``None`` if unsupported."""
        ...


def photo_key(complaint_id: int, index: int) -> str:
    """Return the object key for the ``index``-th photo of a complaint.

    Args:
        complaint_id: Database id of the complaint.
        index: Zero-based position in the upload.

    Returns:
        str: For example ``complaints/42/photo/01.jpg``.
    """
    return f"complaints/{complaint_id}/photo/{index:02d}.jpg"


def voice_key(complaint_id: int, content_type: str) -> str:
    """Return the object key for a complaint's voice note.

    Args:
        complaint_id: Database id of the complaint.
        content_type: Media type, used to pick a file extension.

    Returns:
        str: For example ``complaints/42/voice.ogg``.
    """
    extension = {
        "audio/webm": "webm",
        "audio/ogg": "ogg",
        "audio/mpeg": "mp3",
        "audio/mp4": "m4a",
        "audio/m4a": "m4a",
        "audio/aac": "aac",
        "audio/wav": "wav",
        "audio/3gpp": "3gp",
        "audio/amr": "amr",
    }.get(content_type, "bin")
    return f"complaints/{complaint_id}/voice.{extension}"


class S3MediaStorage:
    """MinIO / S3 implementation of :class:`MediaStorage`.

    The bucket is created on first use when it is missing, so a fresh development
    stack works without a manual ``mc mb`` step.
    """

    def __init__(self, settings: Settings) -> None:
        """Configure the client lazily from application settings.

        Args:
            settings: Provides endpoint, region, credentials and bucket name.
        """
        self._settings = settings
        self._client: S3Client | None = None
        self._signing_client: S3Client | None = None
        self._bucket_ready = False

    def _make_client(self, endpoint_url: str) -> S3Client:
        """Return a SigV4, path-style client for one endpoint.

        Args:
            endpoint_url: S3-compatible endpoint, for example ``http://minio:9000``.

        Returns:
            S3Client: A configured boto3 client.
        """
        import boto3
        from botocore.config import Config

        return boto3.client(
            "s3",
            endpoint_url=endpoint_url,
            region_name=self._settings.s3_region,
            aws_access_key_id=self._settings.s3_access_key,
            aws_secret_access_key=self._settings.s3_secret_key,
            use_ssl=self._settings.s3_use_ssl,
            config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
        )

    def _s3(self) -> S3Client:
        """Return the client used for uploads on the API's own endpoint.

        Returns:
            S3Client: Lazily created client.
        """
        if self._client is None:
            self._client = self._make_client(self._settings.s3_endpoint_url)
        return self._client

    def _signer(self) -> S3Client:
        """Return the client used to sign URLs handed to clients.

        A SigV4 signature covers the ``Host`` header, so rewriting a signed URL to
        another host invalidates it. When the store is published under a different
        name than the API sees (``minio:9000`` inside compose, ``localhost:9000``
        for the phone), the URL must be signed *for the public host*.

        Returns:
            S3Client: A client for the public endpoint, or the internal one when no
            public endpoint is configured.
        """
        public = self._settings.s3_public_endpoint_url.strip()
        if not public:
            return self._s3()
        if self._signing_client is None:
            self._signing_client = self._make_client(public)
        return self._signing_client

    def _ensure_bucket(self) -> None:
        """Create the media bucket when it does not exist yet."""
        if self._bucket_ready:
            return
        from botocore.exceptions import ClientError

        client = self._s3()
        bucket = self._settings.s3_bucket_media
        try:
            client.head_bucket(Bucket=bucket)
        except ClientError:
            try:
                client.create_bucket(Bucket=bucket)
                logger.info("created media bucket %s", bucket)
            except ClientError as exc:  # pragma: no cover - needs a broken MinIO
                raise StorageUnavailable() from exc
        self._bucket_ready = True

    def put(self, key: str, data: bytes, content_type: str) -> None:
        """Upload one object.

        Args:
            key: Destination object key.
            data: Object bytes.
            content_type: Media type stored with the object.

        Raises:
            StorageUnavailable: The object store rejected the upload.
        """
        from botocore.exceptions import BotoCoreError, ClientError

        try:
            self._ensure_bucket()
            self._s3().put_object(
                Bucket=self._settings.s3_bucket_media,
                Key=key,
                Body=data,
                ContentType=content_type,
                CacheControl="private, max-age=0",
            )
        except (BotoCoreError, ClientError) as exc:
            logger.warning("object upload failed: %s", type(exc).__name__)
            raise StorageUnavailable() from exc

    def get(self, key: str) -> bytes | None:
        """Download one object for the AI analysis job.

        A missing object is a normal outcome (a complaint edited by hand, a
        retention policy), so it returns ``None`` and lets the caller fall back to
        manual review instead of raising.

        Args:
            key: Object key.

        Returns:
            bytes | None: The stored bytes, or ``None`` when they cannot be read.
        """
        from botocore.exceptions import BotoCoreError, ClientError

        try:
            response = self._s3().get_object(Bucket=self._settings.s3_bucket_media, Key=key)
            return bytes(response["Body"].read())
        except (BotoCoreError, ClientError, KeyError) as exc:
            logger.warning("could not read object %s: %s", key, type(exc).__name__)
            return None

    def presigned_url(self, key: str, expires_in: int = SIGNED_URL_TTL_SECONDS) -> str | None:
        """Return a signed GET URL for ``key``.

        Args:
            key: Object key.
            expires_in: Seconds the URL stays valid.

        Returns:
            str | None: The URL, or ``None`` when signing is unavailable.
        """
        from botocore.exceptions import BotoCoreError, ClientError

        try:
            return self._signer().generate_presigned_url(
                "get_object",
                Params={"Bucket": self._settings.s3_bucket_media, "Key": key},
                ExpiresIn=expires_in,
            )
        except (BotoCoreError, ClientError):
            logger.warning("could not sign a media URL")
            return None
