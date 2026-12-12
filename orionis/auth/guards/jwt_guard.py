# ruff: noqa: TC001
# Keep guard collaborators and HTTP annotations injectable at runtime.
"""Authenticate access JWTs without reading refresh tables."""

from orionis.auth.concerns.functions import authentication_identifier, authorizable_key
from orionis.auth.contracts.guard import IGuard
from orionis.auth.contracts.authorizable import IAuthorizable
from orionis.auth.contracts.identity_provider import IIdentityProvider
from orionis.auth.entities.guard_result import GuardResult
from orionis.auth.exceptions import (
    AuthException,
    JwtAuthenticationException,
    JwtRequestException,
)
from orionis.auth.jwt.codec import JwtCodec
from orionis.auth.jwt.storage import storage_errors
from orionis.foundation.config.auth.enums.guards import Guards
from orionis.http.request import Request

_INVALID_BEARER_MESSAGE = "Invalid access token."
"""Describe invalid bearer credentials and ineligible identities uniformly."""


class JwtGuard(IGuard):
    """Resolve signed bearer credentials and the current persisted identity."""

    __slots__ = ("__codec", "__identities")
    """Reserve slots for the JWT verifier and identity provider."""

    def __init__(self, codec: JwtCodec, identities: IIdentityProvider) -> None:
        """
        Bind shared collaborators without storing request state.

        Parameters
        ----------
        codec : orionis.auth.jwt.codec.JwtCodec
            Verifier for the configured access token profile.
        identities : orionis.auth.contracts.IIdentityProvider
            Provider of current application identities.

        Returns
        -------
        None
            Initialize the stateless guard.
        """
        self.__codec = codec
        """Verify access tokens against the configured profile and trusted keys."""
        self.__identities = identities
        """Reload the persisted identity identified by the signed subject."""

    @property
    def name(self) -> str:
        """
        Return the JWT guard identifier.

        Returns
        -------
        str
            The guard name ``jwt``.
        """
        return Guards.JWT.value

    @storage_errors
    async def resolve(self, request: Request) -> GuardResult | None:
        """
        Validate one bearer credential, then resolve its exact owner.

        Parameters
        ----------
        request : orionis.http.Request
            Request containing at most one Authorization header.

        Returns
        -------
        orionis.auth.entities.GuardResult | None
            Verified identity and abilities, or no supported credential.

        Raises
        ------
        orionis.auth.exceptions.JwtRequestException
            If multiple Authorization headers make the credential ambiguous.
        orionis.auth.exceptions.JwtAuthenticationException
            If the bearer is invalid or its subject no longer has an active identity.
        orionis.auth.exceptions.JwtStorageException
            If the identity store is unavailable.
        """
        count = request.headers.count("authorization")
        if not count:
            return None
        if count != 1:
            message = "Ambiguous bearer credentials."
            raise JwtRequestException(message)
        header = request.headers["authorization"].strip(" \t")
        scheme, _, token = header.partition(" ")
        if scheme.lower() != "bearer":
            if scheme.partition("\t")[0].lower() != "bearer":
                return None
            raise JwtAuthenticationException(_INVALID_BEARER_MESSAGE)
        claims = self.__codec.decode(token.lstrip(" "))
        identity = await self.__identities.retrieveById(claims.subject)
        if (
            identity is None
            or not isinstance(identity, IAuthorizable)
            or getattr(identity, "active", True) is not True
        ):
            raise JwtAuthenticationException(_INVALID_BEARER_MESSAGE)
        try:
            owner_type, _ = authorizable_key(identity)
            subject = authentication_identifier(identity)
        except AuthException:
            raise JwtAuthenticationException(_INVALID_BEARER_MESSAGE) from None
        if (owner_type, subject) != (claims.owner_type, claims.subject):
            raise JwtAuthenticationException(_INVALID_BEARER_MESSAGE)
        return GuardResult(
            identity=identity,
            guard=self.name,
            abilities=claims.abilities,
            credential_id=claims.credential_id,
        )
