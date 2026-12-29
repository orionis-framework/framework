# Debug HTTP requests with `serve --debugger`

Pause a request in a Python controller, middleware, or service. Orionis
runs Granian and `debugpy` in the same process for both RSGI and ASGI.
The editor connects through the Debug Adapter Protocol (DAP).

[VS Code](#vs-code) · [PyCharm](#pycharm) · [Neovim](#neovim) · [Zed](#zed)

## Start a local session

From the application root, install [debugpy](https://github.com/microsoft/debugpy)
as a development dependency.

```sh
uv add --dev debugpy
```

You can also install the optional extra with `uv add "orionis[debugger]"`.
Use one installation method. Ordinary `serve` runs without this dependency.

Check these settings in the local application's `.env`. Orionis only allows
`--debugger` in development with debugging enabled.

```dotenv
APP_ENV=development
APP_DEBUG=True
```

For the first session, start Orionis once in a terminal and leave it open.

```sh
uv run orionis serve --debugger --debug-wait
```

When you see `Waiting for debugger`, follow the steps for **one** editor
below. Open the same application folder in the editor. Once connected,
wait for the HTTP server panel before requesting the route you want to debug.

- **Editor** — Connect to `127.0.0.1:5678`. If you use `--debug-port=5679`,
  change the port in your editor too.
- **Browser or API client** — Send requests to the application URL printed
  by Orionis. The options `--host` and `--port` control the HTTP listener.

> Keep the [debugger port](https://github.com/microsoft/debugpy#debugpy-cli-usage)
> private. A client with access to it can execute code in the application
> process. Orionis binds it to `127.0.0.1`. Never forward it to an untrusted network.

## VS Code

Install the [Python Debugger extension](https://code.visualstudio.com/docs/python/debugging).
Create `.vscode/launch.json` in the application root. If the file already
exists, append the two entries to its `configurations` array.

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

1. Run **Python: Select Interpreter** in the Command Palette and select
   the application's `.venv`.
2. Press **F9** on an executable line in a controller.
3. In **Run and Debug**, select **Orionis: Attach** and press **F5**.
4. Request the route, inspect **Variables** while execution is paused,
   then press **F5** to continue.

**To debug startup**, stop the terminal server with Ctrl+C. Set a breakpoint
in `bootstrap/app.py`, select **Orionis: Launch** and press **F5**. The CLI
imports the application before `serve` processes `--debug-wait`. Launching
from the editor covers that earlier phase. Orionis reuses the connected
debugger without opening a second listener.

## PyCharm

1. In [PyCharm 2026.1 or later](https://blog.jetbrains.com/pycharm/2026/03/what-s-new-in-pycharm-2026-1/),
   open **Run → Edit Configurations**. Click **+** and choose
   [**Attach to DAP**](https://www.jetbrains.com/help/pycharm/run-debug-configuration-attach-to-dap.html).
2. Name it `Orionis`. Under **Remote address**, set the host to `127.0.0.1`
   and the port to `5678`. Leave **Path Mappings** empty when the editor
   and server use the same local paths. Save with **OK**.
3. Click the gutter next to a controller statement to set a breakpoint.
   Select **Orionis** in the run configuration list and click **Debug**.
4. Request the route, inspect **Variables** in the Debug window and
   click **Resume Program** to finish the request.

If **Attach to DAP** is disabled, follow
[JetBrains' instructions](https://support.jetbrains.com/hc/en-us/articles/40035042728978--Attach-to-DAP-configuration-is-greyed-out-in-PyCharm)
to enable `debugpy.dap.is.enable` in **Registry** and restart PyCharm.

## Neovim

Install [nvim-dap](https://github.com/mfussenegger/nvim-dap) and
[nvim-dap-python](https://github.com/mfussenegger/nvim-dap-python).
With Neovim's built-in `vim.pack` and Git, add this to `init.lua`.
Run `:echo stdpath('config')` to locate the configuration directory.
If your plugin manager already loads both plugins, use only the last
line, once, after they load.

```lua
vim.pack.add({
    "https://github.com/mfussenegger/nvim-dap",
    "https://github.com/mfussenegger/nvim-dap-python",
})
require("dap-python").setup("uv")
```

1. Restart Neovim from the application root. Confirm the plugin installation
   if prompted and open a Python controller.
2. Verify that `:echo executable('uv')` returns `1`.
3. Move to an executable line and run `:DapToggleBreakpoint`. Run
   `:DapContinue` and select the Python configuration named `attach`.
4. Press Enter at both prompts to accept `127.0.0.1` and `5678`, or enter
   your custom port. Request the route. While paused, open
   `:DapToggleRepl` and enter a local variable name to inspect its value.
5. Run `:DapContinue` to resume and `:DapDisconnect` to detach.

## Zed

Create [`.zed/debug.json`](https://zed.dev/docs/debugger) in the application
root. If it already contains an array, append this object.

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

1. Open the application folder in Zed and select its `.venv` in the
   [Python toolchain selector](https://zed.dev/docs/languages/python).
2. Click the gutter next to a controller statement to set a breakpoint.
3. Run `debugger: start` from the command palette and select **Orionis: Attach**.
4. Request the route, inspect the local variables in the debugger panel
   and run `debugger: continue` to resume.

## Session options and troubleshooting

| Command | Behavior |
| --- | --- |
| `uv run orionis serve --debugger` | Start HTTP immediately and attach later. |
| `uv run orionis serve --debugger --debug-port=5679` | Use another local debugger port. Match it in the editor. |
| `uv run orionis serve --hot --debugger` | Keep [Vite HMR](built-in-commands.md) active while debugging Python. |

- **Connection refused** — Check that the terminal shows the debugger
  address. Pick a free port from 1 to 65535, distinct from HTTP and Vite.
  Both `--debug-port` and `--debug-wait` require `--debugger`, which is
  incompatible with `--export`.
- **Changes do not appear** — Python reload is disabled during debugging.
  Stop the server with Ctrl+C, restart it and attach again. Ctrl+C also
  cancels a pending wait.
- **Missed breakpoints** — Verify that the request reaches the selected
  controller. If `debugpy` warns about frozen CPython modules, restart
  with the command below and reconnect from your editor.

```sh
uv run python -Xfrozen_modules=off -m orionis.console.cli serve --debugger --debug-wait
```

[Built-in commands](built-in-commands.md) · [Console index](README.md) · [Español](../es/debugging.md)
