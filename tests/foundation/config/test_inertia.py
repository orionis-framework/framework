# ruff: noqa: PT009, PT027
"""Check Inertia configuration independently of route registration."""

from dataclasses import fields
from config.inertia import BootstrapInertia
from orionis.foundation.config.inertia import InertiaConfig
from orionis.foundation.config.options import InertiaOptions
from orionis.foundation.config.startup import Configuration
from orionis.foundation.core_config import get_core_config_mapping
from tests.foundation.config.test_environment import ConfigurationTestCase


class TestInertiaConfig(ConfigurationTestCase):
    """Keep the application template, environment and native configuration aligned."""

    def testOptionsAndDefaults(self) -> None:
        """Expose every typed setting with safe defaults before HTTP activation.

        Returns
        -------
        None
            Verify the Inertia defaults before enabling the page adapter.
        """
        self.environment.values["APP_KEY"] = b"x" * 32
        values = InertiaConfig().toDict()
        self.assertEqual(set(values), set(InertiaOptions.__annotations__))
        self.assertEqual(values, BootstrapInertia().toDict())
        self.assertEqual(values, get_core_config_mapping()["inertia"])
        defaults = Configuration().inertia
        if not isinstance(defaults, InertiaConfig):
            self.fail("Expected typed Inertia defaults.")
        self.assertEqual(values, defaults.toDict())
        self.assertEqual(values["external_origins"], ())
        self.assertIsNone(values["dev_origin"])
        self.assertIsNone(values["root_view"])
        self.assertEqual(values["client_path"], ".")
        self.assertEqual(values["manifest"], "storage/inertia/client/manifest.json")
        self.assertTrue(values["auto_build"])
        self.assertIsNone(values["ssr_url"])
        self.assertFalse(values["devtools"])
        self.assertFalse(values["live"])
        self.assertFalse(values["translations"])
        self.assertEqual(values["translation_groups"], ())

    def testEnvironmentAndRoundTrip(self) -> None:
        """Use the same environment keys in the built-in and editable sections.

        Returns
        -------
        None
            Compare the restored configuration with the environment overrides.
        """
        self.environment.values["APP_KEY"] = b"x" * 32
        expected = {
            "entry": "resources/js/app.tsx",
            "manifest": "build/client/manifest.json",
            "dev_origin": "http://127.0.0.1:5173",
            "root_id": "example",
            "root_view": "layouts.app",
            "version": "release-5",
            "shared": "app.pages.Shared",
            "translations": True,
            "translation_groups": ("ui", "account-settings"),
            "encrypt_history": True,
            "preserve_big_integers": True,
            "external_origins": ("https://example.com",),
            "ssr_url": "http://127.0.0.1:13714",
            "ssr_required": True,
            "live": True,
            "devtools": True,
            "max_page_bytes": 2048,
            "transfer_ttl": 45,
            "client_path": "client",
            "auto_build": False,
        }
        self.assertEqual(set(expected), {f.name for f in fields(InertiaConfig)})
        self.environment.values.update(
            {f"INERTIA_{key.upper()}": value for key, value in expected.items()},
        )
        self.environment.values["INERTIA_EXTERNAL_ORIGINS"] = ["https://example.com"]
        self.environment.values["INERTIA_TRANSLATION_GROUPS"] = [
            "ui",
            "account-settings",
        ]
        self.assertEqual(BootstrapInertia().toDict(), expected)
        self.assertEqual(InertiaConfig().toDict(), expected)
        configured = Configuration(inertia=expected).inertia
        if not isinstance(configured, InertiaConfig):
            self.fail("Expected Inertia settings to be restored as a configuration.")
        self.assertEqual(configured.toDict(), expected)
        self.assertEqual(get_core_config_mapping()["inertia"], expected)

    def testUnsafeOrInconsistentSettings(self) -> None:
        """Reject malformed roots, ambiguous redirects and invalid resource limits.

        Returns
        -------
        None
            Check that invalid roots, redirects and limits fail during configuration.
        """
        for values in (
            {"root_id": "unsafe id"},
            {"root_view": ""},
            {"root_view": False},
            {"ssr_required": True},
            {"max_page_bytes": 0},
            {"transfer_ttl": -1},
            {"transfer_ttl": True},
            {"live": "False"},
            {"translations": "True"},
            {"translations": True, "translation_groups": []},
            {"translation_groups": "ui"},
            {"translation_groups": [""]},
            {"translation_groups": ["ui", "UI"]},
            {"translation_groups": ["ui.json"]},
            {"translation_groups": ["../private"]},
            {"translation_groups": ["private\\ui"]},
            {"translation_groups": ["*"]},
            {"translation_groups": ["__proto__"]},
            {"translation_groups": ["constructor"]},
            {"translation_groups": [True]},
            {"external_origins": ["http://example.com"]},
            {"external_origins": ["https://example.com:0"]},
            {"external_origins": ["https://*.example.com"]},
            {"external_origins": ["https://user@example.com"]},
            {"external_origins": ["https://example.com/path"]},
        ):
            with (
                self.subTest(values=values),
                self.assertRaises((TypeError, ValueError)),
            ):
                InertiaConfig(**values)

    def testCustomSettingsSurviveDiscovery(self) -> None:
        """Preserve older plugin options when no native page adapter is enabled.

        Returns
        -------
        None
            Verify that discovery retains the existing plugin settings.
        """
        self.environment.values["APP_KEY"] = b"x" * 32
        sections = get_core_config_mapping({"inertia": {"root_template": "legacy"}})
        self.assertEqual(sections["inertia"]["root_template"], "legacy")
