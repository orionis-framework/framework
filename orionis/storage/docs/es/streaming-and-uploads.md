# Transmitir contenido y guardar uploads

[Índice de Storage](README.md) · [Referencia de API](api-reference.md) · [English](../en/streaming-and-uploads.md)

## Elegir entre bytes, chunks y handles

`read()` materializa el objeto completo. Para un consumidor incremental utiliza `async for chunk in file.readStream(chunk_size=65536)`. `writeStream()` consume un iterable async de bytes y solo pide el siguiente chunk después del trabajo correspondiente. No todas las implementaciones usan la misma cantidad de memoria: memory acumula todos los chunks; cloud spolea la entrada a un temporal antes de invocar el SDK; local escribe a un temporal y publica al finalizar.

Los drivers cloud usan `SpooledTemporaryFile` para `open()`: al abrir para
lectura pueden descargar el objeto entero antes de la primera lectura. Las
subidas por bloques también reúnen toda la entrada antes de subirla con el
SDK. El umbral de 8 MiB indica cuándo pasar de memoria a disco, no un
tamaño máximo de archivo.

`readStream()` es la vía incremental. Local, S3 y GCS leen primero un
bloque solicitado y después agrupan lecturas nativas dentro de 1 MiB (al
menos un bloque solicitado). Azure **valida** `chunk_size`, pero entrega
los bloques de su SDK: después del primero agrupa hasta 16 y se detiene
cuando el total alcanza 1 MiB. Un bloque del SDK puede superar ese tamaño
o estar vacío. No hay un productor adelantando lecturas mientras el
consumidor está en pausa.

Con un handle abierto, `async for chunk in stream.chunks(65536, buffer_size=1048576)`
lee desde la posición actual. No lo mezcles con `seek`, escrituras u otras
lecturas del mismo handle. Los tamaños de bloque y buffer deben ser enteros
positivos (no booleanos); un tamaño inválido produce `ValueError` durante
la iteración. Configura timeouts adecuados en el SDK: la cancelación espera
el trabajo nativo activo en vez de terminarlo por la fuerza.

`open()` es síncrono y devuelve un handle lazy con operaciones async. Los modos son `rb`, `wb`, `ab`, `rb+`, `wb+` y `ab+`; los modos de texto no están admitidos. Usa siempre `async with` para cerrar. En memory/cloud los modos de escritura publican al cerrar: cerrar después de una excepción también puede ejecutar flush. Un handle no es una transacción ni ofrece rollback. En local `open("wb")` utiliza el archivo directamente; si necesitas publicación atómica de contenido completo, utiliza `write()`/`writeStream()`.

Los handles de memory y cloud respetan el modo elegido: `rb` rechaza escrituras, `wb` y `ab` rechazan lecturas, y `+` permite ambas. Cada escritura en modo append se realiza al final, incluso después de `seek()`.

En extensiones que utilicen `orionis.storage.buffering.spool_stream`, `max_size` debe ser un entero positivo. Cero, valores negativos, booleanos y otros tipos se rechazan antes de consumir el origen. Es el umbral para pasar el buffer a disco, no un límite del tamaño del payload.

Las operaciones locales esperan al trabajo nativo activo antes de propagar la cancelación. `write()` y `writeStream()` locales validan la visibilidad antes de escribir o consumir el origen, solicitan los permisos del temporal desde su creación según el soporte de la plataforma y eliminan su propio temporal si falla la publicación. Si el nombre del temporal ya existe, lanzan `FileExistsError` y conservan el archivo existente.

La cancelación cloud también espera la operación activa del SDK. Los temporales de upload permanecen abiertos hasta que termine, y un opener que falla libera su temporal. Si falla la limpieza mientras se propaga un error de esa misma operación de almacenamiento, se conserva el original y se informa el fallo secundario al runtime central. Una excepción ajena que el llamador esté gestionando no oculta un nuevo fallo de cierre. S3 valida la visibilidad antes de invocar el SDK o consumir el upload por chunks. Estas garantías no convierten las escrituras remotas en transacciones.

### Abrir y cerrar un archivo local aislado

```python
import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory
from orionis.storage import Disk, LocalStorageDriver


async def main() -> None:
    with TemporaryDirectory() as root:
        disk = Disk("local", LocalStorageDriver(Path(root)))
        file = disk.file("reports/export.bin")
        async with file.open("wb+") as stream:
            assert await stream.write(b"report") == 6
            await stream.seek(0)
            assert await stream.read(3) == b"rep"
        assert await file.read() == b"report"


asyncio.run(main())
```

### Escribir y leer streaming

```python
import asyncio
from collections.abc import AsyncIterator
from orionis.storage import Disk, MemoryStorageDriver


async def chunks() -> AsyncIterator[bytes]:
    for value in (b"alpha", b"-", b"beta"):
        yield value


async def example() -> None:
    file = Disk("memory", MemoryStorageDriver()).file("stream.bin")
    await file.writeStream(chunks())
    received = b"".join([part async for part in file.readStream(chunk_size=3)])
    assert received == b"alpha-beta"


asyncio.run(example())
```

Si fallan tanto el cuerpo del contexto como la persistencia al cerrar, se propaga el error original del cuerpo y los errores de limpieza se envían al runtime central de fallos. Cerrar correctamente tampoco revierte el contenido tras un error del cuerpo.

En una transferencia entre dos discos, el llamador controla el iterador de
origen. `aclosing` lo libera aunque el destino deje de consumir o falle:

```python
from contextlib import aclosing
from orionis.storage.contracts import IDisk, IFile


async def copy_report(source: IDisk, destination: IDisk) -> IFile:
    report = source.file("reports/monthly.csv")
    async with aclosing(report.readStream()) as chunks:
        return await destination.file("archive/monthly.csv").writeStream(chunks)
```

El ejemplo usa los generadores asíncronos de los drivers incluidos. Solo
transfiere el contenido: no copia metadatos ni visibilidad, no elimina el
origen y no hay una transacción entre discos.

## Persistir una carga HTTP

El tipo HTTP `orionis.http.payload.uploaded_file.UploadedFile` mantiene el multipart en un buffer. El adaptador storage `orionis.storage.uploaded_file.UploadedFile` lo referencia y entrega métodos para guardar en un disco. Usa `Storage.uploaded(source)` para obtener este último. No necesitas copiar todo a bytes antes de guardarlo.

Valida tamaño y contenido antes de publicar. Aplica las reglas Schema de archivo/imagen al payload HTTP original: esperan `filename`, `size` y un `read()` síncrono. El adaptador storage tiene métodos async y no sustituye ese protocolo de validación. `originalName()` y `mimeType()` reflejan metadatos del cliente; aun cuando el payload HTTP sanitiza el nombre, la extensión no demuestra el formato del archivo. `hashName()` genera una vez 40 caracteres hex más la extensión; llamar nuevamente al mismo upload conserva el nombre. Esto reduce colisiones, pero una escritura puede reemplazar una ruta existente según el backend.

`store(directory="", disk=None, visibility=None)` usa ese nombre aleatorio. `storeAs(directory, name, disk=None, visibility=None)` permite uno explícito sin separadores, excluyendo nombres vacíos y `.`/`..`. `copy(directory, name=None, disk=None)` guarda y mantiene abierto el origen; `move(...)` guarda y después cierra el buffer HTTP. Ninguno convierte la operación en una transacción con tu modelo. Guarda la ruta que devuelve `stored.path()` y conserva el nombre original solo como metadata de presentación.

La lectura del upload, el avance de sus chunks y el cierre realizado por `move()` esperan al worker nativo activo antes de propagar la cancelación. Guardar asume el cierre del iterador de chunks, incluso si falla el destino; no cierra el upload HTTP prestado. Mantén ese origen abierto hasta que termine la operación y ciérralo desde el ámbito que lo posee.

El ejemplo crea un payload pequeño para ejecutar el recorrido sin servidor; en un controlador `source` procede del parser HTTP.

```python
import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory
from orionis.http.payload.uploaded_file import UploadedFile as HttpUpload
from orionis.storage import StorageManager


class App:
    def __init__(self, root: Path) -> None:
        self.basePath = root

    def config(self, name: str) -> dict:
        assert name == "filesystems"
        return {"default": "local", "disks": {"local": {"path": "private"}}}


async def main() -> None:
    with TemporaryDirectory() as root:
        manager = StorageManager(App(Path(root)))
        source = HttpUpload("report.txt", "text/plain")
        try:
            source.write(b"approved content")
            upload = manager.uploaded(source)
            stored = await upload.store("incoming", visibility="private")
            assert stored.path().startswith("incoming/")
            assert await stored.read() == b"approved content"
            assert await upload.read() == b"approved content"
        finally:
            source.close()


asyncio.run(main())
```

---

[Índice](README.md) · [http](../../../http/docs/es/README.md) · [schemas](../../../schemas/docs/es/README.md)
