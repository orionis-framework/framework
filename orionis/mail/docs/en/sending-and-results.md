# Send mail and interpret results

Use `Mail` from `orionis.support.facades` in a running Orionis application, or inject `IMailManager` from `orionis.mail.contracts` into an action or service. `MailProvider` binds the singleton manager and composer and pins the facade during startup. The composer resolves `IViewEngine` and `IStorageManager` when it is constructed, including for applications that send literal text. Normal HTTP and CLI startup runs the provider. In a standalone script, pair `await app.boot()` with `await app.aclose()`.

## Choose a terminal operation

`mailer()`, `to()` and other fluent methods return independent chains synchronously. Retain the returned chain to use its options. Await the terminal call to build the declaration, render views, read attachments and dispatch the prepared message. `mailer(name)` selects an entry in the application's mail configuration, whose `driver` selects the transport.

| Call | Inputs |
| --- | --- |
| `await chain.send(mailable)` | A `Mailable` instance or class. Supply context through the declaration. |
| `await chain.send("emails.welcome", data, callback)` | An HTML view key, optional context mapping and optional configurator. Omit `data` or use `None` for an empty context. |
| `await chain.send(Content(...), callback=callback)` | Explicit content, including its own optional view context. |
| `await chain.raw(text, callback=None)` | Literal plain text and an optional configurator. |
| `await chain.html(html, callback=None)` | Literal HTML and an optional configurator. |

Pass the first argument to `send()` positionally. With `Content`, pass `callback` by name. Additional arguments on the mailable form, even explicit `None`, raise `MailCompositionException`. See the [API reference](api-reference.md) and [message composition](composing-mail.md).

## Configure a direct send

The configurator runs once per direct send and receives a fresh, mutable `Message` initialized from the chain. It can set the sender and subject and add recipients or attachments. Body declarations stay in the terminal arguments. A synchronous configurator runs on the calling event loop. An awaitable result is awaited. Return `None` or the received `Message`; any other return value raises `MailCompositionException`.

Run this example in a standalone process with Orionis installed. It uses a temporary directory and selects the file driver, so the result describes local MIME publication.

```python
import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory

from orionis import Application
from orionis.mail import Content, MailStatus, Message
from orionis.support.facades import Mail


async def publish_report(root: Path) -> None:
    app = Application(base_path=root)
    app.withConfigApp(key=b"x" * 32)
    app.withConfigMail(
        default="archive",
        from_address={"address": "reports@example.com"},
        mailers={"archive": {"driver": "file", "path": "outbox"}},
    )

    async def address_report(message: Message) -> Message:
        return message.to("ana@example.com").subject("Monthly report")

    await app.boot()
    try:
        result = await Mail.send(
            Content(text="Your report is ready."),
            callback=address_report,
        )
        assert result.status is MailStatus.STORED
        assert result.mailer == "archive"
        assert result.recipients == ("ana@example.com",)
        assert result.accepted_recipients == ()
        path = result.file_path
        assert path is not None and path.parent == root / "outbox"
        assert b"Your report is ready." in path.read_bytes()
    finally:
        await app.aclose()


with TemporaryDirectory() as directory:
    asyncio.run(publish_report(Path(directory)))
```

## Inject the manager and construct a mailable

Passing a `Mailable` class asks the manager to build it through the application container on each send. Pass an instance when your application already has the values required by its constructor. This example uses an initialized application with a configured sender and default mailer. The container supplies `IMailManager` when it invokes `send_status` as an action or through `app.invoke(send_status)`.

```python
from orionis.mail import Content, Envelope, Mailable, MailResult
from orionis.mail.contracts import IMailManager


class StatusText:
    def render(self) -> str:
        return "All systems operational."


class StatusMail(Mailable):
    def __init__(self, status_text: StatusText) -> None:
        self.status_text = status_text

    def envelope(self) -> Envelope:
        return Envelope(subject="Status")

    def content(self) -> Content:
        return Content(text=self.status_text.render())


async def send_status(mail: IMailManager) -> MailResult:
    return await mail.to("ana@example.com").send(StatusMail)
```

## Interpret results and failures

| Status | What the built-in transport confirms |
| --- | --- |
| `MailStatus.ACCEPTED` | SMTP accepted the transaction for every intended recipient. |
| `MailStatus.PARTIAL` | SMTP accepted the transaction for some recipients and refused others. |
| `MailStatus.STORED` | The file driver published a complete `.eml` and returned its path. |

The result records the `message_id`, selected `mailer` and `driver`, intended `recipients`, `accepted_recipients`, and a read-only `rejected_recipients` mapping to SMTP codes and bounded reasons. `file_path` is populated for file publication, which leaves the SMTP acceptance and rejection collections empty. SMTP acceptance ends at the server's response to the transaction. Keep recipient addresses and diagnostics private when recording outcomes.

```python
from orionis.mail import MailResult, MailStatus


result = MailResult(
    message_id="<report@example.com>",
    mailer="notifications",
    driver="smtp",
    status=MailStatus.PARTIAL,
    recipients=("ana@example.com", "ops@example.com"),
    accepted_recipients=("ana@example.com",),
    rejected_recipients={"ops@example.com": (450, "Try again later")},
)
assert result.status is MailStatus.PARTIAL
assert result.accepted_recipients == ("ana@example.com",)
assert result.rejected_recipients["ops@example.com"][0] == 450
```

| Exception | What to check |
| --- | --- |
| `MailCompositionException` | Invalid declarations or callback outcomes, failed mailable resolution, rendering errors or attachment problems. `MailAttachmentException` specializes attachment failures. |
| `MailConfigurationException` | Invalid mailer selection or settings, unregistered drivers or invalid factory results. |
| `MailTransportException` | SMTP transaction or file publication failure. Total SMTP refusal raises here, so there is no rejection result to inspect. |

Retries are controlled by the application. For `PARTIAL`, isolate the rejected recipients and evaluate their codes before retrying. A disconnect after submission can leave the outcome uncertain. Cancelling the await can also leave an already-running SMTP or file worker completing the operation. Treat an uncertain outcome as potentially successful to avoid duplicate sends. Use your own operation records when a workflow needs idempotency.

## Run concurrent sends or hand work to a queue

Register custom drivers during provider startup, before concurrent sends begin. Each operation resolves the selected settings and calls the transport factory. A single SMTP send opens one connection for its transaction and closes it afterward. Preparation renders text and HTML in order and resolves attachments sequentially before composing MIME off the event loop. For a bounded batch of already prepared messages, use the [explicit SMTP batch operation](transports-and-extensions.md#send-an-explicit-smtp-batch).

Use an attached [background task](../../../background/docs/en/response-tasks.md) when response completion should own the send. For durable work, dispatch a job through [queues](../../../queues/docs/en/jobs-and-dispatch.md) using a persistent connection and an explicit retry policy. Store serializable identifiers or inputs in the job, then rebuild the declaration and await the mail manager inside the worker. Apply the same policy for partial or uncertain outcomes when retrying a job.

[Module index](README.md) · [Español](../es/sending-and-results.md)
