# ruff: noqa: E402, PLC0415, S603, T201
# Run only from a checkout. Container subprocesses use argument arrays, no shell.
"""Verify the pinned Inertia matrix and race two isolated session workers."""

from __future__ import annotations

import argparse
import asyncio
import json
import multiprocessing
import os
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor
from contextlib import asynccontextmanager, contextmanager
from pathlib import Path
from typing import TYPE_CHECKING
from unittest.mock import Mock

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Iterator
    from threading import Barrier
    from orionis.session.contracts import ISessionStore

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from orionis.cache.repository import CacheRepository
from orionis.cache.stores.database import DatabaseCacheBackend
from orionis.cache.stores.file import FileCacheBackend
from orionis.database import Connection
from orionis.http import Response
from orionis.session.stores.cache import CacheSessionStore
from orionis.session.stores.database import DatabaseSessionStore
from orionis.session.stores.file import FileSessionStore
from tests.session.test_guarded import TestGuardedSessions, _request, _seed, _stack

_PROTOCOL_CASES = 39
_CLIENTS = {"vue": "vue3", "react": "react", "svelte": "svelte"}
_GATE: Barrier


def verify_matrix() -> None:
    """Check protocol fixtures and the three pinned client lockfiles."""
    suite = ROOT / "tests" / "inertia"
    reference = json.loads((suite / "fixtures/v3/reference.json").read_bytes())
    checks = {f"P{index:02d}" for index in range(1, _PROTOCOL_CASES + 1)}
    if set(reference["cases"]) != checks or not all(reference["cases"].values()):
        message = "Incomplete Inertia fixtures"
        raise ValueError(message)
    for directory, adapter in _CLIENTS.items():
        filename = suite / "browser" / directory / "package-lock.json"
        packages = json.loads(filename.read_bytes())["packages"]
        for package in ("core", adapter, "vite"):
            name = f"node_modules/@inertiajs/{package}"
            found = [
                item["version"] for key, item in packages.items() if key.endswith(name)
            ]
            if found != [reference["inertia"]]:
                message = f"Unexpected version or duplicate {name} in {filename}"
                raise ValueError(message)
    print(f"Checked {_PROTOCOL_CASES} protocol fixtures and three adapter lockfiles.")


@asynccontextmanager
async def store_for(
    driver: str,
    settings: dict,
) -> AsyncIterator[ISessionStore]:
    """Open an independent worker handle to the temporary test backend."""
    if driver == "file":
        yield FileSessionStore(Path(settings["directory"]))
        return
    if driver in {"sql", "sql-cache"}:
        connection = Connection("isolated", settings)
        try:
            if driver == "sql":
                yield DatabaseSessionStore(connection)
            else:
                yield cached(DatabaseCacheBackend(connection, "test_cache"))
        finally:
            await connection.disconnect()
        return
    if driver == "file-cache":
        yield cached(FileCacheBackend(Path(settings["directory"])))
        return

    if driver == "redis":
        from orionis.cache.stores.redis import build
    elif driver == "memcached":
        from orionis.cache.stores.memcached import build
    else:
        raise ValueError(driver)
    backend = build(**settings)
    try:
        yield cached(backend)
    finally:
        await backend.close()


def cached(backend: object) -> CacheSessionStore:
    """Isolate this test's cache namespace within an ephemeral container."""
    manager = Mock()
    manager.store.return_value = CacheRepository(backend, "race")
    return CacheSessionStore(manager)


def attach_gate(barrier: Barrier) -> None:
    """Install a process-shared barrier before submitting independent reads."""
    global _GATE  # noqa: PLW0603 - initialized once per spawned process.
    _GATE = barrier


async def compete(
    driver: str,
    settings: dict,
    identifier: str,
    name: str,
) -> tuple[str, bool]:
    """Read the same state before either worker is allowed to change it."""
    async with store_for(driver, settings) as storage:
        _, manager, _ = _stack(storage)
        session = await manager.startPage(_request(identifier))
        if await manager.peek(session, "visit") != {"ok": True}:
            message = "Missing provisional delivery"
            raise AssertionError(message)
        session.put(name, name)
        await asyncio.to_thread(_GATE.wait)
        claimed = await manager.claim(session, "visit")
        state = await manager.commit(Response(), session)
        return state, claimed


def worker(*args: object) -> tuple[str, bool]:
    """Give each contender an independent event loop and storage handle."""
    return asyncio.run(compete(*args))


async def race(
    executor: ProcessPoolExecutor,
    driver: str,
    settings: dict,
) -> None:
    """Verify exactly one winner for a live write and for a pending delivery."""
    loop = asyncio.get_running_loop()
    case = TestGuardedSessions("testMemory")
    async with (
        store_for(driver, settings) as left,
        store_for(driver, settings) as right,
    ):
        await case.checkStore(left, right)
        _, parent, _ = _stack(left)
        for _ in range(3):
            seed = await _seed(parent)
            if not await parent.publish(seed, "visit", {"ok": True}, 120):
                message = "Publication failed"
                raise AssertionError(message)
            jobs = [
                loop.run_in_executor(executor, worker, driver, settings, seed.id, name)
                for name in ("left", "right")
            ]
            results = await asyncio.gather(*jobs)
            states, claims = zip(*results, strict=True)
            saved = await right.read(seed.id)
            if (
                sorted(states) != ["conflict", "saved"]
                or sorted(claims) != [False, True]
                or len(set(saved.data) & {"left", "right"}) != 1
                or await parent.peek(seed, "visit") is not None
            ):
                message = f"Isolation failed for {driver}"
                raise AssertionError(message)
        print(f"{driver}: lifecycle and 3 two-process races passed.", flush=True)


def docker(*args: str, env: dict[str, str] | None = None) -> str:
    """Run Docker locally and return only its command output."""
    executable = shutil.which("docker")
    if not executable:
        message = "Docker is required for the external store tests"
        raise RuntimeError(message)
    result = subprocess.run(
        [executable, *args],
        capture_output=True,
        text=True,
        check=True,
        env=env,
        timeout=180,
    )
    return result.stdout.strip()


@contextmanager
def database_service(
    image: str,
    port: int,
    readiness: list[str],
    **environment: str,
) -> Iterator[int]:
    """Run an ephemeral isolated database with a loopback-only dynamic port."""
    flags = [item for key in environment for item in ("-e", key)]
    identifier = docker(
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
        deadline = time.monotonic() + 60
        while True:
            try:
                docker("exec", identifier, *readiness)
                break
            except subprocess.CalledProcessError:
                if time.monotonic() > deadline:
                    message = f"Service {image} did not become ready"
                    raise TimeoutError(message) from None
                time.sleep(0.25)
        yield int(docker("port", identifier, str(port)).split(":")[-1])
    finally:
        docker("stop", "--time", "3", identifier)


async def run_docker(executor: ProcessPoolExecutor) -> None:
    """Check direct SQL, SQL cache and native remote cache operations."""
    password = secrets.token_urlsafe(32)
    with database_service(
        "postgres:17-bookworm",
        5432,
        ["pg_isready", "-U", "postgres", "-h", "127.0.0.1"],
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
        for backend in ("sql", "sql-cache"):
            await race(executor, backend, sql)
    with database_service(
        "redis:7.4-alpine",
        6379,
        ["redis-cli", "ping"],
    ) as port:
        await race(executor, "redis", {"port": port})
    with database_service(
        "memcached:1.6-alpine",
        11211,
        ["nc", "-z", "127.0.0.1", "11211"],
    ) as port:
        await race(executor, "memcached", {"port": port})


def main() -> None:
    """Select the local or Docker matrix explicitly, without application secrets."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--docker", action="store_true")
    args = parser.parse_args()
    verify_matrix()
    context = multiprocessing.get_context("spawn")
    with ProcessPoolExecutor(
        max_workers=2,
        mp_context=context,
        initializer=attach_gate,
        initargs=(context.Barrier(2, timeout=45),),
    ) as executor:
        if args.docker:
            asyncio.run(run_docker(executor))
        else:
            with tempfile.TemporaryDirectory() as directory:
                storage = Path(directory)
                for backend in ("file", "file-cache"):
                    asyncio.run(race(executor, backend, {"directory": directory}))
                sql = {"driver": "sqlite", "database": str(storage / "test.db")}
                for backend in ("sql", "sql-cache"):
                    asyncio.run(race(executor, backend, sql))


if __name__ == "__main__":
    main()
