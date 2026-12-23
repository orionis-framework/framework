# ruff: noqa: TC001, TC003
# Runtime contracts support dependency injection and reflection.
"""Define refresh-only SQL storage and shared account-recovery invalidation."""

import json
from collections.abc import Awaitable, Callable
from functools import wraps
from types import CoroutineType
from typing import Any
from orionis.auth.concerns.functions import authorizable_key
from orionis.auth.contracts.authorizable import IAuthorizable
from orionis.auth.exceptions import JwtStorageException
from orionis.auth.jwt.codec import timestamp
from orionis.auth.tokens.functions import hash_token_secret
from orionis.database.exceptions import DatabaseException
from orionis.foundation.config.auth.entities.jwt import Jwt
from orionis.orm.contracts.query_builder import IQueryBuilder
from orionis.orm.schema.constraints import TableIndex, UniqueConstraint
from orionis.orm.schema.table import TableDefinition
from orionis.orm.schema.types import BigInteger, String, Text, Unicode

_IDENTIFIER_STORAGE_LENGTH = 510
"""Reserve enough UTF-16 units for 255 supplementary Unicode characters."""


def binding_digest(*parts: str) -> str:
    """
    Bind exact security identifiers independently of the SQL collation.

    Parameters
    ----------
    *parts : str
        Ordered identifiers forming one profile or authorization owner.

    Returns
    -------
    str
        SHA-256 hex digest of the unambiguous JSON array of identifiers.
    """
    return hash_token_secret(json.dumps(parts, separators=(",", ":")))


def storage_errors[**P, R](
    operation: Callable[P, Awaitable[R]],
) -> Callable[P, CoroutineType[Any, Any, R]]:
    """
    Translate only database failures at a public JWT operation boundary.

    Parameters
    ----------
    operation : collections.abc.Callable
        Asynchronous operation using the database or an identity provider.

    Returns
    -------
    collections.abc.Callable
        Awaitable operation retaining its original public signature.
    """

    @wraps(operation)
    async def invoke(*args: P.args, **kwargs: P.kwargs) -> R:
        """
        Invoke the wrapped operation and translate database failures.

        Parameters
        ----------
        *args : object
            Positional arguments to the wrapped operation.
        **kwargs : object
            Keyword arguments to the wrapped operation.

        Returns
        -------
        object
            Result produced by the wrapped operation.

        Raises
        ------
        orionis.auth.JwtStorageException
            If the wrapped operation raises a database error.
        """
        try:
            return await operation(*args, **kwargs)
        except DatabaseException as error:
            message = "JWT storage is temporarily unavailable."
            raise JwtStorageException(message) from error

    return invoke


def build_jwt_tables(settings: Jwt) -> tuple[TableDefinition, TableDefinition]:
    """
    Build the refresh family and single-use token history schemas.

    Parameters
    ----------
    settings : orionis.foundation.config.auth.Jwt
        Configuration naming the family and refresh tables.

    Returns
    -------
    tuple[orionis.orm.schema.TableDefinition, orionis.orm.schema.TableDefinition]
        Family and digest-history schemas, in creation order.
    """
    family_columns = {
        "id": String(43).primary(),
        "issuer": Unicode(_IDENTIFIER_STORAGE_LENGTH),
        "audience": Unicode(_IDENTIFIER_STORAGE_LENGTH),
        "client_id": Unicode(_IDENTIFIER_STORAGE_LENGTH),
        "profile_key": String(64),
        "owner_key": String(64),
        "subject": Unicode(_IDENTIFIER_STORAGE_LENGTH),
        "owner_type": Unicode(_IDENTIFIER_STORAGE_LENGTH),
        "owner_id": Unicode(_IDENTIFIER_STORAGE_LENGTH),
        "password_fingerprint": String(64),
        "scope": Text().nullable(),
        "current_token": String(43),
        "created_at": BigInteger(),
        "expires_at": BigInteger(),
        "idle_expires_at": BigInteger(),
        "revoked_at": BigInteger().nullable(),
    }
    token_columns = {
        "id": String(43).primary(),
        "family_id": String(43),
        "digest": String(64).unique(),
        "generation": BigInteger(),
        "expires_at": BigInteger(),
        "used_at": BigInteger().nullable(),
    }
    for columns in (family_columns, token_columns):
        for name, column in columns.items():
            column.name = name
    family_schema, _, family_name = settings.families_table.rpartition(".")
    token_schema, _, token_name = settings.refresh_table.rpartition(".")
    return (
        TableDefinition(
            name=family_name,
            schema=family_schema or None,
            columns=family_columns,
            primary_key="id",
            indexes=(
                TableIndex(columns=("profile_key", "owner_key")),
                TableIndex(columns=("profile_key", "expires_at")),
            ),
        ),
        TableDefinition(
            name=token_name,
            schema=token_schema or None,
            columns=token_columns,
            primary_key="id",
            unique_constraints=(UniqueConstraint(columns=("family_id", "generation")),),
        ),
    )


async def revoke_refresh_families(
    db: IQueryBuilder,
    settings: Jwt,
    identity: IAuthorizable,
) -> int:
    """
    Revoke grants on the caller's existing connection and transaction.

    Parameters
    ----------
    db : orionis.orm.contracts.query_builder.IQueryBuilder
        Gateway bound to the credential store.
    settings : orionis.foundation.config.auth.Jwt
        JWT trust profile and table configuration.
    identity : orionis.auth.contracts.IAuthorizable
        Owner whose renewable grants should be disabled in this profile.

    Returns
    -------
    int
        Number of newly revoked refresh families.

    Raises
    ------
    orionis.auth.AuthException
        If the identity has no valid persisted authorization key.
    """
    owner_type, owner_id = authorizable_key(identity)
    family_table, _ = build_jwt_tables(settings)
    profile = binding_digest(settings.issuer, settings.audience, settings.client_id)
    return await (
        db.table(family_table)
        .where("profile_key", profile)
        .where("owner_key", binding_digest(owner_type, owner_id))
        .whereNull("revoked_at")
        .update({"revoked_at": timestamp()})
    )
