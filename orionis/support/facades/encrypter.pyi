# ruff: noqa: PYI021
# Keep public facade methods documented alongside their static signatures.
"""Declare the typed facade for the encrypter."""

from orionis.container.facades.facade import Facade
from orionis.encrypter.contracts.encrypter import IEncrypter

class Crypt(Facade):
    """Encrypt text and recover plaintext with the configured cipher."""

    @classmethod
    def getFacadeAccessor(cls) -> type[IEncrypter]:
        """Return the container key for the encrypter.

        Returns
        -------
        type[IEncrypter]
            The ``IEncrypter`` interface registered with the application.
        """

    @classmethod
    async def resolve(cls, *args: object, **kwargs: object) -> IEncrypter:
        """Resolve the encrypter from the application container.

        Parameters
        ----------
        *args : object
            Positional arguments passed to the container when resolving the service.
        **kwargs : object
            Named arguments passed to the container when resolving the service.

        Returns
        -------
        IEncrypter
            The encrypter bound to the active application.
        """

    @classmethod
    def encrypt(cls, plaintext: str) -> str:
        """Encrypt plaintext using the configured cipher algorithm.

        Parameters
        ----------
        plaintext : str
            The text to encrypt.

        Returns
        -------
        str
            Base64-encoded encrypted payload containing IV, value, tag, and cipher.
        """

    @classmethod
    def decrypt(cls, payload: str) -> str:
        """Decrypt an encrypted payload using the configured cipher algorithm.

        Parameters
        ----------
        payload : str
            Base64-encoded encrypted payload containing IV, value, tag, and cipher.

        Returns
        -------
        str
            The decrypted plaintext as a UTF-8 string.
        """
