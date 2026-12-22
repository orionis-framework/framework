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
from orionis.inertia import Inertia, defer
from orionis.schemas import Schema
from orionis.support.facades import Route


class Report(Schema):
    name: str


async def index(inertia: Inertia) -> Response:
    return await inertia.render("Reports", {
        "title": "Reports",
        "totals": defer(lambda: {"count": 3}, group="stats"),
    })


async def submit(payload: Report, inertia: Inertia) -> Response:
    return inertia.flash("notice", "Received").redirect("/reports")


Route.get("/reports", index)
Route.post("/reports", submit).pageForm(back="/reports", precognition=True)
```

Instala el adaptador v3 de Vue, React o Svelte. Resuelve `Reports` y `Error` a componentes reales. Vite debe producir `public/build/.vite/manifest.json` con la entrada del cliente. Sirve los archivos bajo `/build`. El elemento raíz se llama `app` por defecto. En depuración local, `dev_origin` admite un servidor Vite en la interfaz de bucle local. Usa `orionis serve` para arrancar Orionis. En producción con renderizado en cliente basta con los archivos compilados.

## Ciclo de una visita

Un GET de navegador devuelve HTML con el JSON de arranque y la raíz. Una visita Inertia con `X-Inertia-Version` vigente recibe la página en JSON. El manifiesto y la entrada determinan la versión si no se define otra. Una visita GET autorizada con versión obsoleta recibe 409 y `X-Inertia-Location`. Conserva los archivos de la versión anterior durante el despliegue. Las respuestas incluyen `Vary: X-Inertia` y bloquean el almacenamiento en caché.

Las páginas usan sesiones web y CSRF. Aplica el middleware de autenticación de sesión y las políticas del recurso antes de cargar datos privados. Mantén disponibles en ejecución las anotaciones usadas en la inyección. Usa la cookie XSRF y `X-XSRF-TOKEN` para las mutaciones. Con varios procesos, usa almacenamiento compartido. En aplicaciones mixtas se protegen también las escrituras de sesión de las rutas web ordinarias. Ante conflicto, recarga el estado y comprueba el resultado antes de repetir una operación.

## Formularios y redirecciones

El ejemplo valida el cuerpo con `Report`. Las sondas Precognition requieren la misma protección y devuelven 204 o 422 sin ejecutar la acción. Un fallo de validación normal redirige al GET local indicado y entrega `props.errors`. Para errores de negocio, devuelve `inertia.withErrors({"name": "Obligatorio"}, bag="report").redirect("/reports")`. Los mensajes por defecto tienen prioridad y respetan `X-Inertia-Error-Bag`. Evita incluir entradas completas y credenciales en los mensajes.

`flash` entrega mensajes públicos una vez en `page.flash`. Una redirección con mensajes o errores añade la clave temporal `_orionis_visit`, ligada a la sesión, la identidad y el destino. Ocúltala en los registros de acceso y proxies. Se retira de la URL de la página. El plazo predeterminado es 120 segundos. La transferencia admite 16 KiB y una entrega caducada o repetida puede devolver 410. `redirect` y `back(fallback="/reports")` apuntan a rutas locales. `fragment` conserva el fragmento. `location` fuerza una carga completa y acepta destinos externos únicamente si se autorizó su origen HTTPS.

## Propiedades e historial

Proyecta a primitivas JSON, listas y diccionarios. Comprueba permisos antes de construir las propiedades. `share` dura una petición. La opción `shared` identifica por ruta de importación una clase con `props(request)`. Evita claves duplicadas y reserva `errors`. Para datos costosos, usa funciones sin argumentos. `always` incluye valores en recargas parciales, `optional` exige selección y `defer` agrupa cargas posteriores. `once` admite una clave estable y caducidad Unix en milisegundos. `merge`, `deepMerge` y `scroll` indican al cliente cómo combinar y paginar. Las cabeceras de selección y reinicio no confieren permisos.

`max_page_bytes` vale 1 MiB por defecto. Convierte identificadores grandes a texto o activa `preserve_big_integers` con un cliente compatible. Usa `encrypt_history=True` en configuración cuando proceda y `clear_history=True` en `render` al cambiar de cuenta. El historial contiene datos visibles para el cliente.

## Servicios opcionales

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

Incluye los demás orígenes salientes autorizados en esa configuración. Usa un renderizador de confianza local o una IP privada con TLS. El cliente envía la página autorizada a `/render` o, si comparte el origen de desarrollo, a `/__inertia_ssr`. Si SSR opcional falla, se utiliza el cliente. SSR obligatorio responde 503 ante fallo. Comprueba la hidratación tras cambiar los archivos.

Con `live=True`, `live` declara los eventos. `orionis.inertia.listeners.event_payload` prepara datos públicos. La aplicación proporciona el transporte, autoriza a cada destinatario y cierra suscripciones. `devtools=True` exige depuración local fuera de producción y acceso local. Cada proceso conserva entradas temporales por sesión.

## Pruebas y reversión

Usa `from orionis.inertia.testing import assert_page` y `page = assert_page(response, component="Reports")` tanto para HTML como para JSON. `assertPage` es un alias. Prueba aparte redirecciones, CSRF ausente, versiones inválidas y sesiones rechazadas. Para revertir, detén las escrituras de la versión actual, restaura un almacén de sesiones compatible, retira el registro de páginas y recupera juntos los archivos y la caché de rutas anteriores. Consulta [concurrencia de sesiones](../../../session/docs/es/stores-and-concurrency.md).
