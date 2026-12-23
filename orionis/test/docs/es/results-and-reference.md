# Resultados, configuración y referencia

[Manual](README.md) · [English](../en/results-and-reference.md)

## API pública

Las importaciones estables desde la raíz son:

- `TestCase`: clase base para pruebas de aplicaciones Orionis.
- `McpTestClient`: cliente de peticiones, streams y llamadas a herramientas MCP.
- `McpTestResponse`: respuesta decodificada con `assertOk()` y `assertTextContains()`.

Importa el contrato desde `orionis.test.contracts.engine` (`ITestingEngine`),
la implementación desde `orionis.test.core.engine` (`TestingEngine`) o la
fachada `Test` desde `orionis.support.facades`. El proveedor registra un
singleton: `await Test.resolve()` devuelve el motor configurado de la
aplicación. Su configuración es mutable. Construye `TestingEngine(app)`
cuando necesites filtros independientes; no reconfigures el motor compartido
mientras otro consumidor lo está usando.

| Operación del motor | Comportamiento |
| --- | --- |
| `setDiscoveryRoot(root, *, exclude_dirs=())` | Define una raíz independiente para importar módulos y resolver rutas de pruebas. El recorrido omite los directorios excluidos y permite seleccionarlos explícitamente. |
| `setStartDir(start_dir)`, `setFilePattern(file_pattern)`, `setMethodPattern(method_pattern)` | Seleccionan ruta, patrón de nombre de archivo y patrón de nombre corto del método. |
| `setVerbosity(verbosity)`, `setFailFast(*, fail_fast)`, `withoutPanel()` | Configuran detalle por resultado, parada temprana y ocultación de paneles. Los métodos de configuración son síncronos y devuelven el mismo motor. |
| `discover() -> unittest.TestSuite` | Importa módulos y devuelve una suite nueva sin ejecutar los casos. Una ruta inicial inexistente lanza `FileNotFoundError`; una ruta fuera de la raíz de descubrimiento o un archivo explícito no Python, `ValueError`. |
| `await run() -> list[TestResult]` | Repite el descubrimiento, ejecuta en otro hilo y opcionalmente guarda el informe JSON. Devuelve `[]` si no hay casos; los errores del descubrimiento, runner o escritura pueden propagarse. |

`TestCase.setMethodPattern(pattern)` cambia en el contexto actual qué
métodos envuelve el caso; no configura el descubrimiento de archivos.
Para seleccionar métodos en una ejecución usa el motor o la opción del CLI.

### Tres resultados distintos

- **Comando Reactor:** devuelve `1` si no hay resultados o alguno tiene
  estado `FAILED`/`ERRORED`; devuelve `0` si hay resultados sin esos estados.
  Una suite enteramente omitida puede devolver `0`: comprueba los recuentos
  si CI exige ejecución efectiva.
- **Motor:** devuelve registros estructurados, no un código de salida. Un
  fallo registrado es un resultado, no una excepción lanzada por `engine.run()`.
- **Runner nativo:** `TestRunner(verbosity=0, failfast=False, buffer=False,
  warnings=None, with_panel=True, **kwargs).run(suite)` es síncrono. El
  procesador predeterminado ofrece `wasSuccessful()`, `testsRun` y
  `getTestResults()`. Este runner no arranca la aplicación. Importa
  `TestResultProcessor` desde `orionis.test.executors.results`.

### Campos del informe

`TestResult` (`orionis.test.entities.result`) es una dataclass congelada
que recibe sus argumentos por nombre. Requiere `id`, `name`, `status` y
`execution_time` (segundos). El procesador usa la identidad del objeto Python
para `id`; usa el `name` calificado para identificar un caso entre ejecuciones.
`status` es un `TestStatus` de `orionis.test.enums.status`; `toDict()` exporta
la cadena en mayúsculas. Los campos opcionales valen `None` por defecto al
construir la entidad:

| Campos | Contenido |
| --- | --- |
| `class_name`, `method`, `module`, `file_path`, `doc_string` | Metadatos de la prueba cuando están disponibles. |
| `exception`, `error_message`, `traceback` | Nombre de la clase de excepción, mensaje y lista de cadenas del traceback. `unittest` conserva el motivo de una omisión normal, pero no se copia en `error_message`. |
| `line_no`, `source_code` | Línea del archivo de la prueba y pares `(número_de_línea, texto)` cercanos cuando pueden recuperarse. El procesador entrega una lista vacía si no hay líneas. |

Las subpruebas exitosas no producen registros separados. Las que fallan
sí, por lo que el total exportado puede diferir de `testsRun`. Congelar
el registro no vuelve inmutables sus listas internas. Con caché activa,
cada informe es un **array** JSON UTF-8 en
`app.path("storage_framework")/cache/testing/<segundos-epoch>-<uuid-hex>.json`.
Es un registro de ejecución, no una caché para omitir pruebas; protege los
informes que incluyan rutas, tracebacks o fragmentos de código.

## Errores y casos límite

- Ejecutar un caso consciente de la aplicación sin arrancarla hace fallar la resolución de dependencias.
- Los métodos de ciclo de vida (`setUp`, `tearDown` y variantes de clase/asíncronas) nunca se envuelven como métodos de prueba.
- Los fallos de importación encontrados por el loader se conservan en la suite en vez de ser eliminados por el filtro de métodos.
- Los errores y las omisiones en fixtures de clase se registran incluso antes de iniciar la primera prueba; los resultados fuera de una prueba activa tienen duración cero. Las ubicaciones del error siguen el traceback recibido, incluso cuando el resultado se registra después de terminar el manejo de la excepción.
- `McpTestResponse.assertOk()` falla ante errores JSON-RPC y resultados de herramientas con `isError=True`.
- `request()` sirve para intercambios MCP finitos; usa `stream()` con suscripciones o respuestas abiertas.
- Los éxitos inesperados son fallos, mientras los fallos esperados se exportan como omitidos.
- Una subprueba fallida se representa en los resultados exportados y respeta fail-fast.
- Los nombres de la caché JSON combinan un timestamp y un identificador único; las ejecuciones en el mismo segundo conservan reportes separados.
- La salida con emojis de Rich requiere una terminal Unicode; en páginas de códigos antiguas de Windows configura `PYTHONUTF8=1`.

## Rendimiento y concurrencia

El descubrimiento crea un `TestLoader` y una suite nuevos en cada ocasión. La ejecución se mueve al executor de hilos predeterminado con una copia de las variables de contexto del llamador y cada `TestCase` posee su event loop. Cada motor aplica su propio patrón durante el descubrimiento y restaura el contexto anterior al terminar. El procesador de resultados mantiene el estado en su instancia, por lo que las ejecuciones no comparten verbosidad ni listas de resultados. La caché de importación de Python sigue siendo global al proceso: el descubrimiento rechaza un módulo importado desde otra aplicación en vez de reutilizarlo silenciosamente. Ejecuta proyectos con nombres de módulos coincidentes en procesos separados.

Las peticiones MCP crean ámbitos independientes de la aplicación y cierran los cuerpos de stream en `finally`. El servidor MCP compilado y el bus de eventos en memoria se conservan en el cliente: reutiliza un cliente para probar varias operaciones del mismo servidor manteniendo cada petición dentro de su ámbito.

## Compatibilidad

El módulo requiere Python 3.14+ y extiende los protocolos estándar de `unittest`. Las aserciones y decoradores existentes de `unittest` siguen disponibles. Los filtros de métodos y archivos de Orionis usan semántica glob mediante `fnmatch`, no expresiones regulares. Rich solo controla la presentación; los objetos `TestResult` siguen siendo el contrato legible por máquinas.

## Estructura del módulo

| Ruta | Responsabilidad |
| --- | --- |
| `cases/case.py` | `TestCase` asíncrono aislado y consciente de la aplicación. |
| `clients/mcp.py` | Cliente MCP en proceso y aserciones de respuesta. |
| `contracts/engine.py` | Interfaz del motor usada por el contenedor. |
| `core/engine.py` | Configuración, descubrimiento recursivo, ejecución y caché JSON. |
| `entities/result.py` | `TestResult` estructurado e inmutable. |
| `enums/status.py` | Estados `PASSED`, `FAILED`, `ERRORED` y `SKIPPED`. |
| `executors/results.py` | Adaptador de `unittest.TestResult` y renderizado Rich. |
| `executors/runner.py` | Runner, panel inicial y panel resumen. |
| `provider.py` | Registro diferido del servicio y fijación de la fachada `Test`. |

## Ejemplos

### Usar el runner de menor nivel

```python
import unittest

from orionis.test.executors.runner import TestRunner


class PlainCase(unittest.TestCase):
    def testValue(self) -> None:
        self.assertTrue(True)


suite = unittest.defaultTestLoader.loadTestsFromTestCase(PlainCase)
result = TestRunner(verbosity=0, with_panel=False).run(suite)
assert result.wasSuccessful()
assert result.testsRun == 1
(record,) = result.getTestResults()
assert record.toDict()["status"] == "PASSED"
```

### Ejecutar un módulo seleccionado desde código

Desde código de aplicación (no dentro de la propia suite seleccionada),
pasa la aplicación iniciada que contiene la [prueba inicial](writing-and-running-tests.md):

```python
from orionis.test.core.engine import TestingEngine
from orionis.test.enums.status import TestStatus


async def check_arithmetic(app):
    engine = TestingEngine(app).setStartDir("tests/test_arithmetic.py")
    engine.setMethodPattern("testAdd*").setFailFast(fail_fast=True)
    records = await engine.withoutPanel().setVerbosity(0).run()
    assert len(records) == 1 and records[0].status == TestStatus.PASSED
    return records[0].toDict()
```

### Validar la configuración de pruebas

```python
from orionis.foundation.config.testing import Testing, VerbosityMode

config = Testing(
    verbosity=VerbosityMode.MINIMAL,
    fail_fast=True,
    start_dir="tests/unit",
    file_pattern="test_*.py",
    method_pattern="testCreate*",
    cache_results=False,
)

assert config.verbosity == 1
assert config.fail_fast is True
```

## Fuentes y siguientes pasos

[result.py](../../entities/result.py) · [runner.py](../../executors/runner.py) · [results.py](../../executors/results.py)

[Volver al índice del módulo](README.md).
