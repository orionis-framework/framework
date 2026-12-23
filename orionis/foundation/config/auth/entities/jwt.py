"""Configure opt-in JWT access credentials and rotating refresh tokens."""

import re
from collections.abc import Mapping
from dataclasses import dataclass, field, fields
from pathlib import Path
from typing import Self, cast
from orionis.environment import Env
from orionis.support.entities.base import BaseEntity

type _OptionalText = str | None
"""Describe a nullable text setting read from the environment."""

_MAX_IDENTIFIER_LENGTH = 255
"""Limit the length of each configured trust identifier."""
_MAX_SCOPES = 64
"""Limit the number of distinct scopes in a profile."""


def _absolute_pem_path(value: object) -> bool:
    """
    Check the configured key reference before loading any key material.

    Parameters
    ----------
    value : object
        Candidate path to a public or private PEM file.

    Returns
    -------
    bool
        True for an absolute path supplied as a string.
    """
    return isinstance(value, str) and Path(value).is_absolute()


@dataclass(frozen=True, kw_only=True)
class Jwt(BaseEntity):
    """
    Declare one trusted issuer, audience and first-party client.

    The constructor reads omitted fields from the environment and rejects
    unknown verification settings.
    Key references may be included in the compiled bootstrap configuration.
    Only the enabled codec reads the referenced PEM files.
    """

    enabled: bool = field(
        default_factory=lambda: cast("bool", Env.get("AUTH_JWT_ENABLED", False)),
        metadata={"default": False},
    )
    """Enable the JWT services without changing the API guard implicitly."""
    issuer: str = field(
        default_factory=lambda: cast("str", Env.get("AUTH_JWT_ISSUER", "")),
        metadata={"default": ""},
    )
    """Identify the trusted issuer in the ``iss`` claim."""
    audience: str = field(
        default_factory=lambda: cast("str", Env.get("AUTH_JWT_AUDIENCE", "")),
        metadata={"default": ""},
    )
    """Identify the resource audience accepted in the ``aud`` claim."""
    client_id: str = field(
        default_factory=lambda: cast("str", Env.get("AUTH_JWT_CLIENT_ID", "")),
        metadata={"default": ""},
    )
    """Identify the first-party client in the ``client_id`` claim."""
    algorithm: str = field(
        default_factory=lambda: cast("str", Env.get("AUTH_JWT_ALGORITHM", "PS256")),
        metadata={"default": "PS256"},
    )
    """Select PS256 or RS256 for both signing and verification."""
    public_keys: dict[str, str] = field(
        default_factory=lambda: cast(
            "dict[str, str]",
            Env.get("AUTH_JWT_PUBLIC_KEYS", {}),
        ),
        metadata={"default": {}},
    )
    """Map trusted key IDs to absolute public PEM file paths."""
    private_key: str | None = field(
        default_factory=lambda: cast(
            "_OptionalText",
            Env.get("AUTH_JWT_PRIVATE_KEY", None),
        ),
        metadata={"default": None},
    )
    """Set the absolute signing-key path for an issuer."""
    active_kid: str | None = field(
        default_factory=lambda: cast(
            "_OptionalText",
            Env.get("AUTH_JWT_ACTIVE_KID", None),
        ),
        metadata={"default": None},
    )
    """Select the trusted key ID used to sign new access tokens."""
    access_ttl: int = field(
        default_factory=lambda: cast("int", Env.get("AUTH_JWT_ACCESS_TTL", 300)),
        metadata={"default": 300},
    )
    """Limit access-token lifetime to at most 300 seconds."""
    leeway: int = field(
        default_factory=lambda: cast("int", Env.get("AUTH_JWT_LEEWAY", 30)),
        metadata={"default": 30},
    )
    """Allow the configured clock skew in seconds during verification."""
    refresh_ttl: int = field(
        default_factory=lambda: cast("int", Env.get("AUTH_JWT_REFRESH_TTL", 2592000)),
        metadata={"default": 2592000},
    )
    """Set the absolute refresh-family lifetime in seconds."""
    refresh_idle_ttl: int = field(
        default_factory=lambda: cast(
            "int",
            Env.get("AUTH_JWT_REFRESH_IDLE_TTL", 604800),
        ),
        metadata={"default": 604800},
    )
    """Set the maximum interval in seconds between renewals."""
    allowed_scopes: tuple[str, ...] = field(
        default_factory=lambda: cast(
            "tuple[str, ...]",
            Env.get("AUTH_JWT_ALLOWED_SCOPES", ()),
        ),
        metadata={"default": ()},
    )
    """List the scopes that may restrict issued credentials."""
    connection: str | None = field(
        default_factory=lambda: cast(
            "_OptionalText",
            Env.get("AUTH_JWT_CONNECTION", None),
        ),
        metadata={"default": None},
    )
    """Select the SQL connection for refresh state, or use the default."""
    families_table: str = field(
        default_factory=lambda: cast(
            "str",
            Env.get("AUTH_JWT_FAMILIES_TABLE", "jwt_refresh_families"),
        ),
        metadata={"default": "jwt_refresh_families"},
    )
    """Name the table that stores revocable refresh families."""
    refresh_table: str = field(
        default_factory=lambda: cast(
            "str",
            Env.get("AUTH_JWT_REFRESH_TABLE", "jwt_refresh_tokens"),
        ),
        metadata={"default": "jwt_refresh_tokens"},
    )
    """Name the table that retains refresh digests and consumption history."""

    @classmethod
    def fromConfig(cls, value: object) -> Self:
        """
        Restore the JWT profile from an application's authentication section.

        Parameters
        ----------
        value : object
            Effective JWT entity, serialized settings or an absent section.

        Returns
        -------
        orionis.foundation.config.auth.Jwt
            Validated profile using built-in defaults for missing fields, independent
            of the process environment.

        Raises
        ------
        TypeError
            If the section is not a JWT entity or a configuration mapping.
        ValueError
            If a setting in the mapping violates the JWT profile.
        """
        if isinstance(value, cls):
            return value
        if value is not None and not isinstance(value, Mapping):
            message = "auth.jwt must be a JWT entity or configuration mapping."
            raise TypeError(message)
        settings = {item.name: item.metadata["default"] for item in fields(Jwt)}
        if value is not None:
            settings.update(value)
        return cls(**settings)

    def __post_init__(self) -> None:
        """
        Reject invalid security settings before any credential is accepted.

        Returns
        -------
        None
            Validate and normalize the immutable configuration.

        Raises
        ------
        TypeError
            If key references or the activation flag have an invalid type.
        ValueError
            If the trust profile, lifetimes, scope catalog or storage is invalid.
        """
        super().__post_init__()
        if type(self.enabled) is not bool:
            message = "JWT enabled must be a boolean."
            raise TypeError(message)
        for name, maximum in (
            ("access_ttl", 300),
            ("leeway", 30),
            ("refresh_ttl", 2592000),
            ("refresh_idle_ttl", 604800),
        ):
            value = getattr(self, name)
            minimum = 0 if name == "leeway" else 1
            if type(value) is not int or not minimum <= value <= maximum:
                message = f"JWT {name} must be an integer from {minimum} to {maximum}."
                raise ValueError(message)
        if self.refresh_idle_ttl > self.refresh_ttl:
            message = "JWT refresh inactivity cannot exceed its absolute lifetime."
            raise ValueError(message)
        if self.algorithm not in ("PS256", "RS256"):
            message = "JWT algorithm must be PS256 or RS256."
            raise ValueError(message)
        for name in ("issuer", "audience", "client_id"):
            value = getattr(self, name)
            if not isinstance(value, str) or (
                self.enabled
                and (
                    not value
                    or value != value.strip()
                    or not value.isprintable()
                    or len(value) > _MAX_IDENTIFIER_LENGTH
                )
            ):
                message = f"Enabled JWT requires a bounded, non-empty printable {name}."
                raise ValueError(message)
        self._validateKeys()
        self._validateStorage()
        self._validateScopes()

    def _validateKeys(self) -> None:
        """
        Validate references without reading private material into configuration.

        Returns
        -------
        None
            Store a copy of the trusted public key map.

        Raises
        ------
        TypeError
            If the public key map is not a dictionary.
        ValueError
            If a key ID or path is invalid, or a required key is missing.
        """
        if not isinstance(self.public_keys, dict):
            message = "JWT public_keys must map key identifiers to PEM paths."
            raise TypeError(message)
        keys = dict(self.public_keys)
        for kid, path in keys.items():
            if (
                not isinstance(kid, str)
                or re.fullmatch(r"[A-Za-z0-9_-]{1,128}", kid) is None
            ):
                message = "JWT key identifiers must be bounded ASCII names."
                raise ValueError(message)
            if not _absolute_pem_path(path):
                message = "JWT public key paths must be absolute."
                raise ValueError(message)
        object.__setattr__(self, "public_keys", keys)
        if self.enabled and not keys:
            message = "Enabled JWT requires at least one trusted public key."
            raise ValueError(message)
        if self.active_kid is not None and (
            not isinstance(self.active_kid, str) or self.active_kid not in keys
        ):
            message = "JWT active_kid must identify a trusted public key."
            raise ValueError(message)
        if self.private_key is not None and (
            not _absolute_pem_path(self.private_key) or self.active_kid is None
        ):
            message = (
                "JWT issuance requires an absolute private key path "
                "and trusted active_kid."
            )
            raise ValueError(message)

    def _validateStorage(self) -> None:
        """
        Validate refresh connection and logical table identifiers.

        Returns
        -------
        None
            Return after checking the connection and both table names.

        Raises
        ------
        ValueError
            If the connection name is blank or invalid, or the table names are
            malformed or refer to the same table.
        """
        if self.connection is not None and (
            not isinstance(self.connection, str) or not self.connection.strip()
        ):
            message = "JWT connection must be a non-empty name or None."
            raise ValueError(message)
        for table in (self.families_table, self.refresh_table):
            if (
                not isinstance(table, str)
                or re.fullmatch(
                    r"[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)?",
                    table,
                    re.ASCII,
                )
                is None
            ):
                message = (
                    "JWT table names must be SQL identifiers with an optional schema."
                )
                raise ValueError(message)
        if self.families_table.casefold() == self.refresh_table.casefold():
            message = "JWT refresh tables must have distinct names."
            raise ValueError(message)

    def _validateScopes(self) -> None:
        """
        Normalize the explicit scope catalog after checking its syntax.

        Returns
        -------
        None
            Store a sorted, immutable catalog of distinct scope names.

        Raises
        ------
        ValueError
            If the catalog exceeds its limit or contains an invalid scope name.
        """
        if (
            not isinstance(self.allowed_scopes, (tuple, list))
            or len(self.allowed_scopes) > _MAX_SCOPES
        ):
            message = "JWT allowed_scopes must contain at most 64 scope names."
            raise ValueError(message)
        for scope in self.allowed_scopes:
            if (
                not isinstance(scope, str)
                or re.fullmatch(r"[\x21\x23-\x5b\x5d-\x7e]{1,255}", scope) is None
            ):
                message = "JWT scopes must be bounded OAuth scope-token strings."
                raise ValueError(message)
        object.__setattr__(
            self,
            "allowed_scopes",
            tuple(sorted(set(self.allowed_scopes))),
        )
