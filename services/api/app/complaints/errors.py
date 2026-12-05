"""Problems the complaint API reports, each with English and Kannada text.

Every message carries both languages because the Flutter client shows the text
directly when it has no translation for the code. Kannada is the primary language
of the service area, so it is never a afterthought: a rejection the citizen cannot
read is a rejection they will re-submit.

The HTTP status lives on the class, so a route never has to decide between 413 and
422 twice.
"""

from __future__ import annotations

from typing import Any


class ComplaintProblem(Exception):
    """A request problem with a stable code, an HTTP status and bilingual text.

    Attributes:
        code: Machine-readable identifier, for example ``outside_service_area``.
        status_code: HTTP status the route should return.
        message_en: English sentence shown to the citizen.
        message_kn: Kannada sentence shown to the citizen.
    """

    code = "complaint_error"
    status_code = 400
    message_en = "The complaint could not be processed."
    message_kn = "ದೂರನ್ನು ಪ್ರಕ್ರಿಯೆಗೊಳಿಸಲು ಸಾಧ್ಯವಾಗಲಿಲ್ಲ."

    def __init__(self, code: str | None = None) -> None:
        """Create the problem, optionally overriding the class-level code.

        Args:
            code: More specific code than the class default.
        """
        if code is not None:
            self.code = code
        super().__init__(self.code)

    def detail(self) -> dict[str, Any]:
        """Return the FastAPI ``detail`` body for this problem.

        Returns:
            dict: ``{"code": ..., "message": {"en": ..., "kn": ...}}``.
        """
        return {"code": self.code, "message": {"en": self.message_en, "kn": self.message_kn}}


class OutsideServiceArea(ComplaintProblem):
    """The photo's coordinates fall outside the Davanagere ward polygons."""

    code = "outside_service_area"
    status_code = 422
    message_en = (
        "This location is outside Davanagere city limits. Civic Nexus only accepts "
        "complaints inside Davanagere City Corporation wards."
    )
    message_kn = (
        "ಈ ಸ್ಥಳವು ದಾವಣಗೆರೆ ನಗರ ಮಿತಿಯ ಹೊರಗಿದೆ. ಸಿವಿಕ್ ನೆಕ್ಸಸ್ ದಾವಣಗೆರೆ ನಗರ ನಿಗಮದ ವಾರ್ಡ್‌ಗಳೊಳಗಿನ ದೂರುಗಳನ್ನು ಮಾತ್ರ ಸ್ವೀಕರಿಸುತ್ತದೆ."
    )


class ComplaintNotFound(ComplaintProblem):
    """No complaint with that id is visible to the caller."""

    code = "complaint_not_found"
    status_code = 404
    message_en = "This complaint does not exist, or it is not yours to view."
    message_kn = "ಈ ದೂರು ಅಸ್ತಿತ್ವದಲ್ಲಿಲ್ಲ ಅಥವಾ ನೀವು ಅದನ್ನು ನೋಡಲು ಅನುಮತಿ ಇಲ್ಲ."


class PhotoRejected(ComplaintProblem):
    """An uploaded photo is too large, unreadable or of an unsupported type."""

    status_code = 422
    message_en = "One of the photos could not be accepted."
    message_kn = "ಫೋಟೋಗಳಲ್ಲಿ ಒಂದನ್ನು ಸ್ವೀಕರಿಸಲು ಸಾಧ್ಯವಾಗಲಿಲ್ಲ."


class PhotoTooLarge(PhotoRejected):
    """The photo exceeds ``MAX_PHOTO_BYTES`` before any processing."""

    code = "photo_too_large"
    status_code = 413
    message_en = "Each photo must be 8 MB or smaller."
    message_kn = "ಪ್ರತಿ ಫೋಟೋ 8 MB ಅಥವಾ ಅದಕ್ಕಿಂತ ಕಡಿಮೆ ಇರಬೇಕು."


class PhotoUnreadable(PhotoRejected):
    """The bytes are not an image Pillow can decode."""

    code = "photo_unreadable"
    message_en = "The photo could not be read. Please take it again in the app."
    message_kn = "ಫೋಟೋವನ್ನು ಓದಲು ಸಾಧ್ಯವಾಗಲಿಲ್ಲ. ದಯವಿಟ್ಟು ಆ್ಯಪ್‌ನಲ್ಲಿ ಮತ್ತೊಮ್ಮೆ ತೆಗೆಯಿರಿ."


class PhotoUnsupportedType(PhotoRejected):
    """The declared media type is not JPEG, PNG or WebP."""

    code = "photo_unsupported_type"
    status_code = 415
    message_en = "Photos must be JPEG, PNG or WebP."
    message_kn = "ಫೋಟೋಗಳು JPEG, PNG ಅಥವಾ WebP ಆಗಿರಬೇಕು."


class TooManyPhotos(PhotoRejected):
    """More than three photos were attached."""

    code = "too_many_photos"
    message_en = "Attach between 1 and 3 photos."
    message_kn = "1 ರಿಂದ 3 ಫೋಟೋಗಳನ್ನು ಮಾತ್ರ ಲಗತ್ತಿಸಿ."


class NoPhotos(PhotoRejected):
    """No photo was attached."""

    code = "photos_required"
    message_en = "A complaint needs at least one photo."
    message_kn = "ದೂರಿಗೆ ಕನಿಷ್ಠ ಒಂದು ಫೋಟೋ ಬೇಕು."


class VoiceNoteRejected(ComplaintProblem):
    """The optional voice note is too large or not audio."""

    code = "voice_note_rejected"
    status_code = 415
    message_en = "The voice note must be an audio recording of 5 MB or less."
    message_kn = "ಧ್ವನಿ ಟಿಪ್ಪಣಿ 5 MB ಅಥವಾ ಕಡಿಮೆ ಗಾತ್ರದ ಆಡಿಯೋ ಆಗಿರಬೇಕು."


class StorageUnavailable(ComplaintProblem):
    """The object store refused the uploads."""

    code = "storage_unavailable"
    status_code = 502
    message_en = "The photos could not be saved. Please try again in a moment."
    message_kn = "ಫೋಟೋಗಳನ್ನು ಉಳಿಸಲು ಸಾಧ್ಯವಾಗಲಿಲ್ಲ. ಸ್ವಲ್ಪ ಸಮಯದ ನಂತರ ಮತ್ತೊಮ್ಮೆ ಪ್ರಯತ್ನಿಸಿ."
