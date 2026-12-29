# ruff: noqa: PLC0415, TC001
# Load failure observation only when insertion needs recovery.
# Keep storage contract annotations resolvable at runtime.
"""Retain failed envelopes and diagnostics in framework-owned DB storage."""

import asyncio
import traceback
from typing import Self
from uuid import NAMESPACE_URL, uuid5
from orionis.database.contracts.connection import IConnection
from orionis.database.exceptions import QueryException
from orionis.orm.query.expressions import (
    DeletePlan,
    InsertPlan,
    OrderClause,
    SelectPlan,
    WhereClause,
)
from orionis.queues._database import _DatabaseStorage
from orionis.queues.contracts.failed_repository import IFailedJobRepository
from orionis.queues.entities.failed_job import FailedJob
from orionis.queues.entities.reserved_job import ReservedJob
from orionis.queues.functions import current_time
from orionis.queues.schema import build_failed_jobs_table
from orionis.support.types.sentinel import MISSING, _MissingType


def _failure_key(failed_id: str | _MissingType, failure_id: str | _MissingType) -> str:
    """
    Resolve the contract keyword or the SQL repository's original spelling.

    Parameters
    ----------
    failed_id : str or _MissingType
        Identifier supplied through the repository contract.
    failure_id : str or _MissingType
        Identifier supplied through the original SQL keyword.

    Returns
    -------
    str
        The single supplied identifier.

    Raises
    ------
    TypeError
        If neither keyword, both keywords or a non-string value is supplied.
    """
    if failed_id is not MISSING and failure_id is not MISSING:
        message = "Pass either failed_id or failure_id, not both."
        raise TypeError(message)
    key = failure_id if failed_id is MISSING else failed_id
    if not isinstance(key, str):
        message = "A string failed_id is required."
        raise TypeError(message)
    return key


class DatabaseFailedJobRepository(_DatabaseStorage, IFailedJobRepository):
    """Retain failed envelopes and diagnostics in framework-owned DB storage."""

    __slots__ = ("_connection", "_definition", "_ready", "_ready_lock")
    """Declare the instance attribute slots reserved by this class."""

    def __init__(
        self: Self,
        connection: IConnection,
        table: str = "failed_jobs",
    ) -> None:
        """
        Bind failure storage to a framework database connection.

        Parameters
        ----------
        connection : orionis.database.contracts.IConnection
            Shared framework connection used for failure persistence.
        table : str, optional
            Logical table name for recorded failures.

        Returns
        -------
        None
            Prepare the failed jobs table definition and its initialization lock.
        """
        self._connection = connection
        """Shared framework connection used for failure persistence."""
        self._definition = build_failed_jobs_table(table)
        """Original declaration from which runtime metadata was compiled."""
        self._ready = False
        """Ready flag used by ``DatabaseFailedJobRepository``."""
        self._ready_lock = asyncio.Lock()
        """Synchronization primitive controlling access to ready lock."""

    async def record(
        self: Self,
        reserved: ReservedJob,
        connection: str,
        exception: BaseException,
    ) -> FailedJob:
        """
        Record a terminal failure once for this reservation token.

        Parameters
        ----------
        reserved : orionis.queues.entities.reserved_job.ReservedJob
            Reservation whose encoded envelope must remain retryable.
        connection : str
            Queue connection on which the job failed.
        exception : BaseException
            Original failure including its traceback.

        Returns
        -------
        orionis.queues.entities.failed_job.FailedJob
            Persisted failure or its existing idempotent record.

        Raises
        ------
        orionis.database.QueryException
            If insertion fails and recovery cannot confirm an existing record.
            Preserve the insertion error and observe a failed recovery read.
        """
        await self._ensureSchema()
        failure = FailedJob(
            id=str(
                uuid5(
                    NAMESPACE_URL,
                    f"orionis:queue:{connection}:{reserved.id}:{reserved.token}",
                ),
            ),
            job_id=reserved.id,
            connection=connection,
            queue=reserved.queue,
            payload=reserved.payload,
            attempts=reserved.attempts,
            exception_type=(
                f"{type(exception).__module__}.{type(exception).__qualname__}"
            ),
            exception_message=str(exception),
            traceback="".join(traceback.format_exception(exception)),
            failed_at=current_time(),
        )
        try:
            await self._connection.insert(
                InsertPlan(
                    table=self._definition,
                    values=[
                        {
                            field: getattr(failure, field)
                            for field in self._definition.columns
                        },
                    ],
                ),
            )
        except QueryException as error:
            from orionis.failure.runtime import capture

            try:
                existing = await self.find(failure.id)
            except QueryException as recovery_error:
                await capture(
                    recovery_error,
                    flow="queue",
                    phase="recovery",
                    operation="failed.record.lookup",
                )
                raise error from error.__cause__
            if existing is None:
                raise
            await capture(
                error,
                flow="queue",
                phase="recovery",
                operation="failed.record",
                expected=True,
            )
            return existing
        return failure

    async def all(self: Self) -> tuple[FailedJob, ...]:
        """
        Return recorded failures in chronological order.

        Returns
        -------
        tuple of orionis.queues.entities.failed_job.FailedJob
            Persisted failed jobs ordered by timestamp and identifier.
        """
        await self._ensureSchema()
        rows = await self._connection.select(
            SelectPlan(
                table=self._definition,
                orders=[OrderClause("failed_at"), OrderClause("id")],
            ),
        )
        return tuple(FailedJob(**row) for row in rows)

    async def find(
        self: Self,
        failed_id: str | _MissingType = MISSING,
        *,
        failure_id: str | _MissingType = MISSING,
    ) -> FailedJob | None:
        """
        Find one persisted failure by identifier.

        Parameters
        ----------
        failed_id : str
            Stable identifier of the failed job.
        failure_id : str, optional
            Original SQL repository keyword, accepted in place of ``failed_id``.

        Returns
        -------
        orionis.queues.entities.failed_job.FailedJob or None
            Recorded failure or no matching record.

        Raises
        ------
        TypeError
            If the call does not supply exactly one string identifier.
        """
        key = _failure_key(failed_id, failure_id)
        await self._ensureSchema()
        rows = await self._connection.select(
            SelectPlan(
                table=self._definition,
                wheres=[WhereClause("id", value=key)],
                limit_value=1,
            ),
        )
        return FailedJob(**rows[0]) if rows else None

    async def forget(
        self: Self,
        failed_id: str | _MissingType = MISSING,
        *,
        failure_id: str | _MissingType = MISSING,
    ) -> bool:
        """
        Remove one recorded failure.

        Parameters
        ----------
        failed_id : str
            Stable identifier of the failed job.
        failure_id : str, optional
            Original SQL repository keyword, accepted in place of ``failed_id``.

        Returns
        -------
        bool
            Whether a failure was removed.

        Raises
        ------
        TypeError
            If the call does not supply exactly one string identifier.
        """
        key = _failure_key(failed_id, failure_id)
        await self._ensureSchema()
        return (
            await self._connection.delete(
                DeletePlan(
                    table=self._definition,
                    wheres=[WhereClause("id", value=key)],
                ),
            )
            == 1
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
