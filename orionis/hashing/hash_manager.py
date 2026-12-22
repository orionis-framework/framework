# ruff: noqa: PLC0415, TC001
# Preserve runtime injection types and resolve optional driver implementations lazily.
"""Expose an algorithm-agnostic hashing API."""

from __future__ import annotations
from typing import Literal, Self, overload
from orionis import hashing
from orionis.foundation.config.hashing.entities.hashing import Hashing as _HashingConfig
from orionis.foundation.config.hashing.enums.drivers import Drivers
from orionis.foundation.contracts.application import IApplication
from orionis.hashing.contracts.hash_manager import IHashManager
from orionis.hashing.contracts.hasher import IHasher
from orionis.hashing.exceptions import HashDriverNotSupportedException


class HashManager(IHashManager):
    """
    Expose an algorithm-agnostic hashing API.

    Resolve the configured password hashing driver and delegate every
    operation to it, so application code never depends on a concrete
    algorithm.

    Notes
    -----
    **Concurrency**

    No locks are used. The only mutable state is the driver cache, written
    the first time a driver is resolved: a concurrent first resolution from
    several threads may build the same driver twice, and the last write
    wins. Driver resolution is synchronous and never suspends, so tasks
    sharing an event loop never observe a partially built cache; only the
    hashing work itself is awaited on a worker thread.
    ``setRounds`` mutates the cached driver, and the provider binds this
    class as a singleton, so the change is visible to the whole
    application.
    """

    __slots__ = ("_config", "_default", "_drivers")
    """Declare the instance attribute slots reserved by this class."""

    def __init__(self, app: IApplication) -> None:
        """
        Initialize the manager from the application hashing configuration.

        A missing ``hashing`` section falls back to the defaults declared by
        the configuration entity.

        Parameters
        ----------
        app : orionis.IApplication
            Application container used to read the configuration.

        Returns
        -------
        None
            No return value.
        """
        config_data = app.config("hashing") or {}
        self._config: _HashingConfig = (
            _HashingConfig(**config_data)
            if isinstance(config_data, dict)
            else config_data
        )
        """Validated configuration used to construct and operate the service."""

        self._default: str = str(self._config.driver)
        """Configured driver name used when a caller does not select one."""
        self._drivers: dict[str, IHasher] = {}
        """Configured backend drivers cached by their registered names."""

    # ── Driver resolution ───────────────────────────────────────────────────

    @overload
    def driver(self, name: Literal["argon2"]) -> hashing.Argon2Hasher: ...

    @overload
    def driver(self, name: Literal["bcrypt"]) -> hashing.BcryptHasher: ...

    @overload
    def driver(self, name: str | None = None) -> IHasher: ...

    def driver(self, name: str | None = None) -> IHasher:
        """
        Return the hasher bound to the named (or default) driver.

        Parameters
        ----------
        name : str | None
            Driver name (``'argon2'`` or ``'bcrypt'``). ``None`` selects
            the configured default driver. An empty string also selects it.

        Returns
        -------
        orionis.hashing.contracts.IHasher
            Hasher instance for the requested driver, created on first
            access and cached afterwards.

        Raises
        ------
        orionis.hashing.exceptions.HashDriverNotSupportedException
            If the requested driver is not supported.
        """
        resolved: str = name or self._default
        hasher = self._drivers.get(resolved)
        if hasher is None:
            hasher = self._build(resolved)
            self._drivers[resolved] = hasher
        return hasher

    def getDefaultDriver(self) -> str:
        """
        Return the name of the configured default driver.

        Returns
        -------
        str
            Driver name, such as ``'argon2'`` or ``'bcrypt'``.
        """
        return self._default

    def _build(self, name: str) -> IHasher:
        """
        Instantiate the driver identified by *name*.

        Parameters
        ----------
        name : str
            Driver name to build.

        Returns
        -------
        orionis.hashing.contracts.IHasher
            Configured hasher instance.

        Raises
        ------
        orionis.hashing.exceptions.HashDriverNotSupportedException
            If *name* does not match any supported driver.
        """
        if name == Drivers.ARGON2.value:
            from orionis.hashing.hashers.argon2_hasher import Argon2Hasher

            options = self._config.argon2
            return Argon2Hasher(
                memory=options.memory,
                threads=options.threads,
                time=options.time,
            )

        if name == Drivers.BCRYPT.value:
            from orionis.hashing.hashers.bcrypt_hasher import BcryptHasher

            return BcryptHasher(rounds=self._config.bcrypt.rounds)

        error_msg = (
            f"Unsupported hashing driver: '{name}'. "
            f"Must be one of {sorted(driver.value for driver in Drivers)!s}."
        )
        raise HashDriverNotSupportedException(error_msg)

    # ── Hashing API ─────────────────────────────────────────────────────────

    async def make(
        self,
        value: str,
        *,
        rounds: int | None = None,
        memory: int | None = None,
        threads: int | None = None,
    ) -> str:
        """
        Hash a plain text value with the default driver.

        The hashing work runs on a worker thread, so the event loop stays
        free while the cost parameters are burned.

        Parameters
        ----------
        value : str
            Plain text value to hash.
        rounds : int | None
            Per-call cost override.
        memory : int | None
            Per-call memory cost override, in kibibytes.
        threads : int | None
            Per-call parallelism override.

        Returns
        -------
        str
            Encoded hash produced by the default driver.
        """
        return await self.driver().make(
            value,
            rounds=rounds,
            memory=memory,
            threads=threads,
        )

    async def check(self, value: str, hashed: str) -> bool:
        """
        Verify a plain text value against an encoded hash.

        The verification runs on a worker thread, so the event loop stays
        free while the hash is recomputed.

        Parameters
        ----------
        value : str
            Plain text value to verify.
        hashed : str
            Previously generated hash.

        Returns
        -------
        bool
            ``True`` when the value matches the hash, ``False`` otherwise.
        """
        return await self.driver().check(value, hashed)

    def needsRehash(self, hashed: str) -> bool:
        """
        Determine whether a hash was produced with outdated parameters.

        Parameters
        ----------
        hashed : str
            Previously generated hash.

        Returns
        -------
        bool
            ``True`` when the hash should be regenerated with the current
            configuration.
        """
        return self.driver().needsRehash(hashed)

    def getAlgorithm(self) -> str:
        """
        Return the algorithm identifier of the default driver.

        Returns
        -------
        str
            Algorithm identifier, such as ``'argon2id'`` or ``'bcrypt'``.
        """
        return self.driver().getAlgorithm()

    def setRounds(self, rounds: int) -> Self:
        """
        Set the default cost factor used by the default driver.

        Parameters
        ----------
        rounds : int
            New cost factor.

        Returns
        -------
        typing.Self
            The same manager instance, allowing fluent configuration.

        Raises
        ------
        orionis.hashing.exceptions.HashConfigurationException
            If the value is not valid for the active driver.
        """
        self.driver().setRounds(rounds)
        return self
