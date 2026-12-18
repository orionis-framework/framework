"""Carry immutable, versioned job data independently of backend state."""

import re
from uuid import UUID
import msgspec
from orionis.queues.exceptions import QueueConfigurationError, QueuePayloadError
from orionis.queues.functions import (
    _is_finite_number,
    validate_name,
    validate_seconds,
)


class JobEnvelope(
    msgspec.Struct,
    frozen=True,
    kw_only=True,
    forbid_unknown_fields=True,
):
    """Carry immutable, versioned job data independently of backend state."""

    id: str
    """Identifier used to correlate or locate this protocol or storage record."""
    job: str
    """Registered job class or type identifier."""
    payload: bytes
    """Serialized data required to execute or restore the job."""
    connection: str
    """Configured connection used to store or dispatch the operation."""
    queue: str
    """Name of the queue receiving or storing the job."""
    max_tries: int
    """Maximum number of execution attempts allowed for the job."""
    timeout: float | None
    """Maximum duration allowed for an execution attempt."""
    backoff: tuple[float, ...]
    """Delay policy applied before retrying a failed attempt."""
    retry_until: float | None = None
    """Deadline after which the job must no longer be retried."""
    version: int = 1
    """Version value used by ``JobEnvelope``."""
    retry_after: float | msgspec.UnsetType = msgspec.UNSET
    """Optional lease duration. Omit it on the wire for connection defaults."""
    unique_key: str | msgspec.UnsetType = msgspec.UNSET
    """SHA-256 digest of the scoped job identity for an opt-in unique dispatch."""
    unique_until_processing: bool | msgspec.UnsetType = msgspec.UNSET
    """Release the uniqueness claim at reservation instead of terminal removal."""

    def __post_init__(self) -> None:
        """
        Reject invalid immutable execution options.

        Returns
        -------
        None
            Validate the envelope without mutating its fields.
        """
        if type(self.version) is not int or self.version != 1:
            message = "Unsupported queue envelope version."
            raise QueuePayloadError(message)
        try:
            UUID(self.id)
        except (ValueError, TypeError, AttributeError) as error:
            message = "Queue envelope id must be a UUID."
            raise QueuePayloadError(message) from error
        if not isinstance(self.job, str) or ":" not in self.job:
            message = "Queue envelope job must identify a registered module and class."
            raise QueuePayloadError(message)
        if not isinstance(self.payload, bytes):
            message = "Queue envelope payload must be bytes."
            raise QueuePayloadError(message)
        validate_name(self.connection, "Connection")
        validate_name(self.queue, "Queue")
        if self.unique_key is not msgspec.UNSET and (
            not isinstance(self.unique_key, str)
            or not re.fullmatch(r"[0-9a-f]{64}", self.unique_key)
        ):
            message = "Queue envelope unique_key must be a SHA-256 hex digest."
            raise QueuePayloadError(message)
        if self.unique_until_processing is not msgspec.UNSET and (
            type(self.unique_until_processing) is not bool
            or self.unique_key is msgspec.UNSET
        ):
            message = "Queue envelope uniqueness mode requires a key and a boolean."
            raise QueuePayloadError(message)
        self._validatePolicy()

    def _validatePolicy(self) -> None:
        """
        Check the attempt budget and all durations carried by the message.

        Returns
        -------
        None
            Leave the connection's default lease for dispatch and worker validation.
        """
        if (
            isinstance(self.max_tries, bool)
            or not isinstance(self.max_tries, int)
            or self.max_tries < 1
        ):
            message = "Queue envelope max_tries must be a positive integer."
            raise QueuePayloadError(message)
        if self.timeout is not None:
            validate_seconds(self.timeout, "Job timeout", positive=True)
        if self.retry_after is not msgspec.UNSET:
            validate_seconds(self.retry_after, "Job retry_after", positive=True)
            if self.timeout is not None and self.timeout >= self.retry_after:
                message = "Job timeout must be shorter than job retry_after."
                raise QueueConfigurationError(message)
        if not isinstance(self.backoff, tuple) or not self.backoff:
            message = "Queue envelope backoff must be a nonempty tuple."
            raise QueuePayloadError(message)
        for delay in self.backoff:
            validate_seconds(delay, "Job backoff")
        if self.retry_until is not None and not _is_finite_number(self.retry_until):
            message = "Queue envelope retry_until must be a finite epoch timestamp."
            raise QueuePayloadError(message)
