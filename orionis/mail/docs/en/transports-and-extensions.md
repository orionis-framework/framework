# Configure SMTP, file storage, and custom transports

A mailer selects a configured destination and its driver. Orionis composes the complete MIME message before it calls the selected transport factory. Choose SMTP for server acceptance and `file` for local development or archiving.

## Configure and select a mailer

Use `Mail.mailer("archive")` to select the `archive` entry under `mail.mailers`. A mailer named `smtp` or `file` can infer the matching driver. A different name requires an explicit `driver`. The manager reads the selected entry for each send. Missing entries and unknown drivers raise `MailConfigurationException`.

Set the default mailer, the optional global sender, and the named mailers in `config/mail.py` or in one call to `app.withConfigMail(...)` before application boot. A later call replaces the previous bootstrap overrides for mail. The configuration entity `orionis.foundation.config.mail.Mail` accepts the conventional `Mailers` entity or a dictionary of named entries. The app uses the global sender when the message supplies none. See the [application bootstrap](../../../foundation/docs/en/README.md) and [mail configuration](../../../../config/mail.py).

| Setting | Environment | Default |
| --- | --- | --- |
| Default mailer | `MAIL_MAILER` | `smtp` |
| Global sender address | `MAIL_FROM_ADDRESS` | Empty |
| Global sender name | `MAIL_FROM_NAME` | `APP_NAME` or `Orionis` |
| SMTP URL | `MAIL_URL` | Empty |
| SMTP endpoint | `MAIL_HOST`, `MAIL_PORT` | Empty host, port 587 |
| SMTP encryption | `MAIL_ENCRYPTION` | `TLS` |
| SMTP credentials | `MAIL_USERNAME`, `MAIL_PASSWORD` | Empty pair |
| SMTP socket timeout | `MAIL_TIMEOUT` | `None` |
| File output path | `MAIL_FILE_PATH` | `storage/mail` |

## Validate SMTP settings before connecting

- `TLS` requires a STARTTLS upgrade. When the upgrade fails, the transaction aborts. `SSL` negotiates TLS before the SMTP greeting. `none` or an empty encryption setting enables plaintext. Orionis verifies the certificate and hostname using the system trust store and requires TLS 1.2 or newer.
- An `smtps://` URL sets implicit TLS and port 465 unless the URL specifies a port. An `smtp://` URL applies its hostname and any explicit port and keeps the configured encryption. A URL with credentials overrides both credential fields. Encode reserved characters in credentials and omit paths, query strings, and fragments.
- Supply both the username and password for authentication, or leave both empty. The host must be nonempty, with a port from 1 to 65535. Whitespace and nonprintable characters in host or URL are invalid. Use a positive integer socket timeout in seconds to bound individual socket waits. `None` leaves those waits unbounded.
- An international mailbox local part requires the server to advertise both SMTPUTF8 and 8BITMIME. The composer normalizes international domains to IDNA, so domain normalization alone does not require those extensions.

`SmtpSettings.fromConfig()` resolves and validates the effective configuration without opening a connection. Recipient rejection lines redact configured credentials. Transaction exceptions summarize failures without including the raw server reply. Keep SMTP URLs and full settings out of logs.

```python
from orionis.mail.entities.smtp_settings import SmtpSettings
from orionis.mail.enums.encryption import MailEncryption


settings = SmtpSettings.fromConfig(
    {
        "url": "smtps://mailer.example.com",
        "host": "unused.example.com",
        "port": 587,
        "encryption": "TLS",
        "timeout": 10,
    }
)
assert settings.host == "mailer.example.com"
assert settings.port == 465
assert settings.encryption is MailEncryption.SSL
```

## Interpret SMTP acceptance

The ordinary API makes one connection per message and runs the blocking transaction on the event loop's default executor. A confirmed transaction returns `ACCEPTED` if every recipient was accepted or `PARTIAL` if some were refused. Check `accepted_recipients` and `rejected_recipients` before deciding whether to retry any recipients. Complete refusal and other transaction failures raise `MailTransportException`. The transaction can fail after a server accepts the message, so record that uncertainty and avoid blind retries. These signals cover SMTP acceptance and cannot confirm inbox delivery. See [results and failures](sending-and-results.md) and the [SMTP tests](../../../../tests/mail/transports/test_smtp.py).

## Send an explicit SMTP batch

Use `SmtpTransport.sendMany(messages, *, mailer, driver)` with an iterable of already composed `PreparedMail` objects. It accepts at most 100 messages, raises `ValueError` for a larger batch, and returns an empty tuple for an empty batch. The connection serves the entire batch and then closes. The session negotiates TLS and authenticates once when configured to do so. Results follow message order. Four batch workers and 16 pending slots are shared in the process. When admission is full, `WorkQueueFullError` from `orionis.support.concurrency` is raised before opening an SMTP connection.

If a transaction raises, `MailBatchException.completed` holds the confirmed prefix, which may include partial results. `failed_index` is the zero-based index of the first uncompleted message. A connection or negotiation failure yields index 0. The transport stops at the failure and does not retry. Cancellation of running batch work waits for the worker to finish and release the connection. An ordinary SMTP or file send uses the default executor and native work already running can finish after its caller cancels. See the [batch tests](../../../../tests/mail/transports/test_smtp_batch.py).

This example substitutes a recording SMTP client. It verifies full and partial acceptance using one session, without opening a socket.

```python
import asyncio
from unittest.mock import Mock, patch

from orionis.mail import MailStatus
from orionis.mail.entities.prepared import PreparedMail
from orionis.mail.entities.smtp_settings import SmtpSettings
from orionis.mail.transports import SmtpTransport


async def main() -> None:
    settings = SmtpSettings.fromConfig({"host": "mailer.example.com", "timeout": 5})
    transport = SmtpTransport(settings)
    messages = [
        PreparedMail(
            message_id=f"<batch-{index}@example.com>",
            sender="reports@example.com",
            recipients=("ana@example.com", "lee@example.com"),
            mime=f"Subject: Batch {index}\r\n\r\nHello\r\n".encode(),
            smtp_utf8=False,
        )
        for index in range(2)
    ]

    connection = Mock()
    connection.connect.return_value = (220, b"ready")
    connection.sendmail.side_effect = [
        {},
        {"lee@example.com": (550, b"mailbox unavailable")},
    ]
    with patch(
        "orionis.mail.transports.smtp.smtplib.SMTP", return_value=connection
    ) as smtp:
        first, second = await transport.sendMany(
            messages, mailer="notifications", driver="smtp"
        )

    assert first.status is MailStatus.ACCEPTED
    assert second.status is MailStatus.PARTIAL
    assert second.accepted_recipients == ("ana@example.com",)
    assert second.rejected_recipients["lee@example.com"][0] == 550
    smtp.assert_called_once()
    assert connection.sendmail.call_count == 2
    connection.close.assert_called_once()


asyncio.run(main())
```

## Store a complete message as an EML file

The file transport writes a temporary file in the target directory, flushes and syncs it, and publishes a random `.eml` name using a hard link. The final file appears whole and a collision fails without replacing the existing file. Publication requires filesystem hard-link support. A successful result is `STORED` with `file_path` and empty SMTP acceptance data. This operation stores MIME bytes and schedules no delivery.

The built-in factory resolves relative paths from the application base directory and uses absolute paths as supplied. On Windows it rejects a drive-relative or root-relative path. Choose the destination in application configuration, protect stored bodies, visible addresses, and attachments, and manage retention for that directory. See the [file transport tests](../../../../tests/mail/transports/test_file.py).

```python
import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory

from orionis.mail import MailStatus
from orionis.mail.entities.prepared import PreparedMail
from orionis.mail.transports import FileTransport


async def main() -> None:
    prepared = PreparedMail(
        message_id="<example@example.com>",
        sender="reports@example.com",
        recipients=("ana@example.com",),
        mime=b"Subject: Example\r\n\r\nHello\r\n",
        smtp_utf8=False,
    )
    with TemporaryDirectory() as directory:
        result = await FileTransport(Path(directory)).send(
            prepared, mailer="file", driver="file"
        )
        assert result.status is MailStatus.STORED
        assert result.file_path is not None
        assert result.file_path.read_bytes() == prepared.mime
        assert result.accepted_recipients == ()


asyncio.run(main())
```

## Register a custom driver

Implement `IMailTransport.send(message, *, mailer, driver) -> MailResult` as an asynchronous method. Use the separate sender and recipients on `PreparedMail` for delivery. Its MIME data omits Bcc headers even when the transport envelope includes those recipients. Report acceptance only after confirmation by the transport.

Call `manager.extend(driver, factory)` during startup before concurrent sends. The factory can be synchronous or asynchronous. It receives the application and a copied, read-only configuration mapping with the normalized driver name. It runs once per send after preparation and must return an `IMailTransport` instance. To reuse a stateless transport, resolve it through the container inside the factory. Duplicate names, invalid factories, and re-registration of `smtp` or `file` raise `MailConfigurationException`.

The example below reuses the built-in file factory under a custom driver and exercises the normal manager pipeline. It uses a temporary directory and the real application container.

```python
import asyncio
from collections.abc import Mapping
from pathlib import Path
from secrets import token_bytes
from tempfile import TemporaryDirectory

from orionis import Application
from orionis.foundation.contracts.application import IApplication
from orionis.mail import MailStatus
from orionis.mail.contracts import IMailManager, IMailTransport
from orionis.mail.transports import create_file_transport


async def archive_factory(
    app: IApplication, config: Mapping[str, object]
) -> IMailTransport:
    return create_file_transport(app, config)


async def main(root: Path) -> None:
    app = Application(base_path=root)
    app.withConfigApp(key=token_bytes(32))
    app.withConfigMail(
        default="archive",
        from_address={"address": "reports@example.com", "name": "Reports"},
        mailers={
            "archive": {"driver": "custom_archive", "path": "storage/mail/archive"},
        },
    )
    await app.boot()
    try:
        manager = await app.make(IMailManager)
        manager.extend("custom_archive", archive_factory)

        result = (
            await manager.mailer("archive").to("ana@example.com").raw("Saved report")
        )
        assert result.driver == "custom_archive"
        assert result.status is MailStatus.STORED
        assert result.file_path is not None
        assert result.file_path.parent == root / "storage" / "mail" / "archive"
    finally:
        await app.aclose()


with TemporaryDirectory() as directory:
    asyncio.run(main(Path(directory)))
```

[Module index](README.md) · [API reference](api-reference.md) · [Transport contract](../../contracts/transport.py) · [Manager](../../manager.py) · [Español](../es/transports-and-extensions.md)
