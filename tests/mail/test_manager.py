# ruff: noqa: PT009, PT027
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
"""Exercise ``orionis.mail.manager``."""

import asyncio
from email import policy
from email.parser import BytesParser
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING, cast
from orionis.foundation.config.mail.entities.file import File
from orionis.foundation.config.mail.entities.from_address import FromAddress
from orionis.foundation.config.mail.entities.mail import Mail as MailConfig
from orionis.foundation.config.mail.entities.mailers import Mailers
from orionis.foundation.config.mail.entities.smtp import Smtp
from orionis.mail.composer import MailComposer
from orionis.mail.entities.content import Content
from orionis.mail.exceptions import MailCompositionException, MailConfigurationException
from orionis.mail.manager import MailManager
from orionis.test import TestCase
from orionis.view.engine import Jinja2Engine
from orionis.view.environment import ViewEnvironment
from tests.mail.test_composer import (
    MailApplication,
    MemoryStorage,
    RecordingFactory,
    RecordingTransport,
    create_mail_views,
)

if TYPE_CHECKING:
    from orionis.foundation.contracts.application import IApplication
    from orionis.storage.contracts.manager import IStorageManager


class TestMailManager(TestCase):
    """Test ``MailManager``."""

    def setUp(self) -> None:
        """Construct a manager with real views and memory-backed storage.

        Returns
        -------
        None
            Prepare the fixture for each test.
        """
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        create_mail_views(self.root)
        self.settings = {
            "default": "archive",
            "mailers": {
                "archive": {"driver": "file", "path": "stored"},
                "file": {"path": "default-file"},
                "smtp": {"host": "", "username": "", "password": ""},
            },
        }
        self.app = MailApplication(self.root, self.settings)
        self.storage = MemoryStorage()
        view = Jinja2Engine(ViewEnvironment(cast("IApplication", self.app)))
        composer = MailComposer(view, cast("IStorageManager", self.storage))
        self.manager = MailManager(cast("IApplication", self.app), composer)
        self.base = self.manager.fromAddress("sender@example.com").to("ana@example.com")

    async def testNamedDefaultAndExplicitFileMailerStoreRealMime(self) -> None:
        """Resolve the default and an explicit mailer by configuration name.

        Validates that an unused empty SMTP entry blocks nothing.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        result = await self.base.subject("Notice").raw("Hello")
        explicit = await self.base.mailer("file").html("<p>Hello</p>")

        self.assertEqual(
            (result.mailer, result.driver, result.status),
            ("archive", "file", "stored"),
        )
        self.assertEqual(result.file_path.parent, self.root / "stored")
        self.assertEqual(explicit.file_path.parent, self.root / "default-file")

        parsed = BytesParser(policy=policy.default).parsebytes(
            result.file_path.read_bytes(),
        )
        self.assertEqual(parsed["Subject"], "Notice")
        self.assertEqual(parsed["Message-ID"], result.message_id)
        self.assertEqual(result.accepted_recipients, ())
        self.assertEqual(dict(result.rejected_recipients), {})
        self.assertNotIn("driver", self.settings["mailers"]["file"])

    async def testConventionalEntitiesRemainUsable(self) -> None:
        """Consume the frozen configuration entities without rebuilding them.

        Validates backwards compatibility with the shipped bootstrap.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        self.app.mail_config = MailConfig(
            default="file",
            mailers=Mailers(
                smtp=Smtp(host="", username="", password=""),
                file=File(path="entity"),
            ),
        )
        result = await self.base.raw("")
        self.assertEqual(result.file_path.parent, self.root / "entity")

    async def testRealExtensionUsesConfigFactoryAndContainer(self) -> None:
        """Register a custom driver and send through its normal resolution.

        Validates that the factory receives a detached configuration.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        self.settings["mailers"]["archive"] = {"driver": "recording", "options": [1, 2]}
        factory = RecordingFactory()
        self.manager.extend("recording", factory)

        result = await self.base.send(Content(text="record me"))

        self.assertEqual(result.driver, "recording")
        self.assertEqual(self.app.resolved, [RecordingTransport])
        self.assertEqual(factory.configs[0]["options"], (1, 2))
        self.assertEqual(factory.configs[0]["driver"], "recording")
        with self.assertRaises(TypeError):
            factory.configs[0]["driver"] = "changed"
        self.assertEqual(len(factory.transports[0].messages), 1)

    def testExtensionRejectsDuplicatesAndInvalidRegistrations(self) -> None:
        """Reject duplicate drivers and malformed registrations.

        Validates that a built-in driver is never silently replaced.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        factory = RecordingFactory()
        self.manager.extend("recording", factory)

        for driver in ("recording", "file", "smtp", "", "   ", None, 7):
            with self.assertRaises(MailConfigurationException):
                self.manager.extend(driver, factory)
        with self.assertRaises(MailConfigurationException):
            self.manager.extend("other", "not-callable")

    async def testUnknownNamesAndDriversFailWithoutFallback(self) -> None:
        """Report unknown mailers and drivers instead of falling back.

        Validates that a driver may be registered before its first use.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        with self.assertRaises(MailConfigurationException):
            await self.base.mailer("missing").raw("text")

        self.settings["mailers"]["archive"] = {"driver": "late"}
        with self.assertRaises(MailConfigurationException):
            await self.base.raw("text")

        self.manager.extend("late", RecordingFactory())
        result = await self.base.raw("text")
        self.assertEqual(result.driver, "late")
        self.assertFalse((self.root / "stored").exists())

    async def testInvalidSelectedConfigurationNeverFallsBack(self) -> None:
        """Validate the section, default, and selected entry only on send.

        Validates that each malformed shape produces a clear failure.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        cases = (
            None,
            {},
            {"default": 1, "mailers": {}},
            {"default": "x", "mailers": {"x": {"path": "out"}}},
            {"default": "x", "mailers": {"x": {"driver": False}}},
            {"default": "x", "mailers": {"x": None}},
        )
        for config in cases:
            self.app.mail_config = config
            pending = self.manager.fromAddress("a@b").to("b@c")
            with self.assertRaises(MailConfigurationException):
                await pending.raw("text")
        self.assertFalse((self.root / "stored").exists())

    async def testInvalidFactoryResultsAreRejected(self) -> None:
        """Reject a factory that does not return the transport contract.

        Validates that only IMailTransport instances are used.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """

        def invalid_factory(_app: object, _config: object) -> None:
            """Return a result with an unsupported type.

            Parameters
            ----------
            _app : object
                Application supplied to the invalid transport factory.
            _config : object
                Transport configuration supplied by the mail manager.

            Returns
            -------
            None
                No return value.
            """
            return

        self.settings["mailers"]["archive"] = {"driver": "invalid"}
        self.manager.extend("invalid", invalid_factory)

        with self.assertRaises(MailConfigurationException):
            await self.base.raw("text")

    async def testPreparationFailuresNeverCreateFinalFiles(self) -> None:
        """Stop publication when a view or final envelope is invalid.

        Validates that transports run only after successful preparation.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        with self.assertRaises(MailCompositionException):
            await self.base.send("missing")
        with self.assertRaises(MailCompositionException):
            await self.manager.to("a@b").raw("missing sender")
        self.assertFalse((self.root / "stored").exists())

    async def testConcurrentFileSendsHaveIndependentMimeAndUniqueNames(self) -> None:
        """Publish unique complete files without mixing operation state.

        Validates that the shared manager caches nothing per operation.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        base = self.manager.fromAddress("sender@example.com").subject("Notice")
        results = await asyncio.gather(
            *(
                base.to(f"user{index}@example.com").raw(f"body {index}")
                for index in range(20)
            ),
        )

        self.assertEqual(len({result.file_path for result in results}), 20)
        self.assertEqual(list((self.root / "stored").glob("*.tmp")), [])
        for index, result in enumerate(results):
            parsed = BytesParser(policy=policy.default).parsebytes(
                result.file_path.read_bytes(),
            )
            self.assertEqual(str(parsed["To"]), f"user{index}@example.com")
            self.assertEqual(parsed.get_content().strip(), f"body {index}")

    async def testGlobalSenderAppliesOnlyWhenNoneIsDeclared(self) -> None:
        """Apply the configured sender without overriding an explicit one.

        Validates the Laravel-style global from section for both shapes.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        self.settings["from_address"] = {
            "address": "no-reply@example.com",
            "name": "Example App",
        }

        implicit = await self.manager.to("ana@example.com").raw("global")
        explicit = await self.base.raw("explicit")

        self.assertEqual(
            self._senderOf(implicit.file_path),
            "Example App <no-reply@example.com>",
        )
        self.assertEqual(self._senderOf(explicit.file_path), "sender@example.com")

    async def testGlobalSenderEntityIsReadAndBlankKeepsItMandatory(self) -> None:
        """Read the configuration entity and ignore a blank global mailbox.

        Validates that an unset sender still fails before any transport runs.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        self.app.mail_config = MailConfig(
            default="file",
            from_address=FromAddress(address="ops@example.com", name=""),
            mailers=Mailers(file=File(path="entity")),
        )
        result = await self.manager.to("ana@example.com").raw("entity")
        self.assertEqual(self._senderOf(result.file_path), "ops@example.com")

        self.settings["from_address"] = {"address": "   ", "name": ""}
        self.app.mail_config = self.settings
        with self.assertRaises(MailCompositionException):
            await self.manager.to("ana@example.com").raw("blank")

    def _senderOf(self, path: Path) -> str:
        """Return the From header of a stored message.

        Parameters
        ----------
        path : Path
            Path to the stored message whose sender is inspected.

        Returns
        -------
        str
            The parsed sender header from the stored MIME message.
        """
        parsed = BytesParser(policy=policy.default).parsebytes(path.read_bytes())
        return str(parsed["From"])
