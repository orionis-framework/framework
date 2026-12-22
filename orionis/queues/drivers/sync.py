# ruff: noqa: TC001
# Keep constructor and driver annotations available for runtime inspection.
"""Execute one immediate attempt through the shared worker pipeline."""

from threading import Lock
from uuid import uuid4
import msgspec
from orionis.foundation.contracts.application import IApplication
from orionis.queues.contracts.driver import IQueueDriver
from orionis.queues.contracts.serializer import IJobSerializer
from orionis.queues.entities.envelope import JobEnvelope
from orionis.queues.entities.reserved_job import ReservedJob
from orionis.queues.exceptions import QueueDispatchError
from orionis.queues.worker import FailedResolver, Worker, WorkerOptions
from orionis.support.facades.datetime import DateTime


class SyncQueueDriver(IQueueDriver):
    """Execute one immediate attempt through the shared worker pipeline."""

    __slots__ = ("_active", "_lock", "_retry_after", "_serializer", "_worker")
    """Declare the instance attribute slots reserved by this class."""

    def __init__(
        self,
        app: IApplication,
        serializer: IJobSerializer,
        connection: str,
        failed_resolver: FailedResolver,
        retry_after: float = 90.0,
    ) -> None:
        """
        Prepare immediate execution without a durable backend.

        Parameters
        ----------
        app : orionis.IApplication
            Existing application container.
        serializer : orionis.queues.contracts.serializer.IJobSerializer
            Registered job serializer.
        connection : str
            Logical connection name.
        failed_resolver : orionis.queues.worker.FailedResolver
            Resolver called only on terminal failure.
        retry_after : float, optional
            Execution lease used by the shared pipeline.

        Returns
        -------
        None
            Create the immediate worker and its in-memory registry of active jobs.
        """
        self._active: dict[str, str] = {}
        """Active unique job identifiers on this immediate connection."""
        self._lock = Lock()
        """Protect only the in-memory claim, never the handler execution."""
        self._serializer = serializer
        """Registered job serializer."""
        self._retry_after = retry_after
        """Execution lease used by the shared pipeline."""
        self._worker = Worker(
            app,
            self,
            serializer,
            WorkerOptions(
                connection,
                retry_after=retry_after,
            ),
            failed_resolver,
        )
        """Worker produced by ``Worker``."""

    async def push(self, envelope: JobEnvelope, delay: float = 0.0) -> str:
        """
        Execute the job immediately and propagate its original exception.

        Parameters
        ----------
        envelope : orionis.queues.JobEnvelope
            Immutable job payload and execution settings.
        delay : float, optional
            Delay, which must be zero for immediate execution.

        Returns
        -------
        str
            Completed dispatch identifier or the identifier already executing.

        Raises
        ------
        orionis.queues.exceptions.QueueDispatchError
            If delayed execution is requested.
        """
        if delay != 0:
            message = "The sync connection does not support delayed jobs."
            raise QueueDispatchError(message)
        retry_after = envelope.retry_after or self._retry_after
        reserved = ReservedJob(
            id=envelope.id,
            payload=self._serializer.encodeEnvelope(envelope),
            queue=envelope.queue,
            attempts=1,
            token=uuid4().hex,
            reserved_until=DateTime.now().timestamp() + retry_after,
        )
        key = envelope.unique_key
        # There is no waiting phase for synchronous jobs.
        if key is msgspec.UNSET or envelope.unique_until_processing is True:
            await self._worker.execute(reserved, raise_errors=True)
            return envelope.id
        with self._lock:
            if owner := self._active.get(key):
                if owner == envelope.id:
                    message = "This job is already executing."
                    raise QueueDispatchError(message)
                return owner
            self._active[key] = envelope.id
        try:
            await self._worker.execute(reserved, raise_errors=True)
        finally:
            with self._lock:
                del self._active[key]
        return envelope.id

    async def reserve(
        self,
        queues: tuple[str, ...],
        retry_after: float,
    ) -> ReservedJob | None:
        """
        Return no durable work for an immediate connection.

        Parameters
        ----------
        queues : tuple[str, ``...``]
            Unused channel selection.
        retry_after : float
            Unused lease lifetime.

        Returns
        -------
        None
            Immediate jobs are executed during push.
        """
        del queues, retry_after
        return None

    async def release(self, reserved: ReservedJob, delay: float = 0.0) -> bool:
        """
        Reject persistent retry on an immediate connection.

        Parameters
        ----------
        reserved : orionis.queues.entities.reserved_job.ReservedJob
            Unused immediate reservation.
        delay : float, optional
            Requested retry delay.

        Returns
        -------
        bool
            Result of the operation described above.

        Raises
        ------
        orionis.queues.exceptions.QueueDispatchError
            Always, because immediate jobs have no durable storage.
        """
        del reserved, delay
        message = "The sync connection cannot release a job for persistent retry."
        raise QueueDispatchError(message)

    async def delete(self, reserved: ReservedJob) -> bool:
        """
        Acknowledge completion of an immediate execution.

        Parameters
        ----------
        reserved : orionis.queues.entities.reserved_job.ReservedJob
            Unused immediate reservation.

        Returns
        -------
        bool
            Always true for the in-process execution.
        """
        del reserved
        return True

    async def size(self, queue: str) -> int:
        """
        Return the empty durable size of an immediate channel.

        Parameters
        ----------
        queue : str
            Unused channel name.

        Returns
        -------
        int
            Zero, because no jobs are persisted.
        """
        del queue
        return 0

    async def clear(self, queue: str) -> int:
        """
        Return zero removed jobs for an immediate channel.

        Parameters
        ----------
        queue : str
            Unused channel name.

        Returns
        -------
        int
            Zero, because no jobs are persisted.
        """
        del queue
        return 0

    async def close(self) -> None:
        """
        Signal the worker to stop without closing application services.

        Returns
        -------
        None
            Set the stop signal without waiting for running jobs.
        """
        self._worker.stop()
