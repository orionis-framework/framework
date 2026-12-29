# ruff: noqa: PT009, PT027, SLF001
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
"""Protect cache publication, expiration and borrowed worker resources."""

import asyncio
from contextlib import contextmanager
import json
import warnings
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from types import SimpleNamespace
from typing import TYPE_CHECKING, get_type_hints
from unittest.mock import patch

from orionis.cache.stores.database import DatabaseCacheBackend, build
from orionis.cache.stores.file import FileCacheBackend
from orionis.cache.stores.memory import build as build_memory
from orionis.cache.stores.redis import build as build_redis
from orionis.database.connection import Connection
from orionis.database.exceptions import QueryException
from orionis.test import TestCase

if TYPE_CHECKING:
    from collections.abc import Callable, Generator


class TestStoreRegressions(TestCase):
    """Exercise real cache stores with temporary files and isolated SQLite."""

    def testStoreAnnotationsResolveAtRuntime(self) -> None:
        """Resolve public storage constructors and properties without local hints.

        Returns
        -------
        None
            No return value.
        """
        for function in (
            FileCacheBackend.__init__,
            FileCacheBackend.lockNamespace.fget,
            DatabaseCacheBackend.__init__,
            build,
        ):
            with self.subTest(function=function.__qualname__):
                self.assertIn("return", get_type_hints(function))

    async def testRejectedFileAddLeavesTheKeyAvailable(self) -> None:
        """Keep serialization and write failures from publishing partial entries.

        Returns
        -------
        None
            Fail unless the operation raises ``TypeError``.
        """
        with TemporaryDirectory() as directory:
            backend = FileCacheBackend(Path(directory))
            with self.assertRaises(TypeError):
                await backend.add("value", object())
            entries = await asyncio.to_thread(
                lambda: list(Path(directory).glob("*.json")),
            )
            self.assertEqual(entries, [])
            self.assertTrue(await backend.add("value", "valid"))
            self.assertEqual(await backend.get("value"), "valid")

        original_open = Path.open
        error = OSError("fixture write failure")

        @contextmanager
        def failed_open(path: Path, mode: str) -> Generator[object]:
            """
            Raise the original I/O failure after writing one real byte.

            Parameters
            ----------
            path : pathlib.Path
                Path to the cache entry written by this test.
            mode : str
                File mode requested by the cache writer.

            Yields
            ------
            object
                Writable handle before the simulated failure.
            """
            with original_open(path, mode) as stream:

                def write(data: bytes) -> int:
                    """Write a partial payload before reporting the fixture error.

                    Parameters
                    ----------
                    data : bytes
                        Payload used for the partial write.

                    Returns
                    -------
                    int
                        Byte count withheld after the simulated partial write.

                    Raises
                    ------
                    BaseException
                        If the simulated stream fails after writing the first byte.
                    """
                    stream.write(data[:1])
                    raise error

                yield SimpleNamespace(write=write)

        with TemporaryDirectory() as directory:
            backend = FileCacheBackend(Path(directory))
            with (
                patch.object(Path, "open", failed_open),
                self.assertRaises(OSError) as caught,
            ):
                await backend.add("value", "interrupted")
            self.assertIs(caught.exception, error)
            entries = await asyncio.to_thread(
                lambda: list(Path(directory).glob("*.json")),
            )
            self.assertEqual(entries, [])
            self.assertTrue(await backend.add("value", "valid"))
            self.assertEqual(await backend.get("value"), "valid")

    async def testFileExpirationSurvivesAMonotonicClockReset(self) -> None:
        """Expire persistent entries by wall time after a simulated system restart.

        Returns
        -------
        None
            No return value.
        """
        clock = SimpleNamespace(wall=1_000_000.0, monotonic=100_000.0)
        module_clock = SimpleNamespace(
            time=lambda: clock.wall,
            monotonic=lambda: clock.monotonic,
        )
        with (
            TemporaryDirectory() as directory,
            patch("orionis.cache.stores.file.time", module_clock),
        ):
            backend = FileCacheBackend(Path(directory))
            await backend.set("expiring", "old", ttl=60)
            await backend.set("permanent", "kept")
            clock.wall += 61
            clock.monotonic = 0.0
            reopened = FileCacheBackend(Path(directory))
            self.assertEqual(await reopened.get("expiring", "missing"), "missing")
            self.assertEqual(await reopened.get("permanent"), "kept")

    async def testMalformedFileMetadataBehavesAsACacheMiss(self) -> None:
        """Reject invalid stored envelopes without losing explicit null values.

        Returns
        -------
        None
            No return value.
        """
        with TemporaryDirectory() as directory:
            backend = FileCacheBackend(Path(directory))
            await backend.set("value", "initial")
            entry_path = await asyncio.to_thread(
                lambda: next(Path(directory).glob("*.json")),
            )
            for envelope in (
                {"v": 1, "e": "bad"},
                {"v": 1, "e": []},
                {"v": 1, "e": {}},
                {"e": None},
                [],
            ):
                with self.subTest(envelope=envelope):
                    await asyncio.to_thread(
                        entry_path.write_bytes,
                        json.dumps(envelope).encode(),
                    )
                    self.assertEqual(await backend.get("value", "missing"), "missing")
                    self.assertFalse(await backend.exists("value"))
            await backend.set("value", None)
            self.assertIsNone(await backend.get("value", "missing"))
            self.assertTrue(await backend.exists("value"))

    async def testRedisCloseReleasesTheOwnedConnectionPool(self) -> None:
        """
        Close the Redis pool through the public cache API without a live server.

        Returns
        -------
        None
            Check that the client awaits pool shutdown without deprecated calls.
        """
        backend = build_redis()
        pool = backend.client.connection_pool
        with (
            warnings.catch_warnings(),
            patch.object(pool, "aclose", wraps=pool.aclose) as close_pool,
        ):
            warnings.simplefilter("error", DeprecationWarning)
            await backend.close()
        close_pool.assert_awaited_once_with()

    async def testMemoryClearCancelsObsoleteExpirationCallbacks(self) -> None:
        """Retire old TTL callbacks before a cleared key can be reused.

        Returns
        -------
        None
            No return value.
        """
        backend = build_memory()
        await backend.set("value", "old", ttl=60)
        timer = backend._handlers[backend.build_key("value")]
        try:
            await backend.clear()
            await backend.set("value", "replacement")
            self.assertTrue(timer.cancelled())
            self.assertEqual(await backend.get("value"), "replacement")
        finally:
            timer.cancel()
            await backend.clear()
            await backend.close()

    async def testCancelledFileOperationsWaitForTheirWorkers(self) -> None:
        """Finish each active file operation before returning cancellation.

        Returns
        -------
        None
            No return value.
        """
        cases = (
            ("get", "__readSync", ("value",)),
            ("set", "__writeSync", ("value", 2)),
            ("replace", "__replaceIfPresent", ("value", 2)),
            ("add", "__createSync", ("new", 2)),
            ("increment", "__incrementSync", ("value",)),
            ("delete", "__unlinkSync", ("value",)),
            ("clear", "__unlinkSync", ()),
        )
        loop = asyncio.get_running_loop()
        for method, helper, arguments in cases:
            with self.subTest(method=method), TemporaryDirectory() as directory:
                backend = FileCacheBackend(Path(directory))
                await backend.set("value", 1)
                started = asyncio.Event()
                released = Event()
                finished = Event()
                helper_name = "_FileCacheBackend" + helper
                original = getattr(FileCacheBackend, helper_name)

                def blocked(
                    *args: object,
                    _started: asyncio.Event = started,
                    _released: Event = released,
                    _finished: Event = finished,
                    _original: Callable[..., object] = original,
                    **kwargs: object,
                ) -> object:
                    """Run the real operation after the test releases its worker.

                    Parameters
                    ----------
                    *args : object
                        Additional positional arguments accepted by the fixture.
                    _started : asyncio.Event
                        Unused started required by the caller.
                    _released : Event
                        Unused released required by the caller.
                    _finished : Event
                        Unused finished required by the caller.
                    _original : Callable[..., object]
                        Unused original required by the caller.
                    **kwargs : object
                        Additional keyword arguments accepted by the fixture.

                    Returns
                    -------
                    object
                        The original operation's result after the worker is released.
                    """
                    loop.call_soon_threadsafe(_started.set)
                    try:
                        if not _released.wait(5):
                            message = "The test did not release its cache worker."
                            raise TimeoutError(message)
                        return _original(*args, **kwargs)
                    finally:
                        _finished.set()

                with patch.object(FileCacheBackend, helper_name, blocked):
                    pending = asyncio.create_task(getattr(backend, method)(*arguments))
                    try:
                        await asyncio.wait_for(started.wait(), timeout=5)
                        pending.cancel()
                        await asyncio.sleep(0)
                        self.assertFalse(finished.is_set())
                        self.assertFalse(pending.done())
                    finally:
                        released.set()
                        await asyncio.gather(pending, return_exceptions=True)
                        await asyncio.to_thread(finished.wait, 5)
                    self.assertTrue(finished.is_set())
                    self.assertTrue(pending.cancelled())

    async def testExpiredDatabaseReadPreservesConcurrentRenewal(self) -> None:
        """Delete an expired row only while the stored entry remains expired.

        Returns
        -------
        None
            No return value.
        """
        connection = Connection(
            "sqlite",
            {"driver": "sqlite", "database": ":memory:", "prefix": ""},
        )
        backend = DatabaseCacheBackend(connection, "entries", "locks")
        selected = asyncio.Event()
        resume = asyncio.Event()
        original = Connection.select

        async def paused(*args: object, **kwargs: object) -> object:
            """Pause after materializing the first real SQLite read.

            Parameters
            ----------
            *args : object
                Additional positional arguments accepted by the fixture.
            **kwargs : object
                Additional keyword arguments accepted by the fixture.

            Returns
            -------
            object
                The SQLite rows materialized before the first read pauses.
            """
            rows = await original(*args, **kwargs)
            if not selected.is_set():
                selected.set()
                await resume.wait()
            return rows

        try:
            await connection.statement(
                "CREATE TABLE entries (cache_key TEXT PRIMARY KEY COLLATE NOCASE, "
                "cache_value TEXT, expiration REAL)",
            )
            for batch in (False, True):
                with self.subTest(batch=batch):
                    selected.clear()
                    resume.clear()
                    await backend.set("value", "expired", ttl=-1)
                    with patch.object(Connection, "select", paused):
                        read = (
                            backend.multiGet(["value", "VALUE"], "missing")
                            if batch
                            else backend.get("value", "missing")
                        )
                        pending = asyncio.create_task(read)
                        try:
                            await asyncio.wait_for(selected.wait(), timeout=5)
                            await backend.set("value", "renewed", ttl=60)
                        finally:
                            resume.set()
                            result = await pending
                    self.assertEqual(
                        result,
                        ["missing", "renewed"] if batch else "missing",
                    )
                    self.assertEqual(await backend.get("value"), "renewed")
        finally:
            await connection.disconnect()

    async def testDatabaseInsertFailuresAreNotReportedAsSuccess(self) -> None:
        """Propagate real insert failures when no conflicting row exists.

        Returns
        -------
        None
            Fail unless the operation raises ``QueryException``.
        """
        connection = Connection(
            "sqlite",
            {"driver": "sqlite", "database": ":memory:", "prefix": ""},
        )
        backend = DatabaseCacheBackend(connection, "entries", "locks")
        try:
            await backend.migrate()
            for table in ("entries", "locks"):
                await connection.statement(
                    f"CREATE TRIGGER reject_{table} BEFORE INSERT ON {table} "
                    "BEGIN SELECT RAISE(ABORT, 'fixture insert rejected'); END",
                )
            for operation, arguments in (
                (backend.set, ("value", 1)),
                (backend.acquireLock, ("value", "owner", 60)),
            ):
                with (
                    self.subTest(operation=operation.__name__),
                    self.assertRaises(QueryException),
                ):
                    await operation(*arguments)
        finally:
            await connection.disconnect()
