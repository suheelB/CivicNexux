"""Problems the community endpoints report, with English and Kannada text.

Same shape as :mod:`app.complaints.errors`: a stable code, an HTTP status and one
sentence per language, so the app can show a sentence the citizen understands even
when it has no translation of its own.
"""

from __future__ import annotations

from typing import Any


class CommunityProblem(Exception):
    """A tracking or community request the API refuses.

    Attributes:
        code: Machine-readable identifier, for example ``own_complaint``.
        status_code: HTTP status the route should return.
        message_en: English sentence shown to the citizen.
        message_kn: Kannada sentence shown to the citizen.
    """

    code = "community_error"
    status_code = 400
    message_en = "The request could not be completed."
    message_kn = "ವಿನಂತಿಯನ್ನು ಪೂರ್ಣಗೊಳಿಸಲು ಸಾಧ್ಯವಾಗಲಿಲ್ಲ."

    def __init__(self, code: str | None = None) -> None:
        """Create the problem, optionally overriding the class-level code.

        Args:
            code: More specific code than the class default.
        """
        if code is not None:
            self.code = code
        super().__init__(self.code)

    def detail(self) -> dict[str, Any]:
        """Return the FastAPI ``detail`` body for this problem."""
        return {"code": self.code, "message": {"en": self.message_en, "kn": self.message_kn}}


class OwnComplaint(CommunityProblem):
    """The reporter tried to support their own complaint."""

    code = "own_complaint"
    status_code = 409
    message_en = "This is your own report, so it is already counted."
    message_kn = "ಇದು ನಿಮ್ಮದೇ ದೂರು, ಆದ್ದರಿಂದ ಇದು ಈಗಾಗಲೇ ಎಣಿಸಲ್ಪಟ್ಟಿದೆ."


class ComplaintNotOpen(CommunityProblem):
    """The complaint is already resolved or closed, so it cannot be supported."""

    code = "complaint_not_open"
    status_code = 409
    message_en = "This problem is already closed, so it cannot be supported."
    message_kn = "ಈ ಸಮಸ್ಯೆ ಈಗಾಗಲೇ ಮುಚ್ಚಲಾಗಿದೆ, ಆದ್ದರಿಂದ ಬೆಂಬಲಿಸಲು ಸಾಧ್ಯವಿಲ್ಲ."


class UpvoteRateLimited(CommunityProblem):
    """The citizen supported too many complaints in the last hour."""

    code = "upvote_rate_limited"
    status_code = 429
    message_en = "You supported several problems just now. Wait a little and try again."
    message_kn = "ನೀವು ಈಗಷ್ಟೇ ಹಲವು ಸಮಸ್ಯೆಗಳನ್ನು ಬೆಂಬಲಿಸಿದ್ದೀರಿ. ಸ್ವಲ್ಪ ಸಮಯದ ನಂತರ ಪ್ರಯತ್ನಿಸಿ."

    def __init__(self, retry_after_seconds: int) -> None:
        """Record how long the caller must wait.

        Args:
            retry_after_seconds: Seconds until the oldest counted upvote leaves the
                one-hour window.
        """
        self.retry_after_seconds = max(1, retry_after_seconds)
        super().__init__()


class ReopenNotAllowed(CommunityProblem):
    """The complaint is not resolved, so there is nothing to reopen."""

    code = "complaint_not_resolved"
    status_code = 409
    message_en = "Only a resolved complaint can be reopened."
    message_kn = "ಪರಿಹರಿಸಲಾದ ದೂರನ್ನು ಮಾತ್ರ ಮತ್ತೆ ತೆರೆಯಬಹುದು."
