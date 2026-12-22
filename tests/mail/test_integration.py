# ruff: noqa: PLR2004, PT009, SLF001
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
"""Exercise mail application integration."""

import asyncio
import json
import os
import smtplib
import subprocess
import sys
from email import policy
from email.parser import BytesParser
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING
from orionis import Application
from orionis.container.providers import ServiceProvider
from orionis.http import HttpResponse, response
from orionis.http.base import BaseController
from orionis.http.responses import Response
from orionis.mail import (
    Address,
    Attachment,
    Content,
    Envelope,
    Mailable,
    MailResult,
    Message,
    PendingMail,
)
from orionis.mail.contracts.manager import IMailManager
from orionis.mail.contracts.transport import IMailTransport
from orionis.mail.enums.status import MailStatus
from orionis.storage.contracts.manager import IStorageManager
from orionis.support.facades.mail import Mail
from orionis.test import TestCase
from tests.mail.test_composer import create_mail_views

if TYPE_CHECKING:
    from collections.abc import Mapping
    from orionis.foundation.contracts.application import IApplication
    from orionis.mail.entities.prepared import PreparedMail

_PDF = b"%PDF-1.4\nMail integration fixture\n%%EOF\n"


class WelcomeMail(Mailable):
    """Implement ``Mailable`` with ``envelope`` and ``content``."""

    __slots__ = ("name",)

    def __init__(self, name: str) -> None:
        """Initialize ``name``.

        Parameters
        ----------
        name : str
            Recipient name used in the welcome message.

        Returns
        -------
        None
            Initialize ``name`` on the instance.
        """
        self.name = name

    def envelope(self) -> Envelope:
        """Declare the example sender and subject.

        Returns
        -------
        Envelope
            A welcome envelope using the example application's sender identity.
        """
        return Envelope(
            from_address=Address("no-reply@example.com", "Example App"),
            subject="Welcome",
        )

    def content(self) -> Content:
        """Declare the example view and plain-text alternative.

        Returns
        -------
        Content
            The welcome template, recipient data, and personalized plain-text
            alternative.
        """
        return Content(
            view="emails.welcome",
            data={"name": self.name},
            text=f"Hello, {self.name}. Welcome to our application.",
        )

    def attachments(self) -> list[Attachment]:
        """Declare a guide resolved from the actual configured storage disk.

        Returns
        -------
        list[Attachment]
            A single PDF attachment resolved from the local disk's guide document.
        """
        return [
            Attachment.fromStorage(
                "documents/guide.pdf",
                disk="local",
                name="guide.pdf",
                mime_type="application/pdf",
            ),
        ]


class CompleteWelcomeMail(WelcomeMail):
    """Implement ``WelcomeMail`` with ``envelope``."""

    __slots__ = ()

    def envelope(self) -> Envelope:
        """Declare a self-contained envelope accepted by Mail.send(mailable).

        Returns
        -------
        Envelope
            A complete envelope addressed to Ana with sender and subject already set.
        """
        return Envelope(
            from_address="no-reply@example.com",
            subject="Complete",
            to="ana@example.com",
        )


async def send_welcome() -> MailResult:
    """Execute the reusable Mailable acceptance example.

    Returns
    -------
    MailResult
        The file mailer's result for Ana's reusable welcome message.
    """
    return (
        await Mail.mailer("file")
        .to(Address("ana@example.com", "Ana"))
        .send(
            WelcomeMail("Ana"),
        )
    )


def configure_welcome(message: Message) -> None:
    """Configure the direct controller example with every envelope field.

    Parameters
    ----------
    message : Message
        Message builder receiving the welcome envelope fields.

    Returns
    -------
    None
        No return value.
    """
    message.fromAddress("no-reply@example.com", "Example App")
    message.to("ana@example.com", "Ana")
    message.cc("operations@example.com")
    message.bcc("audit@example.com")
    message.replyTo("support@example.com")
    message.subject("Welcome")
    message.attach(
        Attachment.fromStorage(
            "documents/guide.pdf",
            disk="local",
            name="guide.pdf",
            mime_type="application/pdf",
        ),
    )


class WelcomeController(BaseController):
    """Implement ``BaseController`` with ``sendWelcome``."""

    __slots__ = ()

    async def sendWelcome(self) -> HttpResponse:
        """Return a real JSON response after awaiting the direct view send.

        Returns
        -------
        HttpResponse
            A JSON response containing the sent message's identifier and status.
        """
        result = await Mail.send("emails.welcome", {"name": "Ana"}, configure_welcome)
        return response.json({"message_id": result.message_id, "status": result.status})


class InvoiceDeliveryService:
    """Provide ``sendInvoice`` on the ``InvoiceDeliveryService`` fixture."""

    __slots__ = ()

    async def sendInvoice(
        self,
        recipient: str,
        invoice_number: str,
        attachment_path: str,
    ) -> MailResult:
        """Execute the fluent Content-and-attachment acceptance example.

        Parameters
        ----------
        recipient : str
            Destination email address for the invoice.
        invoice_number : str
            Invoice identifier included in the message.
        attachment_path : str
            Path to the invoice file to attach.

        Returns
        -------
        MailResult
            The file mailer's result for the invoice message and its attachment.
        """
        return await (
            Mail.mailer("file")
            .fromAddress("billing@example.com", "Example Billing")
            .to(recipient)
            .subject(f"Invoice {invoice_number}")
            .attach(
                Attachment.fromStorage(
                    attachment_path,
                    disk="local",
                    name=f"invoice-{invoice_number}.pdf",
                    mime_type="application/pdf",
                ),
            )
            .send(
                Content(
                    view="emails.invoice",
                    data={"invoice_number": invoice_number},
                    text=f"Your invoice {invoice_number} is attached.",
                ),
            )
        )


async def send_notifications() -> None:
    """Execute both literal-body examples without a callback or Mailable.

    Returns
    -------
    None
        No return value.
    """
    await (
        Mail.fromAddress("notifications@example.com", "Example App")
        .to("ana@example.com")
        .subject("Report ready")
        .raw("Your report is ready.")
    )
    await (
        Mail.fromAddress("notifications@example.com", "Example App")
        .to("ana@example.com")
        .subject("Report ready")
        .html("<h1>Your report is ready.</h1>")
    )


class NotificationService:
    """Configure and send test notifications."""

    __slots__ = ()

    async def configureMessage(self, message: Message) -> None:
        """Configure values through the required asynchronous bound callback.

        Parameters
        ----------
        message : Message
            Message builder supplied to the asynchronous callback.

        Returns
        -------
        None
            No return value.
        """
        message.fromAddress("notifications@example.com", "Example App")
        message.to("ana@example.com")
        message.subject("Notification")

    async def sendNotification(self) -> MailResult:
        """Await the asynchronous callback before sending literal text.

        Returns
        -------
        MailResult
            The file mailer's result after the callback configures the notification.
        """
        return await Mail.mailer("file").raw(
            "Your notification is ready.",
            self.configureMessage,
        )


async def send_independent_messages() -> None:
    """Execute concurrent derivations of the same immutable fluent chain.

    Returns
    -------
    None
        No return value.
    """
    base = (
        Mail.mailer("file")
        .fromAddress("notifications@example.com", "Example App")
        .subject("Notification")
    )
    first = base.to("ana@example.com")
    second = base.to("luis@example.com")
    await asyncio.gather(first.raw("Hello, Ana."), second.raw("Hello, Luis."))


class AlertService:
    """Provide ``sendAlert`` on the ``AlertService`` fixture."""

    __slots__ = ("__mail",)

    def __init__(self, mail: IMailManager) -> None:
        """Initialize ``__mail``.

        Parameters
        ----------
        mail : IMailManager
            Mail manager injected into the alert service.

        Returns
        -------
        None
            Initialize ``__mail`` on the instance.
        """
        self.__mail = mail

    async def sendAlert(self, recipient: str) -> MailResult:
        """Send using the contract injected by the real framework container.

        Parameters
        ----------
        recipient : str
            Email address that should receive the alert.

        Returns
        -------
        MailResult
            The injected mail service's result for the plain-text alert.
        """
        return await (
            self.__mail.fromAddress("alerts@example.com", "Example App")
            .to(recipient)
            .subject("Service alert")
            .raw("A service alert requires your attention.")
        )


class RecordingSink:
    """Collect prepared mail delivered by the test transport."""

    __slots__ = ("messages",)

    def __init__(self) -> None:
        """Initialize ``messages``.

        Returns
        -------
        None
            Initialize ``messages`` on the instance.
        """
        self.messages: list[PreparedMail] = []


class RecordingTransport(IMailTransport):
    """Implement ``IMailTransport`` with ``send``."""

    __slots__ = ("sink",)

    def __init__(self, sink: RecordingSink) -> None:
        """Initialize ``sink``.

        Parameters
        ----------
        sink : RecordingSink
            Shared recorder for prepared delivery operations.

        Returns
        -------
        None
            Initialize ``sink`` on the instance.
        """
        self.sink = sink

    async def send(
        self,
        message: PreparedMail,
        *,
        mailer: str,
        driver: str,
    ) -> MailResult:
        """Record one prepared operation without bypassing public driver resolution.

        Parameters
        ----------
        message : PreparedMail
            Fully prepared message to record.
        mailer : str
            Selected mailer name.
        driver : str
            Transport driver selected for delivery.

        Returns
        -------
        MailResult
            A stored-mail result for the message recorded by the test transport.
        """
        self.sink.messages.append(message)
        return MailResult(
            message_id=message.message_id,
            mailer=mailer,
            driver=driver,
            status=MailStatus.STORED,
            recipients=message.recipients,
        )


async def recording_factory(
    app: IApplication,
    config: Mapping[str, object],
) -> IMailTransport:
    """Resolve a driver dependency using the documented factory signature.

    Parameters
    ----------
    app : IApplication
        Application providing the recording sink.
    config : Mapping[str, object]
        Driver settings passed by the mail manager.

    Returns
    -------
    IMailTransport
        The recording transport resolved from the application's service container.

    Raises
    ------
    AssertionError
        Raised by this helper to exercise the failure path.
    """
    if config["label"] != "provider-extension":
        error_msg = "The factory did not receive its normalized central config."
        raise AssertionError(error_msg)
    return await app.make(RecordingTransport)


class RecordingProvider(ServiceProvider):
    """Implement ``ServiceProvider`` with ``register`` and ``boot``."""

    __slots__ = ()

    def register(self) -> None:
        """Register test-only transport dependencies during normal startup.

        Returns
        -------
        None
            No return value.
        """
        self.app.singleton(RecordingSink, RecordingSink)
        self.app.singleton(RecordingTransport, RecordingTransport)

    async def boot(self) -> None:
        """Extend the already registered manager before the driver's first use.

        Returns
        -------
        None
            Record the result in ``manager``.
        """
        manager = await self.app.make(IMailManager)
        manager.extend("recording", recording_factory)


def forbid_smtp(*_args: object, **_kwargs: object) -> None:
    """Fail if a file-only example attempts any SMTP connection.

    Parameters
    ----------
    *_args : object
        Arguments passed to the wrapped callable.
    **_kwargs : object
        Arguments passed to the wrapped callable.

    Returns
    -------
    None
        Raise ``AssertionError`` instead of returning a value.

    Raises
    ------
    AssertionError
        Raised by this helper to exercise the failure path.
    """
    error_msg = "File-only examples must not construct an SMTP connection."
    raise AssertionError(error_msg)


def semantic_content(path: Path) -> list[tuple[object, ...]]:
    """Compare MIME structure and payloads without operation-specific boundaries.

    Parameters
    ----------
    path : Path
        Path to the stored MIME message.

    Returns
    -------
    list[tuple[object, ...]]
        MIME part metadata and decoded payloads in message traversal order.
    """
    parsed = BytesParser(policy=policy.default).parsebytes(path.read_bytes())
    return [
        (
            part.get_content_type(),
            part.get_content_disposition(),
            part.get_filename(),
            part.get_payload(decode=True),
        )
        for part in parsed.walk()
    ]


def require(condition: object, detail: str) -> None:
    """Fail an isolated acceptance check even when Python optimization is enabled.

    Parameters
    ----------
    condition : object
        Acceptance condition that must hold.
    detail : str
        Diagnostic text used when the condition fails.

    Returns
    -------
    None
        No return value.

    Raises
    ------
    AssertionError
        Raised by this helper to exercise the failure path.
    """
    if not condition:
        raise AssertionError(detail)


async def run_examples(app: Application) -> dict[str, object]:
    """Execute all required styles against the real facade, engine, and local disk.

    Parameters
    ----------
    app : Application
        Isolated application providing the mail, view and storage services.

    Returns
    -------
    dict[str, object]
        Message results and integration checks from the supported sending styles.
    """
    require(
        isinstance(Mail.fromAddress("check@example.com"), PendingMail),
        "The fluent facade is not pinned.",
    )
    manager = await app.make(IMailManager)
    require(await Mail.resolve() is manager, "Facade and DI managers differ.")
    storage = await app.make(IStorageManager)
    await storage.disk("local").file("documents/guide.pdf").write(_PDF)
    await storage.disk("local").file("invoices/42.pdf").write(_PDF)
    welcome = await send_welcome()
    require(
        welcome.status == "stored" and welcome.file_path is not None,
        "Welcome mail was not stored.",
    )
    direct = await (
        Mail.mailer("file")
        .fromAddress("no-reply@example.com", "Example App")
        .to(Address("ana@example.com", "Ana"))
        .subject("Welcome")
        .attach(WelcomeMail("Ana").attachments()[0])
        .send(WelcomeMail("Ana").content())
    )
    require(direct.recipients == welcome.recipients, "Envelope parity failed.")
    require(
        semantic_content(direct.file_path) == semantic_content(welcome.file_path),
        "Content parity failed.",
    )
    await Mail.send(CompleteWelcomeMail("Ana"))
    await Mail.to("ana@example.com").send(WelcomeMail("Ana"))
    controller = await app.build(WelcomeController)
    http_response = await controller.sendWelcome()
    require(isinstance(http_response, Response), "The controller returned no response.")
    require(
        json.loads(http_response.getBody())["status"] == "stored",
        "The HTTP response did not confirm file storage.",
    )
    await InvoiceDeliveryService().sendInvoice(
        "ana@example.com",
        "42",
        "invoices/42.pdf",
    )
    await send_notifications()
    await NotificationService().sendNotification()
    await send_independent_messages()
    service = await app.build(AlertService)
    await service.sendAlert("ana@example.com")
    await Mail.raw("direct raw", configure_welcome)
    await Mail.html("<p>direct html</p>", configure_welcome)
    await Mail.send(
        Content(text="plain", html="<p>html</p>"),
        callback=configure_welcome,
    )
    await Mail.fromAddress("a@example.com").bcc("hidden@example.com").raw("Bcc only")
    shared = WelcomeMail("Shared")
    await asyncio.gather(
        Mail.to("first@example.com").send(shared),
        Mail.to("second@example.com").send(shared),
    )
    require(
        shared.name == "Shared" and shared.envelope().to == (),
        "Sending mutated a reusable Mailable.",
    )
    app.config("mail.default", "capture")
    result = await (
        Mail.fromAddress("a@example.com").to("b@example.com").raw("extension")
    )
    sink = await app.make(RecordingSink)
    require(
        result.driver == "recording" and len(sink.messages) == 1,
        "Provider extension did not receive the public send.",
    )
    files = list(app.basePath.glob("outgoing/**/*.eml"))
    require(len(files) == 18, f"Expected 18 files, received {len(files)}.")
    ids = set()
    for path in files:
        parsed = BytesParser(policy=policy.default).parsebytes(path.read_bytes())
        require(
            parsed["Bcc"] is None and parsed["Sender"] is None,
            "The MIME headers leak hidden recipients or invent Sender.",
        )
        require(
            parsed["Date"] is not None and parsed["From"] is not None,
            "Required MIME headers are missing.",
        )
        ids.add(str(parsed["Message-ID"]))
        body = parsed.get_body(("plain",))
        if body and body.get_content().strip() == "Hello, Luis.":
            require(
                str(parsed["To"]) == "luis@example.com",
                "Independent chains mixed recipients.",
            )
    require(len(ids) == len(files), "Message identifiers are not unique.")
    require(
        not list(app.basePath.glob("outgoing/**/*.tmp")),
        "Temporary files remain.",
    )
    return {
        "files": len(files),
        "extension": result.driver,
        "facade_pinned": isinstance(Mail.fromAddress("a@b"), PendingMail),
    }


async def main(runtime: str) -> None:
    """Boot a real isolated application through its public HTTP or CLI entry point.

    Parameters
    ----------
    runtime : str
        Application entry point selected for the examples.

    Returns
    -------
    None
        Create temporary views and exercise the selected public runtime.
    """
    smtplib.SMTP = forbid_smtp
    smtplib.SMTP_SSL = forbid_smtp
    routes = Path.cwd() / "routes"
    routes.mkdir()
    (routes / "__init__.py").write_text("", encoding="utf-8")
    (routes / "console.py").write_text(
        "from orionis.support.facades import Reactor\n",
        encoding="utf-8",
    )
    app = Application(base_path=Path.cwd())
    app.withRouting(console="routes/console.py")
    app.withProviders(RecordingProvider)
    app.withConfigMail(
        default="archive",
        mailers={
            "archive": {"driver": "file", "path": "outgoing/archive"},
            "file": {"path": "outgoing/file"},
            "smtp": {"host": "", "username": "", "password": ""},
            "capture": {"driver": "recording", "label": "provider-extension"},
        },
    )
    app.create()
    view_path = await asyncio.to_thread(create_mail_views, Path.cwd())
    app.config(
        "view",
        {
            "paths": [str(view_path)],
            "cache_path": None,
            "autoescape": True,
        },
    )
    app.config(
        "filesystems",
        {
            "default": "local",
            "disks": {
                "local": {"driver": "local", "path": "storage/attachments"},
            },
        },
    )
    require(Mail._pinned_instance is None, "Import unexpectedly pinned the facade.")
    if runtime == "cli":
        code = await app.handleCommand(["reactor", "list"])
        require(code == 0, "CLI startup failed.")
        result = await run_examples(app)
    else:
        events = iter(({"type": "lifespan.startup"}, {"type": "lifespan.shutdown"}))
        acknowledgements = []
        result = {}

        async def receive() -> dict[str, str]:
            """Return the next queued ASGI event.

            Returns
            -------
            dict[str, str]
                The next lifespan event from the test's ASGI queue.
            """
            return next(events)

        async def send(event: dict[str, str]) -> None:
            """Record the ASGI response event.

            Parameters
            ----------
            event : dict[str, str]
                Outgoing HTTP response frame captured by the test client.

            Returns
            -------
            None
                Record the result in ``acknowledgements``.

            Raises
            ------
            RuntimeError
                Raised by this helper to exercise the failure path.
            """
            acknowledgements.append(event["type"])
            if event["type"] == "lifespan.startup.complete":
                result.update(await run_examples(app))
            if event["type"].endswith("failed"):
                error_msg = event.get("message", "Startup failed.")
                raise RuntimeError(error_msg)

        await app({"type": "lifespan"}, receive, send)
        require(
            acknowledgements
            == [
                "lifespan.startup.complete",
                "lifespan.shutdown.complete",
            ],
            "HTTP lifespan failed.",
        )
    sys.stdout.write(json.dumps({"runtime": runtime, **result}) + "\n")


_ROOT = Path(__file__).resolve().parents[2]


class TestMailApplicationIntegration(TestCase):
    """Test mail application integration."""

    async def _runApplication(self, runtime: str) -> dict[str, object]:
        """Execute the isolated application with the active dependency search path.

        Parameters
        ----------
        runtime : str
            HTTP or CLI entry point exercised by the subprocess fixture.

        Returns
        -------
        dict[str, object]
            Mail example results reported by the isolated application.
        """
        root = _ROOT
        fixture = root / "tests/mail/test_integration.py"
        with TemporaryDirectory() as temporary:
            paths = [temporary, str(root)]
            inherited_path = os.environ.get("PYTHONPATH")
            if inherited_path:
                paths.append(inherited_path)
            environment = {
                **os.environ,
                "PYTHONPATH": os.pathsep.join(paths),
                "PYTHONIOENCODING": "utf-8",
            }
            result = await asyncio.to_thread(
                subprocess.run,
                [sys.executable, str(fixture), runtime],
                cwd=temporary,
                env=environment,
                check=False,
                capture_output=True,
                text=True,
                encoding="utf-8",
                timeout=45,
            )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return json.loads(result.stdout.strip().splitlines()[-1])

    async def testAllExamplesAfterNormalHttpLifespanStartup(self) -> None:
        """Execute every required example after a fresh real HTTP startup.

        Returns
        -------
        None
            Examples and the facade lifecycle are verified in the child process.
        """
        result = await self._runApplication("http")
        self.assertEqual(result["files"], 18)
        self.assertEqual(result["extension"], "recording")
        self.assertTrue(result["facade_pinned"])

    async def testAllExamplesAfterNormalCliStartup(self) -> None:
        """Execute every required example after a fresh real CLI startup.

        Returns
        -------
        None
            Examples and the facade lifecycle are verified in the child process.
        """
        result = await self._runApplication("cli")
        self.assertEqual(result["files"], 18)
        self.assertEqual(result["extension"], "recording")
        self.assertTrue(result["facade_pinned"])


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1]))
