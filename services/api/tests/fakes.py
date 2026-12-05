"""In-memory doubles for the two side effects of filing a complaint.

The tests assert on these instead of reaching for MinIO and Redis, so the suite
stays fast and offline while still proving that *one* photo upload happened per
photo, that a replay uploads nothing, and that a duplicate never queues AI work.
"""

from __future__ import annotations


class RecordingMediaStorage:
    """A ``MediaStorage`` that keeps objects in a dict."""

    def __init__(self) -> None:
        """Start with an empty store."""
        self.objects: dict[str, tuple[bytes, str]] = {}

    def put(self, key: str, data: bytes, content_type: str) -> None:
        """Record one object."""
        self.objects[key] = (data, content_type)

    def presigned_url(self, key: str, expires_in: int = 3600) -> str | None:
        """Return a fake but stable URL for a stored key."""
        return f"memory://{key}" if key in self.objects else None

    def keys(self) -> list[str]:
        """Return every stored key, sorted, for concise assertions."""
        return sorted(self.objects)


class RecordingAnalysisQueue:
    """An ``AnalysisQueue`` that remembers what it was asked to analyse."""

    def __init__(self) -> None:
        """Start with no jobs."""
        self.enqueued: list[int] = []

    def enqueue(self, complaint_id: int) -> None:
        """Record one job."""
        self.enqueued.append(complaint_id)
