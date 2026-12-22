# ruff: noqa: PYI021
# Keep public facade methods documented alongside their static signatures.
"""Declare the typed facade for the hash manager."""

from typing import Literal, overload
from orionis import hashing
from orionis.container.facades.facade import Facade
from orionis.hashing.contracts.hash_manager import IHashManager
from orionis.hashing.contracts.hasher import IHasher

class Hash(Facade):
    """Hash values and verify them with configured password hashers."""

    @classmethod
    def getFacadeAccessor(cls) -> type[IHashManager]:
        """Return the container key for the hash manager.

        Returns
        -------
        type[IHashManager]
            The ``IHashManager`` interface registered with the application.
        """

    @classmethod
    async def resolve(cls, *args: object, **kwargs: object) -> IHashManager:
        """Resolve the hash manager from the application container.

        Parameters
        ----------
        *args : object
            Positional arguments passed to the container when resolving the service.
        **kwargs : object
            Named arguments passed to the container when resolving the service.

        Returns
        -------
        IHashManager
            The hash manager bound to the active application.
        """

    @overload
    @classmethod
    def driver(cls, name: Literal["argon2"]) -> hashing.Argon2Hasher:
        """Return the hasher bound to the named (or default) driver.

        Parameters
        ----------
        name : Literal['argon2']
            Driver name (``'argon2'`` or ``'bcrypt'``). ``None`` selects the
            configured default driver. An empty string also selects it.

        Returns
        -------
        hashing.Argon2Hasher
            Hasher instance for the requested driver, created on first access and
            cached afterwards.
        """

    @overload
    @classmethod
    def driver(cls, name: Literal["bcrypt"]) -> hashing.BcryptHasher:
        """Return the hasher bound to the named (or default) driver.

        Parameters
        ----------
        name : Literal['bcrypt']
            Driver name (``'argon2'`` or ``'bcrypt'``). ``None`` selects the
            configured default driver. An empty string also selects it.

        Returns
        -------
        hashing.BcryptHasher
            Hasher instance for the requested driver, created on first access and
            cached afterwards.
        """

    @overload
    @classmethod
    def driver(cls, name: str | None = None) -> IHasher:
        """Return the hasher bound to the named (or default) driver.

        Parameters
        ----------
        name : str | None, optional
            Driver name (``'argon2'`` or ``'bcrypt'``). ``None`` selects the
            configured default driver. An empty string also selects it.

        Returns
        -------
        IHasher
            Hasher instance for the requested driver, created on first access and
            cached afterwards.
        """

    @classmethod
    def getDefaultDriver(cls) -> str:
        """Return the name of the configured default driver.

        Returns
        -------
        str
            Driver name, such as ``'argon2'`` or ``'bcrypt'``.
        """

    @classmethod
    async def make(
        cls,
        value: str,
        *,
        rounds: int | None = None,
        memory: int | None = None,
        threads: int | None = None,
    ) -> str:
        """Hash a plain text value with the default driver.

        Parameters
        ----------
        value : str
            Plain text value to hash.
        rounds : int | None, optional
            Per-call cost override.
        memory : int | None, optional
            Per-call memory cost override, in kibibytes.
        threads : int | None, optional
            Per-call parallelism override.

        Returns
        -------
        str
            Encoded hash produced by the default driver.
        """

    @classmethod
    async def check(cls, value: str, hashed: str) -> bool:
        """Verify a plain text value against an encoded hash.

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

    @classmethod
    def needsRehash(cls, hashed: str) -> bool:
        """Determine whether a hash was produced with outdated parameters.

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

    @classmethod
    def getAlgorithm(cls) -> str:
        """Return the algorithm identifier of the default driver.

        Returns
        -------
        str
            Algorithm identifier, such as ``'argon2id'`` or ``'bcrypt'``.
        """

    @classmethod
    def setRounds(cls, rounds: int) -> IHashManager:
        """Set the default cost factor used by the default driver.

        Parameters
        ----------
        rounds : int
            New cost factor.

        Returns
        -------
        IHashManager
            The same manager instance, allowing fluent configuration.
        """
