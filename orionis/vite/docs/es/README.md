# Recursos de Vite en Orionis

[English](../en/README.md) · [Índice para agentes](../llms.txt) · [Vistas](../../../view/docs/es/README.md)

Orionis incluye el objeto global de Jinja y los servicios de Python.
El paquete npm `@orionis-framework/vite-plugin` compila los archivos que
recibe el navegador. Usa su exportación predeterminada para Jinja. Para
páginas de Inertia, consulta [Inertia nativo](#inertia-nativo).

## Cargar una entrada en Jinja

Instala Vite y el plugin en el proyecto frontend. En una aplicación con
Jinja, guarda `vite.config.js` junto a `reactor` y crea
`resources/js/app.js`.

```sh
npm install --save-dev vite @orionis-framework/vite-plugin
```

```js
import { defineConfig } from 'vite'
import orionis from '@orionis-framework/vite-plugin'

export default defineConfig({
  plugins: [
    orionis({
      input: 'resources/js/app.js',
      assets: ['resources/images/**'],
      refresh: true,
    }),
  ],
})
```

Guarda un logotipo público en `resources/images/logo.svg` e incluye este
fragmento en una plantilla base de Orionis. Los patrones de `assets`
publican los archivos coincidentes. Limítalos a contenido que pueda
recibir el navegador.

```jinja
<head>
  {{ vite('resources/js/app.js') }}
</head>
<body>
  <img src="{{ vite.asset('resources/images/logo.svg') }}" alt="Orionis">
  {% block content %}{% endblock %}
</body>
```

En una aplicación de confianza con `APP_ENV=development` y `APP_DEBUG=True`,
ejecuta `uv run orionis serve --hot` desde la raíz que contiene `reactor` y
`package.json`. Deja `ORIONIS_VITE_DEV_ORIGIN` sin definir para la detección
local. Guarda el host local, el puerto de la aplicación y el de Vite
en `.env` con `APP_HOST`, `APP_PORT` y `VITE_PORT`. Las opciones `--host`,
`--port` y `--vite-port` tienen prioridad. Si omites el puerto de Vite,
Orionis busca uno libre a partir de 5173. Consulta las [opciones de serve](../../../console/docs/es/built-in-commands.md).

Antes de ejecutar las herramientas del frontend, Orionis revisa
`package.json` y, si existe, `package-lock.json`. Limita cada archivo
a 32 MiB y evita las claves JSON repetidas. El manifiesto de la
compilación de Vite admite hasta 8 MiB.

Abre la URL de la aplicación en el panel **Orionis HTTP Server**. La línea
**Vite HMR** indica la URL real de Vite. El proceso HTTP sigue activo al
editar plantillas de `view.paths`. Con `view.auto_reload` habilitado,
actualiza la página para ver los cambios. Usa `refresh: true` en el plugin
para recargar la página automáticamente al cambiar las plantillas que
coincidan con el patrón. Ctrl+C detiene ambos procesos. Para gestionarlos por separado, inicia `npx vite` y
`uv run orionis serve` en terminales independientes sin `--hot`.

## Seleccionar entradas y recursos

| Expresión de Jinja | Comportamiento |
| --- | --- |
| `{{ vite() }}` | Selecciona la única entrada disponible. Indica las rutas cuando haya varias entradas. |
| `{{ vite('resources/css/app.css', 'resources/js/app.js') }}` | Selecciona ambas rutas tras declararlas en `input`. También acepta una única lista plana de rutas. |
| `{{ vite([]) }}` | Omite la consulta de recursos y devuelve contenido vacío. |
| `{{ vite.asset('resources/images/logo.svg') }}` | Obtiene la URL de desarrollo o busca en el manifiesto por clave o ruta de origen única. |
| `{{ vite.react_refresh() }}` | Inserta el preámbulo de React Refresh antes de los scripts de React durante el desarrollo con Vite activo. Con archivos compilados devuelve contenido vacío. |

Elige las rutas en plantillas de confianza. Mantén activo el escape
automático. El helper devuelve HTML seguro para las etiquetas y una
cadena de texto para la URL de un recurso. Cada llamada para generar
etiquetas elimina duplicados de entradas, estilos e importaciones
estáticas. Declara en `assets` los archivos independientes que la
compilación de JavaScript no genera.

En Python, importa `IVite` desde `orionis.vite`. Inyecta `vite: IVite` en
una acción de controlador u obtén `vite = await app.make(IVite)` durante
la petición. Jinja usa esa misma instancia. Usa `await` con `vite.tags(...)`,
`vite.asset(path)` y `vite.reactRefresh()`. La primera consulta carga
los metadatos que comparten las demás llamadas de esa petición.
`await vite.version()` devuelve el resumen SHA-256 del manifiesto
compilado o `None` con el servidor de desarrollo activo. Conserva el
servicio solo durante la petición. `ViteError` indica rutas inválidas,
manifiestos ausentes, entradas desconocidas o recursos ambiguos.

## Configurar las rutas y el acceso de desarrollo

Ejecuta `uv run orionis bootstrap:config vite` si falta
`config/vite.py`. El archivo extiende `ViteConfig`. Sus campos tienen
prioridad sobre los que se pasen a `app.withConfigVite(...)` antes de
`app.create()`. Consulta el resultado con `app.config("vite")`. La
exportación predeterminada de npm invoca `python reactor vite:paths --json`
con el intérprete seleccionado. La aplicación debe estar disponible
durante la compilación.

| Campo | Variable del servidor | Valor predeterminado |
| --- | --- | --- |
| `build_directory` | `ORIONIS_VITE_BUILD_DIRECTORY` | `build` dentro del disco público |
| `manifest_filename` | `ORIONIS_VITE_MANIFEST_FILENAME` | `.vite/manifest.json` dentro de la compilación |
| `hot_file` | `ORIONIS_VITE_HOT_FILE` | `storage/framework/vite.hot` dentro de la aplicación |
| `dev_origin` | `ORIONIS_VITE_DEV_ORIGIN` | Sin definir, solo admite `localhost`, `127.0.0.1` o `[::1]` con puerto explícito |

Usa rutas POSIX relativas para la compilación y el manifiesto. Mantén el
disco público dentro de la aplicación y el marcador privado fuera de ese
disco. Se admite una ruta absoluta para el marcador dentro de la aplicación.
Exclúyelo del despliegue. Usa archivos regulares en la compilación, sin
enlaces simbólicos ni enlaces duros.

Con `APP_ENV=development` y `APP_DEBUG=True`, Orionis acepta el marcador
JSON del plugin durante 20 segundos después de cada actualización. Las
direcciones en texto plano se ignoran. La detección automática usa los
archivos compilados cuando el marcador falta o es inválido. Con
`serve --hot`, Jinja exige un marcador vigente que coincida con el servidor
iniciado por el supervisor. Los demás entornos usan la compilación.

Para usar un proxy de desarrollo de confianza, configura `server.origin`
en Vite y `ORIONIS_VITE_DEV_ORIGIN` en Orionis con el mismo origen
exacto, por ejemplo `https://assets.dev.example.test`. Omite credenciales,
rutas, barra final, parámetros de consulta y fragmentos. Limita
`server.cors.origin` al origen de la aplicación. Retira la autorización
del proxy en producción y evita almacenar secretos en variables `VITE_*`.

## Inertia nativo

Usa `@orionis-framework/vite-plugin/inertia` junto con el plugin del
adaptador de cliente. Haz coincidir `entry` con `INERTIA_ENTRY` y usa la
[plantilla raíz de Inertia](../../../inertia/docs/es/README.md) para
insertar los recursos una sola vez. Inertia escribe los archivos del navegador
en el disco público configurado, por defecto en `storage/app/public/build/assets/`.
La aplicación lee el manifiesto privado en `storage/inertia/client/manifest.json`.
Mantén este archivo y el renderer SSR fuera del disco público.
Usa una sola integración por proyecto de Vite para evitar conflictos
entre marcadores.

## Verificar la integración

1. Usa el proveedor integrado y elige `IVite` para inyección de dependencias.
   Importa `ViteConfig`, `VitePaths`, `Vite` y `ViteError` desde `orionis.vite`
   para configurar o probar la implementación concreta.
2. Reinicia Orionis y Vite. Compara `python reactor vite:paths --json` con
   el disco público y la URL configurada. En desarrollo, busca las
   solicitudes de `@vite/client` y del módulo de entrada en la pestaña
   de red del navegador.
3. Detén ambos servidores, ejecuta `npx vite build`, inicia `uv run orionis serve`
   y recarga la página. Jinja usa
   `storage/app/public/build` como salida predeterminada. Sirve el disco
   público en su URL configurada. Comprueba que se carguen los archivos
   compilados y el logotipo y que no queden scripts de desarrollo.
   Bloquea el acceso directo al manifiesto.
4. En el repositorio del framework, ejecuta
   `uv run orionis tests --start-dir=tests/vite` y
   `uv run orionis tests --start-dir=tests/foundation/config/test_vite.py`
   para comprobar los contratos del servicio nativo y su configuración.
