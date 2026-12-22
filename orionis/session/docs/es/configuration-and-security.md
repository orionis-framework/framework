# Cookies, renovación y ciclo seguro

[Índice de sesiones](README.md) · [English](../en/configuration-and-security.md)

Configura sesiones en `config/session.py`. La configuración congelada valida nombre, política de cookie, driver e intervalos durante el arranque. Las opciones ambientales se leen al construir el bootstrap; cambiar el entorno de un worker ya iniciado no es un mecanismo de reconfiguración por petición.

| Campo / variable de entorno | Predeterminado | Efecto |
|---|---|---|
| `driver` / `SESSION_DRIVER` | `"memory"` | Selecciona `memory`, `file`, `cache` o `database`. |
| `lifetime` / `SESSION_LIFETIME` | `120` minutos | Vida del registro desde que se guarda, no desde que se crea el ID. |
| `expire_on_close` / `SESSION_EXPIRE_ON_CLOSE` | `False` | Si es verdadero, omite Max-Age; el plazo del servidor se mantiene. |
| `renewal_interval` / `SESSION_RENEWAL_INTERVAL` | `0` segundos | Intervalo mínimo para sesiones sin cambios y con valores escalares. |
| `track_previous_url` / `SESSION_TRACK_PREVIOUS_URL` | `True` | Registra la navegación web elegible. |
| `cookie`, `path`, `domain` / `SESSION_COOKIE`, `SESSION_PATH`, `SESSION_DOMAIN` | `"sessionid"`, `"/"`, `None` | Nombre, ruta y dominio. `None` omite Domain y limita la cookie al host. |
| `secure`, `http_only` / `SESSION_SECURE`, `SESSION_HTTP_ONLY` | `False`, `True` | Atributos Secure y HttpOnly de la cookie. |
| `same_site`, `partitioned` / `SESSION_SAME_SITE`, `SESSION_PARTITIONED` | `"lax"`, `False` | `lax`, `strict` o `none`; permite emitir Partitioned. No separa usuarios en el servidor. |
| `files` / `SESSION_FILES` | `"storage/framework/sessions"` | Directorio de archivos; las rutas relativas se resuelven desde la raíz de la aplicación. Indica un directorio para `file`. |
| `connection`, `table` / `SESSION_DB_CONNECTION`, `SESSION_DB_TABLE` | `None`, `"sessions"` | Conexión SQL (predeterminada si se omite) y tabla. |
| `cache` / `SESSION_CACHE_STORE` | `None` | Repositorio de caché por nombre o el predeterminado del gestor. |

Usa Secure en producción HTTPS. La configuración rechaza `same_site="none"`
sin `secure=True`. Para cookies particionadas o con prefijo, configura los
atributos exigidos por el navegador: emitir el atributo no garantiza que
se acepte. `path` comienza por `/`; un dominio explícito no puede estar en
blanco ni contener puntos iniciales, finales o consecutivos. Los flags son
booleanos. `lifetime` es un entero positivo y `renewal_interval` un entero
entre cero y `lifetime * 60 - 1`. Las opciones inválidas producen `TypeError`
o `ValueError` al configurar.

```python
from orionis.foundation.config.session import Session as SessionConfig

config = SessionConfig(
    driver="memory",
    lifetime=120,
    renewal_interval=300,
    secure=True,
    http_only=True,
    same_site="none",
)
assert config.renewal_interval == 300
```

## Cuándo se renueva la sesión

Estas reglas describen el gestor habitual. Con
[sesiones protegidas](stores-and-concurrency.md#aplicaciones-con-rutas-de-página),
las visitas de página comparan también los valores JSON anidados. Si no hay
un intervalo positivo, renuevan los registros sin cambios al alcanzar la
mitad de su vida útil. Así se evitan una escritura y una cabecera Set-Cookie
en cada GET auxiliar. Un intervalo positivo tiene prioridad. Las solicitudes
web protegidas conservan la renovación en cada guardado con intervalo cero.

Con intervalo `0`, se guarda toda sesión iniciada y no invalidada, incluso
una restaurada sin cambios. Con un intervalo positivo, el gestor puede
omitir **tanto** la escritura **como** `Set-Cookie` si la sesión restaurada
no ha cambiado y aún no toca renovar. El plazo se comprueba al guardar la
respuesta, no al recibir la petición. Con una vida de 120 minutos y un
intervalo de 300 segundos, una lectura escalar a los dos minutos no extiende
el vencimiento original. Al guardar a los cinco minutos se renuevan juntos
el registro y la cookie, salvo revocación.

La optimización solo admite valores de primer nivel de tipo exacto `None`,
`bool`, `bytes`, `float`, `int` o `str`. Cualquier otro tipo, incluso una
tupla o colección anidada, requiere guardar por precaución: mutar un valor
en sitio no tiene por qué activar `dirty`. Las sesiones nuevas, los cambios,
el envejecimiento de flash y la rotación tampoco omiten la escritura. La
invalidación tiene prioridad. Cerrar el navegador no elimina por sí solo el
registro, aunque la cookie no tenga Max-Age.

## Rotar después de cambiar privilegios

```python
from orionis.session.session import Session

session = Session()
session.put("account", 7)
old_id = session.id
session.regenerate()
assert session.wantsRegenerate
assert session.id == old_id
session.invalidate()
assert session.invalidated
```

`regenerate()` solicita una rotación; el ID no cambia inmediatamente. El manager elimina el registro anterior antes de persistir el reemplazo al guardar la respuesta; son operaciones separadas del store, no una transacción sobre ambos identificadores. La API de login de Auth ya integra rotación: no implementes un flujo paralelo que evite su contexto. `invalidate()` limpia datos y marca eliminación/cookie expirada. La expiración conserva path, dominio, Secure, HttpOnly, SameSite y Partitioned configurados, incluidos los prefijos seguros y las sesiones particionadas. `clear()` solo elimina valores; no equivale a logout seguro.

## Recuperación y fallos

Cookies ausentes, malformadas, expiradas o registros corruptos producen una sesión nueva y perezosa. No se pasa un ID inválido al backend. Un error de almacenamiento no se convierte silenciosamente en una cookie que promete persistencia inexistente; inspecciona `SessionStorageException` y el error del backend.

`SessionManager.start(request)`, `save(response, session)` y `abort(session)`
son operaciones asíncronas a cargo del middleware web. Una excepción del
handler convertida en respuesta puede guardar flash o persistir una invalidación.
Si el flujo sale tras el inicio con un error no controlado o cancelación, el
middleware llama a `abort`: elimina el ID existente solo si hay invalidación
o regeneración pendiente, sin emitir cookie ni guardar cambios normales.
No es una reversión transaccional.

No compartas objetos `Session` entre requests ni asumas que HttpOnly impide CSRF. Mantén [la protección CSRF](../../../http/docs/es/middleware-and-security.md), y usa [Auth](../../../auth/docs/es/README.md) para identidad. La sesión no incorpora por sí sola cifrado de cada payload de store.

Evidencia: [configuración](../../../../config/session.py), [manager](../../manager.py), [ciclo de sesión](../../session.py). Pruebas: [manager](../../../../tests/session/test_manager.py), [renovación](../../../../tests/session/test_renewal.py), [config de foundation](../../../foundation/config/session/entities/session.py).
