# ruff: noqa: PLC0415, TC001
# Keep runtime reflection annotations and intentionally deferred imports.
"""Construct scheduler job stores from application configuration."""

from __future__ import annotations
import asyncio
from typing import TYPE_CHECKING, Any
from orionis.console.contracts.store import IScheduleStore
from orionis.database.contracts.connection_manager import IConnectionManager
from orionis.database.exceptions import QueryException
from orionis.foundation.config.scheduler.entities.database import Database
from orionis.foundation.config.scheduler.entities.redis import Redis
from orionis.foundation.config.scheduler.entities.scheduler import (
    Scheduler as ConfigScheduler,
)
from orionis.foundation.contracts.application import IApplication

if TYPE_CHECKING:
    from apscheduler.jobstores.redis import RedisJobStore
    from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore
    from sqlalchemy.engine.url import URL


class ScheduleStore(IScheduleStore):
    """Construct scheduler job stores from application configuration."""

    def __init__(
        self,
        app: IApplication,
        db_manager: IConnectionManager,
    ) -> None:
        """
        Initialize the schedule store.

        Parameters
        ----------
        app : orionis.IApplication
            The application instance.
        db_manager : orionis.database.contracts.IConnectionManager
            The database connection manager.

        Returns
        -------
        None
            This method does not return a value.
        """
        # Cache the application and build the scheduler configuration.
        self.__application: IApplication = app
        """The application instance."""
        self.__scheduler_conf: ConfigScheduler = ConfigScheduler(
            **self.__application.config("scheduler"),
        )
        """Scheduler conf produced by ``ConfigScheduler``."""
        self._db_manager: IConnectionManager = db_manager
        """The database connection manager."""

    @property
    def store(self) -> str:
        """
        Get the configured job store type.

        Returns
        -------
        str
            The job store type (e.g., 'redis', 'database').
        """
        return self.__scheduler_conf.store

    @property
    def config(self) -> ConfigScheduler:
        """
        Get the full scheduler configuration entity.

        Returns
        -------
        orionis.foundation.config.scheduler.Scheduler
            The scheduler configuration (store, jitter, max_instances,
            misfire_grace_time, coalesce, replace_existing, etc.).
        """
        return self.__scheduler_conf

    def redis(self) -> RedisJobStore:
        """
        Create a Redis job store for the scheduler.

        Returns
        -------
        ``apscheduler.jobstores.redis.RedisJobStore``
            A configured Redis job store instance.

        Raises
        ------
        RuntimeError
            If the Redis store configuration is not set.
        """
        # Validate that the Redis store configuration is present.
        redis_store: Redis | None = self.__scheduler_conf.stores.redis
        if redis_store is None:
            error_msg = (
                "The scheduler is configured to use the 'redis' job "
                "store, but 'scheduler.stores.redis' is not configured."
            )
            raise RuntimeError(error_msg)

        # Build the job store from the resolved Redis configuration.
        from apscheduler.jobstores.redis import RedisJobStore

        return RedisJobStore(
            jobs_key=redis_store.key,
            run_times_key=redis_store.run_times_key,
            host=redis_store.host,
            port=redis_store.port,
            db=redis_store.db,
            password=redis_store.password,
        )

    def database(self) -> SQLAlchemyJobStore:
        """
        Create a database job store for the scheduler.

        Returns
        -------
        ``apscheduler.jobstores.sqlalchemy.SQLAlchemyJobStore``
            A configured SQLAlchemy job store instance.

        Raises
        ------
        RuntimeError
            If the database store is absent or its backend lacks required capabilities.
        orionis.database.MissingDatabaseDependencyException
            If the resolved driver package is not installed.
        """
        # Validate that the database store configuration is present.
        database_store: Database | None = self.__scheduler_conf.stores.database
        if database_store is None:
            error_msg = (
                "The scheduler is configured to use the 'database' job "
                "store, but 'scheduler.stores.database' is not configured."
            )
            raise RuntimeError(error_msg)

        # Resolve the connection config and derive the sync engine URL.
        from orionis.database.dialect import (
            build_engine_url,
            configure_session_timezone,
            engine_options,
            initialize_oracle_driver,
            missing_dependency_error,
            resolve_driver,
        )

        config: dict[str, Any] = self._db_manager.configFor(database_store.connection)
        if resolve_driver(config) == "redshift":
            message = (
                "Amazon Redshift cannot back APScheduler's database store; "
                "enforced unique constraints and indexes are required."
            )
            raise RuntimeError(message)
        url: URL = build_engine_url(config, sync=True)
        options: dict[str, Any] = engine_options(config, sync=True)
        try:
            # Build the job store; the sync driver may be missing.
            from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore

            initialize_oracle_driver(config)
            store = SQLAlchemyJobStore(
                url=url,
                tablename=database_store.table,
                engine_options=options,
            )
            configure_session_timezone(store.engine)

            # Apply Oracle-specific column type adjustments for
            # the next_run_time column.
            if resolve_driver(config) == "oracle":
                from sqlalchemy.dialects.oracle import FLOAT

                column = store.jobs_t.c.next_run_time
                column.type = column.type.with_variant(
                    FLOAT(binary_precision=83),
                    "oracle",
                )

            # Return the fully configured job store instance.
            return store

        except ModuleNotFoundError as exc:
            # Map the missing package to an actionable framework error.
            raise missing_dependency_error(
                resolve_driver(config),
                exc,
                sync=True,
            ) from exc

    async def migrate(self) -> None:
        """
        Create the native database job table without starting the scheduler.

        Returns
        -------
        None
            Create missing storage on a worker thread and preserve existing jobs.

        Raises
        ------
        RuntimeError
            If database storage is not configured or its backend is unsupported.
        orionis.database.DatabaseException
            If the SQL connection, driver, or schema creation fails.
        """
        await asyncio.to_thread(self._migrateDatabase)

    def _migrateDatabase(self) -> None:
        """
        Create the configured job store table and release its temporary engine.

        Returns
        -------
        None
            Create APScheduler's native table and indexes if absent.

        Raises
        ------
        orionis.database.QueryException
            If SQLAlchemy cannot create or close the storage; omit driver details.
        """
        from sqlalchemy.exc import SQLAlchemyError

        try:
            store = self.database()
            try:
                store.jobs_t.create(bind=store.engine, checkfirst=True)
            finally:
                store.shutdown()
        except SQLAlchemyError as error:
            message = f"Scheduler table migration failed ({type(error).__name__})."
            raise QueryException(message) from None
