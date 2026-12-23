# ruff: noqa: PT009, PT027
# Keep native TestCase assertions and their diagnostic messages.
"""Verify Vite configuration independently of the view and page services."""

from dataclasses import fields
from pathlib import Path
from unittest.mock import patch
from config.vite import BootstrapVite
from orionis.foundation.config.options import ViteOptions
from orionis.foundation.config.startup import Configuration
from orionis.foundation.config.vite import ViteConfig
from orionis.foundation.core_config import get_core_config_mapping
from tests.foundation.config.test_environment import ConfigurationTestCase


class TestViteConfig(ConfigurationTestCase):
    """Keep framework defaults and the editable Vite template consistent."""

    def testDefaults(self) -> None:
        """
        Expose the same validated defaults through each configuration path.

        Returns
        -------
        None
            Compare the options, metadata, registry and application template.
        """
        self.environment.values["APP_KEY"] = b"x" * 32
        defaults = {
            "build_directory": "build",
            "hot_file": "storage/framework/vite.hot",
            "manifest_filename": ".vite/manifest.json",
            "dev_origin": None,
        }
        self.assertEqual(ViteConfig().toDict(), defaults)
        self.assertEqual(BootstrapVite().toDict(), defaults)
        self.assertEqual(get_core_config_mapping()["vite"], defaults)
        self.assertEqual(Configuration().vite.toDict(), defaults)
        self.assertEqual(set(defaults), set(ViteOptions.__annotations__))
        self.assertEqual(
            {item.name: item.metadata["default"] for item in fields(ViteConfig)},
            defaults,
        )

    def testEnvironmentAndOverrides(self) -> None:
        """
        Read server-only settings when the configuration is constructed.

        Returns
        -------
        None
            Preserve project overrides and ignore public client variables.
        """
        self.environment.values.update(
            APP_KEY=b"x" * 32,
            VITE_BUILD_DIRECTORY="public-variable",
        )
        self.assertEqual(ViteConfig().build_directory, "build")
        expected = {
            "build_directory": "nested/frontend",
            "hot_file": "storage/dev/server.hot",
            "manifest_filename": "metadata/assets.json",
            "dev_origin": "https://vite.example.test:5173",
        }
        self.environment.values.update(
            {f"ORIONIS_VITE_{key.upper()}": value for key, value in expected.items()},
        )
        self.assertEqual(ViteConfig().toDict(), expected)
        self.assertEqual(BootstrapVite().toDict(), expected)
        self.assertEqual(get_core_config_mapping()["vite"], expected)
        self.assertEqual(Configuration(vite=expected).vite.toDict(), expected)
        self.assertIsNone(ViteConfig(dev_origin=None).dev_origin)
        marker = str(Path.cwd() / "storage" / "custom.hot")
        self.assertEqual(ViteConfig(hot_file=marker).hot_file, marker)

    def testResolvedConfigurationSkipsEnvironment(self) -> None:
        """
        Restore a fully resolved application section without reading the environment.

        Returns
        -------
        None
            Preserve configured paths and the explicit absence of a proxy origin.
        """
        self.environment.values.update(
            APP_KEY=b"x" * 32,
            ORIONIS_VITE_HOT_FILE="storage/dev/vite.hot",
        )
        values = get_core_config_mapping()["vite"]
        with patch("orionis.foundation.config.vite.entities.vite.Env") as env:
            self.assertEqual(ViteConfig(**values).toDict(), values)
        env.get.assert_not_called()

    def testRejectAmbiguousPaths(self) -> None:
        """
        Reject traversal, unnamed markers and malformed build paths.

        Returns
        -------
        None
            Check paths before they reach Vite or the filesystem.
        """
        for name in ("build_directory", "manifest_filename", "hot_file"):
            for invalid in ("", "..", "../file", "a/../b", "a/", "a\x00b", False):
                with (
                    self.subTest(name=name, invalid=invalid),
                    self.assertRaises((ValueError, TypeError)),
                ):
                    ViteConfig(**{name: invalid})
        for name in ("build_directory", "manifest_filename"):
            for invalid in ("/absolute", "a//b", "./a", "x\\y", "a?b", "b%2fc", "C:/a"):
                with (
                    self.subTest(name=name, invalid=invalid),
                    self.assertRaises(ValueError),
                ):
                    ViteConfig(**{name: invalid})

    def testValidateDevelopmentOrigin(self) -> None:
        """
        Trust only an explicit HTTP origin for a development proxy.

        Returns
        -------
        None
            Reject ambiguous authorities, credentials and URL components.
        """
        for origin in ("https://assets.test", "http://[::1]:5173"):
            self.assertEqual(ViteConfig(dev_origin=origin).dev_origin, origin)
        for invalid in (
            "",
            " ",
            "ws://vite.test",
            "https://",
            "https://user@host.test",
            "http://test:0",
            "https://test:65536",
            "http://test:",
            "https://test/",
            "https://test/path",
            "https://test?",
            "https://test#x",
            "https://test *",
            "https://*.test",
            "https://bad\ntest",
            "https://%2F",
            "http://[::1]trailing:5173",
            "http://example.test\\bad",
            False,
        ):
            with (
                self.subTest(invalid=invalid),
                self.assertRaises((TypeError, ValueError)),
            ):
                ViteConfig(dev_origin=invalid)
