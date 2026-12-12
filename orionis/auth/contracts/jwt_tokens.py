# ruff: noqa: TC001, TC003
# Keep injectable contracts and public signatures available at runtime.
"""Define the first-party JWT issuance and refresh boundary."""

from abc import ABC, abstractmethod
from collections.abc import Iterable
from orionis.auth.contracts.authorizable import IAuthorizable
from orionis.auth.entities.jwt_token_pair import JwtTokenPair


class IJwtTokenService(ABC):
    """Issue short-lived JWT access tokens and manage persistent refresh grants."""

    __slots__ = ()
    """Keep the service contract free of instance state."""

    @abstractmethod
    async def issue(self, *, abilities: Iterable[str]) -> JwtTokenPair:
        """
        Issue a token pair for a session with the ``tokens.create`` permission.

        Parameters
        ----------
        abilities : collections.abc.Iterable[str]
            Explicit restrictions from the configured scope catalog.

        Returns
        -------
        orionis.auth.JwtTokenPair
            Newly committed access and refresh credentials.

        Raises
        ------
        orionis.auth.AuthConfigurationException
            When the issuer is unavailable or the caller owns a transaction
            on the refresh connection.
        orionis.auth.AuthenticationException
            When the current identity is absent or no longer eligible.
        orionis.auth.AuthorizationException
            When the session or requested scopes do not authorize issuance.
        orionis.auth.JwtStorageException
            When the grant cannot be persisted.
        """

    @abstractmethod
    async def refresh(self, refresh_token: str) -> JwtTokenPair:
        """
        Rotate a refresh secret, revoking its family on recognized reuse.

        Parameters
        ----------
        refresh_token : str
            Opaque secret returned by an earlier issuance or renewal.

        Returns
        -------
        orionis.auth.JwtTokenPair
            One newly committed successor pair.

        Raises
        ------
        orionis.auth.AuthConfigurationException
            When issuance is disabled or an enclosing transaction could
            roll back a returned credential or a detected replay.
        orionis.auth.JwtRefreshException
            When the proof or grant is invalid, expired, revoked or consumed.
        orionis.auth.JwtStorageException
            When storage cannot complete or validate the rotation.
        """

    @abstractmethod
    async def revokeFamily(self, refresh_token: str) -> None:
        """
        Revoke renewal for the family identified by a refresh secret.

        Parameters
        ----------
        refresh_token : str
            Current or previously consumed secret identifying its family.

        Returns
        -------
        None
            Reveal neither token existence nor prior revocation state.

        Raises
        ------
        orionis.auth.AuthConfigurationException
            If the signing profile or refresh storage is misconfigured.
        orionis.auth.JwtStorageException
            If the refresh store cannot complete the operation.
        """

    @abstractmethod
    async def revokeAllFor(self, identity: IAuthorizable) -> int:
        """
        Revoke an owner's families within the configured issuer profile.

        Parameters
        ----------
        identity : orionis.auth.contracts.IAuthorizable
            Owner whose currently persisted refresh families are revoked.

        Returns
        -------
        int
            Number of families changed by this operation.

        Raises
        ------
        orionis.auth.AuthConfigurationException
            If the signing profile or refresh storage is misconfigured.
        orionis.auth.AuthenticationException
            If the request has no authenticated identity.
        orionis.auth.AuthorizationException
            If the session cannot manage the requested owner.
        orionis.auth.AuthException
            If the target has no valid authorization key.
        orionis.auth.JwtStorageException
            If the refresh store cannot complete the operation.
        """

    @abstractmethod
    async def purgeExpired(self, *, limit: int = 100) -> int:
        """
        Remove a bounded batch of expired families and their refresh history.

        Parameters
        ----------
        limit : int, optional
            Maximum number of families, between one and one thousand.

        Returns
        -------
        int
            Number of deleted families.

        Raises
        ------
        orionis.auth.AuthConfigurationException
            If the signing profile or refresh storage is misconfigured.
        ValueError
            If the batch size is not an integer from 1 through 1000.
        orionis.auth.JwtStorageException
            If the refresh store cannot complete the operation.
        """
