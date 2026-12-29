# Depurar peticiones HTTP con `serve --debugger`

Detén una petición en un controlador, un middleware o un servicio de Python.
Orionis ejecuta Granian y `debugpy` en el mismo proceso tanto con RSGI como
con ASGI. El editor se conecta mediante el protocolo de depuración DAP
(Debug Adapter Protocol).

[VS Code](#vs-code) · [PyCharm](#pycharm) · [Neovim](#neovim) · [Zed](#zed)

## Iniciar una sesión local

Desde la raíz de la aplicación, instala [debugpy](https://github.com/microsoft/debugpy)
como dependencia de desarrollo.

```sh
uv add --dev debugpy
```

También puedes instalar el extra opcional con `uv add "orionis[debugger]"`.
Elige uno de los dos métodos. El uso habitual de `serve` funciona sin esta
dependencia.

Comprueba estos valores en el archivo `.env` de la aplicación local.
Orionis solo permite `--debugger` en desarrollo con la depuración habilitada.

```dotenv
APP_ENV=development
APP_DEBUG=True
```

Para la primera sesión, inicia Orionis una sola vez en una terminal y déjala abierta.

```sh
uv run orionis serve --debugger --debug-wait
```

Cuando aparezca `Waiting for debugger`, sigue los pasos de **un solo editor**.
Abre en él la misma carpeta de la aplicación. Una vez conectado, espera a
que aparezca el panel del servidor HTTP antes de enviar una petición a la
ruta que quieres depurar.

- **Editor** — Conéctalo a `127.0.0.1:5678`. Si usas `--debug-port=5679`,
  cambia también el puerto en el editor.
- **Navegador o cliente de API** — Envía las peticiones a la URL de la
  aplicación que muestra Orionis. Las opciones `--host` y `--port` controlan
  el servidor HTTP.

> Mantén privado el [puerto del depurador](https://github.com/microsoft/debugpy#debugpy-cli-usage).
> Un cliente con acceso a él puede ejecutar código en el proceso de la aplicación.
> Orionis limita la escucha a `127.0.0.1`. Nunca reenvíes el puerto a una red
> que no sea de confianza.

## VS Code

Instala la [extensión Python Debugger](https://code.visualstudio.com/docs/python/debugging).
Crea `.vscode/launch.json` en la raíz de la aplicación. Si el archivo ya
existe, agrega las dos entradas al arreglo `configurations`.

```json
{
    "version": "0.2.0",
    "configurations": [
        {
            "name": "Orionis: Attach",
            "type": "debugpy",
            "request": "attach",
            "connect": { "host": "127.0.0.1", "port": 5678 },
            "justMyCode": true
        },
        {
            "name": "Orionis: Launch",
            "type": "debugpy",
            "request": "launch",
            "module": "orionis.console.cli",
            "pythonArgs": ["-B", "-Xfrozen_modules=off"],
            "args": ["serve", "--debugger"],
            "cwd": "${workspaceFolder}",
            "console": "integratedTerminal",
            "subProcess": false,
            "justMyCode": true
        }
    ]
}
```

1. Ejecuta **Python: Select Interpreter** en la paleta de comandos y
   selecciona el entorno `.venv` de la aplicación.
2. Pulsa **F9** en una línea ejecutable del controlador.
3. En **Run and Debug**, selecciona **Orionis: Attach** y pulsa **F5**.
4. Envía una petición a la ruta, inspecciona **Variables** durante la
   pausa y pulsa **F5** para continuar.

**Para depurar el arranque**, detén el servidor de la terminal con Ctrl+C.
Coloca un punto de interrupción en `bootstrap/app.py`, selecciona
**Orionis: Launch** y pulsa **F5**. La CLI importa la aplicación antes de que
`serve` procese `--debug-wait`. Al iniciar desde el editor puedes detener la
ejecución durante esa fase. Orionis reutiliza el depurador conectado sin
abrir un segundo puerto de escucha.

## PyCharm

1. En [PyCharm 2026.1 o posterior](https://blog.jetbrains.com/pycharm/2026/03/what-s-new-in-pycharm-2026-1/),
   abre **Run → Edit Configurations**. Pulsa **+** y selecciona
   [**Attach to DAP**](https://www.jetbrains.com/help/pycharm/run-debug-configuration-attach-to-dap.html).
2. Asigna el nombre `Orionis`. En **Remote address**, indica el host
   `127.0.0.1` y el puerto `5678`. Deja **Path Mappings** vacío si el editor
   y el servidor usan las mismas rutas locales. Guarda con **OK**.
3. Haz clic en el margen junto a una instrucción del controlador para colocar
   un punto de interrupción. Selecciona **Orionis** en la lista de
   configuraciones de ejecución y pulsa **Debug**.
4. Envía una petición a la ruta, inspecciona **Variables** en la ventana
   **Debug** y pulsa **Resume Program** para completar la petición.

Si **Attach to DAP** está deshabilitado, sigue las
[instrucciones de JetBrains](https://support.jetbrains.com/hc/en-us/articles/40035042728978--Attach-to-DAP-configuration-is-greyed-out-in-PyCharm)
para activar `debugpy.dap.is.enable` en **Registry** y reinicia PyCharm.

## Neovim

Instala [nvim-dap](https://github.com/mfussenegger/nvim-dap) y
[nvim-dap-python](https://github.com/mfussenegger/nvim-dap-python).
Si usas el gestor integrado `vim.pack` de Neovim y Git, agrega este bloque
a `init.lua`. Ejecuta `:echo stdpath('config')` para ubicar la carpeta de
configuración. Si tu gestor de complementos ya carga ambos, usa solo la
última línea una vez, después de cargarlos.

```lua
vim.pack.add({
    "https://github.com/mfussenegger/nvim-dap",
    "https://github.com/mfussenegger/nvim-dap-python",
})
require("dap-python").setup("uv")
```

1. Reinicia Neovim desde la raíz de la aplicación. Confirma la instalación
   de los complementos si se solicita y abre un controlador de Python.
2. Comprueba que `:echo executable('uv')` devuelva `1`.
3. Sitúa el cursor en una línea ejecutable y ejecuta `:DapToggleBreakpoint`.
   Ejecuta `:DapContinue` y elige la configuración de Python llamada `attach`.
4. Pulsa Enter en ambos campos para aceptar `127.0.0.1` y `5678` o indica el
   puerto personalizado. Envía una petición a la ruta. Durante la pausa,
   abre `:DapToggleRepl` y escribe el nombre de una variable local para
   inspeccionar su valor.
5. Ejecuta `:DapContinue` para reanudar y `:DapDisconnect` para desconectarte.

## Zed

Crea [`.zed/debug.json`](https://zed.dev/docs/debugger) en la raíz de la
aplicación. Si ya contiene un arreglo, agrega este objeto.

```json
[
    {
        "label": "Orionis: Attach",
        "adapter": "Debugpy",
        "request": "attach",
        "connect": { "host": "127.0.0.1", "port": 5678 }
    }
]
```

1. Abre la carpeta de la aplicación en Zed y selecciona su entorno `.venv`
   en el [selector de Python](https://zed.dev/docs/languages/python).
2. Haz clic en el margen junto a una instrucción del controlador para colocar
   un punto de interrupción.
3. Ejecuta `debugger: start` en la paleta de comandos y elige **Orionis: Attach**.
4. Envía una petición a la ruta, inspecciona las variables locales en el
   panel del depurador y ejecuta `debugger: continue` para reanudar.

## Opciones de sesión y solución de problemas

| Comando | Comportamiento |
| --- | --- |
| `uv run orionis serve --debugger` | Inicia HTTP de inmediato y permite conectar el editor después. |
| `uv run orionis serve --debugger --debug-port=5679` | Usa otro puerto local para el depurador. Configura el mismo puerto en el editor. |
| `uv run orionis serve --hot --debugger` | Mantiene [Vite HMR](built-in-commands.md) activo mientras depuras Python. |

- **Conexión rechazada** — Comprueba que la terminal muestre la dirección
  del depurador. Elige un puerto libre entre 1 y 65535 distinto de los de
  HTTP y Vite. Tanto `--debug-port` como `--debug-wait` requieren `--debugger`,
  que es incompatible con `--export`.
- **Los cambios no aparecen** — La recarga de Python se desactiva durante
  la depuración. Detén el servidor con Ctrl+C, reinícialo y vuelve a
  conectarte. Ctrl+C también cancela la espera de conexión.
- **La ejecución no se detiene** — Comprueba que la petición llegue al
  controlador seleccionado. Si `debugpy` advierte sobre módulos congelados de
  CPython, reinicia con el siguiente comando y vuelve a conectarte desde el editor.

```sh
uv run python -Xfrozen_modules=off -m orionis.console.cli serve --debugger --debug-wait
```

[Comandos incluidos](built-in-commands.md) · [Índice de la consola](README.md) · [English](../en/debugging.md)
