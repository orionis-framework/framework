"""Configure the OpenAPI specification and the public API information block."""

from __future__ import annotations
import re
from dataclasses import dataclass, field
from typing import ClassVar, Self
from urllib.parse import urlsplit
from orionis.environment import Env
from orionis.foundation.config.validation import validate_string
from orionis.support.entities.base import BaseEntity

_DOMAIN_LABEL = r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
"""A DNS label with alphanumeric boundaries."""
_MAIL_ATOM = r"[A-Za-z0-9!$'*+^_~-]+"
"""Conservative mailbox characters safe for a public mailto link."""
_MAILBOX = re.compile(
    rf"{_MAIL_ATOM}(?:\.{_MAIL_ATOM})*@{_DOMAIN_LABEL}(?:\.{_DOMAIN_LABEL})+",
)
"""Bound an unquoted mailbox to a single address on a dotted domain."""
_MAX_MAILBOX = 254
"""Maximum length of a public contact email address."""
_MAX_LOCAL = 64
"""Maximum length before the address separator."""
_AUTHORITY = re.compile(
    rf"(?:{_DOMAIN_LABEL}(?:\.{_DOMAIN_LABEL})*|\[[0-9a-fA-F:.]+\])(?::[0-9]+)?",
)
"""Limit web links to a host and an optional port without user information."""


def _public_link(value: str | None, name: str) -> None:
    """Check browser links before publishing them in an API contract.

    Parameters
    ----------
    value : str or None
        Optional absolute HTTP or HTTPS link.
    name : str
        Field name for the configuration error.

    Returns
    -------
    None
        Accept an omitted link or a valid public web address.

    Raises
    ------
    TypeError
        If the value has an incompatible type.
    ValueError
        If the link contains credentials or ambiguous URL syntax.
    """
    if value is None:
        return
    validate_string(value, name)
    link = urlsplit(value)
    if (
        link.scheme not in {"http", "https"}
        or not _AUTHORITY.fullmatch(link.netloc)
        or link.port == 0
        or not value.isprintable()
        or re.search(r'[\s\\<>"{}|^]|%(?![a-fA-F0-9]{2})', value)
    ):
        message = f"'{name}' must be an absolute HTTP(S) link without credentials."
        raise ValueError(message)


def _entity[T](value: object, cls: type[T], name: str) -> T:
    """Reconstruct a nested object from a serialized configuration section.

    Parameters
    ----------
    value : object
        Instance or dictionary to normalize.
    cls : type
        Configuration class expected at this position.
    name : str
        Configuration field to identify in errors.

    Returns
    -------
    object
        Validated configuration instance.
    """
    if isinstance(value, cls):
        return value
    if isinstance(value, dict):
        return cls(**value)
    message = f"'{name}' must be a {cls.__name__} or a dictionary."
    raise TypeError(message)


@dataclass(frozen=True, kw_only=True, slots=True)
class Contact:
    """Declare the public contact for the documented API."""

    name: str | None = None
    """Display name of the responsible person or team."""
    url: str | None = None
    """Web page with support or contact information."""
    email: str | None = None
    """Single public mailbox for API inquiries."""

    @classmethod
    def optional(
        cls,
        *,
        name: str | None = None,
        url: str | None = None,
        email: str | None = None,
    ) -> Self | None:
        """
        Build a contact only when at least one public field is configured.

        Parameters
        ----------
        name : str or None, optional
            Name to publish in the OpenAPI information object.
        url : str or None, optional
            Public URL for this entry.
        email : str or None, optional
            Public contact address for API support.

        Returns
        -------
        Contact or None
            Validated contact details or an omitted contact.
        """
        if name is None and url is None and email is None:
            return None
        return cls(name=name, url=url, email=email)

    def __post_init__(self) -> None:
        """Reject invalid web links, multiple addresses and mail header injection.

        Returns
        -------
        None
            Validate the configured public contact fields.
        """
        if self.name is not None:
            validate_string(self.name, "contact.name")
        _public_link(self.url, "contact.url")
        if self.email is not None:
            validate_string(self.email, "contact.email")
            if (
                len(self.email) > _MAX_MAILBOX
                or not _MAILBOX.fullmatch(self.email)
                or self.email.index("@") > _MAX_LOCAL
            ):
                message = "'contact.email' must be a single public email address."
                raise ValueError(message)


@dataclass(frozen=True, kw_only=True, slots=True)
class License:
    """Describe the API license using its name and optional identifier or link."""

    name: str
    """Required display name of the license."""
    identifier: str | None = None
    """SPDX license expression, mutually exclusive with the license URL."""
    url: str | None = None
    """Public link to the license text."""

    @classmethod
    def optional(
        cls,
        *,
        name: str | None = None,
        identifier: str | None = None,
        url: str | None = None,
    ) -> Self | None:
        """
        Omit an unset license and reject references with no license name.

        Parameters
        ----------
        name : str or None, optional
            Name to publish in the OpenAPI information object.
        identifier : str or None, optional
            SPDX license identifier, when available.
        url : str or None, optional
            Public URL for this entry.

        Returns
        -------
        License or None
            Validated license details or an omitted license.
        """
        if name is None:
            if identifier is None and url is None:
                return None
            message = "Set OPENAPI_LICENSE_NAME when configuring a license."
            raise ValueError(message)
        return cls(name=name, identifier=identifier, url=url)

    def __post_init__(self) -> None:
        """Require a name and reject conflicting license references.

        Returns
        -------
        None
            Validate the license fields as a group.
        """
        validate_string(self.name, "license.name")
        _public_link(self.url, "license.url")
        if self.identifier is not None:
            validate_string(self.identifier, "license.identifier")
            if self.url is not None:
                message = "Use either 'license.identifier' or 'license.url'."
                raise ValueError(message)


@dataclass(frozen=True, kw_only=True, slots=True)
class Info:
    """Declare optional metadata alongside the application name and version."""

    summary: str | None = None
    """Short description of the API's purpose."""
    description: str | None = None
    """Multiline description of the API."""
    terms_of_service: str | None = None
    """Link to the API terms of service."""
    contact: Contact | dict[str, object] | None = None
    """Optional public support details."""
    license: License | dict[str, object] | None = None
    """Optional licensing information for API consumers."""

    def __post_init__(self) -> None:
        """Validate text and restore typed contact and license values.

        Returns
        -------
        None
            Normalize nested settings before the application commits them.
        """
        for name in ("summary", "description"):
            value = getattr(self, name)
            if value is not None:
                validate_string(value, f"info.{name}")
        _public_link(self.terms_of_service, "info.terms_of_service")
        for name, cls in (("contact", Contact), ("license", License)):
            value = getattr(self, name)
            if value is not None:
                object.__setattr__(self, name, _entity(value, cls, name))


def _environment_info() -> Info:
    """Read optional public metadata when bootstrapping without a project template.

    Returns
    -------
    Info
        Public information independent of the application's name and version.
    """
    return Info(
        summary=Env.get("OPENAPI_SUMMARY", None),
        description=Env.get("OPENAPI_DESCRIPTION", None),
        terms_of_service=Env.get("OPENAPI_TERMS_OF_SERVICE", None),
        contact=Contact.optional(
            name=Env.get("OPENAPI_CONTACT_NAME", None),
            url=Env.get("OPENAPI_CONTACT_URL", None),
            email=Env.get("OPENAPI_CONTACT_EMAIL", None),
        ),
        license=License.optional(
            name=Env.get("OPENAPI_LICENSE_NAME", None),
            identifier=Env.get("OPENAPI_LICENSE_IDENTIFIER", None),
            url=Env.get("OPENAPI_LICENSE_URL", None),
        ),
    )


@dataclass(frozen=True, kw_only=True, init=False)
class OpenAPIConfig(BaseEntity):
    """Configure the contract published when documentation routes are enabled."""

    DEFAULT_SPEC_VERSION: ClassVar[str] = "3.2.1"
    """OpenAPI specification revision used by default."""

    spec_version: str = field(
        default_factory=lambda: Env.get(
            "OPENAPI_SPEC_VERSION",
            OpenAPIConfig.DEFAULT_SPEC_VERSION,
        ),
        metadata={
            "description": "OpenAPI specification revision.",
            "default": DEFAULT_SPEC_VERSION,
        },
    )
    """Specification revision, independent of the application version."""

    info: Info | dict[str, object] = field(
        default_factory=_environment_info,
        metadata={
            "description": "Public API metadata.",
            "default": Info,
        },
    )
    """Public details supplied by the application for its OpenAPI contract."""

    def __post_init__(self) -> None:
        """Accept supported specification versions and normalize the Info Object.

        Returns
        -------
        None
            Retain validated, immutable metadata for this specification.
        """
        validate_string(self.spec_version, "openapi.spec_version")
        if self.spec_version not in {"3.1.0", self.DEFAULT_SPEC_VERSION}:
            message = "'openapi.spec_version' must be '3.1.0' or '3.2.1'."
            raise ValueError(message)
        object.__setattr__(self, "info", _entity(self.info, Info, "openapi.info"))
