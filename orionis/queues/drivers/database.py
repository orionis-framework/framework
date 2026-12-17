# ruff: noqa: TC001
# Keep constructor and driver annotations available for runtime inspection.
"""Persist queued jobs using atomic conditional updates and expiring leases."""

import asyncio
import math
from typing import Self
from uuid import uuid4
import msgspec
from orionis.database.contracts.connection import IConnection
from orionis.orm.query.expressions import (
    AggregateClause,
    AggregateFunction,
    DeletePlan,
    InsertPlan,
    OrderClause,
    SelectPlan,
    UpdatePlan,
    WhereClause,
    WhereType,
)
from orionis.queues._database import _DatabaseStorage
from orionis.queues.contracts.driver import IQueueDriver
from orionis.queues.entities.envelope import JobEnvelope
from orionis.queues.entities.reserved_job import ReservedJob
from orionis.queues.exceptions import QueueStorageError
from orionis.queues.functions import current_time, validate_name, validate_seconds
from orionis.queues.schema import build_jobs_table

_ENCODER = msgspec.json.Encoder()
"""Encoder used by ``database``."""
_CLAIM_ROUNDS = 100
"""Claim rounds value used by ``database``."""


class _LeaseOptions(msgspec.Struct):
    """Read only the lease override without decoding the job's binary state."""

    retry_after: float | None = None
    """Reservation lifetime in seconds when supplied by the producer."""


_LEASE_DECODER = msgspec.json.Decoder(_LeaseOptions)
"""Read lease options from a candidate before the conditional update."""


def _lease_duration(payload: bytes, default: float) -> float:
    """
    Pick the job's lease, keeping malformed envelopes claimable for failure handling.

    Parameters
    ----------
    payload : bytes
        Stored JSON envelope.
    default : float
        Connection lease duration in seconds.

    Returns
    -------
    float
        Positive duration for this reservation.
    """
    try:
        duration = _LEASE_DECODER.decode(payload).retry_after
    except msgspec.DecodeError, RecursionError:
        return default
    if duration is None or not math.isfinite(duration) or duration <= 0:
        return default
    return duration


def eligible_clauses(queue: str, now: float) -> list[WhereClause]:
    """
    Build predicates for an available or expired queue row.

    Parameters
    ----------
    queue : str
        Logical queue whose jobs are eligible.
    now : float
        Current epoch timestamp.

    Returns
    -------
    list of orionis.orm.query.WhereClause
        Predicates shared by candidate lookup and atomic claim.
    """
    return [
        WhereClause("queue", value=queue),
        WhereClause("available_at", operator="<=", value=now),
        WhereClause(
            "",
            where_type=WhereType.NESTED,
            value=[
                WhereClause("reserved_until", where_type=WhereType.NULL),
                WhereClause(
                    "reserved_until",
                    operator="<=",
                    value=now,
                    boolean="or",
                ),
            ],
        ),
    ]


class DatabaseQueueDriver(_DatabaseStorage, IQueueDriver):
    """Persist queued jobs using atomic conditional updates and expiring leases."""

    __slots__ = ("_connection", "_definition", "_ready", "_ready_lock")
    """Declare the instance attribute slots reserved by this class."""

    def __init__(self: Self, connection: IConnection, table: str = "jobs") -> None:
        """
        Bind the queue driver to a framework database connection.

        Parameters
        ----------
        connection : orionis.database.contracts.IConnection
            Shared framework connection used for queue persistence.
        table : str, optional
            Logical table name, with the connection prefix applied by DB.

        Returns
        -------
        None
            Complete the documented operation without returning a value.
        """
        if not connection.supportsUniqueConstraints():
            error_msg = (
                "Database queues require enforced unique constraints "
                "to guarantee one row per job and exclusive reservations."
            )
            raise QueueStorageError(error_msg)
        self._connection = connection
        """Shared framework connection used for queue persistence."""
        self._definition = build_jobs_table(table)
        """Original declaration from which runtime metadata was compiled."""
        self._ready = False
        """Ready flag used by ``DatabaseQueueDriver``."""
        self._ready_lock = asyncio.Lock()
        """Synchronization primitive controlling access to ready lock."""

    async def push(self: Self, envelope: JobEnvelope, delay: float = 0) -> str:
        """
        Store an envelope for immediate or delayed consumption.

        Parameters
        ----------
        envelope : orionis.queues.JobEnvelope
            Immutable serialized job configuration and state.
        delay : float, optional
            Seconds before the job becomes available.

        Returns
        -------
        str
            Persisted job identifier.
        """
        delay = validate_seconds(delay, "delay")
        await self._ensureSchema()
        now = current_time()
        await self._connection.insert(
            InsertPlan(
                table=self._definition,
                values=[
                    {
                        "id": envelope.id,
                        "queue": envelope.queue,
                        "payload": _ENCODER.encode(envelope),
                        "attempts": 0,
                        "available_at": now + delay,
                        "reserved_until": None,
                        "reservation_token": None,
                        "created_at": now,
                    },
                ],
            ),
        )
        return envelope.id

    async def reserve(
        self: Self,
        queues: tuple[str, ...],
        retry_after: float,
    ) -> ReservedJob | None:
        """
        Claim one eligible job in queue priority order.

        Parameters
        ----------
        queues : tuple of str
            Logical queues ordered from highest to lowest priority.
        retry_after : float
            Default lease duration in seconds for jobs without an override.

        Returns
        -------
        orionis.queues.entities.reserved_job.ReservedJob or None
            Acquired reservation, or no available job.

        Raises
        ------
        orionis.queues.exceptions.QueueStorageError
            If an ambient transaction would prevent committing the claim.
        """
        retry_after = validate_seconds(retry_after, "retry_after", positive=True)
        if self._connection.inTransaction():
            error_msg = (
                "Queue reservations must run outside an active database "
                "transaction so the acquired lease is committed before execution."
            )
            raise QueueStorageError(error_msg)
        await self._ensureSchema()
        for queue in queues:
            validate_name(queue, "queue")
            for _ in range(_CLAIM_ROUNDS):
                now = current_time()
                rows = await self._connection.select(
                    SelectPlan(
                        table=self._definition,
                        wheres=eligible_clauses(queue, now),
                        orders=[
                            OrderClause("available_at"),
                            OrderClause("created_at"),
                            OrderClause("id"),
                        ],
                        limit_value=1,
                    ),
                )
                if not rows:
                    break
                row = rows[0]
                attempts = row["attempts"] + 1
                token = uuid4().hex
                payload = bytes(row["payload"])
                duration = _lease_duration(payload, retry_after)
                now = current_time()
                reserved_until = now + duration
                # Acquire only if the observed row remains eligible and unchanged.
                claimed = await self._connection.update(
                    UpdatePlan(
                        table=self._definition,
                        values={
                            "attempts": attempts,
                            "reservation_token": token,
                            "reserved_until": reserved_until,
                        },
                        wheres=[
                            WhereClause("id", value=row["id"]),
                            WhereClause("attempts", value=row["attempts"]),
                            *eligible_clauses(queue, now),
                        ],
                    ),
                )
                if claimed == 1:
                    return ReservedJob(
                        id=row["id"],
                        payload=payload,
                        queue=queue,
                        attempts=attempts,
                        token=token,
                        reserved_until=reserved_until,
                    )
        return None

    def _ownershipClauses(self: Self, reserved: ReservedJob) -> list[WhereClause]:
        """
        Require a current, unexpired reservation for a transition.

        Parameters
        ----------
        reserved : orionis.queues.entities.reserved_job.ReservedJob
            Reservation whose ownership must still hold.

        Returns
        -------
        list of orionis.orm.query.WhereClause
            Predicates fencing reclaimed and expired reservations.
        """
        return [
            WhereClause("id", value=reserved.id),
            WhereClause("reservation_token", value=reserved.token),
            WhereClause("reserved_until", operator=">", value=current_time()),
        ]

    async def release(self: Self, reserved: ReservedJob, delay: float = 0) -> bool:
        """
        Release an owned reservation for another attempt.

        Parameters
        ----------
        reserved : orionis.queues.entities.reserved_job.ReservedJob
            Reservation owned by the releasing worker.
        delay : float, optional
            Seconds before the job becomes available again.

        Returns
        -------
        bool
            Whether a current reservation was released.
        """
        delay = validate_seconds(delay, "delay")
        return (
            await self._connection.update(
                UpdatePlan(
                    table=self._definition,
                    values={
                        "available_at": current_time() + delay,
                        "reserved_until": None,
                        "reservation_token": None,
                    },
                    wheres=self._ownershipClauses(reserved),
                ),
            )
            == 1
        )

    async def delete(self: Self, reserved: ReservedJob) -> bool:
        """
        Acknowledge an owned reservation by removing its row.

        Parameters
        ----------
        reserved : orionis.queues.entities.reserved_job.ReservedJob
            Reservation owned by the acknowledging worker.

        Returns
        -------
        bool
            Whether a current reservation was removed.
        """
        return (
            await self._connection.delete(
                DeletePlan(
                    table=self._definition,
                    wheres=self._ownershipClauses(reserved),
                ),
            )
            == 1
        )

    async def size(self: Self, queue: str) -> int:
        """
        Count ready, delayed, and reserved jobs in one queue.

        Parameters
        ----------
        queue : str
            Logical queue whose jobs are counted.

        Returns
        -------
        int
            Total number of persisted jobs in the queue.
        """
        validate_name(queue, "queue")
        await self._ensureSchema()
        return int(
            await self._connection.scalar(
                SelectPlan(
                    table=self._definition,
                    wheres=[WhereClause("queue", value=queue)],
                    aggregate=AggregateClause(AggregateFunction.COUNT),
                ),
            ),
        )

    async def clear(self: Self, queue: str) -> int:
        """
        Remove every job in one logical queue.

        Parameters
        ----------
        queue : str
            Logical queue whose jobs are removed.

        Returns
        -------
        int
            Number of removed jobs, including active reservations.
        """
        validate_name(queue, "queue")
        await self._ensureSchema()
        return await self._connection.delete(
            DeletePlan(
                table=self._definition,
                wheres=[WhereClause("queue", value=queue)],
            ),
        )

    async def close(self: Self) -> None:
        """
        Leave the shared database connection under its manager's ownership.

        Returns
        -------
        None
            Preserve the framework-managed connection lifecycle.
        """
        self._ready = False
