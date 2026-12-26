# Referencia de API de hashing

[Índice del manual](README.md) · [English](../en/api-reference.md)

## Importaciones

| Nombre público | Módulo |
| --- | --- |
| `HashManager`, `Argon2Hasher`, `BcryptHasher` | [`orionis.hashing`](../../__init__.py) |
| `IHasher`, `IHashManager` | [`orionis.hashing.contracts`](../../contracts/__init__.py) |
| `Hash` | [`orionis.support.facades`](../../../support/facades/__init__.py) |
| `HashProvider` | [`orionis.hashing.provider`](../../provider.py) |
| `HashException`, `HashConfigurationException`, `HashDriverNotSupportedException`, `MissingHashDependencyException` | [`orionis.hashing.exceptions`](../../exceptions.py) |
| `BoundedExecutor`, `WorkQueueFullError` | [`orionis.support.concurrency`](../../../support/concurrency.py) |

El paquete de hashing resuelve sus exportaciones concretas bajo demanda. `IHasher` describe las operaciones compartidas por los dos drivers concretos y el gestor. `IHashManager` añade la selección de driver.

## Operaciones compartidas

```text
async make(value: str, *, rounds: int | None = None, memory: int | None = None, threads: int | None = None) -> str
async check(value: str, hashed: str) -> bool
needsRehash(hashed: str) -> bool
getAlgorithm() -> str
setRounds(rounds: int) -> Self
```

| Método | Resultado y comportamiento |
| --- | --- |
| `make()` | Calcula un hash con salt y lo devuelve como cadena codificada. Los costes opcionales se aplican a esa llamada. |
| `check()` | Verifica la contraseña candidata contra el hash codificado almacenado. Devuelve `True` cuando coincide y `False` si no coincide o el driver rechaza el hash. |
| `needsRehash()` | Compara el formato y los parámetros almacenados con la política actual. Devuelve `True` si el driver considera obsoleto el hash o lo rechaza. |
| `getAlgorithm()` | Devuelve `"argon2id"` o `"bcrypt"` en el driver correspondiente. |
| `setRounds()` | Actualiza el coste del driver activo y devuelve la misma instancia. |

La verificación usa los parámetros codificados en el hash almacenado. Un resultado positivo de `needsRehash()` expresa una decisión de política. Verifica primero la contraseña y luego genera y persiste un reemplazo desde la aplicación. Consulta [Almacenamiento de contraseñas](password-storage.md).

## HashManager y Hash

```text
HashManager(app: IApplication)
driver(name: Literal["argon2"]) -> Argon2Hasher
driver(name: Literal["bcrypt"]) -> BcryptHasher
driver(name: str | None = None) -> IHasher
getDefaultDriver() -> str
```

`HashManager` lee la sección `hashing` de la aplicación al construirse. Si falta, usa los valores predeterminados de la entidad de configuración, que puede consultar el entorno. Crea y guarda en caché los drivers cuando se seleccionan por primera vez. Usa los nombres exactos `"argon2"` o `"bcrypt"` al elegir un driver. Omitir `name`, pasar `None` o pasar una cadena vacía selecciona el driver predeterminado.

Las operaciones compartidas de `HashManager` delegan en ese driver. El proveedor central `HashProvider` registra un singleton de `IHashManager` y fija la fachada `Hash` durante el arranque asíncrono. La fachada expone la selección de driver, las operaciones compartidas y estos métodos tipados.

```text
async resolve(*args: object, **kwargs: object) -> IHashManager
setRounds(rounds: int) -> IHashManager
```

Usa `await Hash.resolve()` o `await app.make(IHashManager)` para resolver explícitamente el servicio. Tras fijar la fachada, los métodos síncronos como `Hash.needsRehash()` devuelven su valor directamente. Consulta el [stub de la fachada](../../../support/facades/hash.pyi).

## Drivers concretos

### Argon2Hasher

```text
Argon2Hasher(*, memory: int = 65536, threads: int = 4, time: int = 3, executor: BoundedExecutor | None = None)
setMemory(memory: int) -> Self
setThreads(threads: int) -> Self
```

`memory` se expresa en KiB, `threads` representa el número de carriles y `time` determina el coste de iteración. En `make()` y `setRounds()`, `rounds` ajusta el coste temporal. El constructor, los ajustes por llamada y los setters validan la combinación completa de costes. Si falla la validación, se conservan los costes configurados anteriormente.

### BcryptHasher

```text
BcryptHasher(*, rounds: int = 12, executor: BoundedExecutor | None = None)
```

`rounds` es el factor de coste expresado como logaritmo en base 2. bcrypt ignora los argumentos `memory` y `threads` de la firma compartida de `make()`. Para una contraseña de más de 72 bytes UTF-8, la creación de un hash bcrypt lanza `ValueError` y la verificación contra un hash bcrypt válido devuelve `False`.

Orionis comprueba este límite antes de enviar la contraseña a bcrypt. Un carácter puede ocupar varios bytes en UTF-8. El controlador nunca recorta la contraseña.

Ambos drivers usan el ejecutor de hashing compartido por defecto. Si pasas un `BoundedExecutor` propio, el llamador es responsable de cerrarlo con `await executor.aclose()`. Consulta la [guía de configuración](configuration.md) para conocer los límites de coste, la capacidad y las reglas de cancelación.

## Excepciones

| Excepción | Causa habitual |
| --- | --- |
| `HashConfigurationException` | El driver concreto rechaza un coste dado al constructor, a un setter o a un ajuste por llamada que sí aplica a ese driver. |
| `HashDriverNotSupportedException` | El gestor no puede resolver el driver solicitado por nombre. |
| `MissingHashDependencyException` | El paquete del backend nativo seleccionado no se pudo cargar. |
| `WorkQueueFullError` | El ejecutor acotado no puede admitir otra operación. Se importa de `orionis.support.concurrency`. |

Las tres primeras heredan de `HashException`. La configuración tipada de arranque puede lanzar `TypeError` o `ValueError` antes de construir el driver. Los fallos del ejecutor o del backend son distintos de una contraseña incorrecta. Consulta las [excepciones de hashing](../../exceptions.py) y la [implementación del ejecutor](../../../support/concurrency.py).
