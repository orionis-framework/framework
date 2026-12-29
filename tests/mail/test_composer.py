# ruff: noqa: PT009, PT027
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
"""Exercise ``orionis.mail.composer``."""

import asyncio
from email import policy
from email.parser import BytesParser
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING, Self, cast
from orionis.mail.composer import MailComposer
from orionis.mail.contracts.transport import IMailTransport
from orionis.mail.entities.attachment import Attachment
from orionis.mail.entities.content import Content
from orionis.mail.entities.envelope import Envelope
from orionis.mail.entities.result import MailResult
from orionis.mail.enums.status import MailStatus
from orionis.mail.exceptions import MailAttachmentException, MailCompositionException
from orionis.storage.disk import Disk
from orionis.storage.drivers.local import LocalStorageDriver
from orionis.storage.drivers.memory import MemoryStorageDriver
from orionis.storage.exceptions import UnsupportedStorageOperationException
from orionis.test import TestCase
from orionis.view.engine import Jinja2Engine
from orionis.view.environment import ViewEnvironment

if TYPE_CHECKING:
    from orionis.foundation.contracts.application import IApplication
    from orionis.mail.entities.prepared import PreparedMail
    from orionis.storage.contracts.manager import IStorageManager
    from orionis.view.contracts.engine import IViewEngine

_MAIL_TEMPLATES = {
    "invoice.html": "<h1>Invoice {{ invoice_number }}</h1>\n",
    "welcome.html": "<h1>Welcome, {{ name }}</h1>\n",
    "welcome.txt": "Hello, {{ name }}.\n",
}


def create_mail_views(base_path: Path) -> Path:
    """Create mail templates in a test-owned temporary directory.

    Parameters
    ----------
    base_path : Path
        Temporary application root owned by the current test.

    Returns
    -------
    Path
        View directory containing the mail templates.

    Raises
    ------
    OSError
        If the temporary templates cannot be created.
    """
    view_path = base_path / "views"
    emails = view_path / "emails"
    emails.mkdir(parents=True, exist_ok=True)
    for name, template in _MAIL_TEMPLATES.items():
        (emails / name).write_text(template, encoding="utf-8")
    return view_path


class ViewApplication:
    """Expose explicit view configuration without an HTTP request."""

    __slots__ = ("base_path",)

    def __init__(self, path: Path) -> None:
        """Initialize ``base_path``.

        Parameters
        ----------
        path : Path
            Temporary root containing the view templates.

        Returns
        -------
        None
            Initialize ``base_path`` on the instance.
        """
        self.base_path = path

    @property
    def basePath(self) -> Path:
        """Return the application root required by ViewEnvironment.

        Returns
        -------
        Path
            The temporary application root used to locate view files.
        """
        return self.base_path

    def config(self, key: str) -> object:
        """Return the temporary template directory as the configured loader.

        Parameters
        ----------
        key : str
            Template loader setting requested by the composer.

        Returns
        -------
        object
            View settings with the temporary template directory and autoescaping
            enabled.

        Raises
        ------
        KeyError
            Raised by this helper to exercise the failure path.
        """
        if key != "view":
            error_msg = "Unexpected configuration section."
            raise KeyError(error_msg)
        return {
            "paths": [str(self.base_path / "views")],
            "cache_path": None,
            "autoescape": True,
        }


class MailApplication(ViewApplication):
    """Expose central mail configuration plus a recording dependency resolver."""

    __slots__ = ("mail_config", "resolved")

    def __init__(self, path: Path, config: object) -> None:
        """Initialize ``mail_config`` and ``resolved``.

        Parameters
        ----------
        path : Path
            Temporary application root for mail templates.
        config : object
            Mail settings exposed to the composer.

        Returns
        -------
        None
            Initialize ``mail_config`` and ``resolved`` on the instance.
        """
        super().__init__(path)
        self.mail_config = config
        self.resolved: list[type] = []

    def config(self, key: str) -> object:
        """Serve the selected section without reading environment variables.

        Parameters
        ----------
        key : str
            Configuration section requested during mail preparation.

        Returns
        -------
        object
            The configured mail section or the parent application's view settings.
        """
        return self.mail_config if key == "mail" else super().config(key)

    async def make(self, contract: type) -> object:
        """Resolve the dependency requested by an extension factory.

        Parameters
        ----------
        contract : type
            Service type requested by the transport factory.

        Returns
        -------
        object
            A new instance of the recorded extension dependency.
        """
        self.resolved.append(contract)
        return contract()


class RenderingEngine:
    """Return a controlled render result instead of a real template."""

    __slots__ = ("failure", "rendered", "requested")

    def __init__(self) -> None:
        """Initialize ``failure`` and ``rendered``.

        Returns
        -------
        None
            Initialize the fixture state.
        """
        self.failure: Exception | None = None
        self.rendered: object = "rendered"
        self.requested: list[tuple[str, dict[str, object]]] = []

    async def render(self, template: str, data: dict[str, object]) -> object:
        """Record the request and return the configured render result.

        Parameters
        ----------
        template : str
            Mail template selected for rendering.
        data : dict[str, object]
            Variables passed to the mail template.

        Returns
        -------
        object
            The configured template output unless rendering raises the preset failure.

        Raises
        ------
        self.failure
            Raised by this helper to exercise the failure path.
        """
        self.requested.append((template, data))
        if self.failure is not None:
            raise self.failure
        return self.rendered


class MemoryStorage:
    """Expose memory-backed disks without local paths or public URLs."""

    __slots__ = ("default_disk", "disks", "selected")

    def __init__(self) -> None:
        """Initialize ``disks`` and ``default_disk``.

        Returns
        -------
        None
            Initialize the fixture state.
        """
        self.disks = {
            "local": Disk("local", MemoryStorageDriver()),
            "remote": Disk("remote", MemoryStorageDriver()),
        }
        self.default_disk = "remote"
        self.selected: list[str | None] = []

    def disk(self, name: str | None = None) -> Disk:
        """Resolve an explicit or default disk and record the selection.

        Parameters
        ----------
        name : str | None
            Disk name or None to select the default disk.

        Returns
        -------
        Disk
            The selected storage disk, falling back to the default when unnamed.
        """
        self.selected.append(name)
        return self.disks[name or self.default_disk]


class RemoteStream:
    """Expose an async stream without any local filesystem handle or path."""

    __slots__ = (
        "close_error",
        "closed",
        "entered",
        "open_error",
        "payload",
        "read_error",
        "release",
    )

    def __init__(self) -> None:
        """Initialize ``close_error`` and ``closed``.

        Returns
        -------
        None
            Initialize the fixture state.
        """
        self.close_error = False
        self.closed = 0
        self.entered = asyncio.Event()
        self.open_error = False
        self.payload: object = b"remote-data"
        self.read_error = False
        self.release = asyncio.Event()
        self.release.set()

    async def __aenter__(self) -> Self:
        """Pause opening when requested to exercise cancellation-safe ownership.

        Returns
        -------
        Self
            The opened remote stream after the release gate allows access.

        Raises
        ------
        PermissionError
            Raised by this helper to exercise the failure path.
        """
        self.entered.set()
        await self.release.wait()
        if self.open_error:
            error_msg = "Remote opening denied."
            raise PermissionError(error_msg)
        return self

    async def read(self) -> object:
        """Return bytes or an explicit simulated driver failure value.

        Returns
        -------
        object
            The configured remote payload unless the simulated read is denied.

        Raises
        ------
        PermissionError
            Raised by this helper to exercise the failure path.
        """
        if self.read_error:
            error_msg = "Remote read denied."
            raise PermissionError(error_msg)
        return self.payload

    async def close(self) -> None:
        """Record stream cleanup, including on read errors.

        Returns
        -------
        None
            Update ``closed`` on the test double.

        Raises
        ------
        OSError
            Raised by this helper to exercise the failure path.
        """
        self.closed += 1
        if self.close_error:
            error_msg = "Remote close failed."
            raise OSError(error_msg)


class RemoteStorage:
    """Serve the real disk/file/stream call shape without a local path."""

    __slots__ = ("metadata_calls", "mime_type", "paths", "selected", "stream")

    def __init__(self) -> None:
        """Initialize ``metadata_calls`` and ``mime_type``.

        Returns
        -------
        None
            Initialize the fixture state.
        """
        self.metadata_calls = 0
        self.mime_type: str | None = None
        self.paths: list[str] = []
        self.selected: list[str | None] = []
        self.stream = RemoteStream()

    def disk(self, name: str | None = None) -> Self:
        """Record the explicit or default disk selected by preparation.

        Parameters
        ----------
        name : str | None
            Disk name or None to select the default disk.

        Returns
        -------
        Self
            The same storage double after recording the disk selection.
        """
        self.selected.append(name)
        return self

    def file(self, path: str) -> Self:
        """Record the normalized logical path without rebuilding a local path.

        Parameters
        ----------
        path : str
            Normalized path relative to the selected disk.

        Returns
        -------
        Self
            The same storage double after recording the logical file path.
        """
        self.paths.append(path)
        return self

    async def mimeType(self) -> str | None:
        """Return backend metadata or a supported metadata-absent signal.

        Returns
        -------
        str | None
            The backend's MIME type or None when metadata is absent.

        Raises
        ------
        UnsupportedStorageOperationException
            Raised by this helper to exercise the failure path.
        """
        self.metadata_calls += 1
        if self.mime_type == "unsupported":
            error_msg = "Metadata unsupported."
            raise UnsupportedStorageOperationException(error_msg)
        return self.mime_type

    def open(self, mode: str) -> RemoteStream:
        """Return a lazily opened stream with no filesystem representation.

        Parameters
        ----------
        mode : str
            Access mode requested for the attachment stream.

        Returns
        -------
        RemoteStream
            The prepared remote stream for binary reading.

        Raises
        ------
        ValueError
            Raised by this helper to exercise the failure path.
        """
        if mode != "rb":
            error_msg = "Expected binary read mode."
            raise ValueError(error_msg)
        return self.stream


class RecordingDelivery:
    """Capture the declarations a chain hands to the delivery pipeline."""

    __slots__ = ("messages",)

    def __init__(self) -> None:
        """Initialize ``messages``.

        Returns
        -------
        None
            Initialize ``messages`` on the instance.
        """
        self.messages: list[
            tuple[str | None, Envelope, Content, tuple[Attachment, ...]]
        ] = []

    async def __call__(
        self,
        mailer: str | None,
        envelope: Envelope,
        content: Content,
        attachments: tuple[Attachment, ...],
    ) -> MailResult:
        """Record one declaration without opening a production transport.

        Parameters
        ----------
        mailer : str | None
            Optional mailer selected for delivery.
        envelope : Envelope
            Addressing and subject information for the message.
        content : Content
            Message body and template declaration.
        attachments : tuple[Attachment, ...]
            Attachments queued for message preparation.

        Returns
        -------
        MailResult
            A stored-mail result identifying the declared envelope recipients.
        """
        self.messages.append((mailer, envelope, content, attachments))
        await asyncio.sleep(0)
        return MailResult(
            message_id="<test@example.com>",
            mailer=mailer or "file",
            driver="file",
            status=MailStatus.STORED,
            recipients=envelope.recipients(),
        )


class RecordingTransport(IMailTransport):
    """Record only prepared mail; never see templates or logical paths."""

    __slots__ = ("messages",)

    def __init__(self) -> None:
        """Initialize ``messages``.

        Returns
        -------
        None
            Initialize ``messages`` on the instance.
        """
        self.messages: list[PreparedMail] = []

    async def send(
        self,
        message: PreparedMail,
        *,
        mailer: str,
        driver: str,
    ) -> MailResult:
        """Record one message and return a typed test-only storage result.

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
            A stored-mail result with the prepared message's recipients.
        """
        self.messages.append(message)
        return MailResult(
            message_id=message.message_id,
            mailer=mailer,
            driver=driver,
            status=MailStatus.STORED,
            recipients=message.recipients,
        )


class RecordingFactory:
    """Exercise the public extension signature and async dependency lookup."""

    __slots__ = ("configs", "transports")

    def __init__(self) -> None:
        """Initialize ``configs`` and ``transports``.

        Returns
        -------
        None
            Initialize ``configs`` and ``transports`` on the instance.
        """
        self.configs: list[object] = []
        self.transports: list[RecordingTransport] = []

    async def __call__(self, app: object, config: object) -> IMailTransport:
        """Obtain a transport dependency through the supplied container.

        Parameters
        ----------
        app : object
            Application container used to resolve transport services.
        config : object
            Settings for the selected transport.

        Returns
        -------
        IMailTransport
            The container-resolved transport recorded for this configuration.
        """
        self.configs.append(config)
        transport = await app.make(RecordingTransport)
        self.transports.append(transport)
        return transport


class TestMailComposer(TestCase):
    """Test ``MailComposer``."""

    def setUp(self) -> None:
        """Build real Jinja and storage engines with isolated fixtures.

        Returns
        -------
        None
            Prepare the fixture for each test.
        """
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.app = ViewApplication(Path(temporary.name))
        create_mail_views(self.app.basePath)
        self.view = Jinja2Engine(ViewEnvironment(cast("IApplication", self.app)))
        self.storage = MemoryStorage()
        self.composer = MailComposer(self.view, cast("IStorageManager", self.storage))
        self.envelope = Envelope(
            from_address="sender@example.com",
            to="ana@example.com",
        )

    async def testRealViewsRenderWithoutRequestAndWithIsolatedContext(self) -> None:
        """Render both alternatives through the configured Jinja engine.

        Validates that a template works without an active HTTP request.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        content = Content(
            view="emails.welcome",
            text_view="emails/welcome.txt",
            data={"name": "Ana & Luis"},
        )
        prepared = await self.composer.prepare(self.envelope, content, ())
        parsed = BytesParser(policy=policy.default).parsebytes(prepared.mime)

        self.assertEqual(parsed.get_content_type(), "multipart/alternative")
        self.assertIn("Ana &amp; Luis", parsed.get_body(("html",)).get_content())
        self.assertIn("Ana &amp; Luis", parsed.get_body(("plain",)).get_content())
        self.assertEqual(str(parsed["Message-ID"]), prepared.message_id)
        self.assertIsNotNone(parsed["Date"])

    async def testMimeAlternativesAndAttachmentsKeepCorrectNesting(self) -> None:
        """Nest alternatives inside multipart/mixed with binary attachments.

        Validates that literal bodies are never rendered as templates.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        await self.storage.disk("remote").file("private/empty.bin").write(b"")
        await self.storage.disk("local").file("documents/guide.pdf").write(b"%PDF-test")
        prepared = await self.composer.prepare(
            self.envelope,
            Content(text="plain {{ literal }}", html="<b>\u00e9</b>"),
            (
                Attachment.fromStorage("private/empty.bin"),
                Attachment.fromStorage(
                    "documents/guide.pdf",
                    disk="local",
                    name="gu\u00eda.pdf",
                    mime_type="application/pdf",
                ),
            ),
        )
        parsed = BytesParser(policy=policy.default).parsebytes(prepared.mime)
        parts = list(parsed.iter_parts())

        self.assertEqual(parsed.get_content_type(), "multipart/mixed")
        self.assertEqual(parts[0].get_content_type(), "multipart/alternative")
        self.assertEqual(parts[1].get_payload(decode=True), b"")
        self.assertEqual(parts[1].get_filename(), "empty.bin")
        self.assertEqual(parts[2].get_filename(), "gu\u00eda.pdf")
        self.assertEqual(parts[2].get_payload(decode=True), b"%PDF-test")
        self.assertIn("{{ literal }}", parsed.get_body(("plain",)).get_content())

    async def testBccOnlyIsPresentOnlyInTransportEnvelope(self) -> None:
        """Keep hidden recipients out of every serialized header.

        Validates that a message may have Bcc recipients only.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        envelope = Envelope(from_address="sender@example.com", bcc="hidden@example.com")
        prepared = await self.composer.prepare(envelope, Content(text="private"), ())
        parsed = BytesParser(policy=policy.default).parsebytes(prepared.mime)

        self.assertEqual(prepared.recipients, ("hidden@example.com",))
        self.assertIsNone(parsed["Bcc"])
        self.assertIsNone(parsed["To"])
        self.assertIsNone(parsed["Sender"])
        self.assertNotIn(b"hidden@example.com", prepared.mime)

    async def testMissingSenderRecipientViewOrFileFailsPreparation(self) -> None:
        """Fail before transport when a required preparation step is invalid.

        Validates that no partial message is ever produced.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        for envelope in (Envelope(to="a@b"), Envelope(from_address="a@b")):
            with self.assertRaises(MailCompositionException):
                await self.composer.prepare(envelope, Content(text=""), ())

        with self.assertRaises(MailCompositionException):
            await self.composer.prepare(self.envelope, Content(view="missing"), ())

        with self.assertRaises(MailAttachmentException):
            await self.composer.prepare(
                self.envelope,
                Content(text=""),
                (Attachment.fromStorage("missing.pdf"),),
            )

    async def testUtf8MailboxesArePreservedAndFlagged(self) -> None:
        """Require SMTPUTF8 for international mailboxes only.

        Validates that Unicode bodies alone do not change the transport.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        prepared = await self.composer.prepare(
            Envelope(from_address="jos\u00e9@example.com", to="ana@example.com"),
            Content(html="<p>Hola, Jos\u00e9</p>"),
            (),
        )
        self.assertTrue(prepared.smtp_utf8)
        self.assertIn("jos\u00e9@example.com".encode(), prepared.mime)

        regular = await self.composer.prepare(self.envelope, Content(text="\u00e9"), ())
        self.assertFalse(regular.smtp_utf8)

    async def testReadsARealLocalStorageDisk(self) -> None:
        """Read local files through the same API used for remote backends.

        Validates that the composer never rebuilds a filesystem path.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        disk = Disk("local", LocalStorageDriver(self.app.basePath / "storage"))
        self.storage.disks["local"] = disk
        await disk.file("documents/guide.pdf").write(b"%PDF-local-fixture")

        prepared = await self.composer.prepare(
            self.envelope,
            Content(text="Guide"),
            (Attachment.fromStorage("documents/guide.pdf", disk="local"),),
        )
        parsed = BytesParser(policy=policy.default).parsebytes(prepared.mime)
        self.assertEqual(
            next(parsed.iter_attachments()).get_payload(decode=True),
            b"%PDF-local-fixture",
        )


class TestMailComposerStorageAttachments(TestCase):
    """Test mail composer storage attachments."""

    def setUp(self) -> None:
        """Build the composer with an explicit pathless storage boundary.

        Returns
        -------
        None
            Prepare the fixture for each test.
        """
        self.storage = RemoteStorage()
        self.composer = MailComposer(
            cast("IViewEngine", object()),
            cast("IStorageManager", self.storage),
        )
        self.envelope = Envelope(
            from_address="sender@example.com",
            to="ana@example.com",
        )

    async def prepareAttachment(self, **options: object) -> PreparedMail:
        """Prepare one message carrying a single declared attachment.

        Parameters
        ----------
        **options : object
            Arguments passed to the wrapped callable.

        Returns
        -------
        PreparedMail
            A prepared message with the private PDF attachment and requested options.
        """
        return await self.composer.prepare(
            self.envelope,
            Content(text="hello"),
            (Attachment.fromStorage("private/document.pdf", **options),),
        )

    async def testResolutionIsDeferredAndStreamsAreClosed(self) -> None:
        """Read attachment bytes only while preparing the message.

        Validates that declaring an attachment touches no backend.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        attachment = Attachment.fromStorage("private/document.pdf", disk="remote")
        self.assertEqual(self.storage.selected, [])

        prepared = await self.composer.prepare(
            self.envelope,
            Content(text="hello"),
            (attachment,),
        )
        parsed = BytesParser(policy=policy.default).parsebytes(prepared.mime)
        part = next(parsed.iter_attachments())

        self.assertEqual(part.get_payload(decode=True), b"remote-data")
        self.assertEqual(part.get_filename(), "document.pdf")
        self.assertEqual(self.storage.selected, ["remote"])
        self.assertEqual(self.storage.stream.closed, 1)

    async def testZeroBytesAndDefaultDiskAreValid(self) -> None:
        """Treat an empty payload as a valid attachment.

        Validates that the default disk is used when none was declared.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        self.storage.stream.payload = b""
        prepared = await self.prepareAttachment()
        parsed = BytesParser(policy=policy.default).parsebytes(prepared.mime)

        self.assertEqual(next(parsed.iter_attachments()).get_payload(decode=True), b"")
        self.assertEqual(self.storage.selected, [None])
        self.assertEqual(self.storage.stream.closed, 1)

    async def testExplicitMetadataOverridesBackendAndPath(self) -> None:
        """Prefer explicit metadata over backend metadata and inference.

        Validates that the backend is not even asked for a MIME type.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        self.storage.mime_type = "invalid metadata"
        prepared = await self.prepareAttachment(
            name="report.txt",
            mime_type="text/plain",
        )
        parsed = BytesParser(policy=policy.default).parsebytes(prepared.mime)
        part = next(parsed.iter_attachments())

        self.assertEqual(part.get_content_type(), "text/plain")
        self.assertEqual(part.get_filename(), "report.txt")
        self.assertEqual(self.storage.metadata_calls, 0)

    async def testMetadataThenNameThenBinaryFallback(self) -> None:
        """
        Prefer backend metadata, then the filename extension, then octet-stream.

        Returns
        -------
        None
            Verify the MIME type of each prepared attachment.
        """
        self.storage.mime_type = "image/png"
        prepared = await self.prepareAttachment()
        parsed = BytesParser(policy=policy.default).parsebytes(prepared.mime)
        self.assertEqual(
            next(parsed.iter_attachments()).get_content_type(),
            "image/png",
        )

        self.storage.mime_type = "unsupported"
        prepared = await self.prepareAttachment(name="report.pdf")
        parsed = BytesParser(policy=policy.default).parsebytes(prepared.mime)
        self.assertEqual(
            next(parsed.iter_attachments()).get_content_type(),
            "application/pdf",
        )

        prepared = await self.prepareAttachment(name="unknown.extension-unregistered")
        parsed = BytesParser(policy=policy.default).parsebytes(prepared.mime)
        self.assertEqual(
            next(parsed.iter_attachments()).get_content_type(),
            "application/octet-stream",
        )

    async def testRejectsUnsafeBackendMetadata(self) -> None:
        """Reject a backend MIME type carrying header parameters.

        Validates that storage metadata is validated like explicit metadata.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        self.storage.mime_type = "text/plain; charset=utf-8"
        with self.assertRaises(MailAttachmentException):
            await self.prepareAttachment()

    async def testDriverFailureValuesAreNotSilentlyEmptyAttachments(self) -> None:
        """Reject non-binary read results after closing the stream.

        Validates that a failure value never becomes an empty attachment.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        for payload in (None, False, "not bytes"):
            self.storage.stream.payload = payload
            before = self.storage.stream.closed
            with self.assertRaises(MailAttachmentException):
                await self.prepareAttachment()
            self.assertEqual(self.storage.stream.closed, before + 1)

    async def testReadFailureClosesAndKeepsOriginalCause(self) -> None:
        """Keep a read failure visible even when cleanup also fails.

        Validates that the original cause survives the translation.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        self.storage.stream.read_error = True
        self.storage.stream.close_error = True
        with self.assertRaises(MailAttachmentException) as raised:
            await self.prepareAttachment()

        self.assertIsInstance(raised.exception.__cause__, PermissionError)
        self.assertEqual(self.storage.stream.closed, 1)

    async def testOpenAndCloseFailuresAbortPreparation(self) -> None:
        """Abort preparation when a stream cannot be opened or closed.

        Validates that neither failure reaches the transport.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        self.storage.stream.open_error = True
        with self.assertRaises(MailAttachmentException):
            await self.prepareAttachment()
        self.assertEqual(self.storage.stream.closed, 1)

        self.storage.stream.open_error = False
        self.storage.stream.close_error = True
        with self.assertRaises(MailAttachmentException):
            await self.prepareAttachment()
        self.assertEqual(self.storage.stream.closed, 2)

    async def testCancellationDuringOpenWaitsForClosureThenPropagates(self) -> None:
        """Retain ownership of an opening stream until cleanup finishes.

        Validates that cancellation is preserved after the stream closes.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        self.storage.stream.release.clear()
        operation = asyncio.create_task(self.prepareAttachment())
        await self.storage.stream.entered.wait()

        operation.cancel()
        await asyncio.sleep(0)
        self.assertFalse(operation.done())

        operation.cancel()
        self.storage.stream.release.set()
        with self.assertRaises(asyncio.CancelledError):
            await operation
        self.assertEqual(self.storage.stream.closed, 1)


class TestMailComposerGuards(TestCase):
    """Test mail composer guards."""

    def setUp(self) -> None:
        """Build a composer over a view engine controlled by the test.

        Returns
        -------
        None
            Prepare the fixture for each test.
        """
        self.view = RenderingEngine()
        self.composer = MailComposer(
            cast("IViewEngine", self.view),
            cast("IStorageManager", MemoryStorage()),
        )

    async def testRejectsAnEnvelopeWithoutSender(self) -> None:
        """Refuse to compose a message that declares no sender.

        Validates the final guard reached through direct composer use.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        with self.assertRaises(MailCompositionException):
            await self.composer.prepare(
                Envelope(to="ana@example.com"),
                Content(text="body"),
                (),
            )

    async def testRejectsNonTextRenderResults(self) -> None:
        """Refuse a view engine result that is not rendered text.

        Validates that a misbehaving engine never produces a MIME body.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        self.view.rendered = b"bytes"
        with self.assertRaises(MailCompositionException):
            await self.composer.prepare(
                Envelope(from_address="a@example.com", to="b@example.com"),
                Content(view="emails.welcome"),
                (),
            )

    async def testTranslatesViewEngineFailures(self) -> None:
        """Translate any engine failure into a composition failure.

        Validates that the original cause is preserved for debugging.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        self.view.failure = RuntimeError("template exploded")
        with self.assertRaises(MailCompositionException) as raised:
            await self.composer.prepare(
                Envelope(from_address="a@example.com", to="b@example.com"),
                Content(view="emails.welcome"),
                (),
            )
        self.assertIs(raised.exception.__cause__, self.view.failure)
