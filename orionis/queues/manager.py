# ruff: noqa: BLE001, PLC0415, TC001
# Keep runtime contract annotations while deferring backend and failure imports.
# Attempt every cleanup before propagating its primary failure.
"""Resolve lazy connections and expose the canonical deferred dispatch API."""

import asyncio
import inspect
from hashlib import sha256
from importlib import import_module
from pathlib import Path
from typing import Unpack, cast
from uuid import uuid4
import msgspec
from orionis.database.contracts.connection_manager import IConnectionManager
from orionis.foundation.config.queue import Queue as QueueConfig, Redis as RedisConfig
from orionis.foundation.contracts.application import IApplication
from orionis.introspection.modules.inspector import ModuleInspector
from orionis.queues.contracts.driver import IQueueDriver
from orionis.queues.contracts.failed_repository import IFailedJobRepository
from orionis.queues.contracts.manager import IQueueManager
from orionis.queues.contracts.serializer import IJobSerializer
from orionis.queues.entities.envelope import JobEnvelope
from orionis.queues.exceptions import (
    QueueConfigurationError,
    QueueRetryError,
    QueueStorageError,
)
from orionis.queues.functions import current_time, validate_name, validate_seconds
from orionis.queues.job import BaseJob
from orionis.queues.pending import PendingDispatch, resolve_uniqueness
from orionis.queues.schema import (
    build_failed_jobs_table,
    build_jobs_table,
    build_unique_jobs_table,
)
from orionis.queues.types import DispatchTiming
from orionis.queues.worker import Worker, WorkerOptions
from orionis.support.concurrency import complete_on_cancel


def _discover_jobs(base_path: Path, jobs_path: Path) -> tuple[type[BaseJob], ...]:
    """
    Import modules from the application jobs directory and collect jobs.

    Parameters
    ----------
    base_path : pathlib.Path
        Application root used to resolve Python module names.
    jobs_path : pathlib.Path
        Jobs directory resolved from the application's ``app_jobs`` path.

    Returns
    -------
    tuple[type[orionis.queues.BaseJob], ``...``]
        Concrete job classes defined in the discovered application modules.

    Raises
    ------
    orionis.queues.exceptions.QueueConfigurationError
        If a discovered module cannot be imported.
    """
    modules = {
        name.removesuffix(".__init__")
        for name in ModuleInspector.discoverModules(base_path, jobs_path)
    }
    discovered: set[type[BaseJob]] = set()
    for name in sorted(modules):
        try:
            module = import_module(name)
        except ImportError as exception:
            message = f"Application queue job module '{name}' cannot be imported."
            raise QueueConfigurationError(message) from exception
        for candidate in vars(module).values():
            if (
                inspect.isclass(candidate)
                and candidate is not BaseJob
                and issubclass(candidate, BaseJob)
                and not inspect.isabstract(candidate)
                and candidate.__module__ == module.__name__
            ):
                discovered.add(candidate)
    return tuple(discovered)


class QueueManager(IQueueManager):
    """Resolve lazy connections and expose the canonical deferred dispatch API."""

    __slots__ = (
        "_app",
        "_config",
        "_driver_lock",
        "_driver_owner",
        "_drivers",
        "_failed",
        "_failed_lock",
        "_failed_owner",
        "_serializer",
    )
    """Declare the instance attribute slots reserved by this class."""

    def __init__(self, app: IApplication, serializer: IJobSerializer) -> None:
        """
        Validate and serialize queue settings without opening backend clients.

        Parameters
        ----------
        app : orionis.IApplication
            Existing application container.
        serializer : orionis.queues.contracts.serializer.IJobSerializer
            Singleton registered-job serializer.

        Returns
        -------
        None
            Retain the normalized wire settings for lazy backend resolution.

        Raises
        ------
        TypeError
            If queue settings have invalid types or unsupported fields.
        ValueError
            If queue settings or their storage relationships are invalid.
        """
        self._app = app
        """Existing application container."""
        self._serializer = serializer
        """Singleton registered-job serializer."""
        configuration = cast("dict[str, object]", app.config("queue"))
        self._config = QueueConfig(**configuration).toDict()
        """Validated configuration used to construct and operate the service."""
        self._drivers: dict[str, IQueueDriver] = {}
        """Configured backend drivers cached by their registered names."""
        self._driver_lock = asyncio.Lock()
        """Synchronization primitive controlling access to driver lock."""
        self._driver_owner: asyncio.Task[object] | None = None
        """Task currently initializing a driver under its publication lock."""
        self._failed: IFailedJobRepository | None = None
        """Backend retaining failed-job records."""
        self._failed_lock = asyncio.Lock()
        """Synchronization primitive controlling access to failed lock."""
        self._failed_owner: asyncio.Task[object] | None = None
        """Task currently initializing the failed-job repository."""

    async def boot(self) -> None:
        """
        Register jobs from the application's configured jobs path.

        Returns
        -------
        None
            Register discovered job classes with the shared serializer.

        Raises
        ------
        orionis.queues.exceptions.QueueConfigurationError
            If the jobs path is invalid or a discovered module cannot be imported.
        """
        jobs_path = self._app.path("app_jobs")
        if not isinstance(jobs_path, Path):
            message = "The application 'app_jobs' path must resolve to a Path."
            raise QueueConfigurationError(message)
        jobs = await asyncio.to_thread(_discover_jobs, self._app.basePath, jobs_path)
        for job_type in jobs:
            self._serializer.register(job_type)

    def dispatch(  # noqa: PLR0913 - independent dispatch options are keyword-only
        self,
        job: BaseJob,
        *,
        timeout: float | None = None,
        retry_after: float | None = None,
        backoff: float | tuple[float, ...] | list[float] | None = None,
        unique: bool | None = None,
        unique_id: str | int | None = None,
        unique_until_processing: bool | None = None,
    ) -> PendingDispatch:
        """
        Create one awaitable dispatch without serializing or persisting data.

        Parameters
        ----------
        job : orionis.queues.BaseJob
            Application job containing persistent constructor state.
        timeout : float | None, optional
            Positive execution limit in seconds for each attempt of this message.
        retry_after : float | None, optional
            Reservation lifetime in seconds, strictly longer than the timeout.
        backoff : float | tuple[float, ``...``] | list[float] | None, optional
            Fixed retry delay or sequence of nonnegative delays in seconds.
            Omitted timing options inherit the job and configuration defaults.
        unique : bool | None, optional
            Coalesce active jobs, or explicitly bypass an inherited policy.
        unique_id : str | int | None, optional
            Enable uniqueness for this identifier instead of the job's uniqueId.
        unique_until_processing : bool | None, optional
            Release the claim at the first reservation when true.

        Returns
        -------
        orionis.queues.PendingDispatch
            Await to receive the accepted or already active job identifier.
        """
        if not isinstance(job, BaseJob):
            message = "Queue.dispatch() requires a BaseJob instance."
            raise QueueConfigurationError(message)
        pending = PendingDispatch(
            self._submit,
            job,
            unique=unique,
            unique_id=unique_id,
            unique_until_processing=unique_until_processing,
        )
        if timeout is not None:
            pending.timeout(timeout)
        if retry_after is not None:
            pending.retryAfter(retry_after)
        if backoff is not None:
            pending.backoff(backoff)
        return pending

    def _connectionName(self, name: str | None) -> str:
        """
        Validate selection against the configured named backends.

        Parameters
        ----------
        name : str | None
            Explicit selection or central default.

        Returns
        -------
        str
            Existing configured connection name.
        """
        selected = self._config["default"] if name is None else name
        validate_name(selected, "Connection")
        if selected not in self._config["connections"]:
            message = f"Queue connection '{selected}' is not configured."
            raise QueueConfigurationError(message)
        return selected

    async def _submit(
        self,
        job: BaseJob,
        connection: str | None,
        queue: str | None,
        delay: float,
        **timing: Unpack[DispatchTiming],
    ) -> str:
        """
        Serialize validated job options and submit to the selected backend.

        Parameters
        ----------
        job : orionis.queues.BaseJob
            Job containing only declared serializable state.
        connection : str | None
            Explicit backend selection.
        queue : str | None
            Explicit channel selection.
        delay : float
            Delay in seconds before availability.
        **timing : orionis.queues.types.DispatchTiming
            Validated per-dispatch timing and uniqueness options.

        Returns
        -------
        str
            Dispatch identifier.
        """
        selected = self._connectionName(connection)
        options = self._config["connections"][selected]
        channel = options["queue"] if queue is None else queue
        validate_name(channel, "Queue")
        self._serializer.register(type(job))
        identity, payload = self._serializer.encode(job)
        defaults = self._config["worker"]
        timeout = timing.get("timeout", job.timeout)
        if timeout is None:
            timeout = defaults["timeout"]
        timeout = validate_seconds(timeout, "Job timeout", positive=True)
        retry_after = timing.get("retry_after", job.retry_after)
        backoff = timing.get("backoff", job.backoff)
        if retry_after is None and timeout >= options["retry_after"]:
            message = "Job timeout must be shorter than connection retry_after."
            raise QueueConfigurationError(message)
        enabled, identifier, until_processing = resolve_uniqueness(job, timing)
        key: str | msgspec.UnsetType = msgspec.UNSET
        if enabled:
            # An integer is encoded as a one-element array to distinguish it
            # from text and avoid the decimal conversion limit on large IDs.
            value = (hex(identifier),) if isinstance(identifier, int) else identifier
            scope = msgspec.json.encode((selected, channel, identity, value))
            key = sha256(scope).hexdigest()
        envelope = JobEnvelope(
            id=str(uuid4()),
            job=identity,
            payload=payload,
            connection=selected,
            queue=channel,
            max_tries=defaults["tries"] if job.tries is None else job.tries,
            timeout=timeout,
            retry_after=msgspec.UNSET if retry_after is None else retry_after,
            backoff=defaults["backoff"] if backoff is None else backoff,
            retry_until=job.retryUntil(),
            unique_key=key,
            unique_until_processing=True if until_processing else msgspec.UNSET,
        )
        driver = await self.connection(selected)
        return await driver.push(envelope, delay)

    async def connection(self, name: str | None = None) -> IQueueDriver:
        """
        Resolve one shared lazy driver for the selected named connection.

        Parameters
        ----------
        name : str | None, optional
            Explicit connection or central default.

        Returns
        -------
        orionis.queues.contracts.driver.IQueueDriver
            Backend shared by its logical channels.
        """
        selected = self._connectionName(name)
        cached = self._drivers.get(selected)
        if cached is not None:
            return cached
        async with self._driver_lock:
            cached = self._drivers.get(selected)
            if cached is None:
                self._driver_owner = asyncio.current_task()
                try:
                    cached = await self._createDriver(selected)
                    self._drivers[selected] = cached
                finally:
                    self._driver_owner = None
            return cached

    async def _createDriver(self, name: str) -> IQueueDriver:
        """
        Construct a configured driver through framework database services.

        Parameters
        ----------
        name : str
            Validated configured connection name.

        Returns
        -------
        orionis.queues.contracts.driver.IQueueDriver
            Driver whose real I/O starts with its first operation.
        """
        options = self._config["connections"][name]
        if options["driver"] == "sync":
            from orionis.queues.drivers.sync import SyncQueueDriver

            return SyncQueueDriver(
                self._app,
                self._serializer,
                name,
                self.failed,
                retry_after=options["retry_after"],
            )
        if options["driver"] == "redis":
            from orionis.queues.drivers.redis import RedisQueueDriver

            return RedisQueueDriver(RedisConfig(**options))

        from orionis.queues.drivers.database import DatabaseQueueDriver

        manager = await self._app.make(IConnectionManager)

        return DatabaseQueueDriver(
            manager.connection(options["connection"]),
            options["table"],
        )

    async def worker(
        self,
        connection: str | None = None,
        queues: tuple[str, ...] | None = None,
        concurrency: int | None = None,
    ) -> Worker:
        """
        Create an independent persistent worker using validated defaults.

        Parameters
        ----------
        connection : str | None, optional
            Explicit backend or central default.
        queues : tuple[str, ``...``] | None, optional
            Channels ordered by priority.
        concurrency : int | None, optional
            Simultaneous job executions or configured default.

        Returns
        -------
        orionis.queues.worker.Worker
            Consumer runtime sharing the existing application container.
        """
        selected = self._connectionName(connection)
        options = self._config["connections"][selected]
        if options["driver"] == "sync":
            message = (
                "The sync connection executes during dispatch; use a durable worker."
            )
            raise QueueConfigurationError(message)
        channels = (options["queue"],) if queues is None else queues
        for channel in channels:
            validate_name(channel, "Queue")
        driver = await self.connection(selected)
        settings = WorkerOptions(
            selected,
            queues=channels,
            concurrency=(
                self._config["worker"]["concurrency"]
                if concurrency is None
                else concurrency
            ),
            retry_after=options["retry_after"],
            sleep=self._config["worker"]["sleep"],
        )
        return Worker(self._app, driver, self._serializer, settings, self.failed)

    async def failed(self) -> IFailedJobRepository:
        """
        Resolve durable failed-job storage only when first requested.

        Returns
        -------
        orionis.queues.contracts.failed_repository.IFailedJobRepository
            Repository shared by all queue connections.
        """
        if self._failed is not None:
            return self._failed
        async with self._failed_lock:
            if self._failed is None:
                self._failed_owner = asyncio.current_task()
                try:
                    from orionis.queues.failed.repository import (
                        DatabaseFailedJobRepository,
                    )

                    manager = await self._app.make(IConnectionManager)
                    options = self._config["failed"]
                    self._failed = DatabaseFailedJobRepository(
                        manager.connection(options["connection"]),
                        options["table"],
                    )
                finally:
                    self._failed_owner = None
            return self._failed

    async def migrate(self) -> None:
        """
        Create every configured database queue table and failed-job storage.

        Returns
        -------
        None
            Create missing tables with their configured names and SQL connection
            prefixes, preserving existing data and lazy backend initialization.

        Raises
        ------
        orionis.database.DatabaseException
            If a configured SQL connection cannot be resolved or its DDL fails.
        orionis.queues.exceptions.QueueStorageError
            If a database does not enforce the required unique constraints.
        """
        manager = await self._app.make(IConnectionManager)
        definitions = [
            (options["connection"], build(options["table"]))
            for options in self._config["connections"].values()
            if options["driver"] == "database"
            for build in (build_jobs_table, build_unique_jobs_table)
        ]
        failed = self._config["failed"]
        definitions.append(
            (
                failed["connection"],
                build_failed_jobs_table(failed["table"]),
            ),
        )
        for name, definition in definitions:
            connection = manager.connection(name)
            if not connection.supportsUniqueConstraints():
                message = (
                    f"Queue table '{definition.name}' requires "
                    "enforced unique constraints."
                )
                raise QueueStorageError(message)
            await connection.createTable(definition)

    async def retryFailed(self, failed_id: str) -> str:
        """
        Requeue preserved job data with attempts reset by a fresh push.

        Parameters
        ----------
        failed_id : str
            Failure record identifier.

        Returns
        -------
        str
            Restored job identifier.

        Raises
        ------
        orionis.queues.exceptions.QueueRetryError
            If the failure is absent, expired or blocked by an active unique job.
        """
        repository = await self.failed()
        failed = await repository.find(failed_id)
        if failed is None:
            message = f"Failed queue job '{failed_id}' does not exist."
            raise QueueRetryError(message)
        envelope = self._serializer.decodeEnvelope(failed.payload)
        if envelope.retry_until is not None and current_time() >= envelope.retry_until:
            message = "The failed job retry deadline has expired."
            raise QueueRetryError(message)
        driver = await self.connection(envelope.connection)
        dispatched = await driver.push(envelope)
        if dispatched != envelope.id:
            message = "A matching job is active. The failed job was kept for retry."
            raise QueueRetryError(message)
        await repository.forget(failed_id)
        return dispatched

    async def close(self) -> None:
        """
        Release queue-owned resources without closing shared database services.

        Returns
        -------
        None
            No return value.

        Raises
        ------
        orionis.queues.exceptions.QueueConfigurationError
            If initialization requests a shutdown that would wait for itself.
        asyncio.CancelledError
            After owned cleanup finishes when the caller is cancelled.
        Exception
            The first ordinary cleanup error after every resource is attempted.
        """
        current = asyncio.current_task()
        if current is self._driver_owner or current is self._failed_owner:
            message = "Queue services cannot close from their own initialization."
            raise QueueConfigurationError(message)
        await complete_on_cancel(self._closeOwned())

    async def _closeOwned(self) -> None:
        """Detach initialized resources and attempt every owned cleanup.

        Returns
        -------
        None
            No return value.

        Raises
        ------
        BaseException
            Cancellation in preference to ordinary errors, or the first failure.
        """
        resources: list[IQueueDriver | IFailedJobRepository]
        async with self._driver_lock:
            resources = list(self._drivers.values())
            self._drivers.clear()
        async with self._failed_lock:
            if self._failed is not None:
                resources.append(self._failed)
                self._failed = None
        errors: list[BaseException] = []
        for resource in resources:
            try:
                await resource.close()
            except (Exception, asyncio.CancelledError) as error:
                errors.append(error)
        if errors:
            from orionis.failure.runtime import capture

            primary = next(
                (
                    error
                    for error in errors
                    if isinstance(error, asyncio.CancelledError)
                ),
                errors[0],
            )
            for error in errors:
                if error is not primary:
                    await capture(error, app=self._app, flow="queue", phase="close")
            raise primary
