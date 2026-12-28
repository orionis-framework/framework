"""
Configure log delivery for the application.

Only the selected channel reads ``LOG_PATH`` and the applicable ``LOG_RETENTION``.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from datetime import time
from orionis.environment import Env
from orionis.foundation.config.logging import (
    Channels,
    Chunked,
    Daily,
    Hourly,
    Level,
    Logging,
    Monthly,
    Stack,
    Weekly,
)


@dataclass(frozen=True, kw_only=True)
class BootstrapLogging(Logging):
    """
    Select the default channel and configure log rotation.

    Set a channel's ``path`` explicitly to override its default log destination.
    """

    # ----------------------------------------------------------------------------------
    # queue_capacity : int, optional
    # --- The capacity of the logging queue.
    # --- Zero keeps synchronous logging. A positive capacity enables a bounded
    # --- queue per handler; overflow raises queue.Full and shutdown drains records.
    # ----------------------------------------------------------------------------------
    queue_capacity: int = field(
        default_factory=lambda: Env.get("LOG_QUEUE_CAPACITY", 0),
    )

    # ----------------------------------------------------------------------------------
    # default : str, optional
    # --- The default logging channel name.
    # --- Uses the LOG_CHANNEL env var or "stack" if not set.
    # ----------------------------------------------------------------------------------
    default: str = field(
        default_factory=lambda: Env.get("LOG_CHANNEL", "stack"),
    )

    # ----------------------------------------------------------------------------------
    # channels : Channels | dict, optional
    # --- Configure each channel's environment keys and fallback values here.
    # ----------------------------------------------------------------------------------
    channels: Channels | dict = field(
        default_factory=lambda: Channels(
            # --------------------------------------------------------------------------
            # stack : Stack, optional
            # --- Log file for entries without time or size rotation.
            # --------------------------------------------------------------------------
            stack=Stack(level=Env.get("LOG_LEVEL", Level.INFO)),
            # --------------------------------------------------------------------------
            # hourly : Hourly, optional
            # --- Hourly log rotation with retention measured in hours.
            # --------------------------------------------------------------------------
            hourly=Hourly(level=Env.get("LOG_LEVEL", Level.INFO)),
            # --------------------------------------------------------------------------
            # daily : Daily, optional
            # --- Daily log rotation with a configurable time and retention in days.
            # --------------------------------------------------------------------------
            daily=Daily(
                level=Env.get("LOG_LEVEL", Level.INFO),
                at=Env.get("LOG_ROTATION_TIME", time(hour=0, minute=0, second=0)),
            ),
            # --------------------------------------------------------------------------
            # weekly : Weekly, optional
            # --- Weekly log rotation with retention measured in weeks.
            # --------------------------------------------------------------------------
            weekly=Weekly(level=Env.get("LOG_LEVEL", Level.INFO)),
            # --------------------------------------------------------------------------
            # monthly : Monthly, optional
            # --- Monthly log rotation with retention measured in months.
            # --------------------------------------------------------------------------
            monthly=Monthly(level=Env.get("LOG_LEVEL", Level.INFO)),
            # --------------------------------------------------------------------------
            # chunked : Chunked, optional
            # --- Rotation by file size, with a size limit and a retained file count.
            # --------------------------------------------------------------------------
            chunked=Chunked(
                level=Env.get("LOG_LEVEL", Level.INFO),
                mb_size=Env.get("LOG_MB_SIZE", 10),
                files=Env.get("LOG_FILES", 5),
            ),
        ),
    )
