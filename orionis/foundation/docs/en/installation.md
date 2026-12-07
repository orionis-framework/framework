# Installation and your first project

Orionis requires Python 3.14 or later. The application installer is distributed as `orionis-installer`. The framework is distributed as `orionis` and provides the CLI used inside an application. Read the guides that match the framework revision running in your project. [Installer on PyPI](https://pypi.org/project/orionis-installer/) · [Framework package metadata](../../../../pyproject.toml)

## Create an application

Install uv and Git. From the parent directory where you want a new project, use the installer to choose a stack, database, and storage driver. Use a fresh destination outside an existing uv workspace when you need an independent project environment. [uv installation](https://docs.astral.sh/uv/getting-started/installation/) · [Git downloads](https://git-scm.com/downloads) · [Installer guide](https://github.com/orionis-framework/installer#readme)

```shell
uvx --python 3.14 --from orionis-installer orionis new example-app
```

The installer provisions a project-local `.venv` and `uv.lock`, configures `.env`, and provisions `APP_KEY`. It offers optional Git initialization and database migrations. The default selection is Blank with SQLite and local storage. For unattended generation, use `--no-interaction` and select a template with `--stack`. Git initialization and migrations require their own positive flags in that mode. Inspect the options with `uvx --python 3.14 --from orionis-installer orionis new --help`. [Installer options](https://pypi.org/project/orionis-installer/#customize-the-installation)

From the new project's root, confirm the interpreter, inspect available commands, and run the example tests.

```shell
cd example-app
uv run --locked python --version
uv run --locked orionis list
uv run --locked orionis test
```

Choose the runtime according to the generated bootstrap. Use `orionis serve` in a project with HTTP routes. Worker projects can use `orionis queue:work` or `orionis schedule:work` when their services are configured. Projects with MCP registrations can inspect their server handles with `orionis mcp:list`. [Project bootstrap](getting-started.md) · [Deployment and diagnostics](deployment-and-reference.md)

The framework CLI loads `app` from `bootstrap.app` using the working directory. Run it from the application root. In a checkout that supplies `reactor`, `python -B reactor` is another entry point into the same command lifecycle. Installing the framework into an existing environment supplies the runtime. Use a skeleton or provide your own application bootstrap. [Framework CLI](../../../console/cli.py) · [Reactor entry point](../../../../reactor)

## Work against this checkout

The framework checkout includes a sample application and a lockfile. From its root, prepare the locked development environment with uv. [uv locking and syncing](https://docs.astral.sh/uv/concepts/projects/sync/)

```shell
uv sync --locked
uv run --locked python -c "from orionis.metadata import VERSION; print(VERSION)"
```

For an editable pip install in a fresh virtual environment, use the commands for your shell.

**Windows PowerShell**

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe -c "from orionis.metadata import VERSION; print(VERSION)"
```

**Linux or macOS**

```bash
python3.14 -m venv .venv
.venv/bin/python -m pip install -e .
.venv/bin/python -c 'from orionis.metadata import VERSION; print(VERSION)'
```

Check the reported framework version against the [project manifest](../../../../pyproject.toml).

## Install an optional driver

SQLite support is in the base distribution. Database extras are `mysql`, `pgsql`, `oracle`, `sqlserver`, `redshift`, and the aggregate `database`. Cloud storage extras are `s3`, `azure`, `gcs`, and the aggregate `storage`. The framework checkout defines `dev`, `docs`, and `benchmark` as dependency groups. This example adds the PostgreSQL extra in a project that uses uv. [Distribution dependencies](../../../../pyproject.toml)

```shell
uv add 'orionis[pgsql]'
```

Configure the matching service and provision its database or storage resources after installing its Python dependencies. [Database setup](../../../database/docs/en/README.md) · [Storage setup](../../../storage/docs/en/README.md)

## Prepare local configuration

Consult the generated project's `.env.reference` for optional settings. Some older skeletons supply `.env.example` or `env.example` instead. File assignments loaded from `.env` override matching process values. Keep the file and generated key private. Use a stable key across workers that read the same encrypted data and coordinate its replacement with readers of existing ciphertext. [Checkout environment reference](../../../../.env.reference) · [Environment precedence](../../../environment/docs/en/operations-and-reference.md) · [Application key setup](../../../encrypter/docs/en/README.md)

| Symptom | Check |
| --- | --- |
| Dependency import fails | Confirm the active interpreter and the installed package or extra. |
| `bootstrap.app` cannot be imported | Run the CLI in the project root and verify `bootstrap/app.py` exports `app`. |
| Bootstrap rejects a route declaration | Verify the file path and the routing facade import. |
| Configured values look stale | Check dotenv precedence, configuration overrides, and [compiled bootstrap state](paths-and-caching.md). |

[Module index](README.md)
