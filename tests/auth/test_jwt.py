# ruff: noqa: PT009, PT027, SLF001
# Use native TestCase assertions and inspect test fixture internals.
"""Exercise signed access, stateless validation and transactional refresh rotation."""

import asyncio
import base64
import hmac
import json
import sys
from dataclasses import replace
from functools import cache
from importlib import import_module
from importlib.util import find_spec
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from orionis.auth.context.context import AuthenticationContext
from orionis.auth.context.functions import bind_auth_context
from orionis.auth.contracts.jwt_tokens import IJwtTokenService
from orionis.auth.contracts.manager import IAuthManager
from orionis.auth.contracts.permission_repository import IPermissionRepository
from orionis.auth.entities.jwt_token_pair import JwtTokenPair
from orionis.auth.exceptions import (
    AuthConfigurationException,
    AuthException,
    AuthenticationException,
    AuthorizationException,
    GuardNotFoundException,
    JwtAuthenticationException,
    JwtRefreshException,
    JwtStorageException,
)
from orionis.auth.guards.jwt_guard import JwtGuard
from orionis.auth.guards.session_guard import SessionGuard
from orionis.auth.guards.token_guard import TokenGuard
from orionis.auth.manager import AuthManager
from orionis.auth.jwt import codec as codec_module
from orionis.auth.jwt.codec import JwtCodec, random_identifier, timestamp
from orionis.auth.jwt.service import JwtTokenService
from orionis.auth.jwt.storage import build_jwt_tables
from orionis.auth.passwords.broker import PasswordBroker
from orionis.auth.passwords.schema import build_password_reset_table
from orionis.auth.middleware import (
    AuthenticateJwtMiddleware,
    AuthenticateTokenMiddleware,
)
from orionis.auth.tokens.functions import hash_token_secret
from orionis.container.context.manager import ScopeManager
from orionis.container.context.scope import ScopedContext
from orionis.container.container import Container
from orionis.database.connection_manager import ConnectionManager
from orionis.foundation.application import Application
from orionis.foundation.config.auth import Auth, Jwt
from orionis.http import response
from orionis.http.kernel import KernelHTTP
from orionis.http.adapters.response.asgi import ASGIResponseAdapter
from orionis.http.adapters.response.rsgi import RSGIResponseAdapter
from orionis.http.default.responses import DefaultResponses
from orionis.http.enums.status import HTTPStatus
from orionis.http.layer.web.start_session import StartSessionMiddleware
from orionis.console.output.http_request import HTTPRequestPrinter
from orionis.console.commands.auth.migrate import AuthMigrateCommand
from orionis.http.payload.estructures.headers import Headers
from orionis.http.routes.loader import RouteLoader
from orionis.session.manager import SessionManager
from orionis.test import TestCase
from tests.auth import test_http as http_auth
from tests.auth.test_manager import _ManagerCase
from tests.fixtures.subprocess_environment import checkout_environment
from tests.http import test_kernel as http_fixtures


@cache
def test_key() -> rsa.RSAPrivateKey:
    """Generate and cache an RSA signing key for this test process.

    Returns
    -------
    rsa.RSAPrivateKey
        The RSA private key shared by signing fixtures in this process.
    """
    return rsa.generate_private_key(public_exponent=65537, key_size=3072)


def provision_key(root: Path, name: str, key: rsa.RSAPrivateKey) -> tuple[str, str]:
    """Write a test-owned PEM pair and return its private and public paths.

    Parameters
    ----------
    root : Path
        Directory owned by the test case.
    name : str
        Filename prefix for both PEM files.
    key : rsa.RSAPrivateKey
        Private key whose matching public key is exported.

    Returns
    -------
    tuple[str, str]
        Paths to the private and public PEM files, in that order.
    """
    private_path = root / f"{name}-private.pem"
    public_path = root / f"{name}-public.pem"
    private_path.write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        ),
    )
    public_path.write_bytes(
        key.public_key().public_bytes(
            serialization.Encoding.PEM,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        ),
    )
    return str(private_path), str(public_path)


def configure_jwt(case: _ManagerCase) -> JwtCodec:
    """Configure the isolated application with a signing and verification key pair.

    Parameters
    ----------
    case : _ManagerCase
        Database-backed case providing the application and temporary directory.

    Returns
    -------
    JwtCodec
        The codec initialized from the fixture application.
    """
    private_path, public_path = provision_key(Path(case._tmp.name), "jwt", test_key())
    case.app._tree["auth"]["jwt"] = Jwt(
        enabled=True,
        issuer="https://issuer.example.invalid",
        audience="https://api.example.invalid",
        client_id="first-party",
        public_keys={"test-key": public_path},
        active_kid="test-key",
        private_key=private_path,
        allowed_scopes=("users.view", "update"),
    ).toDict()
    return JwtCodec(case.app)


class _JwtCase(_ManagerCase):
    """Build an isolated SQL and cryptographic fixture for JWT tests.

    Attributes
    ----------
    codec : JwtCodec
        Codec configured with the temporary signing and verification keys.
    library : ModuleType
        Optional PyJWT module used to sign independent test inputs.
    service : JwtTokenService
        Token issuer and refresh service bound to the test database.
    guard : JwtGuard
        Guard resolving signed credentials against the fixture identities.
    """

    async def asyncSetUp(self) -> None:
        """Require the optional extra and prepare only this test's refresh tables.

        Returns
        -------
        None
            Prepare isolated refresh tables, service, guard and session grants.
        """
        if find_spec("jwt") is None:
            self.skipTest("JWT integration requires the orionis[jwt] extra.")
        await super().asyncSetUp()
        self.codec = configure_jwt(self)
        self.library = import_module("jwt")
        for table in build_jwt_tables(self.codec.settings):
            await self.connection.createTable(table)
        self.service = JwtTokenService(
            self.codec,
            self.manager_db,
            self.identities,
            self.authorizer,
        )
        self.guard = JwtGuard(self.codec, self.identities)
        await self.registrar.givePermissionTo(self.ada, "tokens.create", "users.view")

    async def issue(self) -> JwtTokenPair:
        """Issue a pair through the same authorized-session path applications use.

        Returns
        -------
        JwtTokenPair
            Access and refresh tokens issued for the session identity.
        """
        async with ScopeManager():
            bind_auth_context(
                AuthenticationContext(
                    identity=self.ada,
                    guard="session",
                    repository=self.permissions,
                ),
            )
            return await self.service.issue(abilities=("users.view",))

    def request(self, token: str) -> SimpleNamespace:
        """Build a request fixture with one Bearer authorization header.

        Parameters
        ----------
        token : str
            Credential presented to the guard.

        Returns
        -------
        SimpleNamespace
            The request object passed to the guard.
        """
        return SimpleNamespace(
            headers=Headers([("authorization", f"Bearer {token}")]),
            bearerToken=token,
        )

    def sign(self, claims: dict[str, object], **headers: object) -> str:
        """Sign the supplied claims with the fixture key and selected headers.

        Parameters
        ----------
        claims : dict[str, object]
            JWT payload to sign.
        **headers : object
            Overrides for the protected header fields.

        Returns
        -------
        str
            The signed compact access token.
        """
        return self.library.encode(
            claims,
            test_key(),
            algorithm="PS256",
            headers={"typ": "at+jwt", "kid": "test-key", **headers},
        )

    @staticmethod
    def payload(token: str) -> dict[str, object]:
        """Decode the JSON payload of a token generated by the fixture.

        Parameters
        ----------
        token : str
            Compact token produced by the test fixture.

        Returns
        -------
        dict[str, object]
            The claims decoded from the payload segment.
        """
        encoded = token.split(".")[1]
        return json.loads(base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4)))

    @staticmethod
    def signRaw(header: bytes, payload: bytes) -> str:
        """Sign exact header and payload bytes for parser boundary tests.

        Parameters
        ----------
        header : bytes
            Raw bytes for the protected header segment.
        payload : bytes
            Raw bytes for the claims segment.

        Returns
        -------
        str
            The compact token containing the supplied bytes.
        """
        data = b".".join(
            base64.urlsafe_b64encode(part).rstrip(b"=") for part in (header, payload)
        )
        signature = test_key().sign(
            data,
            padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=32),
            hashes.SHA256(),
        )
        encoded_signature = base64.urlsafe_b64encode(signature).rstrip(b"=")
        return (data + b"." + encoded_signature).decode("ascii")


class TestJwtTokenPair(TestCase):
    """Require explicit disclosure of each bearer credential."""

    def testRequiresExplicitSecretSelectionForJsonResponses(self) -> None:
        """Keep bearer credentials out of implicit JSON responses and representations.

        Returns
        -------
        None
            Check explicit credential disclosure and response cache headers.
        """
        access = random_identifier()
        refresh = random_identifier()
        pair = JwtTokenPair(
            access_token=access,
            refresh_token=refresh,
            expires_at=100,
            refresh_expires_at=900,
            scope="reports.read",
        )
        with self.assertRaises(TypeError):
            response.json(pair)
        with self.assertRaises(TypeError):
            response.json({"result": pair})
        for secret in (pair.access_token, pair.refresh_token):
            self.assertNotIn(secret, repr(pair))
        metadata = {
            "token_type": "Bearer",
            "expires_at": 100,
            "refresh_expires_at": 900,
            "scope": "reports.read",
        }
        self.assertEqual(json.loads(response.json(pair.toDict()).getBody()), metadata)
        payload = {
            **pair.toDict(),
            "access_token": pair.access_token,
            "refresh_token": pair.refresh_token,
        }
        issued = response.json(
            payload,
            headers={"Cache-Control": "no-store, private", "Pragma": "no-cache"},
        )
        self.assertEqual(
            json.loads(issued.getBody()),
            {
                **metadata,
                "access_token": access,
                "refresh_token": refresh,
            },
        )
        self.assertEqual(issued.getHeader("Cache-Control"), ["no-store, private"])
        self.assertEqual(issued.getHeader("Pragma"), ["no-cache"])
        with self.assertRaises(AttributeError):
            pair.scope = "another"
        with self.assertRaises(AttributeError):
            del pair.scope


class TestJwtConfiguration(TestCase):
    """Reject unsafe or inconsistent profile settings."""

    def testRejectsInvalidSecurityOptions(self) -> None:
        """Reject excessive lifetimes, weak algorithm selection and unknown fields.

        Returns
        -------
        None
            Check rejection during configuration construction.
        """
        for options in (
            {"access_ttl": 301},
            {"access_ttl": True},
            {"leeway": 31},
            {"algorithm": "HS256"},
            {"allowed_scopes": ("bad scope",)},
            {"families_table": "jwt_refresh_tokens"},
            {"enabled": True},
            {"refresh_ttl": 60, "refresh_idle_ttl": 61},
        ):
            with (
                self.subTest(options=options),
                self.assertRaises((ValueError, TypeError)),
            ):
                Jwt(**options)
        with self.assertRaises(TypeError):
            Jwt(verify_signature=False)
        with self.assertRaises(ValueError):
            Auth(api_guard="jwt")

    def testRestoresTypedSerializedAndAbsentJwtSettings(self) -> None:
        """Use the same validation when adapting bootstrap and runtime values.

        Returns
        -------
        None
            Check typed, serialized, absent and invalid configuration values.
        """
        profile = Jwt(algorithm="RS256")
        self.assertIs(Jwt.fromConfig(profile), profile)
        self.assertEqual(Jwt.fromConfig(profile.toDict()), profile)
        self.assertFalse(Jwt.fromConfig(None).enabled)
        for value in (False, [], {"unknown": True}):
            with self.subTest(value=value), self.assertRaises(TypeError):
                Jwt.fromConfig(value)

    async def testServiceIsInjectableWithJwtDisabled(self) -> None:
        """Keep the core resolvable without enabling or touching JWT storage.

        Returns
        -------
        None
            Check service resolution and the error returned for refresh.
        """
        app = Application()
        manager = await app.make(IAuthManager)
        with self.assertRaises(GuardNotFoundException):
            manager.guard("jwt")
        service = await app.make(IJwtTokenService)
        self.assertIsInstance(service, JwtTokenService)
        with self.assertRaises(AuthConfigurationException):
            await service.refresh(random_identifier())


class TestJwtCodec(_JwtCase):
    """Verify profile boundaries using real RSA signatures."""

    async def testValidTokenRetainsRestrictionsAndUsesNoRefreshLookup(self) -> None:
        """Resolve access after all refresh state has been deleted.

        Returns
        -------
        None
            Check identity and scopes after removing all refresh rows.
        """
        pair = await self.issue()
        await self.db.table("jwt_refresh_tokens").delete()
        await self.db.table("jwt_refresh_families").delete()
        result = await self.guard.resolve(self.request(pair.access_token))
        self.assertEqual(result.identity.id, self.ada.id)
        self.assertEqual(result.abilities, frozenset({"users.view"}))
        self.assertEqual(await self.db.table("personal_access_tokens").count(), 0)

    def testRejectsInvalidTrustStringsDuringConfiguration(self) -> None:
        """Reject identifiers that cannot be used in both JSON and SQL.

        Returns
        -------
        None
            Check issuer, audience and client identifier validation.
        """
        settings = self.app.config("auth.jwt")
        for name in ("issuer", "audience", "client_id"):
            for value in ("a\u0000b", "\ud800"):
                with self.subTest(name=name), self.assertRaises(ValueError):
                    Jwt(**{**settings, name: value})

    def testIssuerChecksCombinedScopesBeforeSigning(self) -> None:
        """Reject grants that cannot fit in the verifier's payload budget.

        Returns
        -------
        None
            Check a smaller grant still fits and round-trips through the codec.
        """
        scope_names = tuple(f"{number:02d}" + "x" * 253 for number in range(18))
        settings = {**self.app.config("auth.jwt"), "allowed_scopes": scope_names}
        codec = JwtCodec(SimpleNamespace(config=lambda _: settings))
        owner_type = self.ada.getAuthorizableType()
        family_id = random_identifier()
        with self.assertRaises(AuthorizationException):
            codec.encode(
                str(self.ada.id),
                owner_type,
                family_id,
                frozenset(scope_names),
            )
        subset = frozenset(scope_names[:3])
        token, _ = codec.encode(str(self.ada.id), owner_type, family_id, subset)
        self.assertEqual(codec.decode(token).abilities, subset)

    async def testRejectsWrongClaimsAndTypesEvenWithAValidSignature(self) -> None:
        """Reject signed claims outside the configured access-token profile.

        Returns
        -------
        None
            Check missing, extra, incorrectly typed and out-of-profile claims.
        """
        claims = self.payload((await self.issue()).access_token)
        cases = (
            ("iss", "https://wrong.invalid"),
            ("aud", ["https://api.example.invalid"]),
            ("client_id", "other"),
            ("sub", 1),
            ("scope", None),
            ("sub", "\ud800"),
            ("ori_type", "\udfff"),
            ("scope", "users.view users.view"),
            ("scope", "admin"),
            ("exp", str(claims["exp"])),
            ("iat", True),
            ("nbf", 1.5),
            ("sid", "not-a-family"),
            ("jti", "not-a-token"),
        )
        for name, value in cases:
            with (
                self.subTest(claim=name, value=value),
                self.assertRaises(JwtAuthenticationException),
            ):
                self.codec.decode(self.sign({**claims, name: value}))
        for name in claims:
            missing = {key: value for key, value in claims.items() if key != name}
            with (
                self.subTest(missing=name),
                self.assertRaises(JwtAuthenticationException),
            ):
                self.codec.decode(self.sign(missing))
        with self.assertRaises(JwtAuthenticationException):
            self.codec.decode(self.sign({**claims, "roles": ["admin"]}))

    async def testRejectsTamperingAlgorithmsAndTokenTypeConfusion(self) -> None:
        """Reject altered credentials and untrusted token headers.

        Returns
        -------
        None
            Check signature, key, token type and configured algorithm enforcement.
        """
        pair = await self.issue()
        claims = self.payload(pair.access_token)
        for headers in (
            {"alg": "RS256"},
            {"typ": "JWT"},
            {"kid": "unknown"},
            {"jku": "https://untrusted.invalid/keys"},
            {"crit": ["other"]},
        ):
            with (
                self.subTest(headers=headers),
                self.assertRaises(JwtAuthenticationException),
            ):
                self.codec.decode(self.sign(claims, **headers))
        parts = pair.access_token.split(".")
        parts[2] = ("A" if parts[2][0] != "A" else "B") + parts[2][1:]
        with self.assertRaises(JwtAuthenticationException):
            self.codec.decode(".".join(parts))
        with self.assertRaises(JwtAuthenticationException):
            self.codec.decode(pair.refresh_token)
        public_bytes = (
            test_key()
            .public_key()
            .public_bytes(
                serialization.Encoding.DER,
                serialization.PublicFormat.SubjectPublicKeyInfo,
            )
        )
        for algorithm in ("HS256", "none"):
            header = json.dumps(
                {
                    "alg": algorithm,
                    "typ": "at+jwt",
                    "kid": "test-key",
                },
            ).encode()
            data = (
                base64.urlsafe_b64encode(header).rstrip(b"=")
                + b"."
                + pair.access_token.split(".")[1].encode()
            )
            signature = (
                hmac.digest(public_bytes, data, "sha256")
                if algorithm == "HS256"
                else b""
            )
            forged = (
                data + b"." + base64.urlsafe_b64encode(signature).rstrip(b"=")
            ).decode("ascii")
            with (
                self.subTest(algorithm=algorithm),
                self.assertRaises(JwtAuthenticationException),
            ):
                self.codec.decode(forged)

    def testRs256IsAnExplicitSeparateProfile(self) -> None:
        """Require explicit configuration to enable RS256 interoperability.

        Returns
        -------
        None
            Check that only the configured verifier accepts the access token.
        """
        settings = {**self.app.config("auth.jwt"), "algorithm": "RS256"}
        codec = JwtCodec(SimpleNamespace(config=lambda _: settings))
        token, _ = codec.encode(
            str(self.ada.id),
            self.ada.getAuthorizableType(),
            random_identifier(),
            frozenset(),
        )
        self.assertEqual(codec.decode(token).abilities, frozenset())
        with self.assertRaises(JwtAuthenticationException):
            self.codec.decode(token)

    async def testRejectsDuplicateMembersAndHonorsDecodedSizeLimits(self) -> None:
        """Reject duplicate JSON members and enforce the decoded size limits.

        Returns
        -------
        None
            Check both sides of the byte limit for each JSON segment.
        """
        payload = json.dumps(self.payload((await self.issue()).access_token)).encode()
        header = b'{"alg":"PS256","kid":"test-key","typ":"at+jwt"}'
        duplicates = (
            (header[:-1] + b',"typ":"at+jwt"}', payload),
            (header, payload[:-1] + b',"scope":"users.view"}'),
        )
        for raw_header, raw_payload in duplicates:
            with self.assertRaises(JwtAuthenticationException):
                self.codec.decode(self.signRaw(raw_header, raw_payload))
        for header_size, payload_size, valid in (
            (1024, len(payload), True),
            (1025, len(payload), False),
            (len(header), 4096, True),
            (len(header), 4097, False),
        ):
            token = self.signRaw(
                header.ljust(header_size),
                payload.ljust(payload_size),
            )
            if valid:
                self.assertEqual(self.codec.decode(token).subject, str(self.ada.id))
            else:
                with self.assertRaises(JwtAuthenticationException):
                    self.codec.decode(token)

    async def testExpirationAndClockSkewBoundaries(self) -> None:
        """Check exact expiration, bounded future issuance and maximum lifetime.

        Returns
        -------
        None
            Check expiry, issue time, lifetime and clock errors.
        """
        token = (await self.issue()).access_token
        claims = self.payload(token)
        with patch.object(codec_module, "timestamp", return_value=claims["exp"] + 29):
            self.assertEqual(self.codec.decode(token).expires_at, claims["exp"])
        with (
            patch.object(codec_module, "timestamp", return_value=claims["exp"] + 30),
            self.assertRaises(JwtAuthenticationException),
        ):
            self.codec.decode(token)
        with self.assertRaises(JwtAuthenticationException):
            self.codec.decode(self.sign({**claims, "exp": claims["iat"] + 301}))
        with (
            patch.object(codec_module, "timestamp", return_value=claims["iat"] - 31),
            self.assertRaises(JwtAuthenticationException),
        ):
            self.codec.decode(token)
        with (
            patch.object(codec_module, "timestamp", return_value=-1),
            self.assertRaises(AuthConfigurationException),
        ):
            self.codec.encode(
                str(self.ada.id),
                "owner",
                random_identifier(),
                frozenset(),
            )

    async def testVerifierNeedsOnlyAPublicKey(self) -> None:
        """Separate access verification from signing and refresh persistence.

        Returns
        -------
        None
            Check that verification succeeds and signing is unavailable.
        """
        pair = await self.issue()
        settings = {
            **self.app.config("auth.jwt"),
            "private_key": None,
            "active_kid": None,
        }
        verifier = JwtCodec(SimpleNamespace(config=lambda _: settings))
        self.assertEqual(verifier.decode(pair.access_token).subject, str(self.ada.id))
        with self.assertRaises(AuthConfigurationException):
            verifier.encode(str(self.ada.id), "owner", random_identifier(), frozenset())

    async def testKeyRotationAcceptsOnlyProvisionedPublicKeys(self) -> None:
        """Validate old and new issuers during rollover, then retire the old key.

        Returns
        -------
        None
            Check overlapping verification keys and retirement of the earlier key.
        """
        original = self.app.config("auth.jwt")
        old = (await self.issue()).access_token
        next_key = rsa.generate_private_key(public_exponent=65537, key_size=3072)
        private_path, public_path = provision_key(
            Path(self._tmp.name),
            "next",
            next_key,
        )
        settings = {
            **original,
            "active_kid": "next",
            "private_key": private_path,
            "public_keys": {**original["public_keys"], "next": public_path},
        }
        issuer = JwtCodec(SimpleNamespace(config=lambda _: settings))
        new, _ = issuer.encode(
            str(self.ada.id),
            self.ada.getAuthorizableType(),
            random_identifier(),
            frozenset(),
        )
        self.assertEqual(issuer.decode(old).subject, issuer.decode(new).subject)
        verifier_settings = {
            **settings,
            "private_key": None,
            "active_kid": None,
            "public_keys": {"next": public_path},
        }
        verifier = JwtCodec(SimpleNamespace(config=lambda _: verifier_settings))
        self.assertEqual(verifier.decode(new).subject, str(self.ada.id))
        with self.assertRaises(JwtAuthenticationException):
            verifier.decode(old)

    def testRejectsWeakAndMismatchedProvisionedKeys(self) -> None:
        """Check key strength and signing/verification agreement during construction.

        Returns
        -------
        None
            Check that initialization rejects both invalid key configurations.
        """
        path = Path(self._tmp.name) / "other-public.pem"
        original = self.app.config("auth.jwt")
        for size in (2048, 3072):
            with self.subTest(bits=size):
                key = rsa.generate_private_key(public_exponent=65537, key_size=size)
                path.write_bytes(
                    key.public_key().public_bytes(
                        serialization.Encoding.PEM,
                        serialization.PublicFormat.SubjectPublicKeyInfo,
                    ),
                )
                settings = {**original, "public_keys": {"test-key": str(path)}}
                with self.assertRaises(AuthConfigurationException):
                    JwtCodec(SimpleNamespace(config={"auth.jwt": settings}.get))


class TestJwtRefresh(_JwtCase):
    """Exercise digest storage, rotation, replay and grant invalidation."""

    async def testRotationAndReplayCommitFamilyRevocation(self) -> None:
        """Revoke the successor when a consumed refresh token is reused.

        Returns
        -------
        None
            Check durable revocation and continued stateless access verification.
        """
        first = await self.issue()
        second = await self.service.refresh(first.refresh_token)
        self.assertNotEqual(first.refresh_token, second.refresh_token)
        self.assertNotEqual(
            self.codec.decode(first.access_token).credential_id,
            self.codec.decode(second.access_token).credential_id,
        )
        row = (
            await self.db.table("jwt_refresh_tokens")
            .where(
                "digest",
                hash_token_secret(first.refresh_token),
            )
            .first()
        )
        self.assertIsNotNone(row["used_at"])
        with self.assertRaises(JwtRefreshException):
            await self.service.refresh(first.refresh_token)
        family = await self.db.table("jwt_refresh_families").first()
        self.assertIsNotNone(family["revoked_at"])
        with self.assertRaises(JwtRefreshException):
            await self.service.refresh(second.refresh_token)
        self.assertIsNotNone(
            await self.guard.resolve(self.request(second.access_token)),
        )

    async def testLogoutAndUnknownRefreshAreIdempotent(self) -> None:
        """Preserve unrelated grants when an unknown refresh token is revoked.

        Returns
        -------
        None
            Check repeated revocation and the lifetime of the issued access token.
        """
        pair = await self.issue()
        await self.service.revokeFamily(random_identifier())
        second = await self.service.refresh(pair.refresh_token)
        await self.service.revokeFamily(second.refresh_token)
        await self.service.revokeFamily(second.refresh_token)
        with self.assertRaises(JwtRefreshException):
            await self.service.refresh(second.refresh_token)
        self.assertIsNotNone(
            await self.guard.resolve(self.request(second.access_token)),
        )

    async def testConcurrentConnectionsCannotIssueTwoSuccessors(self) -> None:
        """Race two connection managers to renew the same refresh token.

        Returns
        -------
        None
            Check the successor count and committed family revocation.
        """
        pair = await self.issue()
        other_manager = ConnectionManager(self.app)
        self.addAsyncCleanup(other_manager.disconnect)
        other = JwtTokenService(
            self.codec,
            other_manager,
            self.identities,
            self.authorizer,
        )
        barrier = asyncio.Barrier(2)

        async def renew(
            service: IJwtTokenService,
        ) -> JwtTokenPair | JwtRefreshException:
            """Wait for both callers and attempt one refresh on the supplied service.

            Parameters
            ----------
            service : IJwtTokenService
                Token service backed by one of the competing connections.

            Returns
            -------
            JwtTokenPair | JwtRefreshException
                The single renewal outcome recorded for this connection.
            """
            await barrier.wait()
            try:
                return await service.refresh(pair.refresh_token)
            except JwtRefreshException as error:
                return error

        async with asyncio.TaskGroup() as group:
            first = group.create_task(renew(self.service))
            second = group.create_task(renew(other))
        results = [first.result(), second.result()]
        self.assertEqual(sum(isinstance(item, JwtTokenPair) for item in results), 1)
        self.assertEqual(await self.db.table("jwt_refresh_tokens").count(), 2)
        family = await self.db.table("jwt_refresh_families").first()
        self.assertIsNotNone(family["revoked_at"])

    async def testConcurrentWorkersCommitOneSuccessorAndReplayRevocation(self) -> None:
        """Exercise rotation in separate Python processes sharing only SQL state.

        Returns
        -------
        None
            Check both process outcomes and the final shared database state.
        """
        pair = await self.issue()
        script = """
import asyncio
import json
import sys
from tests.auth.test_manager import _StubApp
from orionis.auth.authorization.authorizer import Authorizer
from orionis.auth.identity.provider import ModelIdentityProvider
from orionis.auth.exceptions import JwtRefreshException
from orionis.auth.jwt.codec import JwtCodec
from orionis.auth.jwt.service import JwtTokenService
from orionis.database.connection_manager import ConnectionManager
from orionis.hashing.hash_manager import HashManager
from orionis.orm.resolver import ConnectionResolver

async def main():
    \"\"\"Refresh the shared credential after the parent releases both workers.

    Returns
    -------
    None
        Write the renewal outcome to standard output.
    \"\"\"
    values = json.loads(sys.stdin.readline())
    app = _StubApp(values["database"])
    app._tree["auth"]["jwt"] = values["jwt"]
    manager = ConnectionManager(app)
    ConnectionResolver.setManager(manager)
    try:
        service = JwtTokenService(
            JwtCodec(app), manager,
            ModelIdentityProvider(app, HashManager(app)), Authorizer(app),
        )
        print("ready", flush=True)
        await asyncio.to_thread(sys.stdin.readline)
        try:
            await service.refresh(values["refresh"])
        except JwtRefreshException:
            print("rejected", flush=True)
        else:
            print("issued", flush=True)
    finally:
        await manager.disconnect()

asyncio.run(main())
"""
        data = (
            json.dumps(
                {
                    "database": self.app.config("database.connections.sqlite.database"),
                    "jwt": self.app.config("auth.jwt"),
                    "refresh": pair.refresh_token,
                },
            ).encode()
            + b"\n"
        )
        workers = []
        try:
            for _ in range(2):
                worker = await asyncio.create_subprocess_exec(
                    sys.executable,
                    "-B",
                    "-c",
                    script,
                    cwd=self._tmp.name,
                    env=checkout_environment(),
                    stdin=asyncio.subprocess.PIPE,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                )
                workers.append(worker)
                worker.stdin.write(data)
                await worker.stdin.drain()
            ready = await asyncio.wait_for(
                asyncio.gather(*(worker.stdout.readline() for worker in workers)),
                30,
            )
            self.assertEqual([line.strip() for line in ready], [b"ready", b"ready"])
            outputs = await asyncio.wait_for(
                asyncio.gather(*(worker.communicate(b"go\n") for worker in workers)),
                30,
            )
            for worker, (_, errors) in zip(workers, outputs, strict=True):
                self.assertEqual(worker.returncode, 0, errors.decode())
            self.assertEqual(
                sorted(output.strip() for output, _ in outputs),
                [b"issued", b"rejected"],
            )
        finally:
            for worker in workers:
                if worker.returncode is None:
                    worker.kill()
                await worker.wait()
        self.assertEqual(await self.db.table("jwt_refresh_tokens").count(), 2)
        self.assertIsNotNone(
            (await self.db.table("jwt_refresh_families").first())["revoked_at"],
        )

    async def testSigningFailureRollsBackConsumption(self) -> None:
        """Keep the original refresh token usable after signing fails.

        Returns
        -------
        None
            Check the unused marker and retry the same credential.
        """
        first = await self.issue()
        with (
            patch.object(self.codec, "encode", side_effect=RuntimeError("test signer")),
            self.assertRaises(RuntimeError),
        ):
            await self.service.refresh(first.refresh_token)
        row = await self.db.table("jwt_refresh_tokens").first()
        self.assertIsNone(row["used_at"])
        second = await self.service.refresh(first.refresh_token)
        self.assertNotEqual(first.refresh_token, second.refresh_token)

    async def testPasswordChangeAndInactiveIdentityCannotRenew(self) -> None:
        """Check the active identity and its password fingerprint before renewal.

        Returns
        -------
        None
            Check refresh revocation and guard rejection of an inactive identity.
        """
        first = await self.issue()
        await (
            self.db.table("accounts")
            .where("id", self.ada.id)
            .update(
                {
                    "password": "changed",
                },
            )
        )
        with self.assertRaises(JwtRefreshException):
            await self.service.refresh(first.refresh_token)
        family = await self.db.table("jwt_refresh_families").first()
        self.assertIsNotNone(family["revoked_at"])
        await (
            self.db.table("accounts")
            .where("id", self.ada.id)
            .update(
                {
                    "active": False,
                },
            )
        )
        with self.assertRaises(JwtAuthenticationException):
            await self.guard.resolve(self.request(first.access_token))

    async def testNativePasswordResetRevokesRefreshInItsTransaction(self) -> None:
        """Integrate the existing password broker without revoking access JWTs early.

        Returns
        -------
        None
            Check that the family is revoked and the existing access token verifies.
        """
        pair = await self.issue()
        self.app._tree["auth"]["passwords"] = {
            "table": "jwt_reset_fixture",
            "expiration": 60,
            "throttle": 1,
        }
        await self.connection.createTable(
            build_password_reset_table("jwt_reset_fixture"),
        )
        broker = PasswordBroker(self.app, self.db, self.hasher)
        _, reset = await broker.issue(self.ada.email)
        self.assertIsNotNone(await broker.reset(self.ada.email, reset, "NewPassword1!"))
        self.assertIsNotNone(
            (await self.db.table("jwt_refresh_families").first())["revoked_at"],
        )
        with self.assertRaises(JwtRefreshException):
            await self.service.refresh(pair.refresh_token)
        self.assertIsNotNone(await self.guard.resolve(self.request(pair.access_token)))

    async def testExpiredFamilyAndCleanupDoNotResurrectRefresh(self) -> None:
        """Enforce server-side expiry independently of access token expiration.

        Returns
        -------
        None
            Check rejection and removal of expired refresh state.
        """
        first = await self.issue()
        await self.db.table("jwt_refresh_families").update(
            {
                "expires_at": timestamp() - 1,
            },
        )
        with self.assertRaises(JwtRefreshException):
            await self.service.refresh(first.refresh_token)
        self.assertEqual(await self.service.purgeExpired(), 1)
        self.assertEqual(await self.db.table("jwt_refresh_tokens").count(), 0)

    async def testRotationKeepsTheOriginalAbsoluteDeadline(self) -> None:
        """Renew inactivity without extending a family's absolute lifetime.

        Returns
        -------
        None
            Compare the reported deadline with the original persisted expiry.
        """
        pair = await self.issue()
        deadline = timestamp() + 90
        await self.db.table("jwt_refresh_families").update({"expires_at": deadline})
        renewed = await self.service.refresh(pair.refresh_token)
        self.assertEqual(renewed.refresh_expires_at, deadline)
        self.assertEqual(
            (await self.db.table("jwt_refresh_families").first())["expires_at"],
            deadline,
        )

    async def testStorageFailureDoesNotBecomeInvalidCredentials(self) -> None:
        """Report missing refresh storage as a storage failure.

        Returns
        -------
        None
            Check that refresh raises a JWT storage exception.
        """
        pair = await self.issue()
        await self.db.statement("DROP TABLE jwt_refresh_tokens")
        with self.assertRaises(JwtStorageException):
            await self.service.refresh(pair.refresh_token)

    async def testAuthMigrateCreatesOnlyTheConfiguredRefreshTables(self) -> None:
        """Prepare issuer tables explicitly while leaving verifiers stateless.

        Returns
        -------
        None
            Check repeated issuer migration and public-key-only verifier setup.
        """
        settings = self.app._tree["auth"]["jwt"]
        settings.update(
            {
                "families_table": "new_jwt_families",
                "refresh_table": "new_jwt_refresh",
            },
        )
        command = AuthMigrateCommand()
        self.assertEqual(await command.handle(self.app, self.manager_db), 0)
        self.assertEqual(await command.handle(self.app, self.manager_db), 0)
        tables = {
            row["name"]
            for row in await self.db.select(
                "SELECT name FROM sqlite_master WHERE type = :kind",
                {"kind": "table"},
            )
        }
        self.assertTrue({"new_jwt_families", "new_jwt_refresh"} <= tables)
        self.assertNotIn("jwt_access_tokens", tables)
        settings.update(
            {
                "families_table": "verifier_families",
                "refresh_table": "verifier_refresh",
                "private_key": None,
            },
        )
        self.assertEqual(await command.handle(self.app, self.manager_db), 0)
        tables = {
            row["name"]
            for row in await self.db.select(
                "SELECT name FROM sqlite_master WHERE type = :kind",
                {"kind": "table"},
            )
        }
        self.assertTrue({"verifier_families", "verifier_refresh"}.isdisjoint(tables))

    async def testJwtConfigurationBootsFromColdAndCompiledState(self) -> None:
        """Boot JWT from fresh and compiled configuration in separate processes.

        Returns
        -------
        None
            Check both boot paths and the missing-dependency diagnostic.
        """
        root = Path(self._tmp.name) / "bootstrap-jwt"
        root.mkdir()
        script = """
import asyncio
import json
import sys
from pathlib import Path
from orionis import Application
from orionis.auth.contracts import IAuthManager
from orionis.auth.exceptions import AuthConfigurationException
from orionis.auth.jwt.codec import JwtCodec
from orionis.environment.core.dot_env import DotEnv
from orionis.environment.key.key_generator import SecureKeyGenerator

async def main():
    \"\"\"Boot the requested JWT configuration in a fresh interpreter.

    Returns
    -------
    None
        Report the boot result and close the application.
    \"\"\"
    values = json.loads(sys.stdin.read())
    if values["missing_extra"]:
        sys.modules["jwt"] = None
    root = Path.cwd()
    DotEnv(str(root / ".env"))
    app = Application(base_path=root)
    app.compile(path=str(root / "bootstrap-cache"))
    if values["cold"]:
        app.withConfigApp(key=SecureKeyGenerator.generate(), env="testing", debug=False)
        app.withConfigLogging(
            default="stack",
            channels={"stack": {"path": str(root / "test.log"), "level": "ERROR"}},
        )
        app.withConfigAuth(api_guard="jwt", jwt=values["jwt"])
    app.create()
    try:
        try:
            await app.boot()
        except Exception as error:
            if not values["missing_extra"]:
                raise
            while error is not None:
                if (
                    isinstance(error, AuthConfigurationException)
                    and "orionis[jwt]" in str(error)
                ):
                    print("missing-extra")
                    return
                error = error.__cause__ or error.__context__
            raise
        assert not values["missing_extra"]
        assert app.config("auth.api_guard") == "jwt"
        manager = await app.make(IAuthManager)
        assert manager.guard("jwt").name == "jwt"
        codec = await app.make(JwtCodec)
        assert codec.settings.enabled
        assert codec.settings.issuer == values["jwt"]["issuer"]
        settings = app.config("auth.jwt")
        assert not any(isinstance(value, bytes) for value in settings.values())
        print("bootstrap-ok")
    finally:
        await app.aclose()

asyncio.run(main())
"""
        for cold, missing_extra in ((True, False), (False, False), (False, True)):
            with self.subTest(cold=cold, missing_extra=missing_extra):
                worker = await asyncio.create_subprocess_exec(
                    sys.executable,
                    "-B",
                    "-c",
                    script,
                    cwd=root,
                    stdin=asyncio.subprocess.PIPE,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                )
                try:
                    output, error = await asyncio.wait_for(
                        worker.communicate(
                            json.dumps(
                                {
                                    "cold": cold,
                                    "missing_extra": missing_extra,
                                    "jwt": self.app.config("auth.jwt"),
                                },
                            ).encode(),
                        ),
                        45,
                    )
                    self.assertEqual(worker.returncode, 0, error.decode())
                    expected = b"missing-extra" if missing_extra else b"bootstrap-ok"
                    self.assertEqual(output.strip(), expected)
                finally:
                    if worker.returncode is None:
                        worker.kill()
                    await worker.wait()

    async def testBearerCannotIssueAndJwtCannotRevokeAnUnrelatedPat(self) -> None:
        """Preserve the PAT boundary even if credential identifiers collide.

        Returns
        -------
        None
            Check that the preexisting personal access token remains usable.
        """
        pat = await self.tokens.create(self.ada, "existing")
        async with ScopeManager():
            bind_auth_context(
                AuthenticationContext(
                    identity=self.ada,
                    guard="jwt",
                    credential_id=pat.access_token.id,
                    repository=self.permissions,
                ),
            )
            with self.assertRaises(AuthorizationException):
                await self.service.issue(abilities=())
            with self.assertRaises(AuthException):
                await self.auth.revokeCurrentToken()
        self.assertIsNotNone(await self.tokens.findByPlainText(pat.plain_text))

    async def testIssuanceRequiresPermissionAndAnExplicitScopeCatalog(self) -> None:
        """Require an authorized session and configured scopes to issue a pair.

        Returns
        -------
        None
            Check guest, permission and scope failures independently.
        """
        async with ScopeManager():
            with self.assertRaises(AuthenticationException):
                await self.service.issue(abilities=())
            bind_auth_context(
                AuthenticationContext(
                    identity=self.bob,
                    guard="session",
                    repository=self.permissions,
                ),
            )
            with self.assertRaises(AuthorizationException):
                await self.service.issue(abilities=())
        async with ScopeManager():
            bind_auth_context(
                AuthenticationContext(
                    identity=self.ada,
                    guard="session",
                    repository=self.permissions,
                ),
            )
            with self.assertRaises(AuthorizationException):
                await self.service.issue(abilities=("admin",))


class TestJwtHttp(_JwtCase):
    """Exercise route-selected JWT and PAT in both shared kernel adapters."""

    asgi = http_auth.TestAuthHttpIntegration.asgi
    """Send requests through the same ASGI harness used by the session and PAT tests."""

    def setUp(self) -> None:
        """Detach the test runner's scope before opening request scopes.

        Returns
        -------
        None
            Register cleanup to restore the original scope after each HTTP test.
        """
        token = ScopedContext.setCurrentScope(None)
        self.addCleanup(ScopedContext.reset, token)

    async def asyncSetUp(self) -> None:
        """Reuse the suite's isolated HTTP infrastructure with a JWT route.

        Returns
        -------
        None
            Boot the kernel with isolated JWT and personal access token routes.
        """
        await super().asyncSetUp()
        self.auth = AuthManager(
            self.app,
            self.authorizer,
            self.permissions,
            SessionGuard(self.app, self.identities),
            TokenGuard(self.tokens, self.identities),
            self.tokens,
        )
        self.auth.registerGuard(self.guard)
        self.http_app = http_auth._HttpApp(Path(self._tmp.name))
        self.http_app._tree["auth"]["jwt"] = self.app.config("auth.jwt")
        self.addCleanup(Container._instances.pop, type(self.http_app.container), None)
        self.http_app.instance(IAuthManager, self.auth)
        self.http_app.instance(IPermissionRepository, self.permissions)
        responses = http_fixtures._StubDefaultResponses()
        self.catch = http_auth._HttpCatch(responses, self.http_app)
        jwt_route = replace(
            http_auth.route("/jwt", "identity_handler"),
            auth_guard="jwt",
            compiled_middlewares=(AuthenticateJwtMiddleware, http_auth._CanView),
        )
        routes = {
            "GET": {
                "static": {
                    "/jwt": jwt_route,
                    "/api": http_auth.route("/api", "identity_handler"),
                },
                "dynamic": [],
            },
        }
        self.http_app.builds = {
            RouteLoader: http_fixtures._StubRouteLoader(routes, None),
            DefaultResponses: responses,
            HTTPRequestPrinter: http_fixtures._StubRequestPrinter(),
            StartSessionMiddleware: StartSessionMiddleware(
                SessionManager(self.http_app, object()),
                self.catch,
            ),
            ASGIResponseAdapter: ASGIResponseAdapter(),
            RSGIResponseAdapter: RSGIResponseAdapter(),
            AuthenticateJwtMiddleware: AuthenticateJwtMiddleware(
                self.app,
                self.auth,
                self.permissions,
            ),
            AuthenticateTokenMiddleware: AuthenticateTokenMiddleware(
                self.app,
                self.auth,
                self.permissions,
            ),
            http_auth._CanView: http_auth._CanView(self.authorizer),
        }
        self.kernel = KernelHTTP(self.http_app, self.catch)
        await self.kernel.boot()

    async def testJwtAndPatRoutesAreMutuallyExclusive(self) -> None:
        """Select the declared guard before any credential is interpreted.

        Returns
        -------
        None
            Check acceptance on the selected route and rejection on the other.
        """
        pair = await self.issue()
        pat = await self.tokens.create(self.ada, "pat")
        for path, token, expected in (
            ("/jwt", pair.access_token, HTTPStatus.OK),
            ("/api", pat.plain_text, HTTPStatus.OK),
            ("/jwt", pat.plain_text, HTTPStatus.UNAUTHORIZED),
            ("/api", pair.access_token, HTTPStatus.UNAUTHORIZED),
        ):
            with self.subTest(path=path, status=expected):
                status, body, _ = await self.asgi(
                    path,
                    [(b"authorization", f"Bearer {token}".encode())],
                )
                self.assertEqual(status, expected)
                if status == HTTPStatus.OK:
                    self.assertEqual(body["identity"], self.ada.id)

    async def testJwtErrorsHaveBearerChallengesAndNoStore(self) -> None:
        """Return a challenge and cache headers for missing or invalid credentials.

        Returns
        -------
        None
            Check status, challenge and cache headers for each credential case.
        """
        pair = await self.issue()
        value = f"Bearer {pair.access_token}".encode()
        invalid_token_challenge = b'Bearer error="invalid_token"'
        for headers, expected, challenge in (
            ([], 401, b"Bearer"),
            ([(b"authorization", b"Basic ignored")], 401, b"Bearer"),
            ([(b"authorization", b"Bearer\tinvalid")], 401, invalid_token_challenge),
            ([(b"authorization", b"Bearer invalid")], 401, invalid_token_challenge),
            ([(b"authorization", value)] * 2, 400, b'Bearer error="invalid_request"'),
        ):
            with self.subTest(status=expected, challenge=challenge):
                status, _, response_headers = await self.asgi("/jwt", headers)
                self.assertEqual(status, expected)
                self.assertIn((b"www-authenticate", challenge), response_headers)
                self.assertIn(
                    (b"cache-control", b"no-store, private"),
                    response_headers,
                )

    async def testRsgiUsesTheSameJwtProfile(self) -> None:
        """Resolve a signed access token through the RSGI adapter.

        Returns
        -------
        None
            Check the successful response and disposal of its request scope.
        """
        pair = await self.issue()
        scope = http_fixtures._StubRsgiScope("/jwt")
        scope.headers = http_fixtures._StubRsgiHeaders(
            {
                "host": ["orionis.test"],
                "authorization": [f"Bearer {pair.access_token}"],
            },
        )
        protocol = http_auth._RsgiProtocol()
        await self.kernel.handleRSGI(scope, protocol)
        self.assertEqual(protocol.status, 200)
        self.assertTrue(self.auth.guest())
        self.assertTrue(all(not scope.isActive for scope in self.http_app.scopes))

    async def testDisabledJwtRoutesFailKernelStartup(self) -> None:
        """Reject a declared JWT route during startup when JWT is disabled.

        Returns
        -------
        None
            Check that the boot error identifies the disabled JWT setting.
        """
        self.http_app._tree["auth"]["jwt"]["enabled"] = False
        with self.assertRaisesRegex(ValueError, "auth.jwt.enabled"):
            await KernelHTTP(self.http_app, self.catch).boot()

    async def testGlobalJwtDefaultPreservesAnExplicitPatRoute(self) -> None:
        """Honor auth.api_guard while allowing a route to explicitly retain PAT.

        Returns
        -------
        None
            Check both bearer formats after changing the API default.
        """
        self.http_app._tree["auth"]["api_guard"] = "jwt"
        routes = {
            "GET": {
                "static": {
                    "/jwt": replace(
                        http_auth.route("/jwt", "identity_handler"),
                        compiled_middlewares=(
                            AuthenticateJwtMiddleware,
                            http_auth._CanView,
                        ),
                    ),
                    "/api": replace(
                        http_auth.route("/api", "identity_handler"),
                        auth_guard="token",
                    ),
                },
                "dynamic": [],
            },
        }
        self.http_app.builds[RouteLoader] = http_fixtures._StubRouteLoader(routes, None)
        self.kernel = KernelHTTP(self.http_app, self.catch)
        await self.kernel.boot()
        await self.testJwtAndPatRoutesAreMutuallyExclusive()
