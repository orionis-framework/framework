# Salida y ejecución programática

Elige el alcance que necesita la operación. Un lanzamiento desde la raíz de
la aplicación ejecuta el ciclo de vida de la CLI. Una llamada a Reactor
despacha un comando registrado en el proceso activo.

## Elegir cómo invocar la operación

| Punto de entrada | Alcance y resultado |
| --- | --- |
| `orionis <firma>` | Carga `bootstrap.app` desde el directorio de trabajo, ejecuta el ciclo de vida de la CLI y devuelve el código de salida del proceso. |
| `await app.handleCommand(args)` | Ejecuta los hooks de inicio y cierre de la CLI alrededor del despacho. El kernel puede eliminar de la lista un token inicial del lanzador y opciones iniciales del intérprete. Pasa una lista nueva si necesitas conservar la original. Una lista vacía o la ayuda de nivel superior despachan `list`. |
| `await Reactor.call(signature, args=None)` | Despacha dentro del proceso inicializado, con una operación aislada de fallos y un ámbito de dependencias marcado como consola. Recibe la firma y los argumentos por separado. Ejecuta el comando sin otro ciclo de inicio y cierre de la CLI. |
| `await app.invoke(fn, *args, **kwargs)` o `await app.call(instance, method_name, *args, **kwargs)` | Usan la inyección de dependencias y devuelven el resultado del servicio. Estas llamadas carecen de análisis de argumentos CLI y normalización del código. |

El kernel reconoce un token inicial `reactor` por el nombre del archivo,
incluso con extensión como `reactor.py`. `app:reactor-status` sigue siendo
una firma de comando. El arranque y el kernel omiten las mismas opciones iniciales
del intérprete. Por ejemplo, `orionis -B mcp:start example` reserva stdout para el
protocolo desde el arranque hasta el cierre. Los argumentos posteriores a la firma
llegan al comando. Para seleccionar un intérprete concreto, ejecuta `python -B -m orionis.console.cli <firma>` desde la raíz de la aplicación.
[Punto de entrada CLI](../../cli.py) · [Kernel CLI](../../kernel.py) · [Inyección de dependencias](../../../container/docs/es/README.md)

Con la aplicación inicializada y `app:greet` registrado, invócalo con los
mismos argumentos individuales que pasarías en la terminal.

```python
from orionis.support.facades import Reactor


async def run_greeting() -> int:
    if not await Reactor.hasCommand("app:greet"):
        return 1
    return await Reactor.call("app:greet", ["Ada", "--quiet"])
```

Importa `Reactor` desde `orionis.support.facades`. Si prefieres inyectar el
servicio, usa `IReactor` desde `orionis.console.core.contracts.reactor`.
`await Reactor.hasCommand(signature)` comprueba directamente el registro.
`await Reactor.info()` devuelve una lista cacheada ordenada por firma y
excluye las firmas delimitadas por dobles guiones bajos. Cada entrada contiene
`signature`, `timestamps`, `description`, `arguments`, `object` y `method`.
La clase de comando y el analizador de argumentos son objetos Python. Extrae
los campos que necesites antes de transportar la metadata y trata la lista
cacheada como de solo lectura. [Implementación de Reactor](../../core/reactor.py)

## Interpretar resultados y fallos

- `Reactor.call()` conserva el entero del handler y convierte otros
  resultados normales en `0`. Un código distinto de cero se conserva y se
  reporta como resultado fallido.
- Una excepción manejada de despacho o ejecución suele devolver `1`. Reactor
  la reporta al runtime de fallos activo y al manejador de excepciones de
  consola, con un registro alternativo si el runtime carece de observación.
  Las excepciones fuera del límite manejado pueden propagarse.
- La ayuda de un comando individual y los errores de análisis lanzan
  `SystemExit`, incluso al invocar desde código. La ayuda usa el código `0`
  y una entrada inválida de argparse suele usar `2`. La cancelación puede
  propagarse.

Usa el código de salida para interpretar el resultado. Mantén la lógica de
negocio en servicios cuando el llamador necesite valores estructurados. El
despacho programático comparte el proceso y sus efectos. Registra los
comandos fluidos antes de la primera consulta de metadata. Si los metadatos
persistidos están desactualizados, usa `optimize:clear` y deja que la
próxima carga de la aplicación los reconstruya. [Comandos incluidos](built-in-commands.md) ·
[Declaración de comandos](commands-and-arguments.md) · [Manejo de fallos](../../../failure/docs/es/README.md)

## Escribir salida y solicitar datos

`BaseCommand` hereda `Console`. Un comando puede llamar directamente a
`self.writeLine()`, `self.success()` o `self.table()`. Fuera del comando,
importa `Console` desde `orionis.console` u `orionis.console.output.console`.

```python
from orionis.console import Console

console = Console()
console.writeLine("Import summary")
console.table(["Status", "Rows"], [["created", 12], ["skipped", 3]])
console.success("Finished", timestamp=False)
```

`success`, `info`, `warning`, `fail` y `error` muestran mensajes de estado
síncronos con `timestamp=True` nombrado. Las familias `textSuccess`,
`textInfo`, `textWarning`, `textError` y `textMuted` y sus variantes Bold
aplican estilos ANSI en línea. `textUnderline` subraya el texto. `write()`
acepta `sep`, `end`, `file` y `flush` como `print()`. Usa `writeLine`,
`newLine` o `line` para organizar texto. `clear` y `clearLine` controlan la
terminal.

| Interacción | Comportamiento |
| --- | --- |
| `ask(question)` | Devuelve el texto ingresado. |
| `secret(question)` | Usa `getpass` para ocultar la entrada en una terminal compatible. |
| `confirm(question, *, default=False)` | Una entrada vacía selecciona el valor predeterminado. `Y` y `YES` se aceptan sin distinguir mayúsculas. |
| `choice(question, choices, default_index=0)` | Muestra una lista numerada, vuelve a preguntar tras una entrada inválida y devuelve la opción elegida. Una lista vacía o un índice predeterminado inválido generan `ValueError`. |
| `anticipate(question, options, default=None)` | Lee una línea y devuelve la primera coincidencia de prefijo, la opción predeterminada o el texto ingresado. |

Las interacciones y escrituras bloquean el hilo incluso desde `async handle()`.
Expón argumentos explícitos para la automatización y excluye los secretos
de los valores impresos. `await console.sleep(seconds)` es una pausa
cooperativa. `exitSuccess(message=None)` y `exitError(message=None)` lanzan
`SystemExit` con códigos `0` y `1`. Devolver un entero de `handle()` mantiene
el reporte dentro del flujo de Reactor.

## Mostrar progreso

```python
from orionis.console import ProgressBar

bar = ProgressBar(total=3, width=12)
bar.start()
for _ in range(3):
    bar.advance()
bar.finish()
```

`total` y `width` usan `100` y `50` por defecto. Usa dimensiones positivas
e incrementos no negativos. El dibujo divide por `total`. `start()` reinicia
el progreso, `advance(increment=1)` limita al valor máximo y `finish()`
dibuja el 100 % y salta de línea. La barra captura stdout al construirse
y actualiza con retornos de carro. Usa una barra por flujo de salida
a la vez. `console.progressBar` devuelve una instancia nueva con los
valores predeterminados en cada acceso.
Las tablas y las barras de progreso emiten caracteres Unicode. Si capturas
estos ejemplos mediante una tubería, usa una codificación que los admita,
como UTF-8.

## Usar salida de diagnóstico

`Console.exception(error)` muestra diagnósticos. `Console.dump(...)` y
`Dumper.dump(...)` muestran valores. Importa `Dumper` desde
`orionis.console` para uso directo o `Debug` desde `orionis.support.facades`
para el servicio de la aplicación inicializada. `Console.dump` muestra los
tipos por defecto. `Dumper.dump` y `Dumper.dd` usan `show_types=False`.
Las opciones incluyen `show_index`, `expand_all`, `max_depth` y la ubicación
del código fuente.

Fuera de HTTP, `Dumper.dd()` muestra los valores y termina con código `1`.
Con la salida habitual lanza `SystemExit` y con `redirect_output=True`
usa `os._exit(1)`, que omite la limpieza normal. Dentro de una petición HTTP
con ámbito activo lanza una interrupción `HttpDump`. El kernel en modo de
depuración puede renderizar esa petición en HTML. Con la depuración
desactivada la trata como error de ejecución.
`VarDumper.redirectOutput()` usa temporalmente los flujos originales del
intérprete y restaura los del llamador después de imprimir, incluso si
falla la impresión.

El impresor de depuración HTTP mide cada petición en su contexto, reutiliza
el worker en llamadas repetidas a `start()` y en `stop()` drena las líneas
aceptadas o propaga un fallo de escritura. Su cola acotada descarta el
exceso de líneas. [Salida de peticiones HTTP](../../output/http_request.py) ·
[Registro](../../../logging/docs/es/README.md)

En una terminal interactiva, la CLI muestra un indicador giratorio y una
barra en movimiento en stderr durante el arranque. Señalan actividad sin
estimar el porcentaje de avance. Si la terminal es estrecha, solo se muestran
el indicador y el texto cuando caben. La CLI usa ASCII si hace falta y
respeta `NO_COLOR`. La animación desaparece antes de la primera salida o de
ejecutar el comando. Se omite en CI, con flujos redirigidos y con `TERM=dumb`.

La CLI de MCP por stdio reserva stdout para los bytes del protocolo y
redirige los diagnósticos de stdout a stderr durante la ejecución. El
indicador de inicio se omite para este comando y con salida fuera de una
terminal. [MCP](../../../mcp/docs/es/README.md)

[Índice en español](README.md) · [Referencia de API](api-reference.md)
