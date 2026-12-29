# Configuración tipada y valores en ejecución

Foundation valida la configuración inicial, congela la instantánea de arranque y expone una copia mutable mediante `Application.config()`. Consulta las firmas en la [referencia de API](api-reference.md) y el orden de las etapas en el [ciclo de vida de la aplicación](application-lifecycle.md).

## Configurar el arranque

En un arranque en frío, Foundation reúne los campos efectivos antes de construir las entidades de configuración integradas:

1. Métodos de arranque como `withConfigApp(...)` y `withConfigHttpClient(...)` registran campos nombrados para una sección. Una segunda llamada al mismo método reemplaza los campos pendientes de esa sección.
2. Foundation importa módulos desde el directorio `config` configurado. Instancia sin argumentos las dataclasses congeladas declaradas en cada módulo y usa el nombre del archivo sin extensión como nombre de sección. Usa una dataclass por sección en un archivo con nombre único y evita llamadas de red durante el descubrimiento. Usa `toDict()` si está disponible y `dataclasses.asdict()` en los demás casos.
3. Los campos del archivo prevalecen sobre los programáticos en el primer nivel de cada sección. Si ambas fuentes definen una opción anidada, el valor posterior sustituye al anterior. Cada entidad integrada valida después los campos efectivos y completa los omitidos con sus valores predeterminados, incluidos los que proceden del entorno. Una sección propia de la aplicación se conserva sin un esquema integrado.

Por ejemplo, el `config/app.py` de referencia puede tomar `app.debug` de `APP_DEBUG` y reemplazar un `withConfigApp(debug=False)` pendiente. Ajusta cada opción en la fuente que la controla. En un arranque en caliente, una [instantánea compilada](paths-and-caching.md) válida restaura la configuración efectiva sin volver a descubrir esos módulos.

Consulta el [registro de configuración integrada](../../core_config.py) para ver todas las secciones y las [opciones de configuración](../../config/options.py) para conocer los argumentos tipados de arranque. Una sección puede existir sin un método `withConfig...` dedicado.

| Secciones | Responsabilidad |
| --- | --- |
| `app`, `auth`, `session`, `hashing` | Identidad, entorno, claves, mecanismos de autenticación, sesiones y hash de contraseñas. |
| `inertia` | Entrada de Vite, manifiesto, historial, SSR y servicios opcionales de páginas. |
| `vite` | Directorio de compilación de plantillas, nombre del manifiesto, marcador privado de desarrollo y origen opcional del proxy de Jinja. |
| `openapi` | Versión del contrato y datos públicos de la API. Consulta [`withConfigOpenAPI()`](../../../http/docs/es/openapi.md). |
| `http`, `http_client`, `mcp`, `realtime` | Política HTTP de entrada, clientes salientes, opciones de protocolo y límites de tiempo real. |
| `database`, `cache`, `queue`, `scheduler` | Persistencia, almacenes de caché, workers y estado programado. |
| `filesystems`, `mail`, `logging`, `view`, `testing` | Almacenamiento, entrega, registros, plantillas y ejecución de pruebas. |

## Configurar Vite

Define los valores predeterminados de [Vite](../../../vite/docs/es/README.md) con `app.withConfigVite(...)` antes de `create()` o edita `config/vite.py`. La plantilla extiende `orionis.foundation.config.vite.ViteConfig`. Sus campos prevalecen sobre las opciones programáticas correspondientes. Consulta los valores efectivos con `app.config("vite")`.

| Campo | Variable del servidor | Valor predeterminado |
| --- | --- | --- |
| `build_directory` | `ORIONIS_VITE_BUILD_DIRECTORY` | `build` relativo al disco público |
| `manifest_filename` | `ORIONIS_VITE_MANIFEST_FILENAME` | `.vite/manifest.json` relativo al directorio de compilación |
| `hot_file` | `ORIONIS_VITE_HOT_FILE` | `storage/framework/vite.hot` relativo a la raíz de la aplicación |
| `dev_origin` | `ORIONIS_VITE_DEV_ORIGIN` | `None` para permitir solo direcciones de bucle local |

Usa rutas POSIX relativas para el directorio de compilación de plantillas y el manifiesto. Mantén el marcador en una ubicación privada dentro de la aplicación, incluso al indicar una ruta absoluta. Si utilizas un proxy de desarrollo de confianza para Jinja, indica su origen HTTP(S) exacto sin ruta ni barra final. Deja esa opción sin configurar en producción. Las opciones propias de Inertia, como la entrada del cliente y el renderizador, se mantienen en `config/inertia.py`.

## Leer y modificar valores en ejecución

- `app.config("section.field")` lee una clave separada por puntos. Devuelve `None` si falta la clave o si un elemento intermedio no es un diccionario. Usa la API tras confirmar la configuración con `create()` o restaurar una instantánea compilada válida.
- `app.config()` y las lecturas de contenedores anidados exponen la configuración activa. Los cambios directos son visibles en lecturas posteriores. Una asignación por clave como `app.config("section.field", None)` guarda el valor suministrado y lo devuelve. Escribir bajo un valor escalar reemplaza ese valor intermedio por un diccionario.
- `app.resetRuntimeConfig()` reemplaza el mapa activo por una copia nueva de los valores de arranque y devuelve `True`. Las referencias al mapa anterior siguen apuntando a los valores anteriores.
- Los cambios en ejecución son locales al proceso. Los valores ya leídos por providers, gestores de conexiones u otros servicios pueden requerir un reinicio. `isProduction()` e `isDebug()` reflejan los valores presentes durante `create()`. El indicador de producción comprueba si `app.env` contiene `prod` y el de depuración exige `True`. El código que consulta `app.debug` directamente puede observar un cambio en ejecución.

## Añadir una sección de aplicación

Guarda este archivo completo como `config/payments.py` en el directorio de configuración de la aplicación. Todos los campos necesitan valores predeterminados para que el descubrimiento pueda instanciar la clase sin argumentos.

```python
from dataclasses import dataclass


@dataclass(frozen=True, kw_only=True)
class Payments:
    currency: str = "USD"
    receipt_limit: int = 100
```

En un proceso Python nuevo, desde la raíz de esa aplicación y con el proyecto y Orionis disponibles para importar, crea la aplicación y consulta la sección. Para probar el ejemplo, usa una aplicación desechable con su propia clave de prueba.

```python
from pathlib import Path

from orionis import Application


app = Application(base_path=Path.cwd()).create()
assert app.config("payments.currency") == "USD"
assert app.config("payments.receipt_limit", 25) == 25
assert app.config("payments.receipt_limit") == 25
assert app.config("payments.optional_note", None) is None
assert app.resetRuntimeConfig()
assert app.config("payments.receipt_limit") == 100
```

## Entorno de aplicación, tiempo y credenciales

- La entidad nativa `App` normaliza `APP_ENV` a `development`, `testing` o `production`. `APP_DEBUG` proporciona un indicador booleano independiente, con valor predeterminado `True`. Consulta la [configuración de aplicación](../../../../config/app.py) y la [entidad App](../../config/app/entities/app.py).
- `APP_VERSION` define la versión pública de la aplicación. Su valor predeterminado es `"1.0.0"`. Usa una cadena no vacía, por ejemplo `APP_VERSION="2.1.0-rc.1"`. Para conservar como texto una versión que parece un número, usa `APP_VERSION="str:2.1"`. OpenAPI toma siempre el título y la versión de `app.name` y `app.version`. `OPENAPI_SPEC_VERSION` selecciona la versión del estándar (por defecto `3.2.1`).
- `app.timezone` admite una zona IANA válida y vale `UTC` por defecto. Foundation la aplica a `DateTime` y al proceso antes de registrar los primeros providers. En el arranque, `app.locale` configura la localización de fechas, `LC_ALL` y `LANG`. Un cambio de zona por clave surte efecto de inmediato y un valor inválido lanza `ValueError` antes de guardarse. Si se cambia el mapa activo directamente, `DateTime` toma la zona en su siguiente acceso. El restablecimiento reaplica la zona de arranque.
- La entidad de aplicación admite `AES-256-GCM` por defecto y `AES-128-GCM` como alternativa. La clave normalizada mide exactamente 32 o 16 bytes, respectivamente. Si falta la clave, se genera y persiste un nuevo `APP_KEY`. CBC se rechaza antes de generar la clave. Coordina los cambios de clave o algoritmo con la migración de los datos cifrados. Consulta la [configuración de cifrado](../../../encrypter/docs/es/README.md).
- La configuración de Argon2 limita la memoria y el coste temporal a `2**32 - 1`, el paralelismo a `2**24 - 1` y exige al menos 8 KiB por carril. Estas comprobaciones validan los valores de entrada. Consulta [hashing](../../../hashing/docs/es/README.md).
- [`SecretKey.random(length=32)`](../../config/session/helpers/secret_key.py) devuelve una cadena hexadecimal. `length` indica la cantidad de bytes, por lo que el resultado predeterminado tiene 64 caracteres. La función no guarda el valor ni actualiza la configuración.

## Inertia v3

Registra las páginas con `app.withRouting(inertia="routes/pages.py")`. Define las opciones en `config/inertia.py` o mediante `app.withConfigInertia(...)` antes de `create()`. Los campos del archivo tienen prioridad. Lee la configuración con `app.config("inertia")`. Consulta la [guía de páginas](../../../inertia/docs/es/README.md).

Antes de `create()`, llama a `app.withRouting(docs="/docs", inertia="routes/pages.py")` en una instancia de `Application` importada desde `orionis`. La instancia devuelve la propia aplicación de forma síncrona. La fachada homónima de `orionis.support.facades` declara un resultado esperable. Ambos argumentos solo se aceptan por nombre.

[Índice del módulo](README.md) · [English](../en/configuration.md)
