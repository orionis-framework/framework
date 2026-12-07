# Instalación y primer proyecto

Orionis requiere Python 3.14 o posterior. El instalador se distribuye como `orionis-installer`. El framework se distribuye como `orionis` y proporciona la CLI que se ejecuta dentro de una aplicación. Consulta las guías de la revisión del framework que usa tu proyecto. [Instalador en PyPI](https://pypi.org/project/orionis-installer/) · [Metadatos del framework](../../../../pyproject.toml)

## Crear una aplicación

Instala uv y Git. Desde el directorio padre donde quieres crear un proyecto, usa el instalador para elegir una plantilla y los controladores de base de datos y almacenamiento. Elige un destino nuevo fuera de un espacio de trabajo de uv si necesitas un entorno independiente. [Instalación de uv](https://docs.astral.sh/uv/getting-started/installation/) · [Descarga de Git](https://git-scm.com/downloads) · [Guía del instalador](https://github.com/orionis-framework/installer#readme)

```shell
uvx --python 3.14 --from orionis-installer orionis new example-app
```

El instalador prepara un entorno `.venv` y un `uv.lock` propios, configura `.env` y aprovisiona `APP_KEY`. También ofrece inicializar Git y ejecutar migraciones. La selección predeterminada es Blank con SQLite y almacenamiento local. Para crear el proyecto sin preguntas, usa `--no-interaction` y elige una plantilla con `--stack`. En ese modo, la inicialización de Git y las migraciones requieren sus propias opciones de activación. Consulta las opciones con `uvx --python 3.14 --from orionis-installer orionis new --help`. [Opciones del instalador](https://pypi.org/project/orionis-installer/#customize-the-installation)

Desde la raíz del nuevo proyecto, comprueba el intérprete, revisa los comandos disponibles y ejecuta las pruebas de ejemplo.

```shell
cd example-app
uv run --locked python --version
uv run --locked orionis list
uv run --locked orionis test
```

Elige el entorno de ejecución según el arranque generado. Usa `orionis serve` en un proyecto con rutas HTTP. Un proyecto de workers puede usar `orionis queue:work` o `orionis schedule:work` si esos servicios están configurados. Un proyecto con registros MCP puede consultar sus identificadores con `orionis mcp:list`. [Arranque del proyecto](getting-started.md) · [Despliegue y diagnóstico](deployment-and-reference.md)

La CLI del framework carga `app` desde `bootstrap.app` a partir del directorio de trabajo. Ejecútala desde la raíz de la aplicación. Si el proyecto incluye `reactor`, `python -B reactor` es otra entrada al mismo ciclo de comandos. Instalar el framework en un entorno existente aporta el runtime. Usa una plantilla o proporciona tu propio arranque. [CLI del framework](../../../console/cli.py) · [Punto de entrada Reactor](../../../../reactor)

## Trabajar con este checkout

El checkout del framework incluye una aplicación de ejemplo y un archivo de bloqueo. Desde su raíz, prepara el entorno de desarrollo con las versiones bloqueadas mediante uv. [Bloqueo y sincronización con uv](https://docs.astral.sh/uv/concepts/projects/sync/)

```shell
uv sync --locked
uv run --locked python -c "from orionis.metadata import VERSION; print(VERSION)"
```

Para una instalación editable con pip en un entorno virtual nuevo, usa los comandos de tu shell.

**Windows PowerShell**

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe -c "from orionis.metadata import VERSION; print(VERSION)"
```

**Linux o macOS**

```bash
python3.14 -m venv .venv
.venv/bin/python -m pip install -e .
.venv/bin/python -c 'from orionis.metadata import VERSION; print(VERSION)'
```

Compara la versión del framework con el [manifiesto del proyecto](../../../../pyproject.toml).

## Instalar un controlador opcional

SQLite forma parte de la distribución base. Los extras de base de datos son `mysql`, `pgsql`, `oracle`, `sqlserver`, `redshift` y el agregado `database`. Los extras de almacenamiento en la nube son `s3`, `azure`, `gcs` y el agregado `storage`. El checkout del framework define `dev`, `docs` y `benchmark` como grupos de dependencias. Este ejemplo añade el extra de PostgreSQL en un proyecto que usa uv. [Dependencias de la distribución](../../../../pyproject.toml)

```shell
uv add 'orionis[pgsql]'
```

Configura el servicio correspondiente y aprovisiona sus recursos de base de datos o almacenamiento después de instalar sus dependencias de Python. [Configuración de bases de datos](../../../database/docs/es/README.md) · [Configuración de almacenamiento](../../../storage/docs/es/README.md)

## Preparar la configuración local

Consulta el `.env.reference` del proyecto generado para conocer los ajustes opcionales. Algunas plantillas antiguas incluyen `.env.example` o `env.example` en su lugar. Las asignaciones cargadas de `.env` prevalecen sobre los valores del proceso que tengan la misma clave. Mantén privados el archivo y la clave generada. Conserva una clave estable para los workers que leen los mismos datos cifrados y coordina su reemplazo con los consumidores de datos existentes. [Referencia de entorno del checkout](../../../../.env.reference) · [Precedencia del entorno](../../../environment/docs/es/operations-and-reference.md) · [Configuración de la clave](../../../encrypter/docs/es/README.md)

| Síntoma | Comprobación |
| --- | --- |
| Falla la importación de una dependencia | Confirma el intérprete activo y el paquete o extra instalado. |
| Falla la importación de `bootstrap.app` | Ejecuta la CLI desde la raíz del proyecto y verifica que `bootstrap/app.py` exporte `app`. |
| El arranque rechaza una declaración de ruta | Comprueba la ruta del archivo y la importación de la fachada de rutas. |
| Los valores parecen desactualizados | Revisa la precedencia de dotenv, las sobreescrituras y el [estado compilado del arranque](paths-and-caching.md). |

[Índice del módulo](README.md)
