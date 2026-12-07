# Configurar, extender y diagnosticar vistas

[Índice de vistas](README.md) · [English](../en/configuration-and-extensions.md)

## Configurar carga y caché

Las rutas se buscan por orden: una plantilla del primer directorio oculta otra del mismo nombre en los siguientes. El prefijo `__orionis__/default/` está reservado para las páginas empaquetadas y se resuelve antes que los paths de aplicación. Los paths relativos de búsqueda y caché se anclan a `app.basePath`.

La caché de plantillas de Jinja y la de bytecode son distintas: `cache_size` limita objetos compilados en memoria; `cache_path` conserva bytecode en disco. Poner `cache_path=None` desactiva solo la segunda. Si desactivas `auto_reload`, reinicia o reconstruye el entorno al publicar cambios: modificar una plantilla no fuerza la actualización de un proceso caliente. La caché no guarda respuestas HTML completas ni decide cache headers.

`Undefined` es permisivo: una variable ausente puede renderizar texto vacío. Eso facilita vistas opcionales pero también oculta errores de nombres. Prepara contexto explícito y verifica páginas con datos completos, vacíos y usuarios invitados. Los templates son código de aplicación confiable: el entorno no es un sandbox para aceptar plantillas arbitrarias de usuarios.

## Registrar filtros, tests y globals

El provider propio debe ejecutarse después de registrar los servicios de View. Añade su clase al registro de providers de tu aplicación según la configuración de Foundation. Este ejemplo muestra el cuerpo de la extensión; no registra la clase automáticamente:

```python
from orionis.container.providers.service_provider import ServiceProvider
from orionis.view.contracts.environment import IViewEnvironment


class ViewHelpersProvider(ServiceProvider):
    async def boot(self) -> None:
        environment: IViewEnvironment = await self.app.make(IViewEnvironment)
        environment.addFilter("money", lambda value: f"${value:,.2f}")
        environment.addTest("positive", lambda value: value > 0)
        environment.addGlobal("support_email", "help@example.com")
```

Úsalos con `{{ total | money }}`, `{% if total is positive %}` y `{{ support_email }}`. `addGlobal`/`addFilter`/`addTest` sustituyen un nombre existente; evita sobrescribir helpers fundamentales accidentalmente. `addExtension` admite extensiones Jinja y envuelve errores de registro en `ViewException`.

Para un motor alternativo implementa `IViewEngine.render(template, context) -> str` como método async y sustituye ese binding antes de resolver `IViewFactory`. La fábrica y el engine se cachean como singletons: cambiar un binding después de resolverlos no reconstruye automáticamente referencias existentes. Personaliza el entorno en boot y trátalo como compartido de solo lectura durante requests. No guardes un usuario ni un tenant en un global mutable.


## Configuración

| Campo / variable de entorno | Predeterminado | Significado |
| --- | --- | --- |
| `paths` / `VIEW_PATHS` | `["resources/views"]` | Directorios ordenados de búsqueda. |
| `cache_size` / `VIEW_CACHE_SIZE` | `400` | Caché de plantillas compiladas en memoria; `0` la desactiva, `-1` no limita la capacidad. |
| `cache_path` / `VIEW_CACHE_PATH` | `storage/framework/views` | Directorio de bytecode; `None` lo desactiva. Si está configurado, se crea al construir el entorno. |
| `auto_reload` / `APP_DEBUG` | `True` | Comprueba si la plantilla cargada sigue vigente. |
| `autoescape` / `VIEW_AUTOESCAPE` | `True` | Escapa plantillas de aplicación. Los nombres bajo `__orionis__/default/` siempre activan el autoescape. |

La [configuración incluida](../../../../config/view.py) lee el entorno al
construir la configuración. `paths` requiere una lista o tupla no vacía de
cadenas no vacías ni en blanco; `cache_path` admite `None` o texto no vacío
ni en blanco. `cache_size` es un entero ≥ -1 (no booleano); los dos flags
son booleanos. Las opciones inválidas producen `TypeError` o `ValueError`
antes del renderizado.



### Validar la configuración

```python
from orionis.foundation.config.view import View as ViewConfig

config = ViewConfig(
    paths=["resources/views", "packages/admin/views"],
    cache_size=400,
    cache_path="storage/framework/views",
    auto_reload=False,
    autoescape=True,
)

assert config.paths[0] == "resources/views"
assert config.autoescape is True
```

## Rendimiento y concurrencia

La carga inicial de la plantilla principal, la compilación y las comprobaciones
de recarga usan un pool dedicado (dos workers y hasta 64 trabajos adicionales
pendientes). Sin auto-recarga, una plantilla ya cargada puede leerse de la
caché en memoria de Jinja. El render y los globals async permanecen en el
loop del llamador. `include`, `extends` e imports de Jinja aún pueden hacer
lecturas síncronas de dependencias en ese loop.

`await engine.warmup("reports.index", "layouts/base", "partials/navigation")`
carga los nombres en secuencia sin evaluar globals. Enumera las dependencias
conocidas: no renderiza el árbol recursivamente ni garantiza que siga en
caché tras una expulsión. En `Jinja2Engine` la precarga llama al loader
directamente y puede propagar excepciones nativas de Jinja, a diferencia de
`render`. Ambas operaciones pueden lanzar `WorkQueueFullError` por saturación.

El entorno, el motor y la fábrica son singletons. Jinja conserva hasta `cache_size` plantillas compiladas en memoria y opcionalmente persiste bytecode en disco. Los nombres de caché combinan el nombre aplanado y legible con un digest SHA-1 de ocho caracteres para distinguir nombres que producen el mismo prefijo. Se normalizan los caracteres y dispositivos reservados de Windows para mantener cada archivo generado dentro del directorio configurado. El digest truncado no garantiza ausencia de colisiones.

La normalización de nombres usa una caché limitada a 1.024 entradas, con inserción y expulsión protegidas por un bloqueo. Expulsa el nombre insertado más antiguo (FIFO); los aciertos no cambian ese orden. Los planes de interpolación de rutas con nombre usan una caché LRU independiente limitada a 1.024 entradas. Los hilos en carrera pueden compilar varias veces el mismo plan ausente mientras la caché se mantiene coherente; cada plan es una función pura de la plantilla de ruta. El renderizado es asíncrono, mientras el entorno compartido solo se modifica durante el arranque. Registra globals, filtros, tests y extensiones personalizados al arrancar proveedores, no durante peticiones concurrentes.



## Compatibilidad

El módulo requiere Python 3.14+ y renderizado asíncrono de Jinja2. Las plantillas usan sintaxis Jinja2, no cadenas de formato Python. `PendingView` devuelve el `HTMLResponse` nativo de Orionis, por lo que cabeceras, cookies, trabajo en segundo plano y transportes posteriores siguen los contratos del módulo HTTP.

`orionis.view` no posee reexportaciones raíz; usa `orionis.support.facades.View` en código de aplicación o importa clases concretas desde sus módulos de definición para extensiones y pruebas aisladas.

## Inspeccionar nombres de bytecode

`OrionisBytecodeCache` utiliza nombres legibles más un digest de ocho caracteres para distinguir rutas y extensiones. Es una caché compilada regenerable; no la uses como almacén de datos de negocio. Puedes comprobar la clave sin abrir archivos:

```python
from orionis.view.cache import OrionisBytecodeCache

cache = OrionisBytecodeCache("storage/framework/views")
key = cache.getCacheKey("users/profile.html")
assert key.startswith("users.profile.")
assert len(key.rsplit(".", 1)[-1]) == 8
assert key != cache.getCacheKey("users/profile.j2")
```

## Referencia de implementación para extensiones

| Ruta | Responsabilidad |
| --- | --- |
| `cache.py` | Nombres de bytecode Jinja2 portables y legibles con digest de desambiguación. |
| `contracts/` | Interfaces de entorno, motor y fábrica. |
| `engine.py` | Renderizado Jinja2 asíncrono y normalización de nombres. |
| `environment.py` | Configuración de loaders, escape y cachés en memoria/disco. |
| `exceptions.py` | Jerarquía de excepciones de vistas. |
| `extensions/csrf.py` | Sentencia Jinja `{% csrf %}`. |
| `factory.py` | Fábrica pública de renderizados pendientes. |
| `filters/` | Filtros `json` y `markdown`. |
| `globals/` | Auxiliares de plantilla conscientes de la aplicación. |
| `pending.py` | Renderizado awaitable, cola flash y cola de mutaciones. |
| `provider.py` | Bindings del contenedor y registros integrados. |

---

[Índice](README.md) · [foundation](../../../foundation/docs/es/README.md) · [container](../../../container/docs/es/README.md) · [failure](../../../failure/docs/es/README.md)
