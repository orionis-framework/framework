# Configurar discos, publicación y drivers

[Índice de Storage](README.md) · [Referencia de API](api-reference.md) · [English](../en/disks-and-drivers.md)

## Configurar discos y credenciales

La configuración incluida admite nombres `local`, `public`, `s3`, `azure` y `gcs`. Un nombre de disco selecciona una entrada; su atributo `driver` selecciona la implementación. `local` y `public` usan el mismo driver local con distintas raíces. También puedes asignar el driver `memory` a una entrada existente para un entorno aislado.

`FILESYSTEM_DISK` selecciona el disco predeterminado (`local` si no se
sobrescribe). `Filesystems.default` admite los cinco nombres convencionales,
no un nombre arbitrario de driver. `Disks` convierte los diccionarios de sus
cinco entradas declaradas en entidades de configuración. Un diccionario extra
llamado `archive` no se convierte en una de esas entidades: el gestor lee
`driver` como atributo. Para probar un driver propio, usa una entrada
convencional como en el ejemplo. Los identificadores admitidos son `local`,
`memory`, `aws`/`s3`, `azure` y `gcs`/`google`. `public` nombra un disco,
no un driver.

| Proveedor | Extra de Orionis | Datos consumidos / predeterminados |
|---|---|---|
| Local | ninguno | `LOCAL_PATH=storage/app/private`; public usa `PUBLIC_PATH=storage/app/public`, `PUBLIC_URL=/static`. Las raíces relativas se resuelven desde `app.basePath`. |
| S3 | `s3` (`boto3`) | `S3_KEY`, `S3_SECRET` y `S3_BUCKET` vacíos por defecto; `S3_REGION=us-east-1`, `S3_URL=None`, `S3_ENDPOINT=None`, `S3_USE_PATH_STYLE_ENDPOINT=False`. |
| Azure Blob | `azure` (`azure-storage-blob`) | `AZURE_CONNECTION_STRING` o `AZURE_ACCOUNT_NAME`/`AZURE_ACCOUNT_KEY`, además de `AZURE_CONTAINER` (vacíos por defecto); `AZURE_URL=None`. |
| GCS | `gcs` (`google-cloud-storage`) | `GCS_PROJECT_ID` y `GCS_BUCKET` vacíos por defecto; `GCS_KEY_FILE=None` usa credenciales predeterminadas del SDK; `GCS_URL=None`. |

El [manifiesto del paquete](../../../../pyproject.toml) define las versiones
admitidas y el extra `storage`, que agrupa los tres SDK. Los valores vacíos
no configuran un servicio operativo. Construir un driver cloud no comprueba
la conectividad; el cliente SDK se inicializa de forma diferida, bajo un
lock. Si falta el SDK se lanza `MissingStorageDependencyException` cuando se
necesita. Autenticación, permisos y reintentos dependen del SDK y del servicio.
En cambio, resolver un disco local por primera vez construye el driver y
crea su directorio raíz si no existe.

### Visibilidad y publicación

`url()` construye una ubicación: no concede permisos ni crea una ruta estática del servidor. En local/memory requiere `base_url`; en cloud se puede derivar del proveedor o de la URL configurada. Mantén el disco privado como fuente de archivos confidenciales y autoriza cada descarga.

`temporaryUrl(expires_in=3600)` admite firmas en S3, Azure y GCS, según credenciales. Local y memory lanzan `UnsupportedStorageOperationException`. Azure requiere la clave de cuenta para SAS y no implementa ACL por blob: el parámetro visibility se ignora al escribir, y `setVisibility()` falla explícitamente; configura el contenedor. S3/GCS dependen de que las políticas del bucket permitan las ACL solicitadas. Una URL válida no demuestra existencia, autorización del usuario de tu aplicación ni alcance público.

### Registrar un driver

Implementa `IStorageDriver` y registra una factory síncrona `factory(config)` durante boot antes del primer acceso. `extend()` acepta también reemplazar nombres integrados y limpia la caché de discos; las referencias antiguas que ya guardaste siguen usando el driver anterior. No cambies el registro mientras hay solicitudes concurrentes. La factory no recibe la aplicación ni se espera como corrutina: captura dependencias explícitamente si las necesitas.

Este ejemplo registra un driver de memoria con nombre propio sobre la entrada `local`, sin crear archivos:

```python
import asyncio
from pathlib import Path
from orionis.storage import MemoryStorageDriver, StorageManager


class App:
    basePath = Path.cwd()

    def config(self, name: str) -> dict:
        return {
            "default": "local",
            "disks": {"local": {"driver": "scratch", "path": "unused"}},
        }


async def main() -> None:
    manager = StorageManager(App())
    manager.extend("scratch", lambda config: MemoryStorageDriver())
    file = await manager.disk().put("check.txt", "ok")
    assert await file.read() == b"ok"


asyncio.run(main())
```

## Integración con Orionis

Cuando se inicia el proveedor diferido `StorageProvider`, enlaza `IStorageManager` como singleton y fija la fachada `Storage`. Iniciar la aplicación no necesariamente carga proveedores diferidos; llama `await Storage.pin()` antes del primer acceso síncrono a `Storage.disk()`. HTTP bufferiza uploads; manager los adapta sin acoplar drivers. Las reglas Schema de archivo/imagen validan el contrato del payload HTTP antes de adaptarlo a storage.

Discos public suelen emparejar `PUBLIC_URL=/static` con routing estático. La configuración por sí sola no publica el directorio.

La [configuración incluida](../../../../config/filesystems.py) define esos
valores predeterminados; configura las credenciales fuera del código fuente.
El compositor de correo también resuelve adjuntos mediante `IStorageManager`
a partir del disco y la ruta lógica.



### Usar fachada

```python
from orionis.support.facades import Storage


async def publish_manifest() -> str:
    await Storage.pin()
    file = await Storage.disk("public").put(
        "build/manifest.json",
        '{"version": 1}',
        visibility="public",
    )
    return await file.url()
```

## Errores y casos límite

- Rutas inválidas producen `StoragePathException`; archivos requeridos ausentes, `StorageFileNotFoundException`.
- Los errores locales de permisos o de I/O se propagan como el `PermissionError`/`OSError` original, también al comprobar existencia o listar. Solo las rutas ausentes o que no son directorios utilizan el resultado de ausencia documentado para la operación: por ejemplo, `False`, una lista vacía o `StorageFileNotFoundException`.
- Features no soportadas producen `UnsupportedStorageOperationException`.
- Disco/driver desconocido producen `DiskNotFoundException`/`DriverNotSupportedException`.
- Overwrite sigue contrato/semántica del backend.
- MIME no valida contenido; hash/ETag varían.
- Cloud depende de consistencia, paginación, credenciales y red. El borrado por lotes de S3 comprueba errores de cada objeto y lanza `ClientError` del SDK; otros objetos pueden haberse eliminado ya.
- Al mover a otra clave en la nube, se copia primero y se elimina el origen
  después. Si falla la eliminación, pueden quedar las dos claves. Azure puede
  informar `private` si falla la lectura de la política del contenedor: no
  uses ese metadato como prueba de autorización.
- Streams abiertos deben cerrarse; close/flush puede publicar writes.



## Concurrencia y límites

Cada manager construye y publica una sola instancia por nombre de disco, incluso ante llamadas concurrentes desde hilos. Esto no convierte a los drivers async en recursos compartibles entre event loops. Local publica `write()` y `writeStream()` con temporales únicos y reemplazo: lectores no observan bytes mezclados, pero escritores concurrentes tienen semántica de último reemplazo. Un flujo `exists()` seguido de `write()` no garantiza crear solo si falta. Memory es efímero y no sincroniza threads ni procesos. Los drivers cloud dependen de SDK, red y consistencia del servicio.

No hay transacciones entre múltiples archivos, lock de negocio ni compare-and-swap común. Coordina operaciones sobre la misma clave desde la aplicación. Mantén límites de tamaño, disco temporal y concurrencia: spooling protege RAM a costa de I/O local y no hace el trabajo ilimitado.


## Compatibilidad

Todos implementan `IStorageDriver`, pero ACL, URL firmada, timestamps, ETag, checksum y directorios no son equivalentes. Las rutas de entrada y `file.path()` usan rutas POSIX relativas a la raíz del disco incluso en Windows. Los archivos locales también exponen `absolutePath()` con separadores nativos del filesystem y `relativePath()` relativa a `app.basePath` con separadores `/`. Los drivers personalizados heredan errores de operación no soportada para estos métodos opcionales hasta que proporcionen una implementación.

`normalizePath`/`normalizeFilePath` siguen como aliases legacy; código nuevo debe usar snake_case.

## Referencia de implementación para extensiones

| Ruta | Responsabilidad |
|---|---|
| `manager.py`, `provider.py` | Config, discos lazy, drivers custom y fachada. |
| `disk.py`, `file.py`, `directory.py` | API neutral. |
| `stream.py`, `uploaded_file.py` | Handles async y uploads HTTP. |
| `paths.py` | Normalización y rechazo de traversal. |
| `drivers/local.py`, `drivers/memory.py` | Implementaciones local/efímera. |
| `drivers/s3.py`, `drivers/azure.py`, `drivers/gcs.py` | Cloud opcional. |
| `entities/file_info.py`, `enums/visibility.py` | Metadata y visibilidad. |
| `contracts/`, `exceptions.py` | Interfaces y fallos tipados. |

---

[Índice](README.md) · [http](../../../http/docs/es/README.md) · [container](../../../container/docs/es/README.md) · [mail](../../../mail/docs/es/README.md)
