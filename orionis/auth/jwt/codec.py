# ruff: noqa: PLC0415, TC001
# Optional JWT imports occur only when enabled; DI needs runtime annotations.
"""Validate a bounded access-token profile without consulting token storage."""

from __future__ import annotations
import base64
import json
import re
import secrets
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING
from orionis.auth.exceptions import (
    AuthConfigurationException,
    AuthorizationException,
    JwtAuthenticationException,
)
from orionis.foundation.config.auth.entities.jwt import Jwt
from orionis.foundation.contracts.application import IApplication
from orionis.support.facades import DateTime

if TYPE_CHECKING:
    from collections.abc import Iterable
    from cryptography.hazmat.primitives.asymmetric.rsa import (
        RSAPrivateKey,
        RSAPublicKey,
    )
    from jwt import PyJWS

_CLAIMS = frozenset(
    {
        "iss",
        "aud",
        "sub",
        "iat",
        "nbf",
        "exp",
        "jti",
        "sid",
        "client_id",
        "scope",
        "ori_type",
    },
)
"""List the exact claim names accepted by the access profile."""
_MAX_STRING_LENGTH = 255
"""Limit scalar identity claims to this many Unicode characters."""
_MIN_RSA_BITS = 3072
"""Set the minimum accepted RSA modulus size in bits."""
_MAX_SCOPES = 64
"""Limit the number of abilities accepted in one request."""
_MAX_TOKEN_LENGTH = 8192
"""Bound the compact access token length before verification."""
_MAX_HEADER_BYTES = 1024
"""Limit the number of bytes in the decoded JOSE header."""
_MAX_PAYLOAD_BYTES = 4096
"""Limit the number of bytes in the UTF-8 claims object."""


def timestamp() -> int:
    """
    Read integer Unix seconds from the application clock.

    Returns
    -------
    int
        Current absolute time, independent of the configured display zone.
    """
    return int(DateTime.now().timestamp())


def random_identifier() -> str:
    """
    Generate a canonical 256-bit identifier or opaque refresh secret.

    Returns
    -------
    str
        Unpadded base64url encoding of thirty-two CSPRNG bytes.
    """
    return secrets.token_urlsafe(32)


def validate_identifier(value: object) -> bool:
    """
    Check canonical encoding of a 256-bit value without interpreting it.

    Parameters
    ----------
    value : object
        Candidate refresh secret, family identifier or access token identifier.

    Returns
    -------
    bool
        Whether the value has exactly the supported identifier representation.
    """
    if not isinstance(value, str) or re.fullmatch(r"[A-Za-z0-9_-]{43}", value) is None:
        return False
    raw = base64.urlsafe_b64decode(value + "=")
    return _base64url(raw) == value


def _base64url(raw: bytes) -> str:
    """
    Return the canonical unpadded base64url representation of a segment.

    Parameters
    ----------
    raw : bytes
        Binary value from a compact JWS segment or a random identifier.

    Returns
    -------
    str
        ASCII representation used by the compact JWS format.
    """
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    """
    Reject duplicate JSON members, including equivalent escaped names.

    Parameters
    ----------
    pairs : list[tuple[str, object]]
        Ordered name/value pairs supplied by the JSON decoder.

    Returns
    -------
    dict[str, object]
        Members with unique decoded names, preserving their values.

    Raises
    ------
    ValueError
        If any decoded name occurs more than once.
    """
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            message = "Duplicate JWT member."
            raise ValueError(message)
        result[key] = value
    return result


def _reject_constant(_value: str) -> None:
    """
    Reject non-JSON numeric constants.

    Parameters
    ----------
    _value : str
        Non-finite numeric literal reported by the JSON decoder.

    Returns
    -------
    None
        Parsing stops with an exception.

    Raises
    ------
    ValueError
        Whenever the JSON decoder encounters a non-finite numeric constant.
    """
    message = "Invalid JWT JSON constant."
    raise ValueError(message)


def _string(value: object) -> str:
    """
    Require a bounded claim string without coercion.

    Parameters
    ----------
    value : object
        Identity claim to validate for UTF-8 serialization and storage.

    Returns
    -------
    str
        The original validated string.

    Raises
    ------
    ValueError
        If the value is empty, too long or cannot be encoded as UTF-8.
    """
    if not isinstance(value, str) or not value or len(value) > _MAX_STRING_LENGTH:
        raise ValueError
    value.encode("utf-8")
    return value


def _integer(value: object) -> int:
    """
    Validate the integer type of a NumericDate claim.

    Parameters
    ----------
    value : object
        NumericDate claim from the signed payload.

    Returns
    -------
    int
        The original integer without numeric conversion.

    Raises
    ------
    ValueError
        If the claim is a boolean or any other non-integer value.
    """
    if type(value) is not int:
        raise ValueError
    return value


def _decode_header(segment: str) -> dict[str, object]:
    """
    Decode a bounded protected header before looking up a local key.

    Parameters
    ----------
    segment : str
        Encoded first segment of the compact JWS.

    Returns
    -------
    dict[str, object]
        Untrusted JOSE parameters with unambiguous names and encoding.

    Raises
    ------
    ValueError
        If the header exceeds the size limit or has invalid encoding or JSON.
    TypeError
        If the decoded JSON value is not an object.
    """
    if not segment or len(segment) > (_MAX_HEADER_BYTES * 4 + 2) // 3:
        message = "Invalid JWT encoding."
        raise ValueError(message)
    raw = base64.b64decode(
        segment + "=" * (-len(segment) % 4),
        altchars=b"-_",
        validate=True,
    )
    if _base64url(raw) != segment:
        message = "Invalid JWT segment."
        raise ValueError(message)
    return _parse_object(raw)


def _parse_object(raw: bytes) -> dict[str, object]:
    """
    Read a UTF-8 JSON object with unambiguous member names.

    Parameters
    ----------
    raw : bytes
        Decoded protected header or signed payload.

    Returns
    -------
    dict[str, object]
        Parsed members, with their original JSON types.

    Raises
    ------
    ValueError
        If UTF-8, JSON syntax, member uniqueness or numeric constants are invalid.
    TypeError
        If the top-level JSON value is not an object.
    """
    result = json.loads(
        raw.decode("utf-8"),
        object_pairs_hook=_unique_object,
        parse_constant=_reject_constant,
    )
    if not isinstance(result, dict):
        message = "JWT must contain JSON objects."
        raise TypeError(message)
    return result


@dataclass(frozen=True, slots=True)
class JwtClaims:
    """Expose only claims that passed signature and profile validation."""

    subject: str
    """Identify the authenticated subject by its canonical provider key."""
    owner_type: str
    """Identify the authorization type expected from the identity provider."""
    credential_id: str
    """Identify this signed access token within the issuer profile."""
    family_id: str
    """Identify the refresh family associated with this access token."""
    abilities: frozenset[str]
    """List the scope restrictions verified for this credential."""
    expires_at: int
    """Record the access expiration in Unix seconds."""


class JwtCodec:
    """Validate access JWTs using configured RSA keys and no request state."""

    def __init__(self, app: IApplication) -> None:
        """
        Load trusted keys only when JWT is enabled.

        Parameters
        ----------
        app : orionis.IApplication
            Application supplying the effective authentication configuration.

        Returns
        -------
        None
            Initialize an opt-in codec with provisioned trust material.

        Raises
        ------
        orionis.auth.AuthConfigurationException
            If the enabled profile lacks the JWT dependency or usable key material.
        """
        self.settings = Jwt.fromConfig(app.config("auth.jwt"))
        """Store the validated access profile and references to provisioned keys."""
        self.__library: PyJWS | None = None
        """Hold the JOSE implementation when JWT verification is enabled."""
        self.__public: dict[str, RSAPublicKey] = {}
        """Map configured key identifiers to trusted RSA public keys."""
        self.__private: RSAPrivateKey | None = None
        """Hold the private signing key on an explicitly configured issuer."""
        if not self.settings.enabled:
            return
        try:
            from jwt import PyJWS
        except ModuleNotFoundError as error:
            if error.name != "jwt":
                raise
            message = "JWT requires the optional orionis[jwt] dependency."
            raise AuthConfigurationException(message) from error
        self.__library = PyJWS(algorithms=[self.settings.algorithm])
        self._loadKeys()

    def _loadKeys(self) -> None:
        """
        Load and cross-check the provisioned RSA keys.

        Returns
        -------
        None
            Populate the key ring or reject invalid deployment configuration.

        Raises
        ------
        orionis.auth.AuthConfigurationException
            If a PEM file is unreadable or an RSA key is unsuitable or mismatched.
        """
        from cryptography.exceptions import UnsupportedAlgorithm
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric.rsa import (
            RSAPrivateKey,
            RSAPublicKey,
        )

        try:
            for kid, path in self.settings.public_keys.items():
                key = serialization.load_pem_public_key(Path(path).read_bytes())
                if not isinstance(key, RSAPublicKey) or key.key_size < _MIN_RSA_BITS:
                    message = "JWT requires RSA public keys of at least 3072 bits."
                    raise ValueError(message)
                self.__public[kid] = key
            if self.settings.private_key is not None:
                key = serialization.load_pem_private_key(
                    Path(self.settings.private_key).read_bytes(),
                    password=None,
                )
                if not isinstance(key, RSAPrivateKey) or key.key_size < _MIN_RSA_BITS:
                    message = "JWT requires an RSA private key of at least 3072 bits."
                    raise ValueError(message)
                active_kid = self.settings.active_kid
                if active_kid is None:
                    message = "JWT issuance requires an active key identifier."
                    raise ValueError(message)
                public = self.__public[active_kid]
                if key.public_key().public_numbers() != public.public_numbers():
                    message = "JWT signing and verification keys do not match."
                    raise ValueError(message)
                self.__private = key
        except (OSError, ValueError, TypeError, UnsupportedAlgorithm) as error:
            message = "JWT key configuration could not be loaded."
            raise AuthConfigurationException(message) from error

    def scopes(self, abilities: Iterable[str]) -> frozenset[str]:
        """
        Validate an explicit, bounded subset of the configured scope catalog.

        Parameters
        ----------
        abilities : collections.abc.Iterable[str]
            Requested permission or policy names.

        Returns
        -------
        frozenset[str]
            Explicit restrictions, including an empty set when requested.

        Raises
        ------
        TypeError
            If the argument is a bare string or cannot be iterated.
        ValueError
            If a scope is unknown or the request exceeds 64 entries.
        """
        if isinstance(abilities, (str, bytes)):
            message = "JWT abilities must be a collection, not a string."
            raise TypeError(message)
        result: set[str] = set()
        for index, ability in enumerate(abilities):
            if (
                index >= _MAX_SCOPES
                or not isinstance(ability, str)
                or ability not in self.settings.allowed_scopes
            ):
                message = "JWT abilities exceed the configured scope catalog."
                raise ValueError(message)
            result.add(ability)
        return frozenset(result)

    def encode(
        self,
        subject: str,
        owner_type: str,
        family_id: str,
        abilities: frozenset[str],
    ) -> tuple[str, int]:
        """
        Sign a short-lived access token with server-controlled claims.

        Parameters
        ----------
        subject : str
            Canonical persisted identity identifier.
        owner_type : str
            Polymorphic authorization type of that identity.
        family_id : str
            Random identifier of its refresh family.
        abilities : frozenset[str]
            Explicit restrictions selected from the configured catalog.

        Returns
        -------
        tuple[str, int]
            Signed access credential and its expiration in Unix seconds.

        Raises
        ------
        orionis.auth.AuthConfigurationException
            If the signing configuration or the grant identifiers are invalid.
        orionis.auth.AuthorizationException
            If the requested grant exceeds the payload size limit.
        TypeError
            If the supplied abilities cannot be treated as a collection of scopes.
        ValueError
            If the abilities exceed the configured scope catalog.
        """
        if self.__library is None or self.__private is None:
            message = "JWT issuance requires enabled JWT and a configured signing key."
            raise AuthConfigurationException(message)
        try:
            _string(subject)
            _string(owner_type)
            if not validate_identifier(family_id):
                raise ValueError
        except ValueError:
            message = "JWT issuance requires valid identity and family identifiers."
            raise AuthConfigurationException(message) from None
        now = timestamp()
        if now < 0:
            message = "JWT issuance requires a non-negative Unix timestamp."
            raise AuthConfigurationException(message)
        expires = now + self.settings.access_ttl
        payload = {
            "iss": self.settings.issuer,
            "aud": self.settings.audience,
            "sub": subject,
            "ori_type": owner_type,
            "iat": now,
            "nbf": now,
            "exp": expires,
            "jti": random_identifier(),
            "sid": family_id,
            "client_id": self.settings.client_id,
            "scope": " ".join(sorted(self.scopes(abilities))),
        }
        claims = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode()
        if len(claims) > _MAX_PAYLOAD_BYTES:
            message = "The requested JWT grant exceeds the access payload size limit."
            raise AuthorizationException(message)
        token = self.__library.encode(
            claims,
            self.__private,
            algorithm=self.settings.algorithm,
            headers={"typ": "at+jwt", "kid": self.settings.active_kid},
        )
        if len(token) > _MAX_TOKEN_LENGTH:
            message = "The configured JWT signature and grant exceed the token limit."
            raise AuthConfigurationException(message)
        return token, expires

    def decode(self, token: str) -> JwtClaims:
        """
        Verify signature, structure, types, exact trust identifiers and time.

        Parameters
        ----------
        token : str
            Compact JWT from the selected HTTP bearer credential.

        Returns
        -------
        JwtClaims
            Immutable verified claims, never unverified identity data.

        Raises
        ------
        orionis.auth.JwtAuthenticationException
            If the compact token fails signature or profile validation.
        orionis.auth.AuthConfigurationException
            If access verification is disabled.
        """
        if self.__library is None:
            message = "JWT authentication is disabled."
            raise AuthConfigurationException(message)
        from jwt.exceptions import InvalidTokenError

        try:
            if (
                not isinstance(token, str)
                or not token.isascii()
                or len(token) > _MAX_TOKEN_LENGTH
            ):
                raise ValueError
            header_segment, payload_segment, signature = token.split(".")
            header = _decode_header(header_segment)
            if set(header) != {"alg", "typ", "kid"}:
                raise ValueError
            if header["alg"] != self.settings.algorithm or header["typ"] not in (
                "at+jwt",
                "application/at+jwt",
            ):
                raise ValueError
            kid = header["kid"]
            if not isinstance(kid, str) or kid not in self.__public:
                raise ValueError
            key = self.__public[kid]
            signature_size = (key.key_size + 7) // 8
            if (
                len(signature) != (signature_size * 4 + 2) // 3
                or len(payload_segment) > (_MAX_PAYLOAD_BYTES * 4 + 2) // 3
            ):
                raise ValueError
            verified = self.__library.decode_complete(
                token,
                key,
                algorithms=[self.settings.algorithm],
                options={"verify_signature": True},
            )
            if (
                _base64url(verified["signature"]) != signature
                or _base64url(verified["payload"]) != payload_segment
            ):
                raise ValueError
            payload = _parse_object(verified["payload"])
            if payload.keys() != _CLAIMS:
                raise ValueError
            return self._validateClaims(payload)
        except InvalidTokenError, ValueError, TypeError, RecursionError:
            message = "Invalid access token."
            raise JwtAuthenticationException(message) from None

    def _validateClaims(self, payload: dict[str, object]) -> JwtClaims:
        """
        Apply typed claim and time rules using the application clock.

        Parameters
        ----------
        payload : dict[str, object]
            Signed claims with the exact required member names.

        Returns
        -------
        JwtClaims
            Claims that satisfy the configured first-party access profile.

        Raises
        ------
        ValueError
            If trust claims, validity times, identifiers or scopes violate the profile.
        TypeError
            If the scope claim is not a string.
        """
        for name, expected in (
            ("iss", self.settings.issuer),
            ("aud", self.settings.audience),
            ("client_id", self.settings.client_id),
        ):
            if payload[name] != expected:
                raise ValueError
        now = timestamp()
        issued = _integer(payload["iat"])
        begins = _integer(payload["nbf"])
        expires = _integer(payload["exp"])
        if not (
            0 <= issued == begins <= now + self.settings.leeway
            and 0 < expires - issued <= self.settings.access_ttl
            and now < expires + self.settings.leeway
        ):
            raise ValueError
        if not all(validate_identifier(payload[name]) for name in ("jti", "sid")):
            raise ValueError
        scope = payload["scope"]
        if not isinstance(scope, str):
            raise TypeError
        abilities = self.scopes(scope.split(" ") if scope else ())
        if scope != " ".join(sorted(abilities)):
            raise ValueError
        return JwtClaims(
            subject=_string(payload["sub"]),
            owner_type=_string(payload["ori_type"]),
            credential_id=_string(payload["jti"]),
            family_id=_string(payload["sid"]),
            abilities=abilities,
            expires_at=expires,
        )
