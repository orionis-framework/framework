# Páginas Inertia v3

## Registrar las páginas

Reserva un archivo o una lista de archivos para las páginas en la llamada actual a `withRouting`. Conserva las rutas que ya usas. Omitir `inertia` o pasar `None` deja la integración inactiva. Aplica la configuración antes de `create()`.

```python
# bootstrap
app.withRouting(web="routes/web.py", inertia="routes/pages.py")
app.create()
```

Configura las páginas en `config/inertia.py`. Si falta, ejecuta `orionis bootstrap:config inertia` desde la raíz de la aplicación. El comando conserva un archivo existente. La configuración por sí sola deja el adaptador inactivo hasta que declares los archivos de páginas.

El archivo usa las variables `INERTIA_*` de `.env`. Elige la entrada que Vite incluye en el manifiesto. Para React puedes usar `INERTIA_ENTRY="resources/js/app.tsx"`. Deja `INERTIA_VERSION` sin definir para calcular la versión a partir de los archivos del cliente. Para autorizar una redirección externa, indica orígenes HTTPS exactos, por ejemplo `INERTIA_EXTERNAL_ORIGINS=list:["https://example.com"]`.

Puedes pasar los campos que no declara el archivo mediante `app.withConfigInertia(...)` antes de `create()`. Los campos declarados en el archivo tienen prioridad, incluso si conservan su valor predeterminado. Consulta los valores efectivos con `app.config("inertia.entry")` y `app.config("inertia.transfer_ttl")`.

```python
# routes/pages.py
from orionis.http import Response
from orionis.inertia import IInertia, defer
from orionis.schemas import Schema
from orionis.support.facades import Route


class Report(Schema):
    name: str


async def index(inertia: IInertia) -> Response:
    return await inertia.render(
        "Reports",
        {
            "title": "Reports",
            "totals": defer(lambda: {"count": 3}, group="stats"),
        },
    )


async def submit(payload: Report, inertia: IInertia) -> Response:
    return inertia.flash("notice", "Received").redirect("/reports")


Route.get("/reports", index)
Route.post("/reports", submit).pageForm(back="/reports", precognition=True)
```

Instala el adaptador v3 de Vue, React o Svelte y crea los componentes `Reports` y `Error`. El elemento raíz se llama `app` por defecto.

## Usar la fachada Inertia

Para omitir el parámetro `inertia`, importa la fachada desde `orionis.support.facades`. En el ejemplo anterior, conserva `Report` y el registro de las rutas. Sustituye las importaciones de Inertia y ambas acciones por el siguiente código.

```python
from orionis.inertia import defer
from orionis.support.facades import Inertia


async def index() -> Response:
    return await Inertia.render(
        "Reports",
        {
            "title": "Reports",
            "totals": defer(lambda: {"count": 3}, group="stats"),
        },
    )


async def submit(payload: Report) -> Response:
    return Inertia.flash("notice", "Received").redirect("/reports")
```

La fachada y el contrato inyectable `IInertia` comparten una instancia por petición. Los middlewares pueden compartir propiedades o redirigir. Renderiza la página una sola vez desde la acción, después de la autorización. Úsala solo durante una petición a una ruta registrada mediante `withRouting(inertia=...)`. Llama a `render` con `await`. Tanto `flash` como `redirect` son síncronos.

## Iniciar el cliente local

Desde un proyecto de confianza con Python 3.14, uv y Node 24 con npm, ejecuta

```sh
uv run orionis serve
```

Abre la URL de la aplicación que muestra Orionis. Las plantillas de React, Vue y Svelte usan direcciones locales distintas. Con rutas Inertia, `APP_ENV=development` y `APP_DEBUG=True`, Orionis prepara el cliente antes de iniciar los procesos HTTP. Busca en la raíz o en `INERTIA_CLIENT_PATH` el script `vite build` y tres dependencias directas, `vite`, `@inertiajs/vite` y `@orionis-framework/vite-plugin`. Cada una debe tener una entrada en `package-lock.json` con datos de integridad y sin enlaces locales.

Si falta `node_modules`, Orionis ejecuta `npm ci` con los scripts de instalación desactivados. Solo reinstala dependencias que haya gestionado antes. Si gestionas tu propia instalación, debes tener Vite disponible. El ejecutable local de Vite carga código del proyecto, incluidos sus plugins. Activa la compilación automática solo en proyectos de confianza. npm recibe la configuración del registro y la compilación hereda las variables públicas `VITE_*`. El código del proyecto sigue teniendo acceso a archivos locales como `.env`. Nunca guardes credenciales en `VITE_*`.

Con la configuración predeterminada, el plugin de Vite escribe los recursos del navegador en `storage/app/public/build/assets/` y el manifiesto privado en `storage/inertia/client/manifest.json`. El servidor de desarrollo sirve en `/build/assets/` solo los archivos declarados en el manifiesto y verificados en disco. Las rutas de la aplicación tienen prioridad. Durante el desarrollo con `--hot`, Vite sirve los módulos directamente.

El disco público mantiene su URL propia, normalmente `/static/`. Todo archivo que se coloque allí puede quedar accesible desde el navegador. En producción, asigna `/build/assets/` al directorio de recursos compilados y mantén privados el manifiesto y el renderer SSR. Si personalizas el disco o `ORIONIS_VITE_BUILD_DIRECTORY`, utiliza la misma configuración al compilar y al ejecutar la aplicación.

Orionis observa los archivos del cliente junto con el código Python y reutiliza la compilación mientras siga vigente. Con `--no-reload` solo prepara el cliente al arrancar. Para gestionar la compilación con otro script o gestor de paquetes, usa `INERTIA_AUTO_BUILD=False` y proporciona el manifiesto antes del arranque. `serve --export` solo imprime el comando.

Para actualizar módulos en caliente (HMR) en Vue, React o Svelte, detén los servidores de desarrollo del proyecto y deja `INERTIA_DEV_ORIGIN` sin definir. Guarda `APP_HOST=127.0.0.1`, `APP_PORT=8001` y `VITE_PORT=5174` en líneas separadas del `.env`. Ejecuta `uv run orionis serve --hot` desde la raíz de la aplicación y abre `http://127.0.0.1:8001`. Ctrl+C detiene ambos procesos.

En el panel **Orionis HTTP Server**, **Vite HMR** muestra la URL real de Vite. Al editar un componente de página o la plantilla raíz de `view.paths`, el proceso HTTP sigue activo. Con `view.auto_reload` habilitado, recarga la página completa para ver cambios en la plantilla raíz. Si modificas un controlador u otro archivo del backend vigilado mediante `app.compile(invalidation_paths=...)`, Orionis reinicia el proceso HTTP. Añade `--no-reload` para desactivar esos reinicios y mantener HMR.

`--host`, `--port` y `--vite-port` tienen prioridad sobre esos valores. Omite `VITE_PORT` y `--vite-port` para buscar un puerto libre a partir de 5173. Si el puerto fijo está ocupado, el inicio falla. Usa la URL de Orionis que muestra la terminal para que el origen del navegador coincida con la [política CORS local](../../../console/docs/es/built-in-commands.md).

Si prefieres dos terminales, mantén activo `uv run orionis serve` e inicia `npm run dev` en el directorio del cliente. El plugin de Orionis registra el origen local en `storage/framework/vite.hot`. Orionis comprueba que Vite responde antes de usarlo. Si el archivo falta o apunta a un servidor detenido, el arranque selecciona los recursos compilados. `INERTIA_DEV_ORIGIN` explícito tiene prioridad y requiere un servidor Vite local activo. Reinicia manualmente si desactivaste la recarga.

En producción deja sin configurar el origen de desarrollo. Ejecuta `npm ci` y `npm run build` durante el despliegue. Mantén privado el manifiesto, publica únicamente los recursos del navegador mediante el servidor web o CDN y conserva los archivos versionados anteriores mientras actualizas. El kernel HTTP de producción nunca instala ni compila paquetes.

El marcador JSON identifica el servidor y su entrada. Orionis ignora las
actualizaciones periódicas de la fecha del archivo al recargar y admite
marcadores anteriores de texto con direcciones de bucle local.
Para plantillas convencionales, usa el [plugin predeterminado para Jinja](../../../vite/docs/es/README.md).
Elige un solo modo de integración por proyecto Vite.

## Personalizar el documento y el diseño compartido

Las plantillas de Inertia usan `resources/views/app.html`. Para activar esta vista en un proyecto existente, créala y define `INERTIA_ROOT_VIEW=app` en el entorno que lee `config/inertia.py`. Con `root_view=None` Orionis conserva su documento integrado.

```html
<!doctype html>
<html lang="{{ locale()|replace('_', '-') }}">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    {{ inertia_head }}
</head>
<body>
    {{ inertia_app }}
</body>
</html>
```

Usa cada variable una sola vez. La primera inserta las etiquetas de recursos y los metadatos de la página. La segunda inserta los datos iniciales y el elemento de montaje, con el contenido renderizado cuando SSR tiene éxito. Deja esos elementos a cargo de Orionis. La vista puede heredar de una base Jinja. Las visitas Inertia reciben JSON y omiten la plantilla.

Usa `resources/js/Layouts/AppLayout` para la navegación persistente y la estructura de las páginas. El esqueleto lo registra en la entrada del cliente.

## Configurar el plugin nativo de Vite

Las plantillas de Inertia instalan como dependencias de desarrollo `@orionis-framework/vite-plugin@0.4.0` desde el archivo de `vendor/npm/` y `@inertiajs/vite@3.12.0`. La entrada `/inertia` registra las transformaciones oficiales de Inertia una sola vez. Conserva el adaptador en `vite.config.ts`.

```ts
import { defineConfig } from 'vite'
import orionis from '@orionis-framework/vite-plugin/inertia'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [orionis(), vue()],
})
```

Para Svelte, reemplaza el plugin de Vue por `svelte()`. React usa `[orionis({ entry: 'resources/js/app.tsx' }), react()]`. Configura la misma entrada en Orionis. Si inicias Vite manualmente, indica su puerto en `server.port` o en la variable de proceso `VITE_PORT` y usa `BACKEND_ORIGIN` para permitir otro origen local del backend.

Al compilar para el navegador o para SSR, el plugin busca el script `reactor` en la raíz de la aplicación. Las tres plantillas lo incluyen. Ejecuta `uv sync` antes de compilar para que el plugin pueda invocar `python reactor vite:paths --json` y obtener el disco público y el directorio de compilación. El [explorador interactivo de comandos](../../../console/docs/es/built-in-commands.md) se abre con `uv run orionis reactor`.

Si solo tienes el código del frontend y falta el script `reactor`, el plugin compila con Node y escribe los recursos del navegador en `storage/app/public/build/`. En ese caso no puede detectar la configuración personalizada del disco de Orionis.

Si `INERTIA_CLIENT_PATH=frontend`, pasa `appRoot: '..'` a `orionis` en `frontend/vite.config.ts`. El marcador, el manifiesto y el disco público pertenecen a la aplicación. El renderer privado permanece en `frontend/storage/inertia/ssr` junto a sus dependencias.

## Ciclo de una visita

Un GET de navegador devuelve HTML con el JSON de arranque y la raíz. Una visita Inertia con `X-Inertia-Version` vigente recibe la página en JSON. El manifiesto y la entrada determinan la versión si no se define otra. Una visita GET autorizada con versión obsoleta recibe 409 y `X-Inertia-Location`. Conserva los archivos de la versión anterior durante el despliegue. Las respuestas incluyen `Vary: X-Inertia` y bloquean el almacenamiento en caché.

Las páginas usan sesiones web y CSRF. Aplica el middleware de autenticación de sesión y las políticas del recurso antes de cargar datos privados. Mantén disponibles en ejecución las anotaciones usadas en la inyección. Usa la cookie XSRF y `X-XSRF-TOKEN` para las mutaciones. Con varios procesos, usa almacenamiento compartido. En aplicaciones mixtas se protegen también las escrituras de sesión de las rutas web ordinarias. Ante conflicto, recarga el estado y comprueba el resultado antes de repetir una operación.

## Formularios y redirecciones

El ejemplo valida el cuerpo con `Report`. Las sondas Precognition requieren la misma protección y devuelven 204 o 422 sin ejecutar la acción. Un fallo de validación normal redirige al GET local indicado y entrega `props.errors`. Para errores de negocio, devuelve `inertia.withErrors({"name": "Obligatorio"}, bag="report").redirect("/reports")`. Los mensajes por defecto tienen prioridad y respetan `X-Inertia-Error-Bag`. Evita incluir entradas completas y credenciales en los mensajes.

`flash` entrega mensajes públicos una vez en `page.flash`. Una redirección con mensajes o errores añade la clave temporal `_orionis_visit`, ligada a la sesión, la identidad y el destino. Ocúltala en los registros de acceso y proxies. Se retira de la URL de la página. El plazo predeterminado es 120 segundos. La transferencia admite 16 KiB y una entrega caducada o repetida puede devolver 410. `redirect` y `back(fallback="/reports")` apuntan a rutas locales. `fragment` conserva el fragmento. `location` fuerza una carga completa y acepta destinos externos únicamente si se autorizó su origen HTTPS.

## Propiedades e historial

Proyecta a primitivas JSON, listas y diccionarios. Comprueba permisos antes de construir las propiedades. `share` dura una petición. La opción `shared` identifica por ruta de importación una clase con `props(request)`. Evita claves duplicadas y reserva `errors`. Para datos costosos, usa funciones sin argumentos. `always` incluye valores en recargas parciales, `optional` exige selección y `defer` agrupa cargas posteriores. `once` admite una clave estable y caducidad Unix en milisegundos. `merge`, `deepMerge` y `scroll` indican al cliente cómo combinar y paginar. Las cabeceras de selección y reinicio no confieren permisos.

`max_page_bytes` vale 1 MiB por defecto. Convierte identificadores grandes a texto o activa `preserve_big_integers` con un cliente compatible. Usa `encrypt_history=True` en configuración cuando proceda y `clear_history=True` en `render` al cambiar de cuenta. El historial contiene datos visibles para el cliente.

## Compartir traducciones

Las traducciones están desactivadas por defecto. Selecciona grupos públicos en `config/inertia.py` o define ambas variables de entorno. Cada grupo debe corresponder a un nombre de archivo sin extensión. Guarda las credenciales y los mensajes internos del servidor fuera de estos archivos.

```dotenv
APP_LOCALE="es"
APP_FALLBACK_LOCALE="en"
INERTIA_TRANSLATIONS=True
INERTIA_TRANSLATION_GROUPS=list:["ui"]
```

Crea `resources/lang/en/ui.json` y `resources/lang/es/ui.json` dentro del directorio de idiomas configurado. El archivo en inglés puede aportar los mensajes de respaldo.

```json
{"greeting":"Hello :name","reports":"One report|:count reports"}
```

El archivo en español puede sustituir solo el saludo.

```json
{"greeting":"Hola :name"}
```

Usa el adaptador de tu cliente dentro de una página o un layout. Este componente de React muestra «Hola Ada» y «2 reports».

```tsx
import { useTranslations } from '@orionis-framework/vite-plugin/i18n/react'

export default function Reports() {
    const { __, choice } = useTranslations()
    return <p>{__('ui.greeting', { name: 'Ada' })} · {choice('ui.reports', 2)}</p>
}
```

En Vue o Svelte, importa `useTranslations` desde `@orionis-framework/vite-plugin/i18n/vue` o `@orionis-framework/vite-plugin/i18n/svelte`. Las funciones leen la propiedad compartida `page.props.i18n`. Su campo `locale` refleja el idioma activo del traductor de Orionis, `locales` enumera los idiomas con grupos públicos y `messages` asocia claves planas como `ui.login.title` a cadenas. El navegador recibe los mensajes con el respaldo ya aplicado.

Elige las funciones que uses dentro del componente.

```ts
const { __, trans, choice, locale, locales } = useTranslations()
```

`trans` es un alias de `__`. Si falta una clave, ambas devuelven la clave o el texto alternativo de `__('ui.title', {}, 'Inicio')`. Usa `locale()` para leer el idioma activo y `locales()` para consultar los idiomas públicos. Para que una visita actualice los textos, traduce al renderizar, dentro de un `computed` de Vue o con `$derived` de Svelte. Muestra el resultado como texto.

Con `uv run orionis serve --hot`, guardar `resources/lang/es/ui.json` hace que Vite solicite de nuevo la página. El proceso HTTP continúa activo. Si cambias `APP_LANGUAGE_PATH` por otro directorio relativo de la aplicación, configura también `languagePath` en el plugin de Vite para que observe ese directorio.

Reserva `i18n` y sus rutas hijas al activar las traducciones. El HTML, SSR y las visitas parciales usan el mismo catálogo, que cuenta para el límite `max_page_bytes`. La página restringida `Error` puede incluir este catálogo público incluso antes de la autorización. Si el catálogo falla, lo omite. Las propiedades compartidas por la aplicación quedan fuera de esa página. Los archivos raíz como `es.json` siguen siendo privados aunque coincida una clave.

En desarrollo local con depuración se comprueban los cambios de archivos en cada visita. En producción, actualiza la [caché de traducciones](../../../localization/docs/es/catalogs.md) en cada proceso tras desplegar. Evita `Lang.setLocale()` en los controladores porque cambia el idioma para todo el proceso.

## Servicios opcionales

Para SSR opcional, ejecuta `npm run build:ssr` en el directorio del cliente tras compilar los recursos del navegador. Inicia el renderizador en primer plano desde la raíz de la aplicación. Configura el gestor de procesos para detener el árbol completo y evitar que Node siga activo tras un cierre forzado.

```sh
uv run orionis inertia:start-ssr
```

Orionis carga `storage/inertia/ssr/server.mjs` del cliente con Node en modo producción y V8 con `--optimize-for-size`. En otra terminal, `uv run orionis inertia:status` comprueba el bloqueo del supervisor local (código 0 si está activo y 1 si está detenido). Verifica la disponibilidad HTTP por separado. `uv run orionis inertia:stop-ssr` solicita la parada local. Un renderizador remoto requiere su propio supervisor.

Para SSR, configura el renderizador y autoriza su origen en el cliente HTTP.

```dotenv
INERTIA_SSR_URL="http://127.0.0.1:13714"
INERTIA_SSR_REQUIRED=False
HTTP_CLIENT_ALLOWED_ORIGINS=list:["http://127.0.0.1:13714"]
```

Si tus archivos de configuración no declaran estos campos, puedes configurarlos en el arranque.

```python
origin = "http://127.0.0.1:13714"
app.withConfigHttpClient(allowed_origins=(origin,))
app.withConfigInertia(ssr_url=origin, ssr_required=False)
```

Incluye los demás orígenes salientes autorizados en esa configuración. Usa un renderizador de confianza local o una IP privada con TLS. El plugin utiliza un renderizador independiente en `/render`. Para cambiar el puerto predeterminado, define `SSR_PORT` al ejecutar `npm run build:ssr` y actualiza ambos orígenes de la configuración anterior. La detección automática de Vite solo selecciona recursos del navegador. Si usas un servidor de desarrollo personalizado que ofrece `/__inertia_ssr`, configura explícitamente el mismo origen local en `INERTIA_DEV_ORIGIN` e `INERTIA_SSR_URL`. Si SSR opcional falla, se utiliza el cliente. SSR obligatorio responde 503 ante fallo. Comprueba la hidratación tras cambiar los archivos.

Con `live=True`, `live` declara los eventos. `orionis.inertia.properties.listeners.event_payload` prepara datos públicos. La aplicación proporciona el transporte, autoriza a cada destinatario y cierra suscripciones. `devtools=True` exige `APP_ENV=development`, depuración activa y acceso por la interfaz local. Solo se conservan nombres de propiedades de hasta 128 caracteres entre las primeras 128 propiedades de la visita. Cada proceso conserva entradas temporales por sesión.

## Pruebas y reversión

Usa `from orionis.inertia.testing import assert_page` y `page = assert_page(response, component="Reports")` tanto para HTML como para JSON. Prueba aparte redirecciones, CSRF ausente, versiones inválidas y sesiones rechazadas. Para revertir, detén las escrituras de la versión actual, restaura un almacén de sesiones compatible, retira el registro de páginas y recupera juntos los archivos y la caché de rutas anteriores. Consulta [concurrencia de sesiones](../../../session/docs/es/stores-and-concurrency.md).
