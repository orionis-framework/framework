# ruff: noqa: TC001, TC003
# Runtime collaborators and public annotations are required for injection.
"""Manage revocable refresh families without storing or looking up access JWTs."""

import hmac
from collections.abc import Iterable
from typing import Annotated
import msgspec
from orionis.auth.concerns.functions import authentication_identifier, authorizable_key
from orionis.auth.context.functions import authentication_lock, current_auth_context
from orionis.auth.contracts.authenticatable import IAuthenticatable
from orionis.auth.contracts.authorizable import IAuthorizable
from orionis.auth.contracts.authorizer import IAuthorizer
from orionis.auth.contracts.identity_provider import IIdentityProvider
from orionis.auth.contracts.jwt_tokens import IJwtTokenService
from orionis.auth.entities.jwt_token_pair import JwtTokenPair
from orionis.auth.exceptions import (
    AuthConfigurationException,
    AuthException,
    AuthenticationException,
    AuthorizationException,
    JwtRefreshException,
    JwtStorageException,
)
from orionis.auth.identity.provider import ModelIdentityProvider
from orionis.auth.jwt.codec import (
    JwtCodec,
    random_identifier,
    timestamp,
    validate_identifier,
)
from orionis.auth.jwt.storage import (
    binding_digest,
    build_jwt_tables,
    revoke_refresh_families,
    storage_errors,
)
from orionis.auth.tokens.functions import hash_token_secret
from orionis.database.contracts.connection_manager import IConnectionManager
from orionis.database.contracts.transaction import ITransaction
from orionis.orm.contracts.raw_builder import IRawQueryBuilder
from orionis.orm.query_builder import QueryBuilder

_UNAUTHENTICATED = "Unauthenticated."
"""Describe the absence of a current authenticated identity."""

_MAX_CLEANUP_BATCH = 1000
"""Limit the number of families deleted in a maintenance transaction."""


class _Family(msgspec.Struct, frozen=True):
    """Validate the persisted grant before using it to mint another token."""

    id: str
    """Identify the refresh family independently of its rotating records."""
    subject: str
    """Identify the subject by its canonical provider lookup key."""
    owner_type: str
    """Record the persisted authorization type of the owner."""
    owner_id: str
    """Record the owner's canonical authorization identifier."""
    password_fingerprint: Annotated[str, msgspec.Meta(pattern="^[a-f0-9]{64}$")]
    """Bind renewal to the password hash present at issuance."""
    scope: str | None
    """List the renewable scope names, using ``None`` for an empty grant."""
    expires_at: int
    """Record the immutable absolute expiration in Unix seconds."""
    idle_expires_at: int
    """Record the current idle expiration in Unix seconds."""
    revoked_at: int | None
    """Record the revocation time in Unix seconds, or ``None`` while active."""


class _Refresh(msgspec.Struct, frozen=True):
    """Validate the persisted single-use refresh record."""

    id: str
    """Identify this generation's single-use record."""
    family_id: str
    """Identify the family that owns this generation."""
    generation: int
    """Record the rotation sequence number within the family."""
    expires_at: int
    """Record the last valid time boundary for this secret in Unix seconds."""
    used_at: int | None
    """Record first consumption in Unix seconds for replay detection."""


def _read_record[T: msgspec.Struct](row: dict[str, object], record: type[T]) -> T:
    """
    Read required, typed columns from one refresh storage row.

    Parameters
    ----------
    row : dict[str, object]
        Raw family or token row from the configured database.
    record : type
        Projection declaring the columns needed by this operation.

    Returns
    -------
    object
        Instance of the requested record type with its stored fields validated.

    Raises
    ------
    orionis.auth.JwtStorageException
        If a required column is missing or contains an invalid value.
    """
    try:
        # SQLAlchemy can return quoted_name keys, which strict msgspec rejects.
        values = {name: row[name] for name in record.__struct_fields__}
        return msgspec.convert(values, type=record, strict=True)
    except (KeyError, msgspec.ValidationError) as error:
        message = "JWT refresh storage contains an invalid record."
        raise JwtStorageException(message) from error


def _matches_identity(
    identity: IAuthenticatable | None,
    subject: str,
    owner: tuple[str, str],
    fingerprint: str,
) -> bool:
    """
    Check current eligibility and both identity bindings for a grant.

    Parameters
    ----------
    identity : orionis.auth.contracts.IAuthenticatable or None
        Result of the provider lookup, including any active model scopes.
    subject : str
        Exact authentication identifier persisted in the credential.
    owner : tuple[str, str]
        Authorization type and identifier attached to the family.
    fingerprint : str
        Digest of the password hash at the time the grant was established.

    Returns
    -------
    bool
        Whether the current identity may use this grant.
    """
    if (
        identity is None
        or not isinstance(identity, IAuthorizable)
        or getattr(identity, "active", True) is not True
    ):
        return False
    try:
        return (
            authentication_identifier(identity) == subject
            and authorizable_key(identity) == owner
            and hmac.compare_digest(
                hash_token_secret(identity.getAuthPassword()),
                fingerprint,
            )
        )
    except AuthException:
        return False


class JwtTokenService(IJwtTokenService):
    """Coordinate issuance, rotation and replay invalidation on one SQL connection."""

    def __init__(
        self,
        codec: JwtCodec,
        manager: IConnectionManager,
        identities: IIdentityProvider,
        authorizer: IAuthorizer,
    ) -> None:
        """
        Bind shared collaborators without retaining request identities.

        Parameters
        ----------
        codec : orionis.auth.jwt.codec.JwtCodec
            Issuer profile and signing keys.
        manager : orionis.database.contracts.IConnectionManager
            Manager owning the transaction and all native refresh queries.
        identities : orionis.auth.contracts.IIdentityProvider
            Provider that reloads each subject before issuance and renewal.
        authorizer : orionis.auth.contracts.IAuthorizer
            Evaluator of issuance and grant management permissions.

        Returns
        -------
        None
            Initialize the service on one explicitly selected SQL connection.
        """
        self.__codec = codec
        """Sign access tokens with the configured issuer key."""
        self.__settings = codec.settings
        """Retain the issuer profile and configured refresh lifetimes."""
        connection = self.__settings.connection or manager.getDefaultName()
        self.__manager = manager
        """Resolve the SQL connection used by the refresh store."""
        self.__connection_name = connection
        """Identify the connection shared by native identity and refresh queries."""
        self.__db = QueryBuilder(manager, connection)
        """Build queries on the selected refresh connection."""
        self.__identities = identities
        """Reload the identity before issuance and renewal."""
        self.__authorizer = authorizer
        """Evaluate token issuance and grant management permissions."""
        self.__profile = binding_digest(
            self.__settings.issuer,
            self.__settings.audience,
            self.__settings.client_id,
        )
        """Bind family queries to the exact issuer, audience and client."""
        tables = build_jwt_tables(self.__settings)
        self.__family_table = tables[0]
        """Describe the columns used for family state and ownership."""
        self.__token_table = tables[1]
        """Describe the columns used for refresh digests and rotation history."""

    def _enabled(self) -> None:
        """
        Require an enabled signing profile and enforced unique constraints.

        Returns
        -------
        None
            Allow only explicitly configured issuing services to proceed.

        Raises
        ------
        orionis.auth.AuthConfigurationException
            If the signing profile or refresh storage is misconfigured.
        """
        if not self.__settings.enabled or self.__settings.private_key is None:
            message = "JWT issuance and refresh require a configured JWT issuer."
            raise AuthConfigurationException(message)
        connection = self.__manager.connection(self.__connection_name)
        if not connection.supportsUniqueConstraints():
            message = "JWT refresh storage requires enforced unique constraints."
            raise AuthConfigurationException(message)

    def _credentialTransaction(self) -> ITransaction:
        """
        Open a root transaction for issuance or rotation.

        Returns
        -------
        orionis.database.contracts.ITransaction
            Transaction whose exit settles credentials or replay revocation.

        Raises
        ------
        orionis.auth.AuthConfigurationException
            When a surrounding transaction could undo the decision after return.
        """
        connection = self.__manager.connection(self.__connection_name)
        if connection.inTransaction():
            message = "JWT issuance and renewal require their own root transaction."
            raise AuthConfigurationException(message)
        return connection.transaction()

    async def _identity(self, subject: str) -> IAuthenticatable | None:
        """
        Reload an identity on the refresh connection for the native provider.

        Parameters
        ----------
        subject : str
            Canonical authentication identifier.

        Returns
        -------
        orionis.auth.contracts.IAuthenticatable or None
            Current subject returned by the configured identity provider.

        Raises
        ------
        orionis.auth.AuthConfigurationException
            If the native model and refresh store use different connections.
        """
        if type(self.__identities) is ModelIdentityProvider:
            native_name = (
                self.__identities.model().connection or self.__manager.getDefaultName()
            )
            if native_name != self.__connection_name:
                message = (
                    "JWT refresh and the native identity must use the same "
                    "SQL connection."
                )
                raise AuthConfigurationException(message)
            return await self.__identities.retrieveById(subject, manager=self.__manager)
        return await self.__identities.retrieveById(subject)

    def _families(self) -> IRawQueryBuilder:
        """
        Build a fresh query constrained to this exact trust profile.

        Returns
        -------
        orionis.orm.contracts.raw_builder.IRawQueryBuilder
            Independent query scoped by issuer, audience and client.
        """
        return self.__db.table(self.__family_table).where("profile_key", self.__profile)

    def _tokens(self) -> IRawQueryBuilder:
        """
        Build a fresh query against refresh digest/history storage.

        Returns
        -------
        orionis.orm.contracts.raw_builder.IRawQueryBuilder
            Independent query over refresh records.
        """
        return self.__db.table(self.__token_table)

    async def _findRefresh(self, secret: str) -> _Refresh | None:
        """
        Look up a well-shaped secret without retaining its plaintext.

        Parameters
        ----------
        secret : str
            Opaque refresh credential presented by the caller.

        Returns
        -------
        _Refresh | None
            Validated stored record or no recognized credential.
        """
        if not validate_identifier(secret):
            return None
        row = await self._tokens().where("digest", hash_token_secret(secret)).first()
        if row is None:
            return None
        return _read_record(row, _Refresh)

    @storage_errors
    async def issue(self, *, abilities: Iterable[str]) -> JwtTokenPair:
        """
        Issue credentials for a session with the ``tokens.create`` permission.

        Parameters
        ----------
        abilities : collections.abc.Iterable[str]
            Explicit scope restrictions selected from the configured catalog.

        Returns
        -------
        orionis.auth.JwtTokenPair
            Credentials disclosed only after their refresh grant commits.

        Raises
        ------
        orionis.auth.AuthConfigurationException
            If the issuer is misconfigured or the caller owns a refresh transaction.
        orionis.auth.AuthenticationException
            If the request lacks an eligible, persisted identity.
        orionis.auth.AuthorizationException
            If session permissions, scopes or encoded grant size forbid issuance.
        orionis.auth.JwtStorageException
            If the refresh store cannot complete the operation.
        """
        self._enabled()
        if current_auth_context().isGuest:
            raise AuthenticationException(_UNAUTHENTICATED)
        try:
            scopes = self.__codec.scopes(abilities)
        except ValueError, TypeError:
            message = "Requested JWT scopes are not permitted."
            raise AuthorizationException(message) from None
        async with authentication_lock():
            context = current_auth_context()
            owner = context.identity
            if owner is None:
                raise AuthenticationException(_UNAUTHENTICATED)
            if (
                context.guard != "session"
                or context.credentialId is not None
                or not isinstance(owner, IAuthorizable)
                or not await self.__authorizer.can(context, "tokens.create")
            ):
                message = "JWT issuance requires an authorized session identity."
                raise AuthorizationException(message)
            try:
                subject = authentication_identifier(owner)
                owner_key = authorizable_key(owner)
            except AuthException:
                raise AuthenticationException(_UNAUTHENTICATED) from None
            fingerprint = hash_token_secret(owner.getAuthPassword())
            identity = await self._identity(subject)
            if (
                not _matches_identity(identity, subject, owner_key, fingerprint)
                or context.identity is not owner
            ):
                raise AuthenticationException(_UNAUTHENTICATED)
            owner_type, owner_id = owner_key
            family_id, token_id, secret = (
                random_identifier(),
                random_identifier(),
                random_identifier(),
            )
            now = timestamp()
            absolute = now + self.__settings.refresh_ttl
            deadline = min(absolute, now + self.__settings.refresh_idle_ttl)
            scope = " ".join(sorted(scopes))
            async with self._credentialTransaction():
                await self._families().insert(
                    {
                        "id": family_id,
                        "issuer": self.__settings.issuer,
                        "audience": self.__settings.audience,
                        "client_id": self.__settings.client_id,
                        "profile_key": self.__profile,
                        "owner_key": binding_digest(owner_type, owner_id),
                        "subject": subject,
                        "owner_type": owner_type,
                        "owner_id": owner_id,
                        "password_fingerprint": fingerprint,
                        "scope": scope or None,
                        "current_token": token_id,
                        "created_at": now,
                        "expires_at": absolute,
                        "idle_expires_at": deadline,
                        "revoked_at": None,
                    },
                )
                await self._tokens().insert(
                    {
                        "id": token_id,
                        "family_id": family_id,
                        "digest": hash_token_secret(secret),
                        "generation": 0,
                        "expires_at": deadline,
                        "used_at": None,
                    },
                )
                access, expires = self.__codec.encode(
                    subject,
                    owner_type,
                    family_id,
                    scopes,
                )
            return JwtTokenPair(
                access_token=access,
                refresh_token=secret,
                expires_at=expires,
                refresh_expires_at=deadline,
                scope=scope,
            )

    @storage_errors
    async def refresh(self, refresh_token: str) -> JwtTokenPair:
        """
        Rotate a refresh secret and revoke the family on recognized replay.

        Parameters
        ----------
        refresh_token : str
            Opaque secret of a current or previously consumed grant.

        Returns
        -------
        orionis.auth.JwtTokenPair
            One newly committed successor pair.

        Raises
        ------
        orionis.auth.AuthConfigurationException
            If the issuer is misconfigured or the caller owns a refresh transaction.
        orionis.auth.JwtRefreshException
            If the secret is unknown, expired, revoked or reused.
        orionis.auth.JwtStorageException
            If the refresh store cannot complete the operation.
        """
        self._enabled()
        transaction = self._credentialTransaction()
        record = await self._findRefresh(refresh_token)
        if record is None:
            message = "Invalid refresh token."
            raise JwtRefreshException(message)
        result: JwtTokenPair | None = None
        successor = random_identifier()
        async with transaction:
            # This write is the family lock and CAS, including on SQLite.
            claimed = await (
                self._families()
                .where("id", record.family_id)
                .where("current_token", record.id)
                .whereNull("revoked_at")
                .update({"current_token": successor})
            )
            row = await self._families().where("id", record.family_id).first()
            family = None if row is None else _read_record(row, _Family)
            current = await self._findRefresh(refresh_token)
            if family is not None and family.revoked_at is None and current is not None:
                if current.used_at is not None:
                    await (
                        self._families()
                        .where("id", family.id)
                        .update({"revoked_at": timestamp()})
                    )
                elif claimed == 1:
                    result = await self._rotate(family, current, successor)
        if result is None:
            message = "Invalid refresh token."
            raise JwtRefreshException(message)
        return result

    async def _rotate(
        self,
        family: _Family,
        record: _Refresh,
        successor: str,
    ) -> JwtTokenPair | None:
        """
        Finish a claimed rotation in the caller's transaction.

        Parameters
        ----------
        family : _Family
            Locked refresh grant.
        record : _Refresh
            Single-use credential linked to this grant.
        successor : str
            Record identifier assigned by the family's compare-and-swap.

        Returns
        -------
        orionis.auth.JwtTokenPair | None
            Successor pair, or ``None`` after marking the family revoked.

        Raises
        ------
        orionis.auth.JwtStorageException
            If the current refresh record could not be marked as consumed.
        """
        identity = await self._identity(family.subject)
        now = timestamp()
        if min(
            family.expires_at,
            family.idle_expires_at,
            record.expires_at,
        ) <= now or not _matches_identity(
            identity,
            family.subject,
            (family.owner_type, family.owner_id),
            family.password_fingerprint,
        ):
            await self._families().where("id", family.id).update({"revoked_at": now})
            return None
        consumed = await (
            self._tokens()
            .where("id", record.id)
            .whereNull("used_at")
            .update({"used_at": now})
        )
        if consumed != 1:
            message = "JWT refresh storage lost ownership of the current credential."
            raise JwtStorageException(message)
        scopes = frozenset((family.scope or "").split()) & frozenset(
            self.__settings.allowed_scopes,
        )
        scope = " ".join(sorted(scopes))
        deadline = min(family.expires_at, now + self.__settings.refresh_idle_ttl)
        secret = random_identifier()
        await self._tokens().insert(
            {
                "id": successor,
                "family_id": family.id,
                "digest": hash_token_secret(secret),
                "generation": record.generation + 1,
                "expires_at": deadline,
                "used_at": None,
            },
        )
        await (
            self._families()
            .where("id", family.id)
            .update(
                {
                    "idle_expires_at": deadline,
                    "scope": scope or None,
                },
            )
        )
        access, expires = self.__codec.encode(
            family.subject,
            family.owner_type,
            family.id,
            scopes,
        )
        return JwtTokenPair(
            access_token=access,
            refresh_token=secret,
            expires_at=expires,
            refresh_expires_at=deadline,
            scope=scope,
        )

    @storage_errors
    async def revokeFamily(self, refresh_token: str) -> None:
        """
        Revoke a refresh family using a current or previously consumed secret.

        Parameters
        ----------
        refresh_token : str
            Current or consumed secret proving knowledge of the family.

        Returns
        -------
        None
            Do not disclose the existence or prior state of a grant.

        Raises
        ------
        orionis.auth.AuthConfigurationException
            If the signing profile or refresh storage is misconfigured.
        orionis.auth.JwtStorageException
            If the refresh store cannot complete the operation.
        """
        self._enabled()
        record = await self._findRefresh(refresh_token)
        if record is not None:
            await (
                self._families()
                .where("id", record.family_id)
                .whereNull("revoked_at")
                .update({"revoked_at": timestamp()})
            )

    @storage_errors
    async def revokeAllFor(self, identity: IAuthorizable) -> int:
        """
        Revoke current stored grants of an owner after session authorization.

        Parameters
        ----------
        identity : orionis.auth.contracts.IAuthorizable
            Authorization owner whose families should be revoked in this profile.

        Returns
        -------
        int
            Number of newly revoked refresh families.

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
        self._enabled()
        if current_auth_context().isGuest:
            raise AuthenticationException(_UNAUTHENTICATED)
        async with authentication_lock():
            context = current_auth_context()
            owner = context.identity
            if owner is None:
                raise AuthenticationException(_UNAUTHENTICATED)
            if (
                context.guard != "session"
                or context.credentialId is not None
                or not isinstance(owner, IAuthorizable)
                or (
                    authorizable_key(owner) != authorizable_key(identity)
                    and not await self.__authorizer.can(context, "tokens.manage")
                )
            ):
                message = "Managing refresh grants requires an authorized session."
                raise AuthorizationException(message)
            return await revoke_refresh_families(self.__db, self.__settings, identity)

    @storage_errors
    async def purgeExpired(self, *, limit: int = 100) -> int:
        """
        Delete expired families and their history in family-first lock order.

        Parameters
        ----------
        limit : int, optional
            Maximum number of families to delete, between one and one thousand.

        Returns
        -------
        int
            Number of families removed in this maintenance transaction.

        Raises
        ------
        orionis.auth.AuthConfigurationException
            If the signing profile or refresh storage is misconfigured.
        ValueError
            If the batch size is not an integer from 1 through 1000.
        orionis.auth.JwtStorageException
            If the refresh store cannot complete the operation.
        """
        self._enabled()
        if type(limit) is not int or not 1 <= limit <= _MAX_CLEANUP_BATCH:
            message = "JWT cleanup limit must be between 1 and 1000."
            raise ValueError(message)
        # The absolute deadline is immutable. Read candidates before the write
        # transaction so a concurrent rotation cannot pin an old SQLite snapshot.
        rows = await (
            self._families()
            .where("expires_at", "<=", timestamp())
            .select("id")
            .orderBy("expires_at")
            .orderBy("id")
            .limit(limit)
            .get()
        )
        identifiers = [row["id"] for row in rows]
        if not identifiers:
            return 0
        async with self.__db.transaction():
            # Settle any pending rotation on its parent row before deleting
            # children, including successors committed while this delete waited.
            removed = await self._families().whereIn("id", identifiers).delete()
            await self._tokens().whereIn("family_id", identifiers).delete()
            return removed
