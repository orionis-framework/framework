"""Coordinate SQL uniqueness claims with queue writes in one transaction."""

from __future__ import annotations
import asyncio
from typing import TYPE_CHECKING
from sqlalchemy.exc import IntegrityError
from orionis.database.exceptions import QueryException
from orionis.orm.query.expressions import (
    DeletePlan,
    InsertPlan,
    JoinCondition,
    JoinExpression,
    JoinType,
    SelectPlan,
    WhereClause,
    WhereType,
)
from orionis.queues._database import _DatabaseStorage
from orionis.queues.schema import build_unique_jobs_table

if TYPE_CHECKING:
    from orionis.database.contracts.connection import IConnection
    from orionis.orm.query.expressions import UpdatePlan
    from orionis.queues.entities.envelope import JobEnvelope


class _UniqueJobs(_DatabaseStorage):
    """Arbitrate cross-process dispatches without changing the existing jobs table."""

    __slots__ = ("_connection", "_definition", "_ready_lock")
    """Keep claim storage bound to the driver's managed connection."""

    def __init__(self, connection: IConnection, table: str) -> None:
        """Share the owning queue's connection, prefix and transaction context.

        Parameters
        ----------
        connection : orionis.database.contracts.IConnection
            Managed SQL connection of the queue.
        table : str
            Name of the jobs table.

        Returns
        -------
        None
            Prepare the claim table definition without opening a connection.
        """
        self._connection = connection
        self._definition = build_unique_jobs_table(table)
        self._ready_lock = asyncio.Lock()
        self._ready = False

    async def publish(self, envelope: JobEnvelope, job: InsertPlan) -> str:
        """Commit the message and its claim together or return the existing ID.

        Parameters
        ----------
        envelope : orionis.queues.JobEnvelope
            Job with a scoped unique key.
        job : orionis.orm.query.InsertPlan
            Queue insert containing the original payload and scheduling policy.

        Returns
        -------
        str
            Job ID of the owner at the time of dispatch.
        """
        await self._ensureSchema()
        claim = InsertPlan(
            table=self._definition,
            values=[
                {
                    "unique_key": envelope.unique_key,
                    "job_id": envelope.id,
                    "queue": envelope.queue,
                    "until_processing": envelope.unique_until_processing is True,
                },
            ],
        )
        # Both a top-level transaction and a caller-owned savepoint must be
        # rolled back before reading the winner on databases such as PostgreSQL.
        retried = False
        while True:
            claiming = False
            try:
                async with self._connection.transaction():
                    await self._connection.insert(job)
                    claiming = True
                    await self._connection.insert(claim)
                    claiming = False
            except QueryException as error:
                if not claiming or not isinstance(error.__context__, IntegrityError):
                    raise
                owner = await self._owner(envelope, job)
                if owner is not None:
                    return owner
                # A fast worker may have deleted the winner before the read.
                if retried:
                    raise
                retried = True
            else:
                return envelope.id

    async def _owner(self, envelope: JobEnvelope, job: InsertPlan) -> str | None:
        """Verify a duplicate against both indexed records after rollback.

        Parameters
        ----------
        envelope : orionis.queues.JobEnvelope
            Candidate message carrying the scoped digest.
        job : orionis.orm.query.InsertPlan
            Queue insert identifying the jobs table.

        Returns
        -------
        str or None
            Active owner ID, excluding orphaned claims and other queues.
        """
        rows = await self._connection.select(
            SelectPlan(
                table=self._definition,
                alias="c",
                columns=("job_id",),
                joins=[
                    JoinExpression(
                        join_type=JoinType.INNER,
                        table=job.table,
                        alias="j",
                        conditions=[JoinCondition("c.job_id", second="j.id")],
                    ),
                ],
                wheres=[
                    WhereClause("c.unique_key", value=envelope.unique_key),
                    WhereClause("j.queue", value=envelope.queue),
                ],
            ),
        )
        return rows[0]["job_id"] if rows else None

    async def reserve(self, plan: UpdatePlan, job_id: str) -> int:
        """Drop a pending-only claim in the same transaction as the first lease.

        Parameters
        ----------
        plan : orionis.orm.query.UpdatePlan
            Fenced lease acquisition for the job.
        job_id : str
            Original job, never a later owner of the same unique key.

        Returns
        -------
        int
            Number of reservations acquired.
        """
        await self._ensureSchema()
        async with self._connection.transaction():
            count = await self._connection.update(plan)
            if count == 1:
                await self._connection.delete(
                    DeletePlan(
                        table=self._definition,
                        wheres=[
                            WhereClause("job_id", value=job_id),
                            WhereClause("until_processing", value=True),
                        ],
                    ),
                )
            return count

    async def delete(self, plan: DeletePlan, job_id: str) -> bool:
        """Remove the matching claim only after successfully fencing the ACK.

        Parameters
        ----------
        plan : orionis.orm.query.DeletePlan
            Queue deletion guarded by the active lease and reservation token.
        job_id : str
            Acknowledged job identifier.

        Returns
        -------
        bool
            Whether this worker still owned and removed the message.
        """
        await self._ensureSchema()
        async with self._connection.transaction():
            if await self._connection.delete(plan) != 1:
                return False
            await self._connection.delete(
                DeletePlan(
                    table=self._definition,
                    wheres=[WhereClause("job_id", value=job_id)],
                ),
            )
            return True

    async def clear(self, plan: DeletePlan) -> int:
        """Remove claims for cleared jobs while preserving concurrent submissions.

        Parameters
        ----------
        plan : orionis.orm.query.DeletePlan
            Queue-specific message deletion.

        Returns
        -------
        int
            Number of messages removed, excluding claim rows.
        """
        await self._ensureSchema()
        live = SelectPlan(table=plan.table, columns=("id",), wheres=plan.wheres)
        async with self._connection.transaction():
            count = await self._connection.delete(plan)
            # A producer can commit a new job between these two statements.
            await self._connection.delete(
                DeletePlan(
                    table=self._definition,
                    wheres=[
                        *plan.wheres,
                        WhereClause("job_id", where_type=WhereType.NOT_IN, value=live),
                    ],
                ),
            )
            return count

    def close(self) -> None:
        """Forget schema readiness when closing the owning driver.

        Returns
        -------
        None
            Require the next operation to verify the claim table again.
        """
        self._ready = False
