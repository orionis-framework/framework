"""Represent the authentication and authorization configuration."""

from dataclasses import dataclass, field
from typing import cast
from orionis.environment import Env
from orionis.foundation.config.auth.entities.identity import Identity
from orionis.foundation.config.auth.entities.jwt import Jwt
from orionis.foundation.config.auth.entities.password_reset import PasswordReset
from orionis.foundation.config.auth.entities.remember import RememberAuth
from orionis.foundation.config.auth.entities.session import SessionAuth
from orionis.foundation.config.auth.entities.tokens import Tokens
from orionis.foundation.config.auth.enums.guards import Guards
from orionis.support.entities.base import BaseEntity

# Define the supported authentication guard names.
_GUARD_NAMES: frozenset[str] = frozenset(Guards._member_names_)
"""Define the supported authentication guard names."""


@dataclass(frozen=True, kw_only=True, init=False)
class Auth(BaseEntity):
    """
    Represent the authentication and authorization configuration.

    Attributes
    ----------
    default : orionis.foundation.config.auth.enums.Guards | str
        Guard used when a middleware or a facade call does not name one.
        Accepts a ``Guards`` member or a plain string.
    identity : orionis.foundation.config.auth.Identity | dict
        Where the application identity lives and how it is verified.
    session : orionis.foundation.config.auth.SessionAuth | dict
        Options of the session guard used by web routes.
    tokens : orionis.foundation.config.auth.Tokens | dict
        Options of the personal access token guard used by API routes.
    passwords : orionis.foundation.config.auth.PasswordReset | dict
        Trusted reset URL, token table, lifetime and resend delay.
    remember : orionis.foundation.config.auth.RememberAuth | dict
        Optional persistent login cookie name, lifetime and HTTPS requirement.
    api_guard : orionis.foundation.config.auth.enums.Guards | str
        Default API resolver, independent of the web session guard.
    jwt : orionis.foundation.config.auth.Jwt | dict
        Opt-in signed access and rotating refresh settings.
    """

    default: Guards | str = field(
        default_factory=lambda: cast(
            "str",
            Env.get("AUTH_GUARD", Guards.SESSION.value),
        ),
        metadata={
            "description": "Guard used when no explicit guard is named.",
            "default": "session",
        },
    )

    identity: Identity | dict = field(
        default_factory=Identity,
        metadata={
            "description": (
                "Where the application identity lives and how it is verified."
            ),
            "default": lambda: Identity().toDict(),
        },
    )

    session: SessionAuth | dict = field(
        default_factory=SessionAuth,
        metadata={
            "description": "Options of the session guard.",
            "default": lambda: SessionAuth().toDict(),
        },
    )

    tokens: Tokens | dict = field(
        default_factory=Tokens,
        metadata={
            "description": "Options of the personal access token guard.",
            "default": lambda: Tokens().toDict(),
        },
    )

    passwords: PasswordReset | dict = field(
        default_factory=PasswordReset,
        metadata={
            "description": "Trusted reset URL, token table, lifetime and resend delay.",
            "default": lambda: PasswordReset().toDict(),
        },
    )

    remember: RememberAuth | dict = field(
        default_factory=RememberAuth,
        metadata={
            "description": (
                "Optional persistent login cookie name, lifetime and HTTPS requirement."
            ),
            "default": lambda: RememberAuth().toDict(),
        },
    )

    api_guard: Guards | str = field(
        default_factory=lambda: cast(
            "str",
            Env.get("AUTH_API_GUARD", Guards.TOKEN.value),
        ),
        metadata={
            "description": "Default bearer guard on non-public HTTP API routes.",
            "default": "token",
        },
    )
    jwt: Jwt | dict = field(
        default_factory=Jwt,
        metadata={
            "description": "Optional signed access and rotating refresh credentials.",
            "default": lambda: Jwt().toDict(),
        },
    )

    def __post_init__(self) -> None:
        """
        Validate and normalize the authentication configuration.

        Returns
        -------
        None
            Store canonical guard names and typed authentication sections.

        Raises
        ------
        TypeError
            If an option has an unexpected type.
        ValueError
            If a guard is unsupported or JWT is selected while disabled.
        """
        super().__post_init__()

        # Reject types that are neither Guards enum nor string
        if not isinstance(self.default, (Guards, str)):
            error_msg = (
                "The default authentication guard must be an instance of "
                "Guards or a string."
            )
            raise TypeError(error_msg)

        # Validate string guard names and normalise to canonical enum value
        if isinstance(self.default, str):
            _value = self.default.upper().strip()
            if _value not in _GUARD_NAMES:
                error_msg = (
                    f"Invalid authentication guard: {self.default}. "
                    f"Must be one of {sorted(_GUARD_NAMES)!s}."
                )
                raise ValueError(error_msg)
            object.__setattr__(self, "default", Guards[_value].value)
        else:
            object.__setattr__(self, "default", self.default.value)

        # Convert plain dictionaries into typed configuration entities
        self.__normalizeSection("identity", Identity)
        self.__normalizeSection("session", SessionAuth)
        self.__normalizeSection("tokens", Tokens)
        self.__normalizeSection("passwords", PasswordReset)
        self.__normalizeSection("remember", RememberAuth)
        jwt = self.__normalizeSection("jwt", Jwt)
        if not isinstance(self.api_guard, str):
            error_msg = "The API guard must be token or jwt."
            raise TypeError(error_msg)
        api_guard = self.api_guard.strip().lower()
        if api_guard not in {Guards.TOKEN.value, Guards.JWT.value}:
            error_msg = "The API guard must be token or jwt."
            raise ValueError(error_msg)
        object.__setattr__(self, "api_guard", api_guard)
        if Guards.JWT.value in (self.default, api_guard) and not jwt.enabled:
            error_msg = "Selecting the jwt guard requires auth.jwt.enabled."
            raise ValueError(error_msg)

    def __normalizeSection[T](self, name: str, entity: type[T]) -> T:
        """
        Coerce a configuration section into its typed entity.

        Parameters
        ----------
        name : str
            Name of the attribute holding the section.
        entity : type
            Configuration class used to construct the section from a dictionary.

        Returns
        -------
        orionis.support.entities.BaseEntity
            Instance of the requested section class stored on this configuration.

        Raises
        ------
        TypeError
            If the section is neither the entity nor a dictionary.
        """
        value = getattr(self, name)
        if not isinstance(value, (entity, dict)):
            error_msg = (
                f"The auth '{name}' configuration must be an instance of "
                f"{entity.__name__} or a dictionary."
            )
            raise TypeError(error_msg)
        if isinstance(value, dict):
            value = entity(**value)
            object.__setattr__(self, name, value)
        return value
