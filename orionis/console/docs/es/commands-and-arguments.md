# Declarar, descubrir y ejecutar comandos

Orionis admite clases de comando que descubre en la aplicación y registros
fluidos cargados desde las rutas de consola. Reactor ejecuta ambos tipos y
procesa sus argumentos mediante `argparse`. Cada tipo recibe los valores
procesados de una forma distinta.

## Definir una clase de comando

Con las rutas predeterminadas, este generador escribe
`app/console/commands/sync_users_command.py` con la clase `SyncUsersCommand`.
Valida la firma y rechaza duplicados ya registrados. Implementa `handle()`
antes de ejecutar la operación generada. [Implementación del generador](../../commands/make/console.py)

```shell
orionis make:console-command sync_users --signature app:sync_users --description "Sync application users."
orionis app:sync_users --help
```

Para escribir la clase directamente, guarda este ejemplo como
`app/console/commands/greet_command.py` dentro de la ruta predeterminada.

```python
from typing import ClassVar

from orionis.console import Argument
from orionis.console.base import BaseCommand


class GreetCommand(BaseCommand):
    signature = "app:greet"
    description = "Print a greeting."
    timestamps = False
    arguments: ClassVar[list[Argument]] = [
        Argument(name_or_flags="name", help="Name to greet."),
        Argument(name_or_flags=("-n", "--times"), type_=int, default=1),
        Argument(name_or_flags="--quiet", action="store_true", default=False),
    ]

    async def handle(self) -> int:
        count = self.getArgument("times")
        if count < 1:
            self.error("--times must be positive", timestamp=False)
            return 2
        if not self.getArgument("quiet"):
            for _ in range(count):
                self.writeLine(f"Hello, {self.getArgument('name')}!")
        return 0
```

```shell
orionis app:greet Ada --times 2
orionis app:greet --help
```

Importa `BaseCommand` desde `orionis.console.base`. Declara `signature`,
una `description` opcional, `timestamps=True` o `False` y una lista de clase
`arguments` con objetos `Argument`. Por defecto se muestran las marcas de
tiempo, la lista está vacía y se usa una descripción genérica. Implementa
`async def handle(...)` y anota las dependencias que deba inyectar el
contenedor. Reactor construye el comando en un ámbito de consola y llama a
`setArguments()` con los valores procesados antes de invocar `handle`.
En este flujo, lee los valores de la CLI con `getArgument()` o
`getArguments()` y reserva los parámetros del método para los servicios
inyectados. Si sobrescribes `__init__()` para inyección, llama a
`super().__init__()`.

`getArgument(key, default=None)` aplica el valor alternativo si falta la
clave y conserva un `None` explícito. `getArguments()` devuelve una copia
superficial. `setArguments(args)` incorpora un diccionario al estado de
argumentos de la instancia.

## Definir argumentos de CLI

Construye `Argument` con argumentos nombrados. Valida sus campos y
normaliza `name_or_flags` a una tupla. La tabla agrupa las opciones por uso.

| Propósito | Campos |
| --- | --- |
| Nombre y destino | `name_or_flags` es obligatorio. Usa un nombre posicional o una o más opciones. Con `dest=None`, argparse deriva el nombre procesado. |
| Conversión y valores admitidos | `type_=None` admite un convertidor opcional. `choices=None` admite un iterable opcional distinto de una cadena. |
| Cantidad y acciones | `nargs=None` admite un entero, `"?"`, `"*"` o `"+"`. `action=None` acepta el nombre de una acción de argparse o un `ArgumentAction`. `required=False` se aplica a opciones. |
| Valores predeterminados y constantes | Si omites `default` y `const`, se usa el centinela `MISSING`. Reactor elimina del resultado los argumentos con ese centinela. Declara un valor predeterminado explícito si necesitas incluir el argumento aunque el usuario lo omita. |
| Ayuda y extensiones | `help`, `metavar` y `version` tienen `None` como valor inicial. `extra` empieza como un diccionario nuevo y se transmite al final a argparse, por lo que puede sobrescribir opciones. |

`-h` y `--help` están reservados. Para que un posicional sea opcional, usa
`nargs="?"` y un valor predeterminado. Las acciones booleanas y de constante
como `store_true` y `store_const` rechazan `type_`. Define `version` para la
acción `version`. Los campos se validan al construir `Argument`. Argparse
comprueba combinaciones adicionales al crear el analizador o procesar los
argumentos. Reactor desactiva la abreviación de opciones largas.

Puedes comprobar un argumento sin inicializar la aplicación.

```python
import argparse

from orionis.console import Argument

parser = argparse.ArgumentParser(allow_abbrev=False)
Argument(
    name_or_flags=("-f", "--format"),
    choices=["json", "csv"],
    default="json",
    dest="format_name",
).addToParser(parser)
assert vars(parser.parse_args(["--format", "csv"])) == {"format_name": "csv"}
```

Usa convertidores importables con una ruta de módulo para comandos registrados.
La metadata guarda sus rutas y las vuelve a resolver como invocables.
Para un convertidor propio, usa una función con nombre al nivel del módulo.
Los convertidores ausentes, los imports fallidos y las referencias no
invocables producen errores explícitos. La metadata actual conserva un
`"__MISSING__"` literal en un valor predeterminado o constante y lo distingue
del centinela.

## Registrar un handler fluido

Coloca el siguiente código en un módulo de rutas de consola configurado,
como `routes/console.py`, y llama a `register_reports()` al nivel del módulo.
Así podrás ejecutar `reports:build --format csv`. Un registro fluido admite
una clase ordinaria.

```python
from orionis.console import Argument
from orionis.support.facades import Reactor


class ReportHandler:
    async def run(self, format_name: str) -> int:
        print(f"Report format: {format_name}")
        return 0


def register_reports() -> None:
    (
        Reactor.command("reports:build", [ReportHandler, "run"])
        .description("Build a report.")
        .arguments(
            [
                Argument(
                    name_or_flags="--format",
                    choices=["json", "csv"],
                    default="json",
                    dest="format_name",
                ),
            ]
        )
        .timestamp(enabled=False)
    )
```

Usa `[HandlerClass, "method"]` con una clase importable y un método invocable.
Usa `[HandlerClass]` si sus instancias implementan `__call__`. Para un handler que
carece de `IBaseCommand`, Reactor proporciona los valores procesados como
argumentos nombrados, con el `dest` o el nombre derivado por argparse. Si el
handler fluido implementa `IBaseCommand`, usa el mismo acceso a argumentos
que una clase descubierta. Los métodos `description(str)`,
`arguments(list[Argument])` y `timestamp(*, enabled=True)` devuelven el
constructor fluido para encadenar llamadas.

## Descubrimiento y estado de salida

El cargador construye la metadata a partir del catálogo incluido, después de
las clases definidas en módulos importables bajo `app_console_commands` y
finalmente de las rutas fluidas de consola configuradas. Elige firmas únicas.
Si dos definiciones comparten firma, el registro posterior reemplaza la
metadata anterior. Para las clases descubiertas se eliminan los espacios
exteriores y se valida un nombre ASCII en minúsculas que admite guiones medios
o bajos individuales entre palabras. Un prefijo opcional antes de `:` comienza
con una letra minúscula y admite solo minúsculas y dígitos. Usa la misma
convención para los registros fluidos. El guion medio y el bajo son distintos.
[Cargador de comandos](../../core/loader.py)

Registra comandos fluidos al cargar las rutas o antes de la primera consulta
de metadata. `Reactor.call()`, `hasCommand()` e `info()` pueden activar esa
consulta. Si se habilita la compilación, el cargador puede reutilizar metadata
válida del disco. Usa `optimize:clear` para la metadata compilada desactualizada
y reinicia un proceso en marcha después de cambiar los registros.
[Optimización](built-in-commands.md)

Devuelve un entero para indicar el estado. Otros resultados normales se
convierten en `0`. Las excepciones manejadas de despacho o ejecución
devuelven `1`. La ayuda de un comando y los errores de argumentos lanzan
`SystemExit`; argparse suele usar `2` para una entrada inválida. Para
invocar desde código y escribir en la terminal, consulta la
[guía de ejecución](output-and-programmatic-execution.md). Los hooks de
tareas se detallan en la [guía de planificación](task-scheduling.md).

[Índice en español](README.md) · [Referencia de API](api-reference.md)
