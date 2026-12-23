# Configurar SMTP, almacenamiento y transportes propios

Un mailer selecciona un destino configurado y su driver. Orionis compone el mensaje MIME completo antes de llamar a la factoría del transporte elegido. Usa SMTP para obtener la aceptación del servidor y `file` para desarrollo local o archivo.

## Configurar y seleccionar un mailer

Usa `Mail.mailer("archive")` para seleccionar la entrada `archive` en `mail.mailers`. Un mailer llamado `smtp` o `file` puede inferir el driver correspondiente. Con otro nombre, indica `driver` explícitamente. El gestor lee la entrada seleccionada para cada envío. Una entrada ausente o un driver desconocido provocan `MailConfigurationException`.

Define el mailer predeterminado, el remitente global opcional y los mailers con nombre en `config/mail.py` o en una llamada a `app.withConfigMail(...)` antes del arranque. Una llamada posterior sustituye los ajustes anteriores de correo para el arranque. La entidad `orionis.foundation.config.mail.Mail` admite la entidad convencional `Mailers` o un diccionario de entradas con nombre. La aplicación usa el remitente global cuando el mensaje carece de uno. Consulta el [arranque de la aplicación](../../../foundation/docs/es/README.md) y la [configuración de correo](../../../../config/mail.py).

| Ajuste | Entorno | Valor predeterminado |
| --- | --- | --- |
| Mailer predeterminado | `MAIL_MAILER` | `smtp` |
| Dirección del remitente global | `MAIL_FROM_ADDRESS` | Vacía |
| Nombre del remitente global | `MAIL_FROM_NAME` | `APP_NAME` u `Orionis` |
| URL SMTP | `MAIL_URL` | Vacía |
| Destino SMTP | `MAIL_HOST`, `MAIL_PORT` | Host vacío, puerto 587 |
| Cifrado SMTP | `MAIL_ENCRYPTION` | `TLS` |
| Credenciales SMTP | `MAIL_USERNAME`, `MAIL_PASSWORD` | Par vacío |
| Tiempo de espera del socket SMTP | `MAIL_TIMEOUT` | `None` |
| Ruta de salida de file | `MAIL_FILE_PATH` | `storage/mail` |

## Validar los ajustes SMTP antes de conectar

- `TLS` exige una actualización mediante STARTTLS. Si la actualización falla, se interrumpe la transacción. `SSL` negocia TLS antes del saludo SMTP. `none` o un valor de cifrado vacío habilitan texto claro. Orionis verifica el certificado y el nombre del host con el almacén de confianza del sistema y exige TLS 1.2 o posterior.
- Una URL `smtps://` selecciona TLS implícito y el puerto 465, salvo que la URL indique otro. Una URL `smtp://` aplica su host y el puerto que especifique, y conserva el cifrado configurado. Si la URL incluye credenciales, sustituye ambos campos. Codifica los caracteres reservados de las credenciales y omite rutas, consultas y fragmentos.
- Proporciona usuario y contraseña para autenticarte, o deja ambos vacíos. El host debe tener un valor y el puerto estar entre 1 y 65535. Los espacios y caracteres no imprimibles invalidan el host o la URL. Usa un entero positivo en segundos para limitar cada espera del socket. `None` deja esas esperas sin límite.
- Una parte local internacionalizada exige que el servidor anuncie SMTPUTF8 y 8BITMIME. El compositor normaliza los dominios internacionales a IDNA, por lo que la normalización del dominio por sí sola no exige esas extensiones.

`SmtpSettings.fromConfig()` resuelve y valida los ajustes efectivos sin abrir una conexión. Los motivos de rechazo ocultan las credenciales configuradas. Las excepciones de transacción resumen los fallos sin incluir la respuesta original del servidor. Excluye las URL SMTP y la configuración completa de los registros de aplicación.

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

## Interpretar la aceptación SMTP

La API normal abre una conexión por mensaje y ejecuta la transacción bloqueante en el ejecutor predeterminado del bucle. Una transacción confirmada devuelve `ACCEPTED` si todos los destinatarios fueron aceptados o `PARTIAL` si algunos fueron rechazados. Consulta `accepted_recipients` y `rejected_recipients` antes de decidir si conviene reintentar para algún destinatario. El rechazo total y otros fallos de transacción provocan `MailTransportException`. La transacción puede fallar después de que el servidor acepte el mensaje, así que registra esa incertidumbre y evita reintentos a ciegas. Estas señales corresponden a la aceptación SMTP y no confirman la entrega al buzón. Consulta [resultados y fallos](sending-and-results.md) y las [pruebas de SMTP](../../../../tests/mail/transports/test_smtp.py).

## Enviar un lote SMTP explícito

Usa `SmtpTransport.sendMany(messages, *, mailer, driver)` con un iterable de objetos `PreparedMail` ya compuestos. Acepta hasta 100 mensajes, lanza `ValueError` para un lote mayor y devuelve una tupla vacía si el lote está vacío. La conexión atiende a todo el lote y se cierra al terminar. Si están configuradas, la negociación TLS y la autenticación se realizan una sola vez por sesión. Los resultados mantienen el orden de los mensajes. El proceso comparte cuatro trabajadores de lotes y 16 plazas de espera. Cuando se agota la capacidad, se lanza `WorkQueueFullError` de `orionis.support.concurrency` antes de abrir una conexión SMTP.

Si falla una transacción, `MailBatchException.completed` conserva los resultados confirmados previos, incluidos posibles resultados parciales. `failed_index` es el índice desde cero del primer mensaje sin completar. Un fallo de conexión o negociación produce el índice 0. El transporte se detiene tras el fallo y no reintenta. Si se cancela un lote en curso, se espera a que termine el trabajador y libere la conexión. Un envío SMTP o file normal usa el ejecutor predeterminado y una operación nativa ya iniciada puede terminar tras la cancelación del consumidor. Consulta las [pruebas de lotes](../../../../tests/mail/transports/test_smtp_batch.py).

Este ejemplo sustituye el cliente SMTP por uno de pruebas. Comprueba la aceptación total y parcial en una sola sesión, sin abrir un socket.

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

## Almacenar un mensaje completo como archivo EML

El transporte file escribe un archivo temporal en el directorio de destino, vacía su búfer y sincroniza el archivo, y publica un nombre `.eml` aleatorio mediante un enlace duro. El archivo final aparece completo y una colisión falla sin sustituir el archivo existente. La publicación requiere que el sistema de archivos admita enlaces duros. Un resultado satisfactorio es `STORED` con `file_path` y datos de aceptación SMTP vacíos. La operación almacena los bytes MIME y no programa ninguna entrega.

La factoría integrada resuelve las rutas relativas desde el directorio base de la aplicación y usa las absolutas tal como se indican. En Windows rechaza las rutas relativas a una unidad o a su raíz. Elige el destino en la configuración de la aplicación, protege los cuerpos, las direcciones visibles y los adjuntos almacenados, y gestiona la retención de ese directorio. Consulta las [pruebas del transporte file](../../../../tests/mail/transports/test_file.py).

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

## Registrar un driver propio

Implementa `IMailTransport.send(message, *, mailer, driver) -> MailResult` como método asíncrono. Para entregar el mensaje, usa el remitente y los destinatarios de `PreparedMail`. Los datos MIME omiten las cabeceras Bcc aunque el sobre de transporte incluya esos destinatarios. Informa de la aceptación cuando el transporte la confirme.

Llama a `manager.extend(driver, factory)` durante el arranque, antes de los envíos concurrentes. La factoría puede ser síncrona o asíncrona. Recibe la aplicación y una copia de solo lectura de la configuración con el nombre del driver normalizado. Se ejecuta una vez por envío tras la preparación y debe devolver una instancia de `IMailTransport`. Para reutilizar un transporte sin estado, resuélvelo mediante el contenedor dentro de la factoría. Los nombres duplicados, las factorías inválidas y volver a registrar `smtp` o `file` provocan `MailConfigurationException`.

El ejemplo reutiliza la factoría file integrada con un driver propio y pasa por el flujo normal del gestor. Usa un directorio temporal y el contenedor real de la aplicación.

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

[Índice del módulo](README.md) · [Referencia de API](api-reference.md) · [Contrato de transporte](../../contracts/transport.py) · [Gestor](../../manager.py) · [English](../en/transports-and-extensions.md)
