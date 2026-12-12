# ruff: noqa: PT009, PT027
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
"""Exercise mail configuration."""

from dataclasses import FrozenInstanceError, asdict
from config.mail import BootstrapMail
from orionis.foundation.config.mail.entities.file import File
from orionis.foundation.config.mail.entities.from_address import FromAddress
from orionis.foundation.config.mail.entities.mail import Mail
from orionis.foundation.config.mail.entities.mailers import Mailers
from orionis.foundation.config.mail.entities.smtp import Smtp
from orionis.test import TestCase


class TestMailConfiguration(TestCase):
    """Test mail configuration."""

    def testNamedMailerSurvivesSerialization(self) -> None:
        """Preserve named mailers through the central configuration entity.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        original = {
            "archive": {"driver": "file", "path": "storage/mail/archive"},
        }
        config = Mail(default="archive", mailers=original)
        self.assertEqual(asdict(config)["mailers"], original)
        self.assertIsNot(config.mailers, original)

    def testBootstrapKeepsFrozenDataclassContract(self) -> None:
        """Keep the existing bootstrap and conventional entities usable.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        config = BootstrapMail(
            default="file",
            mailers=Mailers(
                smtp=Smtp(host="", username="", password=""),
                file=File(path="storage/mail"),
            ),
        )
        self.assertEqual(config.toDict()["mailers"]["file"]["path"], "storage/mail")
        with self.assertRaises(FrozenInstanceError):
            config.default = "smtp"

    def testGlobalSenderAcceptsEntitiesAndDictionariesOnly(self) -> None:
        """Expose a serializable global sender and reject other shapes.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        config = Mail(
            from_address=FromAddress(address="no-reply@example.com", name="App"),
        )
        self.assertEqual(
            config.toDict()["from_address"],
            {"address": "no-reply@example.com", "name": "App"},
        )
        self.assertEqual(
            Mail(from_address={"address": "a@b.co"}).from_address,
            {"address": "a@b.co"},
        )
        with self.assertRaises(TypeError):
            Mail(from_address="no-reply@example.com")
        with self.assertRaises(TypeError):
            FromAddress(address=None)
