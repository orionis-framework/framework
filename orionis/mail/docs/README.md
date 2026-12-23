# Mail in Orionis

`orionis.mail` builds a message from recipients, content, and attachments, composes it as MIME, and hands it to a configured transport. Send from a booted application with `Mail` or an injected `IMailManager`. Use the file mailer to inspect `.eml` output locally.

| Topic | English | Español |
| --- | --- | --- |
| Module overview | [English manual](en/README.md) | [Manual en español](es/README.md) |
| Recipients, bodies, and attachments | [Composing mail](en/composing-mail.md) | [Composición](es/composing-mail.md) |
| Send calls, results, and failures | [Sending and results](en/sending-and-results.md) | [Envíos y resultados](es/sending-and-results.md) |
| SMTP, file, and custom drivers | [Transports and extensions](en/transports-and-extensions.md) | [Transportes y extensiones](es/transports-and-extensions.md) |
| Public imports and signatures | [API reference](en/api-reference.md) | [Referencia de API](es/api-reference.md) |

[llms.txt](llms.txt) provides the public APIs, delivery rules, and minimal examples for coding agents.

## Compatibility examples

These bilingual examples also serve as fixtures for the [documentation tests](../../../tests/mail/test_docs.py). Call the functions that use `Mail` from a booted application with a configured sender and `file` mailer. The driver registration example uses `archive_factory` from the preceding block.

### Declare a sender and recipients

```python
from orionis.mail import Address, Content, Envelope

sender = Address("notifications@example.com", "Example App")
envelope = Envelope(
    subject="Welcome",
    from_address=sender,
    to=("ana@example.com", "ops@example.com"),
    reply_to="support@example.com",
)
content = Content(text="Welcome to Orionis.", html="<p>Welcome to Orionis.</p>")
assert envelope.recipients() == ("ana@example.com", "ops@example.com")
assert content.text == "Welcome to Orionis."
print(sender.asHeader())
```

### Declare a reusable mailable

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
assert mail.attachments() == ()
print(mail.content().text)
```

### Configure one message

```python
from orionis.mail import Attachment, Message


def configure_invoice(message: Message) -> Message:
    return (
        message.fromAddress("billing@example.com", "Billing")
        .to("ana@example.com", "Ana")
        .cc(["audit@example.com", "audit@example.com"])
        .subject("Invoice 42")
        .attach(Attachment.fromStorage("invoices/42.pdf"))
    )


message = Message()
assert configure_invoice(message) is message
```

### Declare a named storage attachment

```python
from orionis.mail import Attachment

attachment = Attachment.fromStorage(
    "reports/annual.pdf",
    disk="private",
    name="Annual Report.pdf",
    mime_type="application/pdf",
)
assert attachment.path == "reports/annual.pdf"
assert attachment.disk == "private"
assert attachment.name == "Annual Report.pdf"
print(attachment.mime_type)
```

### Build independent fluent branches

```python
import asyncio

from orionis.mail import MailResult, MailStatus, PendingMail


async def deliver(mailer, envelope, content, attachments):
    recipients = envelope.recipients()
    return MailResult(
        message_id="<branch@example.com>",
        mailer=mailer or "fixture",
        driver="fixture",
        status=MailStatus.ACCEPTED,
        recipients=recipients,
        accepted_recipients=recipients,
    )


async def verify_branches() -> None:
    base = PendingMail(deliver).to("default@example.com")
    first = base.to("first@example.com")
    second = base.to("second@example.com")
    assert (await base.raw("Base")).recipients == ("default@example.com",)
    assert (await first.raw("First")).recipients == (
        "default@example.com",
        "first@example.com",
    )
    assert (await second.raw("Second")).recipients == (
        "default@example.com",
        "second@example.com",
    )


asyncio.run(verify_branches())
```

### Publish a prepared message with the file transport

```python
import asyncio
from tempfile import TemporaryDirectory
from pathlib import Path
from orionis.mail.entities.prepared import PreparedMail
from orionis.mail.transports.file import FileTransport


async def main() -> None:
    prepared = PreparedMail(
        message_id="<example@example.com>",
        sender="a@example.com",
        recipients=("b@example.com",),
        mime=b"Subject: Example\r\n\r\nHello\r\n",
        smtp_utf8=False,
    )
    with TemporaryDirectory() as root:
        result = await FileTransport(Path(root)).send(
            prepared, mailer="file", driver="file"
        )
        assert result.file_path is not None
        assert result.file_path.read_bytes() == prepared.mime
        print(result.status)


asyncio.run(main())
```

### Validate SMTP settings without connecting

```python
from orionis.mail.entities.smtp_settings import SmtpSettings
from orionis.mail.enums.encryption import MailEncryption

settings = SmtpSettings.fromConfig(
    {
        "url": "smtps://user:secret@mail.example.com",
        "host": "ignored.example.com",
        "port": 587,
        "encryption": "TLS",
        "username": "",
        "password": "",
        "timeout": 10,
    }
)
assert settings.host == "mail.example.com"
assert settings.port == 465
assert settings.encryption is MailEncryption.SSL
assert "secret" not in repr(settings)
print(settings.host)
```

### Inspect a transport result

```python
from pathlib import Path
from orionis.mail import MailResult, MailStatus

result = MailResult(
    message_id="<stored@example.com>",
    mailer="archive",
    driver="file",
    status=MailStatus.STORED,
    recipients=("ana@example.com",),
    file_path=Path("archive/message.eml"),
)
assert result.status == "stored"
assert result.accepted_recipients == ()
assert result.file_path.name == "message.eml"
print(result.mailer)
```

### Configure a direct send callback

```python
from orionis.mail import Message
from orionis.support.facades import Mail


def configure_invoice(message: Message) -> None:
    message.fromAddress("billing@example.com", "Billing")
    message.to("ana@example.com", "Ana")
    message.subject("Your invoice")


async def send_invoice():
    return await Mail.mailer("file").raw("Invoice 42 is ready.", configure_invoice)
```

### Implement an asynchronous custom transport factory

```python
from collections.abc import Mapping
from pathlib import Path
from orionis.foundation.contracts.application import IApplication
from orionis.mail.contracts.transport import IMailTransport
from orionis.mail.transports.file import FileTransport


async def archive_factory(
    app: IApplication,
    config: Mapping[str, object],
) -> IMailTransport:
    path = Path(str(config.get("path", "storage/mail/archive")))
    if not path.is_absolute():
        path = app.basePath / path
    return FileTransport(path)
```

### Register the custom driver

```python
from orionis.mail.contracts import IMailManager


def register_archive(manager: IMailManager) -> None:
    manager.extend("custom_archive", archive_factory)
```

### Send through the application facade

```python
from orionis.mail import MailStatus, Message
from orionis.support.facades import Mail


def configure(message: Message) -> None:
    message.to("ana@example.com").subject("Status")


async def send_status():
    result = await Mail.mailer("file").raw("All systems operational", configure)
    assert result.status is MailStatus.STORED
    return result
```

### Send a mailable class through dependency injection

```python
from orionis.mail import Content, Envelope, Mailable, MailStatus
from orionis.support.facades import Mail


class StatusMail(Mailable):
    def envelope(self) -> Envelope:
        return Envelope(subject="Status")

    def content(self) -> Content:
        return Content(text="The report is ready.")


async def send_mailable():
    result = await Mail.mailer("file").to("ana@example.com").send(StatusMail)
    assert result.status is MailStatus.STORED
    return result
```
