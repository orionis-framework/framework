# Enviar correo e interpretar resultados

Usa `Mail` de `orionis.support.facades` en una aplicación Orionis iniciada o inyecta `IMailManager` de `orionis.mail.contracts` en una acción o servicio. `MailProvider` registra el manager y el compositor como singletons y vincula la fachada durante el arranque. El compositor resuelve `IViewEngine` e `IStorageManager` al construirse, incluso en aplicaciones que envían texto literal. El arranque normal HTTP o CLI ejecuta el proveedor. En un script independiente, usa `await app.boot()` y cierra con `await app.aclose()`.

## Elegir la operación de envío

`mailer()`, `to()` y los demás métodos fluidos devuelven cadenas independientes de forma síncrona. Conserva la cadena devuelta para usar sus opciones. Espera la operación de envío para construir la declaración, renderizar las vistas, leer los adjuntos y despachar el mensaje preparado. `mailer(name)` selecciona una entrada de la configuración y su campo `driver` determina el transporte.

| Llamada | Entradas |
| --- | --- |
| `await chain.send(mailable)` | Una instancia o clase `Mailable`. Proporciona el contexto en la declaración. |
| `await chain.send("emails.welcome", data, callback)` | Clave de una vista HTML, contexto opcional y configurador opcional. Omite `data` o usa `None` para un contexto vacío. |
| `await chain.send(Content(...), callback=callback)` | Contenido explícito, con su propio contexto opcional de vistas. |
| `await chain.raw(text, callback=None)` | Texto literal y un configurador opcional. |
| `await chain.html(html, callback=None)` | HTML literal y un configurador opcional. |

Pasa el primer argumento de `send()` por posición. Con `Content`, pasa `callback` por nombre. Los argumentos adicionales en el envío de un mailable, incluso `None` explícito, provocan `MailCompositionException`. Consulta la [referencia de API](api-reference.md) y la [composición de mensajes](composing-mail.md).

## Configurar un envío directo

El configurador se ejecuta una vez por envío directo y recibe un `Message` mutable con las opciones iniciales de la cadena. Puede definir remitente y asunto y añadir destinatarios o adjuntos. El cuerpo se declara en los argumentos de envío. Un configurador síncrono se ejecuta en el event loop que inició el envío. Si devuelve un valor awaitable, Orionis lo espera. Devuelve `None` o el `Message` recibido. Cualquier otro valor provoca `MailCompositionException`.

Ejecuta este ejemplo en un proceso independiente con Orionis instalado. Usa un directorio temporal y el driver de archivos, por lo que el resultado describe la publicación local de un mensaje MIME.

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

## Inyectar el manager y construir un mailable

Al pasar una clase `Mailable`, el manager pide al contenedor que la construya en cada envío. Pasa una instancia si tu aplicación ya dispone de los valores que requiere el constructor. Este ejemplo usa una aplicación iniciada con remitente y mailer predeterminados configurados. El contenedor proporciona `IMailManager` cuando ejecuta `send_status` como acción o mediante `app.invoke(send_status)`.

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

## Interpretar resultados y fallos

| Estado | Qué confirma el transporte integrado |
| --- | --- |
| `MailStatus.ACCEPTED` | SMTP aceptó la transacción para todos los destinatarios previstos. |
| `MailStatus.PARTIAL` | SMTP aceptó la transacción para algunos destinatarios y rechazó a otros. |
| `MailStatus.STORED` | El driver de archivos publicó un `.eml` completo y devolvió su ruta. |

El resultado incluye `message_id`, `mailer` y `driver` seleccionados, `recipients` previstos, `accepted_recipients` y un mapa de solo lectura `rejected_recipients` con los códigos SMTP y motivos de longitud limitada. La publicación en archivos incluye `file_path` y deja vacías las colecciones de aceptación y rechazo SMTP. La aceptación SMTP se limita a la respuesta del servidor durante la transacción. Protege las direcciones y los diagnósticos al registrar el resultado.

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

| Excepción | Qué revisar |
| --- | --- |
| `MailCompositionException` | Declaraciones o resultados del configurador inválidos, fallos al resolver un mailable o renderizar una vista, y problemas con adjuntos. `MailAttachmentException` identifica los fallos de adjuntos. |
| `MailConfigurationException` | Selección o ajustes del mailer inválidos, drivers sin registrar o un resultado inválido de la función que construye el transporte. |
| `MailTransportException` | Fallo de la transacción SMTP o de la publicación local. Si SMTP rechaza a todos los destinatarios, el envío termina con esta excepción. |

La aplicación controla los reintentos. Para `PARTIAL`, separa los destinatarios rechazados y evalúa sus códigos antes de reintentar. Una desconexión tras el envío puede dejar el resultado sin confirmar. Al cancelar la espera, un worker SMTP o de archivos que ya esté en ejecución puede completar la operación. Trata un resultado incierto como potencialmente exitoso para evitar duplicados. Conserva registros propios de las operaciones si necesitas idempotencia.

## Ejecutar envíos concurrentes o delegarlos a una cola

Registra los drivers propios durante el arranque de los proveedores, antes de iniciar envíos concurrentes. Cada operación resuelve la configuración elegida e invoca la función que construye el transporte. Un envío SMTP individual abre una conexión para su transacción y la cierra al terminar. La preparación renderiza el texto y el HTML en orden y resuelve los adjuntos de forma secuencial antes de componer el MIME fuera del event loop. Para agrupar mensajes ya preparados, usa el [envío explícito de un lote SMTP](transports-and-extensions.md#enviar-un-lote-smtp-explícito).

Usa una [tarea en segundo plano adjunta](../../../background/docs/es/response-tasks.md) si el envío debe permanecer ligado al ciclo de la respuesta. Para trabajo durable, envía un job a [una cola](../../../queues/docs/es/jobs-and-dispatch.md) con una conexión persistente y una política explícita de reintentos. Guarda identificadores o valores serializables en el job, reconstruye la declaración y espera el envío en el worker. Aplica la misma política de resultados parciales o inciertos al reintentar un job.

[Índice del módulo](README.md) · [English](../en/sending-and-results.md)
