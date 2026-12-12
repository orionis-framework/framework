# Escribir y ejecutar pruebas

[Manual](README.md) · [English](../en/writing-and-running-tests.md)

## Inicio rápido

Guarda esta clase en `tests/test_arithmetic.py` de la aplicación que vas a probar:

```python
from orionis.test import TestCase


class TestArithmetic(TestCase):
    async def testAddition(self) -> None:
        self.assertEqual(2 + 2, 4)
```

Ejecuta la suite desde la raíz del proyecto:

```powershell
orionis tests --start-dir tests/test_arithmetic.py --no-panel --verbosity 1
orionis tests --start-dir tests --file-pattern "test_arithmetic.py" --method-pattern "testAdd*"
```

Desde la raíz del repositorio del framework, `uv run orionis tests` descubre sus pruebas públicas y las ejecuta en una aplicación temporal. Si una aplicación tiene registrado su propio comando `tests`, usa `orionis test` para seleccionar el ejecutor del framework.

## Conceptos principales

### Casos conscientes de la aplicación

`TestCase` extiende `unittest.IsolatedAsyncioTestCase`. Al construirse envuelve solo el método seleccionado —no los hooks del ciclo de vida— y lo ejecuta mediante `Application.invoke()`. Así los métodos reciben la misma resolución automática de dependencias que los callables de la aplicación. La ruta de invocación acepta métodos de prueba síncronos y asíncronos.

Cada caso obtiene un event loop aislado. El umbral de callbacks lentos se establece en un segundo y se conserva el modo de depuración de asyncio. El patrón de nombres vive en un `ContextVar`, por lo que contextos concurrentes de descubrimiento no se sobrescriben.

### Descubrimiento y ejecución

`TestingEngine` recorre recursivamente el directorio configurado, incluidos directorios sin `__init__.py`, carga archivos coincidentes y filtra métodos individuales. Las rutas relativas se resuelven desde la raíz de descubrimiento, que por defecto coincide con la raíz de la aplicación. Usa `engine.setDiscoveryRoot(raiz_fuentes)` cuando una aplicación aislada deba ejecutar pruebas que residen en otro árbol de fuentes. Un archivo Python explícito selecciona únicamente ese módulo, sin recorrer directorios hermanos ni aplicar el patrón de archivos. Las rutas deben existir dentro de la raíz de descubrimiento. El motor propaga los errores de recorrido. Se rechaza un módulo ya importado desde otro proyecto para evitar ejecutar pruebas equivocadas.

El patrón de métodos se aplica a nombres cortos, incluidos prefijos personalizados como `check*`. El motor instala su patrón solo mientras construye los casos y restaura el patrón del llamador al terminar, incluso si falla una importación. Crea una suite nueva en cada ejecución y ejecuta el runner síncrono de `unittest` en un hilo con las variables de contexto del llamador, manteniendo disponible su event loop.

`orionis tests` devuelve 1 y muestra un diagnóstico explícito si el descubrimiento o los filtros no producen resultados. Una ejecución vacía no constituye una validación exitosa. Los resultados no vacíos siguen distinguiendo pruebas aprobadas, fallidas, con error y omitidas; las omisiones no se cuentan como aprobaciones.

El descubrimiento importa módulos en el hilo del llamador, antes de ejecutar
la suite en otro hilo. No es una simulación: el código a nivel de módulo se
ejecuta y los errores de importación son observables. Selecciona un directorio
de pruebas público conocido; la exclusión del directorio privado en el script
de CI del framework no es un filtro general del motor.

## Flujos de trabajo comunes

### Probar dependencias resueltas

Anota el método como cualquier callable invocado por la aplicación. La
importación debe estar disponible en tiempo de ejecución. Configura una caché
de pruebas aislada (por ejemplo, en memoria): este ejemplo escribe y elimina
una clave única.

```python
from uuid import uuid4
from orionis.cache.contracts.cache_manager import ICacheManager
from orionis.test import TestCase


class TestHealth(TestCase):
    async def testCache(self, cache: ICacheManager) -> None:
        key = f"tests:health:{uuid4().hex}"
        try:
            await cache.set(key, "ok", ttl=10)
            self.assertEqual(await cache.get(key), "ok")
        finally:
            await cache.delete(key)
```

## Configuración

La [configuración incluida](../../../../config/testing.py) y la entidad
`Testing` usan estos valores predeterminados. Rutas y patrones deben ser
cadenas no vacías ni en blanco, los flags booleanos y la verbosidad un entero
admitido o `VerbosityMode`.

| Variable de entorno | Predeterminado | Significado |
| --- | --- | --- |
| `TESTING_VERBOSITY` | `2` | `0` silencioso, `1` compacto, `2` detallado. |
| `TESTING_FAIL_FAST` | `False` | Detenerse tras el primer fallo o error. |
| `TESTING_START_DIR` | `tests` | Directorio de descubrimiento o archivo Python explícito. |
| `TESTING_FILE_PATTERN` | `test_*.py` | Patrón de archivos. |
| `TESTING_METHOD_PATTERN` | `test*` | Patrón de métodos. |
| `TESTING_CACHE_RESULTS` | `False` | Persistir resultados estructurados como JSON. |

Los argumentos CLI sustituyen los valores configurados correspondientes. `--no-panel` oculta los paneles Rich inicial y final independientemente de la verbosidad por prueba.

Usa `--start-dir` (`-s`), `--file-pattern`, `--method-pattern`, `--verbosity`
(`-v`) y `--fail-fast` (`-f`, con `1` o `0`). `--fail-fast=0` permite
sobrescribir un `True` configurado. La caché se activa mediante
`testing.cache_results`, no con un flag `--cache`. Para silenciar el runner
combina **ambos** `--verbosity 0` y `--no-panel`; ninguno silencia la salida
del código probado.

## Integración con Orionis

`TestingProvider` enlaza `ITestingEngine` como singleton y fija la fachada `Test` durante el arranque. El comando `orionis tests` resuelve ese motor, aplica las opciones de línea de comandos, lo ejecuta y deriva el estado del proceso a partir de los resultados estructurados.

Para automatización, distingue el código de salida de Reactor de la
[lista de resultados del motor](results-and-reference.md). Para aserciones
de protocolo o cierre de suscripciones, consulta las [pruebas MCP](mcp-testing.md).

## Aislar el estado de una prueba

Cada caso usa un event loop aislado; la aplicación, sus singletons y los datos externos pueden seguir compartidos. La base no promete rollback de base de datos, vaciado de caché ni un scope independiente por método. Usa almacenes temporales o de memoria, claves únicas y cleanup explícito. El ejemplo de caché elimina su clave en `finally`. Para resolver un servicio scoped, abre `async with app.beginScope()` y resuélvelo dentro del bloque; no lo solicites como argumento antes de que exista ese scope. Los hooks `setUp` y `asyncSetUp` conservan sus firmas unittest y no reciben inyección automática.

## Fuentes y siguientes pasos

[case.py](../../cases/case.py) · [engine.py](../../core/engine.py) · [test_example.py](../../../../tests/test_example.py)

[Volver al índice del módulo](README.md).
