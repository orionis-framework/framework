# ruff: noqa: PT009, PT027, S603
# Use native TestCase assertions and an isolated interpreter for bootstrap.
"""Verify JWT environment configuration through the application bootstrap."""

import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from config.auth import BootstrapAppAuth
from orionis.foundation.config.auth import Auth, Jwt
from orionis.test import TestCase

_BOOTSTRAP = """
import json
import sys
from pathlib import Path
from orionis import Application
from orionis.environment.core.dot_env import DotEnv
from orionis.environment.key.key_generator import SecureKeyGenerator

root = Path.cwd()
DotEnv(str(root / ".env"))
app = Application(base_path=root)
app.compile(path=str(root / "bootstrap-cache"))
app.withConfigApp(env="testing", key=SecureKeyGenerator.generate(), debug=False)
overrides = json.load(sys.stdin)
if overrides:
    app.withConfigAuth(**overrides)
app.create()
print(json.dumps(app.config("auth")))
"""
"""Load the selected project's authentication section in a fresh interpreter."""


def _profile(directory: Path) -> dict[str, object]:
    """Build distinct non-default values for each environment setting.

    Parameters
    ----------
    directory : pathlib.Path
        Base path for the signing and verification key references.

    Returns
    -------
    dict[str, object]
        Expected serialized JWT settings, including all sixteen fields.
    """
    return {
        "enabled": True,
        "issuer": "https://issuer.example.invalid",
        "audience": "https://resource.example.invalid",
        "client_id": "first-party",
        "algorithm": "RS256",
        "public_keys": {"primary": (directory / "public.pem").as_posix()},
        "private_key": (directory / "private.pem").as_posix(),
        "active_kid": "primary",
        "access_ttl": 127,
        "leeway": 0,
        "refresh_ttl": 7200,
        "refresh_idle_ttl": 1800,
        "allowed_scopes": ["orders.read", "orders.write"],
        "connection": "identity",
        "families_table": "auth.families",
        "refresh_table": "auth.renewals",
    }


def _environment(profile: dict[str, object]) -> dict[str, str]:
    """Encode the profile as values a process or dotenv file can supply.

    Parameters
    ----------
    profile : dict[str, object]
        JWT settings keyed by their public configuration names.

    Returns
    -------
    dict[str, str]
        Environment keys with raw strings, numbers, booleans and JSON containers.
    """
    return {
        f"AUTH_JWT_{name.upper()}": (
            value if isinstance(value, str) else json.dumps(value)
        )
        for name, value in profile.items()
    }


class TestJwtEnvironment(TestCase):
    """Exercise core defaults, the editable template and compiled configuration."""

    def setUp(self) -> None:
        """Isolate each configuration profile from ambient authentication settings.

        Returns
        -------
        None
            Restore the original process environment during test cleanup.
        """
        super().setUp()
        self.enterContext(patch.dict(os.environ))
        for name in tuple(os.environ):
            if name.startswith("AUTH_") or name == "PYTHON_DOTENV_DISABLED":
                del os.environ[name]

    def _load(
        self,
        directory: Path,
        variables: dict[str, str],
        **overrides: object,
    ) -> dict[str, object]:
        """Load the temporary project with the selected environment and overrides.

        Parameters
        ----------
        directory : pathlib.Path
            Project directory that owns the dotenv file and compiled snapshot.
        variables : dict[str, str]
            Process environment supplied before Orionis opens the dotenv file.
        **overrides : object
            Keyword arguments passed to the application's authentication configuration.

        Returns
        -------
        dict[str, object]
            Serialized authentication configuration from the child interpreter.
        """
        result = subprocess.run(
            [sys.executable, "-B", "-c", _BOOTSTRAP],
            cwd=directory,
            env={
                **os.environ,
                **variables,
                "PYTHONPATH": str(Path(__file__).resolve().parents[3]),
            },
            input=json.dumps(overrides),
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=45,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def testDefaultsMatchAcrossCoreTemplateAndSnapshot(self) -> None:
        """Match every default across construction, restoration and bootstrap.

        Returns
        -------
        None
            Compare the complete JWT profile with no configured overrides.
        """
        expected = Jwt()
        self.assertEqual(Jwt.fromConfig(None), expected)
        self.assertEqual(BootstrapAppAuth().jwt, expected)
        root = Path(self.enterContext(TemporaryDirectory()))
        loaded = self._load(root, {})
        self.assertEqual(loaded["jwt"], json.loads(json.dumps(expected.toDict())))

    def testCoreLoadsProcessSettingsAndRestoresTheCompiledProfile(self) -> None:
        """Read all JWT fields during cold bootstrap and reuse their snapshot.

        Returns
        -------
        None
            Verify API and session guard selection and preserve the compiled values.
        """
        root = Path(self.enterContext(TemporaryDirectory()))
        expected = _profile(root)
        variables = {**_environment(expected), "AUTH_API_GUARD": "jwt"}
        cold = self._load(root, variables)
        self.assertEqual(cold["jwt"], expected)
        self.assertEqual(cold["api_guard"], "jwt")
        self.assertEqual(cold["default"], "session")
        warm = self._load(root, {"AUTH_JWT_ACCESS_TTL": "int:invalid"})
        self.assertEqual(warm, cold)

    def testStockTemplateLoadsDotenvAheadOfProgrammaticOverrides(self) -> None:
        """Load every JWT field from dotenv through the stock configuration file.

        Returns
        -------
        None
            Prefer discovered settings and preserve the default API token guard.
        """
        root = Path(self.enterContext(TemporaryDirectory()))
        config = root / "config"
        config.mkdir()
        stock = Path(__file__).resolve().parents[3] / "config" / "auth.py"
        (config / "auth.py").write_bytes(stock.read_bytes())
        (config / "__init__.py").touch()
        expected = _profile(root)
        values = _environment(expected)
        (root / ".env").write_text(
            "".join(f"{key}={value}\n" for key, value in values.items()),
            encoding="utf-8",
        )
        resolved = self._load(
            root,
            {"AUTH_JWT_CLIENT_ID": "process-value"},
            jwt={"issuer": "https://programmatic.example.invalid"},
        )
        self.assertEqual(resolved["jwt"], expected)
        self.assertEqual(resolved["api_guard"], "token")

    def testProgrammaticOverrideSkipsTheCorrespondingEnvironmentRead(self) -> None:
        """Apply explicit JWT fields ahead of environment defaults in the core.

        Returns
        -------
        None
            Override a malformed environment value and inherit the remaining fields.
        """
        root = Path(self.enterContext(TemporaryDirectory()))
        expected = _profile(root)
        variables = {**_environment(expected), "AUTH_JWT_ACCESS_TTL": "int:invalid"}
        resolved = self._load(root, variables, jwt={"enabled": False, "access_ttl": 71})
        self.assertEqual(
            resolved["jwt"],
            {**expected, "enabled": False, "access_ttl": 71},
        )
        self.assertEqual(resolved["api_guard"], "token")

    def testCoreAndStockRejectInvalidEnvironmentValues(self) -> None:
        """Reject invalid environment values at configuration construction.

        Returns
        -------
        None
            Verify the same typing and guard constraints through both factories.
        """
        for name, value in (
            ("AUTH_JWT_ENABLED", "str:false"),
            ("AUTH_JWT_ACCESS_TTL", "int:invalid"),
            ("AUTH_JWT_PUBLIC_KEYS", '["not-a-key-map"]'),
            ("AUTH_JWT_ALLOWED_SCOPES", "reports.read,reports.write"),
            ("AUTH_API_GUARD", "jwt"),
        ):
            with self.subTest(key=name), patch.dict(os.environ, {name: value}):
                for factory in (Auth, BootstrapAppAuth):
                    with (
                        self.subTest(factory=factory.__name__),
                        self.assertRaises((TypeError, ValueError)),
                    ):
                        factory()

    def testRuntimeRestorationIgnoresAmbientJwtValues(self) -> None:
        """Restore absent and partial JWT settings independently of the environment.

        Returns
        -------
        None
            Keep an absent snapshot disabled and restore explicit partial fields.
        """
        with patch.dict(
            os.environ,
            {
                "AUTH_JWT_ENABLED": "true",
                "AUTH_JWT_LEEWAY": "int:invalid",
            },
        ):
            self.assertFalse(Jwt.fromConfig(None).enabled)
            restored = Jwt.fromConfig({"access_ttl": 71})
            self.assertFalse(restored.enabled)
            self.assertEqual(restored.access_ttl, 71)
