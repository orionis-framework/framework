# ruff: noqa: PT009, PT027
# Use the configuration suite's native TestCase assertions and isolated environment.
"""Check the configuration shared by API metadata and the stock template."""

from dataclasses import asdict
from config.openapi import BootstrapOpenAPI
from orionis.foundation.config.openapi import Contact, Info, License, OpenAPIConfig
from orionis.foundation.config.startup import Configuration
from orionis.foundation.core_config import get_core_config_mapping
from tests.foundation.config.test_environment import ConfigurationTestCase


class TestOpenAPIConfig(ConfigurationTestCase):
    """Verify metadata reconstruction and public-field validation."""

    def testDefaultsLeaveApplicationMetadataUnset(self) -> None:
        """Keep the application identity out of both OpenAPI configuration layers.

        Returns
        -------
        None
            Check that OpenAPI leaves the title and version to the application.
        """
        self.environment.values["APP_KEY"] = b"x" * 32
        expected = {"spec_version": "3.2.1", "info": asdict(Info())}
        self.assertNotIn("title", expected["info"])
        self.assertNotIn("version", expected["info"])
        self.assertTrue(all(value is None for value in expected["info"].values()))
        self.assertEqual(OpenAPIConfig().toDict(), expected)
        self.assertEqual(BootstrapOpenAPI().toDict(), expected)
        self.assertEqual(get_core_config_mapping()["openapi"], expected)

    def testStartupReconstructsNestedMetadata(self) -> None:
        """Round-trip complete metadata through the registry and startup entity.

        Returns
        -------
        None
            Compare the restored contact and license with the original metadata.
        """
        self.environment.values["APP_KEY"] = b"x" * 32
        info = Info(
            summary="Servicios de gestión documental.",
            description="API REST para la administración y consulta\nde documentos.",
            terms_of_service="https://ejemplo.com/terminos",
            contact=Contact(
                name="Equipo de Desarrollo",
                url="https://ejemplo.com/soporte",
                email="soporte+api@ejemplo.com",
            ),
            license=License(name="MIT", identifier="MIT"),
        )
        original = BootstrapOpenAPI(spec_version="3.1.0", info=info)
        section = get_core_config_mapping({"openapi": original.toDict()})["openapi"]
        self.assertEqual(section, asdict(original))
        restored = Configuration(openapi=section).openapi
        self.assertEqual(restored.spec_version, "3.1.0")
        self.assertEqual(restored.info, info)
        section["info"]["contact"]["name"] = "Support"
        self.assertEqual(restored.info.contact.name, "Equipo de Desarrollo")

    def testEnvironmentDefaultsInBothConfigurationLayers(self) -> None:
        """Resolve every optional field at startup with or without a template.

        Returns
        -------
        None
            Check environment resolution with and without a project template.
        """
        self.environment.values.update(
            OPENAPI_SPEC_VERSION="3.1.0",
            OPENAPI_SUMMARY="Public API",
            OPENAPI_DESCRIPTION="First line\nSecond line",
            OPENAPI_TERMS_OF_SERVICE="https://example.com/terms",
            OPENAPI_CONTACT_NAME="Support",
            OPENAPI_CONTACT_URL="https://example.com/contact",
            OPENAPI_CONTACT_EMAIL="api@example.com",
            OPENAPI_LICENSE_NAME="MIT",
            OPENAPI_LICENSE_IDENTIFIER="MIT",
        )
        expected = Info(
            summary="Public API",
            description="First line\nSecond line",
            terms_of_service="https://example.com/terms",
            contact=Contact(
                name="Support",
                url="https://example.com/contact",
                email="api@example.com",
            ),
            license=License(name="MIT", identifier="MIT"),
        )
        for entity in (OpenAPIConfig, BootstrapOpenAPI):
            with self.subTest(entity=entity.__name__):
                options = entity()
                self.assertEqual(options.spec_version, "3.1.0")
                self.assertEqual(options.info, expected)
        self.environment.values.pop("OPENAPI_LICENSE_IDENTIFIER")
        self.environment.values["OPENAPI_LICENSE_URL"] = "https://example.com/license"
        for entity in (OpenAPIConfig, BootstrapOpenAPI):
            self.assertEqual(entity().info.license.url, "https://example.com/license")
        self.environment.values.pop("OPENAPI_LICENSE_NAME")
        for entity in (OpenAPIConfig, BootstrapOpenAPI):
            with self.assertRaisesRegex(ValueError, "OPENAPI_LICENSE_NAME"):
                entity()

    def testMalformedConfigurationFailsEarly(self) -> None:
        """Reject unsupported revisions, malformed metadata and unknown info keys.

        Returns
        -------
        None
            Verify that configuration rejects each unsupported metadata entry.
        """
        for options in (
            {"spec_version": "3.0.0"},
            {"spec_version": "1.0.0"},
            {"spec_version": 3.1},
            {"info": None},
            {"info": {"version": "9.0.0"}},
            {"info": {"title": "Other application"}},
            {"info": {"summary": True}},
            {"info": {"description": ""}},
            {"info": {"contact": []}},
            {"info": {"contact": {"name": "\n"}}},
            {"info": {"license": {"identifier": "MIT"}}},
            {"info": {"license": {"name": " "}}},
            {"info": {"license": {"name": "MIT", "identifier": ""}}},
            {"info": {"unknown": "ignored"}},
        ):
            with (
                self.subTest(options=options),
                self.assertRaises((TypeError, ValueError)),
            ):
                OpenAPIConfig(**options)

    def testLicenseReferencesAreMutuallyExclusive(self) -> None:
        """Allow a link instead of an identifier and reject both together.

        Returns
        -------
        None
            Check that the license accepts only one reference.
        """
        link = "https://example.org/license#terms"
        info = Info(license={"name": "Example", "url": link})
        self.assertEqual(info.license, License(name="Example", url=link))
        with self.assertRaisesRegex(ValueError, "license.identifier"):
            License(name="MIT", identifier="MIT", url=link)

    def testLinksRequireAnUnambiguousHttpDestination(self) -> None:
        """Reject user information, unsupported schemes and malformed destinations.

        Returns
        -------
        None
            Verify that valid HTTP links survive destination validation.
        """
        for url in (
            "javascript:alert(1)",
            "//example.com/tos",
            "/relative",
            "https://user:pass@example.com",
            "https://@example.com",
            "https://example.com:99999",
            "https://example.com\\@invalid",
            "https://example.com/\nname",
            "https://example.com/invalid path",
            "https://example.com/%zz",
        ):
            with self.subTest(url=url):
                with self.assertRaises(ValueError):
                    Info(terms_of_service=url)
                with self.assertRaises(ValueError):
                    Contact(url=url)
                with self.assertRaises(ValueError):
                    License(name="Example", url=url)
        url = "http://[::1]:8000/help?lang=es#support"
        self.assertEqual(Contact(url=url).url, url)

    def testContactAcceptsOnlyOnePublicMailbox(self) -> None:
        """Reject mailto parameters, header injection and invalid mailbox syntax.

        Returns
        -------
        None
            Check that invalid contact addresses are rejected.
        """
        for email in (
            "no-address",
            "one@example.com, two@example.com",
            "one@example.com\r\nBcc:two@example.com",
            "one@example.com?bcc=two@example.com",
            "one%0d%0abcc@example.com",
            "one..two@example.com",
            "one@-bad.example",
            "x" * 65 + "@example.org",
        ):
            with self.subTest(email=email), self.assertRaises(ValueError):
                Contact(email=email)
