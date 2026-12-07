# Configuración del hashing y capacidad de ejecución

## Configurar la aplicación

El archivo `config/hashing.py` incluido con el proyecto y la entidad nativa `Hashing` de Foundation leen estas variables de entorno. La sección se consulta con `app.config("hashing")`. La entidad nativa acepta entidades anidadas `Argon2` y `Bcrypt` o diccionarios y valida ambas configuraciones durante el arranque. [Configuración base](../../../../config/hashing.py) · [Entidad de configuración](../../../foundation/config/hashing/entities/hashing.py)

| Ajuste | Variable de entorno | Valor inicial | Valores admitidos |
| --- | --- | --- | --- |
| `hashing.driver` | `HASH_DRIVER` | `argon2` | `argon2` o `bcrypt`. La entidad también acepta valores de `Drivers` y normaliza los nombres de texto. |
| `hashing.argon2.memory` | `ARGON_MEMORY` | 65536 KiB | Entero entre 1 y `2**32 - 1`, con al menos 8 KiB por carril. |
| `hashing.argon2.threads` | `ARGON_THREADS` | 4 | Entero entre 1 y `2**24 - 1`. |
| `hashing.argon2.time` | `ARGON_TIME` | 3 | Entero entre 1 y `2**32 - 1`. |
| `hashing.bcrypt.rounds` | `BCRYPT_ROUNDS` | 12 | Entero entre 4 y 31. |

Argon2 genera hashes Argon2id. `memory` representa el coste total de memoria por llamada, `threads` fija el paralelismo y `time` cuenta las pasadas sobre la memoria. Las rondas de bcrypt expresan el logaritmo en base dos de sus iteraciones. Ambas configuraciones rechazan los booleanos como costes. Las entidades de configuración lanzan `TypeError` ante tipos inválidos y `ValueError` ante valores inválidos. Los constructores concretos, los ajustes aplicables por llamada y los setters usan `HashConfigurationException` ante costes inválidos.

## Resolver implementaciones y aplicar los costes

El proveedor nativo registra `IHashManager` como singleton y fija la fachada `Hash` durante el arranque asíncrono de proveedores. El gestor toma la configuración al resolverse. Aplica los cambios al iniciar una nueva instancia de la aplicación y revisa la invalidación de la caché de arranque si compilas la configuración. [Proveedor](../../provider.py) · [Foundation](../../../foundation/docs/es/paths-and-caching.md)

El gestor crea cada implementación al resolverla por primera vez y la guarda en caché. Pasa el nombre canónico `argon2` o `bcrypt` a `driver()`. Omite el nombre o pasa `None` o una cadena vacía para seleccionar la implementación predeterminada. Cada implementación carga su backend nativo bajo demanda y reutiliza la instancia para sus costes actuales. Orionis declara `pwdlib[argon2,bcrypt]` como dependencia base. [Gestor](../../hash_manager.py) · [Manifiesto de dependencias](../../../../pyproject.toml)

- En Argon2, `make(..., rounds=...)` modifica el coste temporal de esa llamada. También admite ajustes de `memory` y `threads`. Los ajustes aplicables crean un backend temporal y conservan los costes predeterminados del driver. En bcrypt, `rounds` modifica el factor de coste de esa llamada y se ignoran `memory` y `threads`.
- Los setters cambian los costes predeterminados compartidos e invalidan el backend en caché. Un bloqueo breve protege las lecturas de costes y la publicación en caché. Una operación que ya leyó los parámetros puede finalizar con los valores anteriores. Configura los costes compartidos antes de atender solicitudes concurrentes.
- El coste configurado controla los hashes nuevos y la comparación que hace `needsRehash()`. La verificación usa los costes del hash almacenado. Acepta hashes solo de un almacén de credenciales confiable y sigue el [flujo de contraseñas](password-storage.md) al actualizar registros.

## Dimensionar la capacidad de ejecución

`make()` y `check()` ejecutan trabajo bloqueante en un pool dedicado, separado del ejecutor predeterminado del bucle de eventos. Por defecto, las instancias de Argon2 y bcrypt de un proceso comparten hasta dos llamadas activas y 14 adicionales en cola. El límite se aplica entre bucles de eventos. Al llenarse la cola, se lanza de inmediato `WorkQueueFullError` de `orionis.support.concurrency`. Gestiona la saturación en el límite de la aplicación. `needsRehash()` es síncrono e inspecciona el hash codificado y la política vigente. [Pool predeterminado](../../execution.py) · [Ejecutor acotado](../../../support/concurrency.py)

La cancelación puede retirar una operación de la cola antes de que se inicie. Si el trabajo nativo ya está en ejecución, la cancelación espera a que termine y la operación conserva su cupo hasta entonces. Por ello, un timeout de asyncio no puede garantizar la interrupción inmediata del trabajo nativo.

El coste de memoria predeterminado de Argon2 es de 64 MiB por llamada, antes del consumo adicional del backend y del proceso. El consumo real también depende de los costes codificados en los hashes existentes, las llamadas nativas concurrentes, los carriles por llamada y el número de procesos de trabajo. Los rangos admitidos corresponden a la validación del backend. Mide la latencia y la memoria con tu carga real y conserva el coste de hashing cuando respondas a una saturación temporal.

### Compartir un ejecutor propio

Pasa el mismo `BoundedExecutor` con `executor=` a ambas implementaciones para compartir un presupuesto de ejecución separado. El siguiente ejemplo usa costes reducidos para pruebas. El propietario cierra el ejecutor después de terminar el trabajo.

```python
import asyncio

from orionis.hashing import Argon2Hasher, BcryptHasher
from orionis.support.concurrency import BoundedExecutor


async def main() -> None:
    executor = BoundedExecutor(1, max_pending=0, name="test-hash")
    try:
        argon2 = Argon2Hasher(memory=32, threads=1, time=1, executor=executor)
        bcrypt = BcryptHasher(rounds=4, executor=executor)
        candidate = "sample-password"

        argon2_hash = await argon2.make(candidate)
        assert await argon2.check(candidate, argon2_hash)
        bcrypt_hash = await bcrypt.make(candidate)
        assert await bcrypt.check(candidate, bcrypt_hash)
    finally:
        await executor.aclose()


asyncio.run(main())
```

[Referencia de API](api-reference.md) · [Índice del módulo](README.md) · [English](../en/configuration.md)
