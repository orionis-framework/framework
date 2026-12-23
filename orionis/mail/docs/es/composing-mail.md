# Componer correo

Declara los destinatarios y el contenido antes de enviar. Puedes construir `Envelope`, `Address`, `Content` y `Attachment` sin iniciar Orionis. Inicia una aplicación para usar la fachada `Mail` con el motor de vistas, los discos de almacenamiento y los mailers configurados.

## Elegir el cuerpo del mensaje

| Entrada | Llamada |
| --- | --- |
| Texto plano literal | `await pending.raw(text, callback=None)` |
| HTML literal | `await pending.html(html, callback=None)` |
| Plantilla HTML con contexto | `await pending.send("emails.welcome", {"name": name})` |
| Alternativas explícitas de texto y HTML | `await pending.send(Content(...))` |
| Declaración reutilizable | `await pending.send(mailable)` |

Cada `Content` exige al menos un cuerpo. Usa `view` o `html` para HTML, y `text_view` o `text` para texto plano. Los dos tipos de cuerpo pueden coexistir. Una cadena literal vacía cuenta como cuerpo. El identificador de una plantilla debe tener contenido. Con el motor de vistas estándar, `emails.welcome` se resuelve como `emails/welcome.html`. Usa una ruta explícita como `emails/welcome.txt` para una plantilla de texto plano. El motor usa el mismo diccionario `data` explícito para ambas vistas.

Las claves del contexto deben ser cadenas. Orionis toma una copia de los contenedores, como diccionarios y listas, y rechaza los que tienen ciclos. Los valores como los objetos de aplicación conservan su identidad. Prefiere datos simples para las plantillas, sobre todo si reutilizas una declaración. El HTML literal se usa directamente. Para contenido dinámico usa el motor de vistas y su configuración de escape. [Renderizado de vistas](../../../view/docs/es/README.md)

## Definir remitente y destinatarios

`Address` recibe un buzón y, por separado, un nombre visible opcional. Orionis normaliza el dominio a ASCII en minúsculas mediante IDNA y conserva las mayúsculas y minúsculas de la parte local. Se rechazan los caracteres de control en encabezados. Un buzón con caracteres Unicode en la parte local necesita SMTPUTF8 para enviarse por SMTP. Los nombres visibles Unicode se codifican como encabezados normales. Consulta la [configuración de SMTP](transports-and-extensions.md).

`Envelope` elimina duplicados dentro de cada lista de direcciones según el buzón normalizado. La lista de destinatarios de transporte elimina duplicados de la unión en orden To, Cc, Bcc. `reply_to` solo define el encabezado de respuesta. Se rechaza un buzón presente en To/Cc y también en Bcc. Bcc queda fuera de los encabezados MIME, pero sus destinatarios se conservan en el sobre de transporte y pueden aparecer en `MailResult`. Limita el acceso a los resultados que incluyan destinatarios ocultos.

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

## Reutilizar declaraciones y crear envíos independientes

Implementa `envelope()` y `content()` como métodos síncronos de un `Mailable`. Sobrescribe `attachments()` para devolver una secuencia de declaraciones cuando haga falta. Orionis llama a estos métodos al enviar, así que prepara los datos necesarios antes de construir el mailable. Pasa la instancia a `send()` o pasa la clase para que el contenedor la construya en ese envío. El mailable lleva su propio contenido y `send()` rechaza argumentos adicionales de datos o callback en ese caso.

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

Los métodos fluidos devuelven ramas nuevas de `PendingMail`. Comparten el servicio configurado y cada una conserva sus propias opciones. El remitente y el asunto explícitos reemplazan los del mailable. Se agregan destinatarios, direcciones de respuesta y adjuntos. Si el sobre combinado carece de remitente, Orionis prueba `mail.from_address`. Para componer el mensaje se necesita un remitente y al menos un destinatario en To, Cc o Bcc.

El callback de un envío directo configura el `Message` mutable de esa operación. Parte de las opciones de la cadena y sus cambios escalares tienen prioridad en ese envío. La cadena original puede usarse después para otra rama. Consulta las [sobrecargas de envío y los callbacks](sending-and-results.md) y la [referencia de API](api-reference.md).

## Adjuntar un archivo de almacenamiento

Usa `Attachment.fromStorage(path, *, disk=None, name=None, mime_type=None)` con una ruta lógica relativa al disco. `disk=None` elige el disco predeterminado. El nombre visible personalizado debe ser un nombre de archivo sin ruta. El archivo se abre durante la composición y puede cambiar o desaparecer después de declararlo. Autoriza el acceso al archivo antes de preparar el adjunto.

El tipo MIME se toma del valor explícito, de los metadatos del disco o del nombre visible, en ese orden. Para tipos desconocidos se usa `application/octet-stream`. Un valor explícito o devuelto por el disco debe ser un par `tipo/subtipo` sin parámetros. El tipo MIME describe la parte y no valida el contenido del archivo. Los adjuntos se leen por completo antes de serializar el mensaje en memoria. Limita la cantidad y el tamaño total de los adjuntos en la aplicación. Para documentos grandes, considera un enlace de descarga autorizado. [Discos de almacenamiento](../../../storage/docs/es/README.md)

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

## Inspeccionar un mensaje compuesto con el driver file

Esta vista previa inicia una aplicación temporal, escribe un adjunto local y abre el archivo MIME guardado. Comprueba las dos alternativas de cuerpo y la ausencia del encabezado Bcc. También envía un segundo mensaje desde la rama fluida original para verificar el aislamiento de destinatarios. Ejecútala en un proceso Python aparte sobre un sistema de archivos que admita enlaces duros.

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

El renderizado y la lectura de adjuntos terminan antes de que el transporte envíe o escriba el mensaje. Los fallos de vistas y MIME lanzan `MailCompositionException`. Los errores de adjuntos lanzan su subclase `MailAttachmentException`. Consulta [envío y resultados](sending-and-results.md) para los resultados de entrega y las [pruebas del compositor](../../../../tests/mail/test_composer.py) para MIME, almacenamiento y cancelación.

[Índice del módulo](README.md) · [English](../en/composing-mail.md)
