# Referencia de API de Storage

[Manual](README.md) · [English](../en/api-reference.md)

## Importaciones y selección

| Importar desde | Nombres públicos |
| --- | --- |
| `orionis.support.facades` | `Storage`: fachada del gestor de la aplicación. |
| `orionis.storage` | `StorageManager`, `Disk`, `File`, `Directory`, `FileInfo`, `Visibility`, `AsyncStream`, `UploadedFile`; `LocalStorageDriver`, `MemoryStorageDriver`, `S3StorageDriver`, `AzureStorageDriver`, `GoogleStorageDriver`. |
| `orionis.storage.contracts` | `IStorageManager`, `IStorageDriver`, `IDisk`, `IFile`, `IDirectory`, `IStorageStream`, `IUploadedFile`. |
| `orionis.storage.exceptions` | `StorageException` y sus subclases específicas. No todos los errores nativos o de SDK se envuelven en esta base. |

Usa `await Storage.pin()` antes del primer acceso síncrono a la fachada, u
obtén el gestor con `await Storage.resolve()` y úsalo directamente. Los
métodos `disk(name=None) -> IDisk`, `default() -> IDisk`, `uploaded(source) -> IUploadedFile`
y `extend(driver, factory) -> None` del gestor son **síncronos**. Para uso
independiente construye `Disk(name, driver)`; la memoria pertenece a cada instancia del driver.

## Disco y referencias

| Llamada | Retorno |
| --- | --- |
| `disk.name()` / `disk.file(path)` / `disk.directory(path="")` | `str` / `IFile` / `IDirectory`. Síncronos; `""` identifica el directorio raíz, nunca un archivo. |
| `await disk.put(path, contents, visibility=None)` | `IFile`. `contents` es `bytes` o `str`; los drivers incluidos codifican texto como UTF-8. |
| `await disk.exists(path)` / `await disk.delete(path)` | `bool` para un **archivo**; para directorios usa una referencia de directorio. |
| `await disk.copy(source, target)` / `await disk.move(source, target)` | `IFile` del destino en ese disco. |
| `file.path()` / `directory.path()` | `str` relativo a la raíz del disco. Para archivos locales, `absolutePath()` da la ruta del sistema y `relativePath()` la relativa a la aplicación. Todos son síncronos. |
| `await file.read()` / `await file.write(contents, visibility=None)` | `bytes` completos / misma referencia `IFile`. |
| `await file.exists()` / `await file.delete()` | `bool` (existe / se eliminó). |
| `await file.copyTo(target)` / `await file.moveTo(target)` / `await file.rename(name)` | Nuevo `IFile` del destino; `name` es un nombre sin directorio. La referencia anterior no cambia de ruta. |
| `await file.size()` / `await file.mimeType()` / `await file.lastModified()` | Tamaño en bytes / MIME o `None` / `datetime` en la zona de la aplicación. |
| `await file.hash(algorithm="sha256")` / `await file.info()` | Resumen hexadecimal / instantánea `FileInfo` inmutable con argumentos por nombre. |
| `await file.url()` / `await file.temporaryUrl(expires_in=3600)` | URL como cadena; el plazo se mide en segundos y la firma depende del driver. Ninguno comprueba autorización. |
| `await file.visibility()` / `await file.setVisibility(visibility)` | Cadena de visibilidad / mismo `IFile` si se admite. `Visibility.PUBLIC` y `.PRIVATE` representan `"public"` y `"private"`. |
| `await file.download(destination)` | `pathlib.Path` en el **servidor**. Si el destino es un directorio existente, recibe el nombre base del origen. |
| `await directory.create()` / `await directory.exists()` / `await directory.delete()` | Mismo `IDirectory` / `bool` / `bool`. La eliminación de directorios es recursiva. |
| `await directory.files()` / `await directory.allFiles()` | `list[IFile]`, hijos directos / descendientes. |
| `await directory.directories()` / `await directory.allDirectories()` | `list[IDirectory]`, hijos directos / descendientes. |

## Streams y cargas HTTP

| Llamada | Retorno o responsabilidad |
| --- | --- |
| `file.readStream(chunk_size=65536)` | Iterador async de bytes; usa `async for`, no `await`. Cierra el generador de un driver incluido si terminas antes. |
| `await file.writeStream(stream, visibility=None)` | Mismo `IFile`; recibe un **iterable asíncrono de bytes**, no un archivo síncrono. |
| `file.open(mode="rb")` | `IStorageStream` diferido. El contexto async adquiere y cierra el handle subyacente. |
| `await stream.read(size=-1)` / `await stream.write(data)` | Bytes (`-1` lee hasta el final) / cantidad de bytes escritos. |
| `await stream.seek(offset, whence=0)` / `await stream.close()` | Posición absoluta en bytes / `None`. El cierre puede publicar escrituras pendientes. |
| `stream.chunks(size=65536, *, buffer_size=1048576)` | Iterador async desde la posición actual del handle. |
| `upload.originalName()` / `extension()` / `size()` / `mimeType()` / `hashName()` | Síncronos: nombre de origen, extensión, tamaño en bytes, MIME declarado o `None`, nombre generado estable. |
| `await upload.read()` | Contenido completo del origen en bytes. |
| `await upload.store(directory="", disk=None, visibility=None)` / `await upload.storeAs(directory, name, disk=None, visibility=None)` | `IFile` guardado con nombre base generado o explícito. Ninguno cierra el origen. |
| `await upload.copy(directory, name=None, disk=None)` / `await upload.move(directory, name=None, disk=None)` | `IFile` guardado. Solo `move` cierra el origen HTTP prestado después de guardar. |

Consulta la [guía de streams](streaming-and-uploads.md) para publicación al
cerrar, uso de temporales, ritmo de lectura y fallos. El [contrato del
driver](../../contracts/driver.py) define la interfaz de los adaptadores;
en la aplicación usa normalmente el gestor y los contratos de archivo o directorio.

## Señales de fallo

`DiskNotFoundException` indica que falta la entrada del disco;
`DriverNotSupportedException`, que la entrada no tiene una fábrica de driver.
`MissingStorageDependencyException` indica que falta un SDK opcional.
`StoragePathException` rechaza rutas lógicas o nombres inválidos;
`StorageFileNotFoundException` identifica un origen requerido inexistente.
`UnsupportedStorageOperationException` cubre modos, rutas, visibilidad o firma
no admitidos. Un `False` al eliminar un archivo ausente y un listado vacío no
son sustitutos del manejo de errores de acceso, transporte o serialización.
Consulta las [limitaciones por driver](disks-and-drivers.md).
