# Estado de usuario y formularios con flash

[Índice de sesiones](README.md) · [English](../en/state-and-flash.md)

Usa una sesión para preferencias pequeñas o estado temporal del navegador. Los datos no pertenecen al objeto request de una sola petición, pero tampoco son almacenamiento de dominio permanente. Evita contraseñas, secretos y objetos ORM completos.

## Acceder desde un handler

```python
from orionis.http import response
from orionis.session.contracts.session import ISession


async def choose_theme(session: ISession):
    session.put("theme", "dark")
    return response.redirect("/settings", 303).withFlash("notice", "Theme saved")
```

El middleware web vincula `ISession` al ámbito activo y adjunta el mismo
objeto a `request.state.session` antes de las comprobaciones CSRF y la
resolución de identidad. La fachada `Session` de `orionis.support.facades`
usa ese vínculo. Arrancar la aplicación no basta para tener sesión en una
tarea CLI o una ruta API sin estado. Los métodos de estado son síncronos;
consulta sus retornos en la [referencia de API](api-reference.md).

```python
from orionis.session.session import Session

session = Session()
assert session.id is None and not session.started
assert session.get("theme", "system") == "system"
session.put("theme", "dark")
assert session.started and session.dirty
assert session.get("theme") == "dark"
```

Escribir un valor igual al existente no ensucia la sesión. Sin embargo, mutar una colección obtenida puede alterar datos sin llamar a `put`; la renovación considera conservadoramente esos payloads mutables. `all()` devuelve una copia superficial: los valores anidados siguen compartidos. Un diccionario pasado a `Session(data=...)` se conserva por referencia. No expongas `all()` como respuesta pública: incluye bolsas internas.

## Patrón POST, redirect, GET

`flash(key, value)` deja datos disponibles en la petición actual y la siguiente. Al empezar otra petición, el manager descarta la bolsa vieja y promueve la nueva. Los cambios de este envejecimiento se persisten aunque el handler no escriba más datos. No es una cola de mensajes ni persiste indefinidamente.

```python
from orionis.session.session import Session

session = Session()
session.flashInput(
    {"email": "ada@example.test", "password": "secret", "_csrf": "secret"}
)
session.flashErrors({"email": "Already registered"})
assert session.getOldInput("email") == "ada@example.test"
assert session.getOldInput("password") is None
assert session.getErrors() == {"email": ["Already registered"]}
```

Lee el flash con `getFlash(key, default=None)`, no con `get(key)`. Leerlo
no lo consume; un valor vuelto a guardar tiene prioridad sobre el anterior.
`flashInput` excluye seis nombres **del primer nivel y con coincidencia
exacta de mayúsculas**: `_csrf`, `csrf_token`, `current_password`,
`new_password`, `password` y `password_confirmation`. No oculta valores
anidados. Pasa solo los campos que necesite el formulario siguiente.

`flashErrors` acepta un mapping o una excepción de validación. Extrae
`message` de los detalles estructurados y `getErrors()` devuelve listas de
cadenas, sin los códigos de regla. `0` y `False` se conservan como texto.
Un mensaje ausente o `None` en un objeto de fallo individual se convierte
en una cadena vacía. Varias escrituras de entradas o errores se combinan
**dentro de la petición actual**: se sustituye el valor del campo repetido,
sin concatenarlo ni mezclarlo con la bolsa de la petición anterior.

Los métodos de respuesta `withInput`, `withErrors` y `withFlash` encolan
datos para que el middleware los aplique antes de guardar. Con el
seguimiento activo, un `GET` o `HEAD` con respuesta 2xx que no sea AJAX
ni solicite JSON registra `request.url` como URL anterior. **Es una
escritura**: incluso un controlador que solo lee puede acabar creando la
sesión y la cookie. Un formulario enviado por POST, una redirección o una
respuesta de error no sustituyen la última página visitada con éxito.
Usa los helpers HTTP de redirección en vez de confiar en un `Referer` arbitrario.

## Duración y pruebas

Un `Session()` aislado sirve para probar manipulación de valores, pero no demuestra persistencia entre peticiones: eso depende del manager, cookies y store. No compartas esa instancia entre solicitudes concurrentes. Lee [stores](stores-and-concurrency.md) y [seguridad](configuration-and-security.md).

Evidencia: [Session](../../session.py), [flash](../../flash.py), [middleware web](../../../http/layer/web/start_session.py). Pruebas: [datos](../../../../tests/session/test_session.py), [flash](../../../../tests/session/test_flash.py), [persistencia web](../../../../tests/http/layer/web/test_session_persistence.py).
