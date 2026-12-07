# Almacenar, verificar y actualizar contraseñas

Genera el hash al establecer la contraseña y verifica el valor recibido al iniciar sesión. Orionis usa Argon2id de forma predeterminada y admite bcrypt para registros existentes. Consulta la [configuración](configuration.md) para conocer los costes y límites de ejecución y la [referencia de API](api-reference.md) para las firmas.

## Almacenar y verificar una contraseña

1. Aplica la política de contraseñas de tu aplicación al texto recibido antes de generar el hash.
2. Llama a `await Hash.make(password)` y guarda la cadena completa en una columna que admita los formatos compatibles. Cada llamada genera una sal nueva, por lo que dos llamadas con la misma contraseña pueden producir cadenas distintas.
3. Al iniciar sesión, recupera el hash de un almacén de credenciales confiable y ejecuta `await Hash.check(candidate, stored_hash)`. Usa el resultado booleano para decidir si la contraseña coincide. La aplicación controla el límite de intentos, la creación de sesiones, las actualizaciones de registros y la respuesta a un inicio fallido.

Una vez iniciados los proveedores de la aplicación, usa `Hash` desde `orionis.support.facades` o inyecta `IHashManager` desde `orionis.hashing.contracts`. El proveedor central `HashProvider` registra el gestor como singleton y fija la fachada durante el arranque. El código independiente puede instanciar directamente `Argon2Hasher` o `BcryptHasher`. Mantén las contraseñas y los hashes fuera de los registros de diagnóstico. Para valores que la aplicación deba recuperar más adelante, usa el [cifrado](../../../encrypter/docs/es/README.md).

## Actualizar después de verificar la contraseña

Llama a `needsRehash(stored_hash)` de forma síncrona después de un `check()` exitoso. Compara los parámetros codificados con la política del driver actual. Tanto los hashes compatibles de menor coste como los de mayor coste pueden diferir de esa política. Define la política de destino antes de desplegar el cambio.

La verificación, la comprobación de parámetros y la generación del hash son llamadas separadas. Genera un reemplazo solo si la contraseña coincide y hace falta actualizarlo. Haz que la aplicación escriba el reemplazo únicamente si el hash almacenado sigue siendo el que verificó. Así evitas sobrescribir un restablecimiento de contraseña u otra actualización concurrente. El proveedor de identidad predeterminado verifica mediante el gestor inyectado. La aplicación se encarga de cualquier actualización durante el inicio de sesión. [Proveedor de identidad](../../../auth/identity/provider.py)

El ejemplo usa costes reducidos para probar el flujo con credenciales ficticias.

```python
import asyncio

from orionis.hashing import Argon2Hasher
from orionis.hashing.contracts import IHasher


async def verify_password(
    hasher: IHasher,
    candidate: str,
    stored_hash: str,
) -> tuple[bool, str | None]:
    if not await hasher.check(candidate, stored_hash):
        return False, None
    if hasher.needsRehash(stored_hash):
        return True, await hasher.make(candidate)
    return True, None


async def main() -> None:
    # Reduced costs for this test only.
    old = Argon2Hasher(memory=32, threads=1, time=1)
    current = Argon2Hasher(memory=64, threads=1, time=2)

    candidate = "example password"
    stored_hash = await old.make(candidate)

    assert await verify_password(current, "wrong password", stored_hash) == (
        False,
        None,
    )
    valid, replacement = await verify_password(current, candidate, stored_hash)
    assert valid and replacement is not None
    assert replacement != stored_hash
    assert not current.needsRehash(replacement)
    assert await verify_password(current, candidate, replacement) == (True, None)


asyncio.run(main())
```

## Migrar registros entre algoritmos

`Hash.make()`, `Hash.check()` y `Hash.needsRehash()` usan el driver predeterminado. Al pasar de bcrypt a Argon2id, selecciona explícitamente el driver del registro con `Hash.driver("bcrypt")` o `manager.driver("bcrypt")`. Usa un identificador de algoritmo almacenado que sea confiable o un formato validado de tu propio almacén de credenciales. Si la contraseña coincide, genera el reemplazo con el driver de destino. Si guardas el identificador del driver, actualízalo junto con el hash en la misma escritura condicional.

Llama a este ejemplo en una aplicación que ya haya iniciado sus proveedores. Devuelve un reemplazo para que la aplicación lo persista. Durante una migración de bcrypt a Argon2id, el driver predeterminado es `argon2` y `stored_driver` puede ser `bcrypt` para los registros existentes.

```python
from typing import Literal

from orionis.support.facades import Hash


async def verify_stored_password(
    candidate: str,
    stored_hash: str,
    stored_driver: Literal["argon2", "bcrypt"],
) -> tuple[bool, str | None]:
    verifier = Hash.driver(stored_driver)
    if not await verifier.check(candidate, stored_hash):
        return False, None

    if stored_driver == Hash.getDefaultDriver() and not Hash.needsRehash(stored_hash):
        return True, None

    return True, await Hash.make(candidate)
```

El driver bcrypt verifica hashes compatibles con los marcadores `$2a$`, `$2b$`, `$2x$` y `$2y$`. Los nuevos hashes de bcrypt usan `$2b$`. Por tanto, un prefijo anterior compatible puede requerir regeneración aun con el mismo coste. El driver `argon2` genera Argon2id y puede verificar registros compatibles de la familia Argon2, incluidos Argon2i y Argon2d con el backend instalado. [Pruebas de formatos de hash](../../../../tests/hashing/test_invalid_hashes.py)

## Gestionar verificaciones fallidas y errores del servicio

- Si el hash es una cadena, una contraseña incorrecta, un hash vacío, un formato que el driver seleccionado no admite o una codificación inválida producen `False` al verificar. `needsRehash()` puede devolver `True` con un hash inutilizable o ajeno al driver. Exige una coincidencia antes de usar ese resultado para reemplazar una credencial.
- Los métodos públicos esperan cadenas para la contraseña y el hash almacenado. Valida los tipos de entrada en el límite de la aplicación. Los errores de tipo o de codificación del backend pueden propagarse independientemente del resultado booleano.
- bcrypt admite contraseñas de hasta 72 bytes UTF-8. `make()` lanza `ValueError` con una contraseña que supere ese límite. `check()` devuelve `False` al comparar una contraseña demasiado larga con un hash bcrypt válido. Conserva el texto recibido y usa un driver y una política de aplicación compatibles con contraseñas más largas.
- `make()` y `check()` ejecutan el trabajo nativo en un ejecutor de hashing con capacidad limitada. La verificación usa los costes codificados en el registro. Trata `WorkQueueFullError`, una configuración inválida y las dependencias faltantes como fallos operativos. Consulta la [configuración y los límites de ejecución](configuration.md) y la [referencia de API](api-reference.md).

[Índice del módulo](README.md) · [Autenticación](../../../auth/docs/es/README.md) · [English](../en/password-storage.md)
