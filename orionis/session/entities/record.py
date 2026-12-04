"""Persistent representation of a single session."""

from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from orionis.support import facades


@dataclass(slots=True)
class SessionRecord:
    """
    Persistent representation of a single session.

    This object is the sole exchange currency between the
    ``SessionManager`` and any ``ISessionStore`` implementation.
    It must never be exposed directly to application code.

    Attributes
    ----------
    id : str
        Unique session identifier (URL-safe random token).
    data : dict[str, typing.Any]
        Serialisable payload stored alongside the session.
    expires_at : datetime.datetime
        Expiration instant in the configured application timezone.
    """

    id: str
    data: dict[str, Any]
    expires_at: datetime

    def __post_init__(self) -> None:
        """Expose an aware deadline and keep it serializable by the session stores.

        Returns
        -------
        None
            Normalize the session deadline to the application timezone.
        """
        if self.expires_at.utcoffset() is None:
            message = "Session expiration must include a timezone."
            raise ValueError(message)
        local = self.expires_at.astimezone(facades.DateTime.getZoneInfo())
        # Store codecs accept a native datetime, including its DST fold.
        self.expires_at = datetime.combine(local.date(), local.timetz())
