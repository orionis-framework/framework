# ruff: noqa: PT009
# Use the native TestCase assertions for worker and storage outcomes.
"""Verify guarded session writes and one-use delivery across spawned processes."""

from __future__ import annotations

import asyncio
import multiprocessing
import os
import secrets
import shutil
import subprocess
from concurrent.futures import ProcessPoolExecutor
from contextlib import asynccontextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING
from unittest import skipUnless
from unittest.mock import Mock

from orionis.cache.repository import CacheRepository
from orionis.cache.stores import memcached, redis
from orionis.cache.stores.database import DatabaseCacheBackend
from orionis.cache.stores.file import FileCacheBackend
from orionis.database import Connection
from orionis.http import Response
from orionis.session.stores.cache import CacheSessionStore
from orionis.session.stores.database import DatabaseSessionStore
from orionis.session.stores.file import FileSessionStore
from orionis.test import TestCase
from tests.session import test_guarded
from tests.session.test_guarded import _request, _seed, _stack

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator
    from threading import Barrier
    from orionis.session.contracts import ISessionStore


_GATE: Barrier


def _cached(backend: object) -> CacheSessionStore:
    """Wrap a cache backend in a session store with an isolated namespace.

    Parameters
    ----------
    backend : object
        Cache backend owned by the current worker.

    Returns
    -------
    CacheSessionStore
        Session store sharing the race namespace with the other worker.
    """
    manager = Mock()
    manager.store.return_value = CacheRepository(backend, "race")
    return CacheSessionStore(manager)


@asynccontextmanager
async def _store(driver: str, settings: dict) -> AsyncGenerator[ISessionStore]:
    """
    Open an independent session store and close its database or cache client.

    Parameters
    ----------
    driver : str
        Session backend or cache adapter under test.
    settings : dict
        Temporary directory, database settings, or local cache port.

    Yields
    ------
    ISessionStore
        A handle to the same temporary storage as the competing worker.
    """
    if driver == "file":
        yield FileSessionStore(Path(settings["directory"]))
    elif driver == "file-cache":
        yield _cached(FileCacheBackend(Path(settings["directory"])))
    elif driver in {"sql", "sql-cache"}:
        connection = Connection("isolated", settings)
        try:
            if driver == "sql":
                yield DatabaseSessionStore(connection)
            else:
                yield _cached(DatabaseCacheBackend(connection, "test_cache"))
        finally:
            await connection.disconnect()
    else:
        factory = {"redis": redis.build, "memcached": memcached.build}[driver]
        backend = factory(endpoint="127.0.0.1", port=settings["port"])
        try:
            yield _cached(backend)
        finally:
            await backend.close()


def _attach_gate(barrier: Barrier) -> None:
    """Install the shared read barrier in a newly spawned worker.

    Parameters
    ----------
    barrier : Barrier
        Two-party barrier shared by the worker processes.

    Returns
    -------
    None
        Bind the barrier once for all races in this worker.
    """
    global _GATE  # noqa: PLW0603 - the pool initializes each child once.
    _GATE = barrier


def _workers() -> ProcessPoolExecutor:
    """Start a pool that cannot inherit the parent process's session handles.

    Returns
    -------
    ProcessPoolExecutor
        Two spawned workers synchronized after each provisional read.
    """
    context = multiprocessing.get_context("spawn")
    return ProcessPoolExecutor(
        max_workers=2,
        mp_context=context,
        initializer=_attach_gate,
        initargs=(context.Barrier(2, timeout=45),),
    )


def _worker(
    driver: str,
    settings: dict,
    identifier: str,
    name: str,
) -> tuple[str, bool]:
    """Race a write and a delivery claim in a worker-owned event loop.

    Parameters
    ----------
    driver : str
        Session backend selected for this race.
    settings : dict
        Connection settings for the temporary store.
    identifier : str
        Session ID seeded by the parent process.
    name : str
        Unique key and value written by this worker.

    Returns
    -------
    tuple[str, bool]
        Commit status and whether this worker claimed the pending delivery.
    """

    async def compete() -> tuple[str, bool]:
        """Read the original state before allowing either worker to write.

        Returns
        -------
        tuple[str, bool]
            The worker's commit status and delivery claim outcome.
        """
        async with _store(driver, settings) as storage:
            _, manager, _ = _stack(storage)
            session = await manager.startPage(_request(identifier))
            if await manager.peek(session, "visit") != {"ok": True}:
                message = f"{driver} worker {name} missed the pending delivery"
                raise AssertionError(message)
            session.put(name, name)
            await asyncio.to_thread(_GATE.wait)
            claimed = await manager.claim(session, "visit")
            return await manager.commit(Response(), session), claimed

    return asyncio.run(compete())


async def _docker(*args: str, env: dict[str, str] | None = None) -> str:
    """Run a bounded Docker command without blocking the test event loop.

    Parameters
    ----------
    *args : str
        Docker subcommand and its individual arguments.
    env : dict[str, str] | None
        Process environment for passing ephemeral container settings.

    Returns
    -------
    str
        Standard output without surrounding whitespace.

    Raises
    ------
    RuntimeError
        If Docker was requested but its executable is unavailable.
    subprocess.CalledProcessError
        If the Docker command fails.
    """
    executable = shutil.which("docker")
    if not executable:
        message = "ORIONIS_SESSION_TEST_DOCKER=1 requires Docker"
        raise RuntimeError(message)
    result = await asyncio.to_thread(
        subprocess.run,
        [executable, *args],
        capture_output=True,
        text=True,
        check=True,
        env=env,
        timeout=180,
    )
    return result.stdout.strip()


@asynccontextmanager
async def _service(
    image: str,
    port: int,
    readiness: tuple[str, ...],
    **environment: str,
) -> AsyncGenerator[int]:
    """
    Start a disposable service on a dynamically assigned loopback port.

    Parameters
    ----------
    image : str
        Docker image for the temporary service.
    port : int
        Service port inside the container.
    readiness : tuple[str, ...]
        Command that succeeds when the service accepts connections.
    **environment : str
        Container settings passed by name through the Docker process environment.

    Yields
    ------
    int
        Host port mapped to the ready service until the container stops.

    Raises
    ------
    TimeoutError
        If the service does not become ready within a minute.
    """
    flags = [item for key in environment for item in ("-e", key)]
    container = await _docker(
        "run",
        "-d",
        "--rm",
        "-p",
        f"127.0.0.1::{port}",
        *flags,
        image,
        env={**os.environ, **environment},
    )
    try:
        async with asyncio.timeout(60):
            while True:
                try:
                    await _docker("exec", container, *readiness)
                    break
                except subprocess.CalledProcessError:
                    await asyncio.sleep(0.25)
        address = await _docker("port", container, str(port))
        yield int(address.rsplit(":", 1)[1])
    finally:
        await _docker("stop", "--time", "3", container)


class TestSessionProcessIsolation(TestCase):
    """Check session isolation with independent workers and storage handles."""

    async def _race(
        self,
        executor: ProcessPoolExecutor,
        driver: str,
        settings: dict,
        *,
        check_lifecycle: bool = False,
    ) -> None:
        """Require one successful commit and one claim in each of three races.

        Parameters
        ----------
        executor : ProcessPoolExecutor
            Pool of two synchronized workers.
        driver : str
            Backend shared by both workers.
        settings : dict
            Temporary backend configuration.
        check_lifecycle : bool
            Exercise the guarded lifecycle for stores outside the local suite.

        Returns
        -------
        None
            Verify the winning write, rejected update, and consumed delivery.
        """
        loop = asyncio.get_running_loop()
        async with _store(driver, settings) as left, _store(driver, settings) as right:
            if check_lifecycle:
                case = test_guarded.TestGuardedSessions("checkStore")
                await case.checkStore(left, right)
            _, parent, _ = _stack(left)
            names = ("left", "right")
            for _ in range(3):
                seed = await _seed(parent)
                self.assertTrue(await parent.publish(seed, "visit", {"ok": True}, 120))
                jobs = [
                    loop.run_in_executor(
                        executor,
                        _worker,
                        driver,
                        settings,
                        seed.id,
                        name,
                    )
                    for name in names
                ]
                results = await asyncio.gather(*jobs)
                states, claims = zip(*results, strict=True)
                self.assertCountEqual(states, ("conflict", "saved"), driver)
                self.assertCountEqual(claims, (False, True), driver)
                saved = await right.read(seed.id)
                self.assertIsNotNone(saved, driver)
                winner = names[states.index("saved")]
                self.assertEqual(set(saved.data).intersection(names), {winner}, driver)
                self.assertEqual(saved.data[winner], winner, driver)
                self.assertIsNone(await parent.peek(seed, "visit"), driver)

    async def testLocalStores(self) -> None:
        """Race file and SQLite sessions with direct and cache-backed storage.

        Returns
        -------
        None
            Check process isolation across four temporary local backends.
        """
        with TemporaryDirectory() as directory, _workers() as executor:
            files = {"directory": directory}
            sql = {"driver": "sqlite", "database": str(Path(directory) / "test.db")}
            for driver in ("file", "file-cache"):
                await self._race(executor, driver, files)
            for driver in ("sql", "sql-cache"):
                await self._race(executor, driver, sql)

    @skipUnless(
        os.environ.get("ORIONIS_SESSION_TEST_DOCKER") == "1",
        "Set ORIONIS_SESSION_TEST_DOCKER=1 to start disposable session services",
    )
    async def testDistributedStores(self) -> None:
        """Race PostgreSQL sessions and SQL, Redis, and Memcached session caches.

        Returns
        -------
        None
            Check the guarded lifecycle and process isolation for each service.
        """
        password = secrets.token_urlsafe(32)
        with _workers() as executor:
            async with _service(
                "postgres:17-bookworm",
                5432,
                ("pg_isready", "-U", "postgres", "-h", "127.0.0.1"),
                POSTGRES_PASSWORD=password,
            ) as port:
                sql = {
                    "driver": "pgsql",
                    "host": "127.0.0.1",
                    "port": port,
                    "database": "postgres",
                    "username": "postgres",
                    "password": password,
                }
                for driver in ("sql", "sql-cache"):
                    await self._race(executor, driver, sql, check_lifecycle=True)
            async with _service(
                "redis:7.4-alpine",
                6379,
                ("redis-cli", "ping"),
            ) as port:
                await self._race(
                    executor,
                    "redis",
                    {"port": port},
                    check_lifecycle=True,
                )
            async with _service(
                "memcached:1.6-alpine",
                11211,
                ("nc", "-z", "127.0.0.1", "11211"),
            ) as port:
                await self._race(
                    executor,
                    "memcached",
                    {"port": port},
                    check_lifecycle=True,
                )
