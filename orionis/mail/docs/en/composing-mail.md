# Compose mail

Declare recipients and content before sending. `Envelope`, `Address`, `Content`, and `Attachment` can be constructed without booting Orionis. Boot an application to use the `Mail` facade with its configured view engine, storage disks, and mailers.

## Choose the message body

| Input | Call |
| --- | --- |
| Literal plain text | `await pending.raw(text, callback=None)` |
| Literal HTML | `await pending.html(html, callback=None)` |
| HTML template with view context | `await pending.send("emails.welcome", {"name": name})` |
| Explicit text and HTML alternatives | `await pending.send(Content(...))` |
| Reusable declaration | `await pending.send(mailable)` |

Each `Content` requires at least one body. Use `view` or `html` for HTML, and `text_view` or `text` for plain text. The two body types may coexist. An empty literal string is a body. Template identifiers must be nonempty. With the standard view engine, `emails.welcome` resolves to `emails/welcome.html`. Use an explicit path such as `emails/welcome.txt` for a plain-text template. The renderer uses the same explicit `data` mapping for both views.

Context keys must be strings. Orionis snapshots containers such as dictionaries and lists, and rejects cyclic containers. Values such as application objects keep their original identity. Prefer plain data for templates, especially when reusing a declaration. Literal HTML bypasses template rendering. Use the configured view engine and its escaping settings for dynamic template content. [View rendering](../../../view/docs/en/README.md)

## Address the message

`Address` accepts one mailbox and a separate optional display name. Orionis normalizes the domain to lowercase ASCII using IDNA and preserves the local part's case. Header controls are rejected. A Unicode local part requires SMTPUTF8 when sent through SMTP. Unicode display names alone use ordinary header encoding. See [SMTP configuration](transports-and-extensions.md).

`Envelope` deduplicates within each address collection by normalized mailbox. The transport recipient list deduplicates the union in To, Cc, Bcc order. `reply_to` sets a reply header only. A mailbox shared between To/Cc and Bcc is invalid. Bcc is absent from MIME headers, but Bcc recipients remain in the delivery envelope and can appear in `MailResult`. Limit access to results that include hidden recipients.

```python
from orionis.mail import Address, Content, Envelope

address = Address("Ana@EXAMPLE.COM", "Ana")
envelope = Envelope(
    subject="Receipt 42",
    from_address="billing@example.com",
    to=(address, "Ana@example.com"),
    cc="audit@example.com",
    bcc="archive@example.com",
    reply_to="support@example.com",
)
assert envelope.to == (address,)
assert envelope.recipients() == (
    "Ana@example.com",
    "audit@example.com",
    "archive@example.com",
)

data = {"items": ["Tea"]}
content = Content(view="emails.receipt", text="Receipt 42", data=data)
data["items"].append("Coffee")
assert content.data["items"] == ("Tea",)
```

## Reuse declarations and derive independent sends

Implement synchronous `envelope()` and `content()` on a `Mailable`. Override `attachments()` to return a sequence of declarations when needed. Orionis calls these methods at send time, so supply any data they need before constructing the mailable. Pass the instance to `send()` or pass its class so the application container constructs it for that send. A mailable carries its own content and accepts no extra `data` or callback argument.

```python
from orionis.mail import Content, Envelope, Mailable


class WelcomeMail(Mailable):
    def __init__(self, name: str) -> None:
        self.name = name

    def envelope(self) -> Envelope:
        return Envelope(subject="Welcome", to="ana@example.com")

    def content(self) -> Content:
        return Content(
            view="emails.welcome",
            text=f"Welcome, {self.name}.",
            data={"name": self.name},
        )


mail = WelcomeMail("Ana")
assert mail.envelope().subject == "Welcome"
assert mail.content().text == "Welcome, Ana."
assert mail.attachments() == ()
```

Fluent methods return new `PendingMail` branches. They share the configured service, but each branch owns a snapshot of its options. Explicit sender and subject replace the values in the mailable. Recipients, reply addresses, and attachment declarations are appended. If the merged envelope has no sender, Orionis tries `mail.from_address`. Composition requires a sender and at least one To, Cc, or Bcc recipient.

A direct send callback configures the operation's mutable `Message`. It starts from the chain options, so its scalar changes take precedence on that send. The original chain is available for a separate branch afterward. See [send overloads and callbacks](sending-and-results.md) and the [API reference](api-reference.md).

## Attach a file from storage

Use `Attachment.fromStorage(path, *, disk=None, name=None, mime_type=None)` with a logical disk-relative path. `disk=None` selects the default storage disk. A custom display name must be a basename. The file opens during composition and can change or disappear after declaration. Authorize access to the file before preparing its attachment.

The MIME type comes from the explicit value, the disk's metadata, or the visible filename, in that order. Unknown types fall back to `application/octet-stream`. An explicit or reported value must be a bare `type/subtype` pair. The MIME type describes the part and does not validate the file's contents. Attachments are read completely before the message is serialized in memory. Bound attachment count and combined size at the application level. For large documents, consider an authorized download link. [Storage disks](../../../storage/docs/en/README.md)

```python
from orionis.mail import Attachment

attachment = Attachment.fromStorage(
    "reports/annual.pdf",
    disk="local",
    name="Annual Report.pdf",
    mime_type="application/pdf",
)
assert attachment.path == "reports/annual.pdf"
assert attachment.disk == "local"
assert attachment.name == "Annual Report.pdf"
assert attachment.mime_type == "application/pdf"
```

## Inspect a composed message with the file driver

This preview boots a disposable application, writes a local attachment, and opens the stored MIME file. It verifies both body alternatives and the absence of a Bcc header. It also sends a second message from the original fluent branch to verify recipient isolation. Run it in a separate Python process on a filesystem that supports hard links.

```python
import asyncio
from email import policy
from email.parser import BytesParser
from pathlib import Path
from secrets import token_bytes
from tempfile import TemporaryDirectory

from orionis import Application
from orionis.mail import Attachment, Content, MailStatus
from orionis.storage.contracts import IStorageManager
from orionis.support.facades import Mail


async def preview(root: Path) -> None:
    templates = root / "resources" / "views" / "emails"
    templates.mkdir(parents=True)
    (templates / "receipt.html").write_text(
        "<p>Receipt {{ number }}</p>", encoding="utf-8"
    )

    app = Application(base_path=root)
    app.withConfigApp(key=token_bytes(32))
    app.withConfigMail(default="file", mailers={"file": {"path": "outbox"}})
    app.withConfigFilesystems(
        default="local", disks={"local": {"driver": "local", "path": "attachments"}}
    )
    await app.boot()
    try:
        storage = await app.make(IStorageManager)
        await storage.disk("local").file("receipt.txt").write(b"Receipt 42\n")

        base = Mail.fromAddress("billing@example.com")
        receipt = (
            base.to("ana@example.com")
            .bcc("archive@example.com")
            .subject("Receipt 42")
            .attach(Attachment.fromStorage("receipt.txt", disk="local"))
        )
        result = await receipt.send(
            Content(view="emails.receipt", text="Receipt 42", data={"number": 42})
        )
        assert result.status is MailStatus.STORED
        assert result.file_path is not None
        assert result.recipients == ("ana@example.com", "archive@example.com")

        mime = BytesParser(policy=policy.default).parsebytes(
            result.file_path.read_bytes()
        )
        assert mime["Bcc"] is None
        assert mime.get_body(("plain",)).get_content().strip() == "Receipt 42"
        assert mime.get_body(("html",)).get_content().strip() == "<p>Receipt 42</p>"
        assert next(mime.iter_attachments()).get_payload(decode=True) == b"Receipt 42\n"

        check = await base.to("ops@example.com").subject("Status").raw("Ready")
        assert check.recipients == ("ops@example.com",)
    finally:
        await app.aclose()


with TemporaryDirectory() as directory:
    asyncio.run(preview(Path(directory)))
```

Rendering and attachment reads finish before the transport sends or writes a message. View and MIME failures raise `MailCompositionException`. Attachment errors raise its more specific subclass `MailAttachmentException`. See [sending and results](sending-and-results.md) for delivery outcomes and [the composer tests](../../../../tests/mail/test_composer.py) for MIME, storage, and cancellation behavior.

[Module index](README.md) · [Español](../es/composing-mail.md)
