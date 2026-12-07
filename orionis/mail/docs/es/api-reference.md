# Referencia de la API de correo

[Índice del módulo](README.md) · [English](../en/api-reference.md)

## Importaciones públicas

| Nombres | Importar desde |
| --- | --- |
| `Address`, `Attachment`, `Content`, `Envelope`, `MailResult`, `MailStatus`, `Mailable`, `Message`, `PendingMail` | [`orionis.mail`](../../__init__.py) |
| `IMailManager`, `IMailTransport` | [`orionis.mail.contracts`](../../contracts/__init__.py) |
| `Mail` | [`orionis.support.facades`](../../../support/facades/__init__.py) |
| `MessageCallback`, `TransportFactory`, `Recipients`, `Delivery` | [`orionis.mail.types`](../../types.py) |
| `MailOptions`, `PreparedMail`, `SmtpSettings` | [`orionis.mail.entities`](../../entities/__init__.py) |
| `MailEncryption` | [`orionis.mail.enums.encryption`](../../enums/encryption.py) |
| `FileTransport`, `SmtpTransport`, `create_file_transport`, `create_smtp_transport` | [`orionis.mail.transports`](../../transports/__init__.py) |
| `MailException` | [`orionis.mail.exceptions`](../../exceptions.py) |

## API fluida de envío

Usa los métodos terminales asíncronos de `Mail`, `IMailManager` o una rama de `PendingMail`. La fachada requiere una aplicación iniciada. Los métodos de configuración devuelven ramas separadas. Las variantes de `send()` para una vista o un contenido reciben el primer argumento por posición. Con `Content`, pasa el callback por nombre. Consulta [envíos y resultados](sending-and-results.md).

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

`await Mail.resolve()` obtiene el gestor de la aplicación. El proveedor registra `IMailManager` como singleton y fija la fachada `Mail`. Registra una factoría propia con `extend()` antes de enviar mediante el driver configurado. Consulta [transportes propios](transports-and-extensions.md).

## Mensaje del callback

El callback recibe un `Message` mutable para una sola operación. Puede modificarlo y devolver `None` o esa misma instancia. Un callback asíncrono puede proceder de la misma manera tras esperar su trabajo. Los métodos siguientes de `Message` devuelven el mismo objeto.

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

## Mailables reutilizables

Usa métodos síncronos para declarar un `Mailable`. Por defecto, `attachments()` devuelve una secuencia vacía. Pasa una instancia o pasa la clase al gestor configurado para que el contenedor la construya. Usa la API fluida para añadir destinatarios por envío o sustituir valores escalares del sobre. Consulta [composición](composing-mail.md).

```text
envelope() -> Envelope
content() -> Content
attachments() -> Sequence[Attachment]
```

## Direcciones, sobres, cuerpos y adjuntos

`Recipients` acepta una cadena, un `Address`, o una lista o tupla de esos valores. El sobre normaliza direcciones y devuelve los destinatarios del envío de `to`, `cc` y `bcc`, en ese orden. Las direcciones de respuesta pertenecen a las cabeceras. `Attachment` identifica un objeto de almacenamiento que se lee durante la preparación. `Content` declara texto o HTML literal, nombres de plantillas y datos de renderizado.

```text
Address(address: str, name: str | None = None)
Address.asHeader() -> HeaderAddress
Envelope(*, subject: str = '', from_address: str | Address | None = None, to: Recipients = (), cc: Recipients = (), bcc: Recipients = (), reply_to: Recipients = ())
Envelope.recipients() -> tuple[str, ...]
Content(*, view: str | None = None, html: str | None = None, text: str | None = None, text_view: str | None = None, data: Mapping[str, object] | None = None)
Attachment(*, path: str, disk: str | None = None, name: str | None = None, mime_type: str | None = None)
Attachment.fromStorage(path: str, *, disk: str | None = None, name: str | None = None, mime_type: str | None = None) -> Self
```

## Resultados y errores de entrega

`MailResult` expone `message_id`, `mailer`, `driver`, `status`, `recipients`, `accepted_recipients`, `rejected_recipients` y `file_path`. Los últimos tres tienen como valores por defecto una tupla vacía, un diccionario vacío y `None`. SMTP puede devolver `MailStatus.ACCEPTED` o `MailStatus.PARTIAL`. `MailStatus.STORED` indica que el transporte de archivos publicó el mensaje localmente. El resultado describe lo que informó el transporte.

- `MailConfigurationException` Falta el remitente configurado o la configuración de mailer, driver o transporte es inválida.
- `MailCompositionException` Entrada del mensaje inválida, callback incompatible o fallo de renderizado.
- `MailAttachmentException` Falló la búsqueda, validación o lectura de un adjunto. Es un error de composición.
- `MailTransportException` El transporte no pudo completar el envío o SMTP rechazó todos los destinatarios.
- `MailBatchException` Error al enviar un lote. Expone los resultados `completed` y el índice `failed_index` del primer envío sin completar.

Estos errores derivan de `MailException`. Consulta [la interpretación de resultados y cancelaciones](sending-and-results.md) para determinar qué implica cada fallo para el llamador.

## Interfaz del transporte

`IMailTransport.send()` recibe un `PreparedMail` y devuelve un `MailResult`. Los transportes integrados implementan esa firma. `SmtpTransport.sendMany()` envía mensajes ya preparados en una sola conexión SMTP y se invoca en el transporte. Consulta [la configuración, la gestión de conexiones y los lotes](transports-and-extensions.md).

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
