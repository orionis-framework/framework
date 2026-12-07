# Mail API reference

[Module index](README.md) · [Español](../es/api-reference.md)

## Public imports

| Names | Import from |
| --- | --- |
| `Address`, `Attachment`, `Content`, `Envelope`, `MailResult`, `MailStatus`, `Mailable`, `Message`, `PendingMail` | [`orionis.mail`](../../__init__.py) |
| `IMailManager`, `IMailTransport` | [`orionis.mail.contracts`](../../contracts/__init__.py) |
| `Mail` | [`orionis.support.facades`](../../../support/facades/__init__.py) |
| `MessageCallback`, `TransportFactory`, `Recipients`, `Delivery` | [`orionis.mail.types`](../../types.py) |
| `MailOptions`, `PreparedMail`, `SmtpSettings` | [`orionis.mail.entities`](../../entities/__init__.py) |
| `MailEncryption` | [`orionis.mail.enums.encryption`](../../enums/encryption.py) |
| `FileTransport`, `SmtpTransport`, `create_file_transport`, `create_smtp_transport` | [`orionis.mail.transports`](../../transports/__init__.py) |
| `MailException` | [`orionis.mail.exceptions`](../../exceptions.py) |

## Fluent sending API

Use the async terminal methods on `Mail`, `IMailManager`, or a `PendingMail` branch. The facade requires application startup. Branch methods return separate builders. The view and content forms of `send()` take the first argument positionally. With `Content`, supply the callback by keyword. See [sending and results](sending-and-results.md).

```text
PendingMail(delivery: Delivery, options: MailOptions | None = None, mailable_builder: Callable[[type[Mailable]], Awaitable[Mailable]] | None = None)
mailer(name: str) -> PendingMail
fromAddress(address: str | Address, name: str | None = None) -> PendingMail
to(addresses: Recipients, name: str | None = None) -> PendingMail
cc(addresses: Recipients, name: str | None = None) -> PendingMail
bcc(addresses: Recipients, name: str | None = None) -> PendingMail
replyTo(addresses: Recipients, name: str | None = None) -> PendingMail
subject(value: str) -> PendingMail
attach(attachment: Attachment) -> PendingMail
async send(mailable: Mailable | type[Mailable], /) -> MailResult
async send(view: str, /, data: Mapping[str, object] | None = None, callback: MessageCallback | None = None) -> MailResult
async send(content: Content, /, *, callback: MessageCallback | None = None) -> MailResult
async raw(text: str, callback: MessageCallback | None = None) -> MailResult
async html(html: str, callback: MessageCallback | None = None) -> MailResult
```

```text
async Mail.resolve(*args: object, **kwargs: object) -> IMailManager
IMailManager.extend(driver: str, factory: TransportFactory) -> None
```

`await Mail.resolve()` obtains the application manager. The provider binds `IMailManager` as a singleton and pins the `Mail` facade. Register a custom factory with `extend()` before sending through its configured driver. See [custom transports](transports-and-extensions.md).

## Callback message

A callback receives a mutable `Message` for one operation. It can modify the supplied message and return `None` or that same instance. An async callback can do the same after awaiting its own work. The `Message` mutators below return the same object.

```text
Message(options: MailOptions | None = None)
fromAddress(address: str | Address, name: str | None = None) -> Self
to(addresses: Recipients, name: str | None = None) -> Self
cc(addresses: Recipients, name: str | None = None) -> Self
bcc(addresses: Recipients, name: str | None = None) -> Self
replyTo(addresses: Recipients, name: str | None = None) -> Self
subject(value: str) -> Self
attach(attachment: Attachment) -> Self
```

## Reusable mailables

Use synchronous methods to declare a `Mailable`. The default `attachments()` returns an empty sequence. Pass an instance, or pass a class through the configured manager so the container can build it. Use the fluent builder to add per-send recipients or override scalar envelope fields. See [composing mail](composing-mail.md).

```text
envelope() -> Envelope
content() -> Content
attachments() -> Sequence[Attachment]
```

## Addresses, envelopes, bodies, and attachments

`Recipients` accepts a string, an `Address`, or a list or tuple of those values. An envelope normalizes addresses and returns delivery recipients from `to`, `cc`, and `bcc` in that order. Reply-to addresses are header metadata. `Attachment` names a storage object to read when preparing the message. A `Content` object supplies literal text or HTML, template names, and rendering data.

```text
Address(address: str, name: str | None = None)
Address.asHeader() -> HeaderAddress
Envelope(*, subject: str = '', from_address: str | Address | None = None, to: Recipients = (), cc: Recipients = (), bcc: Recipients = (), reply_to: Recipients = ())
Envelope.recipients() -> tuple[str, ...]
Content(*, view: str | None = None, html: str | None = None, text: str | None = None, text_view: str | None = None, data: Mapping[str, object] | None = None)
Attachment(*, path: str, disk: str | None = None, name: str | None = None, mime_type: str | None = None)
Attachment.fromStorage(path: str, *, disk: str | None = None, name: str | None = None, mime_type: str | None = None) -> Self
```

## Delivery results and errors

`MailResult` exposes `message_id`, `mailer`, `driver`, `status`, `recipients`, `accepted_recipients`, `rejected_recipients`, and `file_path`. The last three default to an empty tuple, an empty mapping, and `None`. SMTP can return `MailStatus.ACCEPTED` or `MailStatus.PARTIAL`. `MailStatus.STORED` describes local publication by the file transport. The result describes the transport outcome at submission or local publication.

- `MailConfigurationException` Missing configured sender or invalid mailer, driver, or transport settings.
- `MailCompositionException` Invalid message input, callback behavior, or rendering failure.
- `MailAttachmentException` Attachment lookup, validation, or reading failed. This is a composition error.
- `MailTransportException` The transport could not complete the send or every SMTP recipient was refused.
- `MailBatchException` A batch transport error with `completed` results and the first uncompleted `failed_index`.

These errors derive from `MailException`. See [result interpretation and cancellation](sending-and-results.md) for deciding what a failure means for the caller.

## Transport boundary

`IMailTransport.send()` accepts a `PreparedMail` and returns a `MailResult`. The built-in transports implement that signature. `SmtpTransport.sendMany()` sends prepared messages over one SMTP connection and is available on the transport itself. See [transport configuration, connection ownership, and batching](transports-and-extensions.md).

```text
PreparedMail(*, message_id: str, sender: str, recipients: tuple[str, ...], mime: bytes, smtp_utf8: bool)
async IMailTransport.send(message: PreparedMail, *, mailer: str, driver: str) -> MailResult
FileTransport(path: Path)
SmtpSettings.fromConfig(config: Mapping[str, object]) -> Self
SmtpTransport(settings: SmtpSettings)
async SmtpTransport.sendMany(messages: Iterable[PreparedMail], *, mailer: str, driver: str) -> tuple[MailResult, ...]
create_file_transport(app: IApplication, config: Mapping[str, object]) -> IMailTransport
create_smtp_transport(app: IApplication, config: Mapping[str, object]) -> IMailTransport
```
