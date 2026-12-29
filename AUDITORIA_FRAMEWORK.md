# Auditoría de Orionis Framework 1.22.0 y plan de corrección

**Corte:** 29 de diciembre de 2026 · `1.x` · [b656aff8b7f53710e1e5af1437dbb8d6227c9a49](https://github.com/orionis-framework/framework/tree/b656aff8b7f53710e1e5af1437dbb8d6227c9a49).
Las rutas y líneas se refieren a esa revisión. **Este PR contiene el informe, no aplica los arreglos.**

## 1. Qué corregir primero

Hay **tres fallos de alta prioridad**: agregados que devuelven cifras falsas sin avisar,
consultas válidas del constructor que generan SQL no ejecutable en SQLite y adaptadores HTTP
que entregan contenido para estados que lo prohíben. La primera mejora de rendimiento que
conviene abordar es la lectura de caché SQL: una sola diferencia de mayúsculas en un lote
de 500 claves elevó el número de lecturas de **2 a 502**.

| Orden | Evidencia | Decisión recomendada |
|---|---|---|
| P1 · F1–F3 | Resultados incorrectos o fallos de ejecución reproducidos | Añadir primero la prueba que falla y corregir cada causa en un PR independiente. |
| P1 · R1 | Crecimiento de consultas medido con colación insensible a mayúsculas | Poner un límite de consultas por lote antes de optimizar la latencia. |
| P2 · F4–F8 | Incompatibilidades de argumentos, traducción, igualdad, tipos y enlaces | Corregir el contrato y las pruebas; no retirar una API usada sin transición. |
| P2 · IA | La firma aparece para 290/290 operaciones, pero el lector no siempre reúne importación, alcance y ejemplo | Conectar las fuentes existentes por símbolo y versión. Bloquear las contradicciones antes de reducir el contexto. |
| P2 · R2–R4 | Escrituras secuenciales, búsquedas cuadráticas y copias de memoria | Comparar soluciones con las mismas entradas y resultados; conservar solo las que mejoren el caso real. |
| P3 · C1–C4, L1–L3, R5 | Decisiones de compatibilidad, candidatos de limpieza y perfiles de arranque | Acordar la semántica o demostrar el beneficio antes de cambiar código. |

P1 indica impacto alto **en el escenario descrito**, no frecuencia conocida en producción.
P2 es una corrección acotada o una mejora con evidencia; P3 requiere una decisión o una medición adicional.

[Alcance](#2-alcance-y-método) · [Defectos](#3-defectos-reproducidos) ·
[Contratos](#4-contratos-que-requieren-una-decisión) · [Limpieza](#5-código-muerto-y-redundancia) ·
[Rendimiento](#6-rendimiento-medidas-hipótesis-y-presupuestos) ·
[Documentación para IA](#7-documentación-para-ia-precisión-con-menos-contexto) ·
[Matriz por componente](#8-matriz-de-alcance) · [Plan de entrega](#9-plan-de-entrega)

## 2. Alcance y método

| Inventario versionado | Resultado |
|---|---|
| Paquete `orionis/` | 1.313 archivos `.py`, 27 `.pyi` (24 de fachadas), 285.146 líneas físicas y 7.289 definiciones de funciones y métodos en `.py`. |
| Pruebas públicas | 795 archivos Python, 770 llamados `test_*.py`. El [descubridor de CI](.github/scripts/run_tests.py#L69-L106) agrupó 32 directorios y 3 archivos de raíz. |
| Ejecución en Linux x86-64 | **35 suites, 10.445 casos: 10.412 aprobados, 33 omitidos, 0 fallos y 0 errores.** |
| Exportaciones diferidas | 651 entradas en 77 mapas. Se comprobó que resolvieran al objeto de origen y quedaran en el espacio de nombres. No se invocaron todas las operaciones. |
| Configuración | Coinciden los 20 nombres de `config/`, el [registro](orionis/foundation/core_config.py#L11-L117), el mapa de arranque y los campos de [Configuration](orionis/foundation/config/startup.py#L54). Eso no verifica todos los valores posibles. |
| Documentación | 30 componentes; 152 temas vigentes por idioma, 60 índices de entrada, 30 resúmenes `llms.txt` y 4 guías generales. Se separaron 3 textos históricos. |

Se analizó el árbol sintáctico (AST) de las fuentes, se cruzaron exportaciones, contratos,
implementaciones, tipos de fachada, proveedores y llamadas de prueba. Después se reprodujeron
casos límite en procesos locales con datos sintéticos. Se compararon **resultados además de tiempos**.
La inspección general abarcó todos los módulos; las reproducciones profundas fueron dirigidas,
no una lectura manual de cada línea ni una prueba de todas las combinaciones.

**Entorno:** Python 3.14.11, SQLAlchemy 2.1.10, aiosqlite 0.22.1, SQLite 3.55.0,
uv 0.13.16 y Ruff 0.17.8. Pasaron lint y formato sobre fuentes, pruebas públicas,
benchmarks, herramientas, scripts de CI, `setup.py` y configuración. Se comprobaron también
docstrings y comas finales. Las pruebas existentes pasaron sin detectar los casos de la sección 3.

### Reproducción desde la raíz

Con el entorno de desarrollo preparado según [CORE.md](orionis/guidelines/CORE.md#L96-L159):

```sh
uv run --no-sync python -B .github/scripts/run_tests.py --list
uv run --no-sync python -B .github/scripts/run_tests.py --continue-on-error --verbosity=1
uv run --no-sync orionis tests --start-dir=tests/docs --verbosity=1
uv run --no-sync ruff check orionis tests benchmarks tools .github/scripts setup.py config --exclude 'tests/real_database/**' --statistics
uv run --no-sync ruff format --check orionis tests benchmarks tools .github/scripts setup.py config --exclude 'tests/real_database/**'
uv run --no-sync python -B -m benchmarks.openapi.run
```

Para una regresión, sustituir `tests/docs` por el directorio o archivo público indicado.
El [lanzador](tests/framework_cli.py#L13-L44) crea una aplicación temporal y activa la inyección
que usa [TestCase](orionis/test/cases/case.py#L173-L207). No depender de una aplicación local.

**Límites:** no se midió cobertura de sentencias ni tráfico real. No se revisaron el sitio
generado `docs/`, aplicaciones locales ni `tests/real_database/`. No se verificaron servidores
SQL externos, clústeres, proveedores cloud reales, navegadores, Windows ni macOS. No se infiere
ausencia de defectos de pruebas omitidas, firmas válidas o búsquedas sin coincidencias.

## 3. Defectos reproducidos

### F1 · P1 · `Collection` confunde claves de datos con métodos de `dict`

Ejemplo síncrono, sin aplicación:

```python
from orionis.support.types import Collection

c = Collection([{"items": 2}, {"items": 4}])
print(c.pluck("items").all())
print(c.sum("items"), c.avg("items"), c.min("items"), c.max("items"))
```

**Observado:** `[2, 4]` y `0 0 0 0`. **Esperado:** `[2, 4]` y `6 3.0 2 4`.
También falla con `keys` y `values`; `price` funciona. Con una sola fila, `min` y `max`
llegan a devolver el método enlazado. Afecta también a los resultados expuestos como
[`orionis.orm.Collection` y `ModelCollection`](orionis/orm/collections/collection.py#L3-L10):
son la misma clase.

**Causa:** [la extracción para agregados](orionis/support/types/collection.py#L1443-L1518)
prueba `getattr` antes que la clave. `pluck` hace lo contrario. Los [agregados](orionis/support/types/collection.py#L162-L245)
y [sum](orionis/support/types/collection.py#L1057-L1079) convierten ciertos errores en cero.

**Cambio y cierre:** para un diccionario buscar solo la clave, distinguiendo con el centinela
existente entre ausencia y `None`. Conservar atributos de objetos, la clave vacía, ceros y
la [omisión de claves ausentes](orionis/support/docs/es/collections-and-strings.md).
No ampliar por accidente la semántica de claves literales a rutas anidadas. Extender
[test_collection.py](tests/support/types/test_collection.py#L286-L391) con los cuatro agregados,
una y varias filas, una clave ausente que también sea método y un objeto con atributo real.

### F2 · P1 · SQLite rechaza una rama de `union` o `unionAll` con orden o límite propio

En el entorno de [TestRawQueryBuilder](tests/orm/query/test_raw_builder.py#L86-L112),
con tabla `users` vacía y la [fachada DB fijada](orionis/orm/provider.py#L33), ejecutar
`await reproduce_union()` una vez. La construcción es síncrona; `insert` y `get` se esperan.

```python
from orionis.support.facades import DB


async def reproduce_union():
    await DB.table("users").insert([{"name": n, "active": True} for n in "AAAAB"])
    left = DB.table("users").select("id").where("id", 1)
    right = DB.table("users").select("id").orderBy("id", "desc").limit(1)
    return await left.unionAll(right).orderBy("id").get()
```

**Observado:** `QueryException` con `OperationalError`. Al ejecutar directamente en SQLite el
SQL de [`toSql(literal_binds=True)`](orionis/orm/query/base_builder.py#L117-L147) con estos datos
sintéticos, el diagnóstico fue `near "(": syntax error`. Recreando la consulta en cada ensayo,
fallaron `get()`, `first()`, `exists()`, `count()` y `paginate()` con ambos operadores.
También se reproduce con solo orden o solo límite en la rama. Sin esas cláusulas la unión funciona.
**Control:** la consulta equivalente devuelve `1, 5`:

```sql
SELECT id FROM users WHERE id = 1
UNION ALL
SELECT id FROM (SELECT id FROM users ORDER BY id DESC LIMIT 1) AS subq
ORDER BY id;
```

**Causa:** [`unionAll`](orionis/orm/query/base_builder.py#L1648-L1687) conserva el plan de la rama,
pero [el compilador](orionis/database/compiler.py#L735-L851) acaba produciendo
`UNION ALL (SELECT … ORDER BY … LIMIT …)`. SQLite no admite esos paréntesis en esa posición.
La comprobación de `CompoundSelect` no cubre la rama `Select` con paginación.

**Cambio y cierre:** proyectar las ramas que lo necesiten sobre una tabla derivada antes de
combinarlas. No desplazar sus límites al resultado global. Revisar si sigue siendo necesario
el caso `CompoundSelect`: los caminos actuales de `_compileSelect` ya producen `Select`,
incluso al combinar ramas. Comprobar `offset`, anidamiento, alias, duplicados y mezcla de
operadores de izquierda a derecha. Para el ejemplo, exigir identificadores `[1, 5]`, primer ID `1`,
existencia verdadera, total `2` y página coherente. Extender las [pruebas de uniones](tests/orm/query/test_base_builder.py#L1049-L1104)
y verificar la compilación por dialecto antes de generalizar el cambio.

### F3 · P1 · ASGI y RSGI entregan cuerpos para 204, 205 y 304

Con el doble GET de [test_response_transport.py](tests/http/adapters/test_response_transport.py#L79-L103),
crear una respuesta nueva por adaptador mediante `from orionis.http import Response, response`.
Capturar los eventos de `await ASGIResponseAdapter().send(request, result, None, send)`
y las llamadas de `await RSGIResponseAdapter().send(request, result, protocol)`.
Se midió la **salida del adaptador**, no lo que un servidor pudiera descartar después.

| Construcción de `result` | GET 200, control | GET 204, 205 o 304, cada uno | Resultado exigido en estos tres estados |
|---|---:|---:|---:|
| `Response(b"x").withStatusCode(status)` | 1 byte | 1 byte | 0 bytes |
| `response.json({"ok": True}, status_code=status)` | 11 bytes | 11 bytes | 0 bytes |
| `response.noContent(status)` | 0 bytes | 0 bytes | 0 bytes |

Para `HEAD` el cuerpo sí quedó vacío, pero con 204 ambos adaptadores añadieron
`Content-Length` (`1`, `11` o `0`, respectivamente). En 204 no se debe enviar esa cabecera.
No confundirlo con un `HEAD` ordinario o un 304 que puede indicar la longitud de la representación correspondiente.

**Causa:** [ASGI](orionis/http/adapters/response/asgi.py#L68-L156) y
[RSGI](orionis/http/adapters/response/rsgi.py#L54-L82) seleccionan por método y tipo de contenido,
sin aplicar al estado final la restricción que ya existe para [respuestas de esquema](orionis/http/_schema_response.py#L136-L145)
y [OpenAPI](orionis/http/openapi/operations.py#L362). Los caminos de
[HEAD en ASGI](orionis/http/adapters/response/asgi.py#L332-L357) y
[RSGI](orionis/http/adapters/response/rsgi.py#L274-L298) infieren longitud sin distinguir 204.

**Cambio y cierre:** compartir la decisión sobre cuerpo y cabeceras antes de abrir un archivo,
seleccionar un rango o iterar un flujo. Definir si se rechaza la construcción inválida o se
normaliza al enviar; en ningún caso entregar contenido prohibido. Cerrar el origen sin iniciarlo,
respetar cancelación y ejecutar el trabajo posterior una sola vez si corresponde.
Probar GET y HEAD, estados directos y mutados, bytes, JSON, archivos y flujos en ambos adaptadores,
incluidos 200 y 206 como controles. Usar [los dobles HTTP del proyecto](tests/http/test_support.py#L19-L45)
y contrastar las reglas de contenido con RFC 9110, secciones 6.4.1, 8.6 y 15.3.6.

### F4 · P2 · El repositorio de trabajos fallidos no acepta el argumento del contrato

Con `from orionis.support.facades import Queue` en una aplicación con colas inicializadas,
`repo = await Queue.failed()` devuelve
[`IFailedJobRepository`](orionis/support/facades/queue.pyi#L131-L140). El
[gestor](orionis/queues/manager.py#L427-L454) construye el repositorio SQL.
Sobre SQLite vacío:

| Llamada | Observado | Control posicional y resultado esperado |
|---|---|---|
| `await repo.find(failed_id="x")` | `TypeError`, palabra clave inesperada | `await repo.find("x")` → `None` |
| `await repo.forget(failed_id="x")` | `TypeError`, palabra clave inesperada | `await repo.forget("x")` → `False` |

El [contrato](orionis/queues/contracts/failed_repository.py#L53-L82) declara `failed_id`;
la [implementación](orionis/queues/failed/repository.py#L166-L214), `failure_id`.
Unificar en `failed_id`. Revisar consumidores del nombre concreto antes de retirarlo;
si se admite temporalmente como alias, rechazar el uso simultáneo. Extender la
[prueba posicional](tests/queues/failed/test_repository.py#L82-L115) con ambas formas,
un registro existente, uno ausente y borrado repetido.

### F5 · P2 · Localización modifica prefijos de marcadores sin valor

Ejemplo síncrono con catálogo vacío, sin inicializar una aplicación:

```python
from pathlib import Path
from tempfile import TemporaryDirectory
from orionis.localization import TranslationLoader, TranslationRepository, Translator

with TemporaryDirectory() as directory:
    loader = TranslationLoader(Path(directory))
    tr = Translator(
        locale="es",
        fallback="es",
        loader=loader,
        repository=TranslationRepository(loader),
    )
    print(tr.get(":name_full :name", name="Ada"))
    print(tr.choice(":name_full|:count :name_full", 2, name="Ada"))
```

**Observado:** `Ada_full Ada` y `2 Ada_full`. **Esperado:** `:name_full Ada` y
`2 :name_full` según el [manual de interpolación](orionis/localization/docs/es/translating-content.md).
También falla con `tr.get(":name_full", name="Ada")`. Cuando se pasan ambos nombres sí funciona.

Ordenar los nombres conocidos de mayor a menor no delimita el final de un marcador ausente:
fallan tanto el camino de `str.replace` como la [expresión regular](orionis/localization/translator.py#L454-L501).
Definir una gramática común, sustituir identificadores completos en una pasada y no reinterpretar
el texto insertado. Probar nombre corto solo, ambos nombres, puntuación, `:Name`, `:NAME`,
pluralización y valores con otros marcadores. Ampliar [regresiones](tests/localization/test_translation_regressions.py#L22-L52)
y [pruebas del traductor](tests/localization/test_translator.py#L609-L625).

### F6 · P2 · Colecciones iguales pueden tener `hash` distinto

`a = Collection({"x": 1, "y": 2})` y `b = Collection({"y": 2, "x": 1})` cumplen `a == b`.
En la reproducción, `hash(a) != hash(b)` y `len({a, b}) == 2`. La igualdad de diccionarios
ignora el orden; [el hash](orionis/support/types/collection.py#L41-L51) convierte en tupla
las claves en orden de inserción, a diferencia de [la comparación](orionis/support/types/collection.py#L1626-L1646).
Además, mutar una colección de lista con `push` después de usarla como clave pudo impedir recuperarla.

Exigir que la igualdad implique el mismo hash para toda permutación admitida. Definir el tratamiento
de valores no hashables y separar el problema de la mutabilidad: documentar la restricción como
en [StdClass](orionis/support/types/std.py#L33-L52) o deprecar el uso mutable como clave antes de
prohibirlo. No retirar sin transición el [comportamiento probado para listas](tests/support/types/test_collection.py#L1628-L1641).
Verificar recuperación en diccionario y deduplicación en conjunto, no valores numéricos fijos de hash.

### F7 · P2 · La fachada `Application.withRouting` omite `docs` e `inertia`

`from orionis import Application` expone la clase de arranque. El
[contrato](orionis/foundation/contracts/application.py#L332-L343) y la
[implementación](orionis/foundation/application.py#L2677-L2688) aceptan tras `*`
`websocket`, `docs: str | None` e `inertia: str | list[str] | None`, todos con valor inicial `None`.
La llamada `app.withRouting(...)` **antes de `create()`** devuelve `Self` sin `await`.

`from orionis.support.facades import Application` es otra entrada. Su
[stub](orionis/support/facades/application.pyi#L301-L334) solo declara `websocket` tras `*`.
El lector reproduce la omisión al consultar `Application.withRouting` en `support`,
mientras que en `foundation` aparecen los tres parámetros. Es un defecto de **tipado y descubrimiento**,
no un rechazo de los parámetros por la clase real.

Alinear los dos parámetros y su documentación. Mantener `Awaitable[IApplication]` para el despacho
de la fachada sin fijar; [la metaclase](orionis/container/facades/meta.py#L181-L215) distingue ambos estados.
Probar las dos rutas de importación por separado y no sugerir reconfigurar una aplicación bloqueada.
Referencias: [configuración de rutas](tests/foundation/test_application_config.py#L758-L829)
y [registro de Inertia](tests/inertia/_journey.py#L412).

### F8 · P2 · Los manuales apuntan a recursos que no viajan con el lector

Se renderizaron **394** archivos vigentes de componentes con `markdown` y las extensiones
`fenced_code` y `tables`. Se resolvieron los `href` locales con ruta respecto de su origen,
sin contar URL externas ni fragmentos solos. Se cotejaron con el árbol Git y con los archivos
y directorios de ambos paquetes. Se cuentan **apariciones**, no solo destinos únicos.

| Contexto | Enlaces locales analizados | Apariciones sin destino | Destinos distintos ausentes |
|---|---:|---:|---:|
| Checkout versionado | 4.107 | 12 | 4 |
| Distribución fuente (`sdist`) | 4.107 | 236 | 108 |
| Wheel | 4.107 | 311 | 127 |

En el checkout faltan `bootstrap/app.py` (6 referencias), `app/exceptions/handler.py` (2),
`app/models/user.py` (2) y `database/migrations/m0000000005_create_users_table.py` (2).
Ejemplos EN/ES en [caché](orionis/cache/docs/es/source-artifacts.md),
[arranque](orionis/foundation/docs/es/paths-and-caching.md),
[despliegue](orionis/foundation/docs/es/deployment-and-reference.md),
[fallos](orionis/failure/docs/es/policies-and-reference.md) y [ORM](orionis/orm/docs/es/schema-and-type-reference.md).
Son rutas de aplicación, no evidencia de archivos disponibles en este repositorio.

En el wheel quedan además sin destino 222 referencias a pruebas, 52 a `config/`,
21 a `pyproject.toml`, 2 a `setup.py` y 2 a la referencia de entorno. Esto concuerda con
el [manifiesto](MANIFEST.in#L1-L11) y la [reubicación de plantillas](setup.py#L55-L76);
**no se propone incluir aplicaciones, pruebas ni archivos de entorno en el paquete**.

**Control:** se construyeron `sdist` y wheel desde las entradas versionadas, sin red.
Los 401 recursos documentales (394 vigentes + 3 históricos + 4 guías) coincidieron byte a byte
con las fuentes en ambos archivos. El wheel incluyó los 24 stubs. El lector aislado desde
el wheel descomprimido abrió el índice, un resumen, un tema ES y `Queue.dispatch`, con versión
y origen correctos. No equivale a instalar en un entorno consumidor limpio.

**Cambio y cierre:** distinguir enlace local distribuido, evidencia del repositorio fijada
a la revisión y ejemplo de ruta de una aplicación. En el último caso usar texto, no un enlace roto.
Remitir a recursos empaquetados cuando existan. Ampliar [test_component_links.py](tests/docs/test_component_links.py#L41-L72):
hoy comprueba `.md` y `llms.txt`, no los demás destinos. Exigir cero enlaces locales irresolubles
en cada contexto declarado y ausencia de referencias inventadas al proyecto del usuario.

## 4. Contratos que requieren una decisión

Estos resultados son reproducibles. La conducta alternativa no está definida de manera
suficiente para tratarla como un arreglo automático.

| ID | Caso y evidencia | Decisión y prueba necesaria |
|---|---|---|
| C1 | Con `users` de F2, `limit(0).get()` da `[]`, pero `limit(0).first()` devuelve una fila. Tanto el [builder de tabla](orionis/orm/query/raw_builder.py#L103-L124) como el [de modelos](orionis/orm/query/builder.py#L368-L390) reemplazan el límite por 1. | Definir si `first` respeta el conjunto acotado o sustituye el límite. Probar 0, 1, desplazamiento y reutilización del constructor. No cambiar `exists` ni agregados por analogía: [ignoran los límites de lectura por diseño](orionis/orm/docs/es/querying.md). |
| C2 | Con nombres `A,A,A,A,B`, `select("name").distinct()` devuelve dos filas; `count()` da 2 y `count("name")` da 5. Tras `groupBy("name")`, `count()` da 2, `count("name")` da 4 y `sum("id")` da 10. SQL por grupo produjo `(A,4,10)` y `(B,1,5)`. | El [compilador](orionis/database/compiler.py#L755-L763) deriva `COUNT(*)` agrupado o distinto, no todos los agregados. [El terminal](orionis/orm/query/base_builder.py#L1954-L1981) consume [solo el primer escalar](orionis/database/connection.py#L520-L547). Definir si se agrega la proyección, se requieren resultados por grupo o se rechaza la combinación. No depender del primer grupo sin orden. Probar nulos, `having`, vacío y alias. |
| C3 | `Collection([{"g": "alpha"}, {"g": "beta"}]).groupBy("g")` crea un diccionario. `get("alpha")` funciona; `first()`, `last()`, `take(1)`, `forPage(1, 1)` e `implode(",")` lanzan `KeyError` por índices o cortes. | El [manual](orionis/support/docs/es/collections-and-strings.md) define iteración por claves y `all()` como diccionario. Decidir qué operaciones de [secuencia](orionis/support/types/collection.py#L75-L149) se admiten sobre [grupos](orionis/support/types/collection.py#L1101-L1129). Probar grupos vacíos, claves de texto y numéricas; preservar iteración y serialización documentadas. |
| C4 | En instancias nuevas de `Task("sample", [])`, `everyHours(True)` acepta una hora y `every(True)` una semana. `everyMondayAt(True)` falla en el planificador y `everyMondayAt("9")` falla al comparar, no con el `ValueError` anunciado. | Fijar la política para booleanos, tipos y rangos antes de construir el disparador. Unificar [validación semanal](orionis/console/fluent/task.py#L2976-L3041) y [de intervalos](orionis/console/fluent/task.py#L3497-L3551) sin cambiar fechas, zona ni retardos. Cubrir los siete días y límites en [test_task.py](tests/console/fluent/test_task.py#L1987-L2025). |

### Introspección en Python 3.14

Sobre objetos Orionis únicos de los mapas diferidos y sus métodos públicos declarados directamente,
`inspect.signature` resolvió **2.154 de 2.205** intentos (514 objetos y 1.691 métodos).
Hubo 12 `NameError`, 38 `ValueError` y 1 `TypeError`. No todo objeto admite una firma;
no se clasifican automáticamente las últimas 39 excepciones como errores.

| Superficie | Casos con `NameError` | Nombres solo disponibles para el comprobador de tipos |
|---|---:|---|
| [BaseTaskListener](orionis/console/base/listener.py#L7-L104) | 7 callbacks | `TaskEvent` |
| [WebSocket](orionis/http/websocket.py#L11-L14) | Constructor y `accept` | `IWebSocketTransport`, `Mapping` |
| [WebSocketMiddleware](orionis/http/websocket_middleware.py#L7-L21) | `handle` | `WebSocket` |
| [McpTestClient](orionis/test/clients/mcp.py#L134-L187) | Constructor y `stream` | `IContainer`, `AsyncIterator` |

Ejemplo: `from orionis.test import McpTestClient; import inspect; inspect.signature(McpTestClient)`.
Los 12 casos se pudieron leer con `annotation_format=annotationlib.Format.STRING`. Esto sirve para
mostrar texto, no para inyectar objetos. [El resolvedor de dependencias](orionis/introspection/dependencies/reflection.py#L86-L112)
ya recurre a `Format.FORWARDREF`. **No se demostró un fallo general de la inyección.**
Exigir resolución real donde la API la prometa; en los demás casos tolerar referencias diferidas,
sin importar SDK opcionales ni crear ciclos. Probar firma, resolución de tipos y
[carga diferida](tests/test_backend_lazy_imports.py) por separado.

## 5. Código muerto y redundancia

### L1 · Ramas privadas simplificables

| Evidencia | Acción acotada |
|---|---|
| [Collection.__checkIsCallable](orionis/support/types/collection.py#L1543-L1576): 8 llamadas internas, ninguna pasa `raise_exception=False` ni usa el retorno. | Dejar un validador que retorne `None` y conserve el `ValueError`; retirar el modo booleano solo tras probar callbacks inválidos. |
| [Collection.__getValue y __dataGet](orionis/support/types/collection.py#L1443-L1518): los 4 agregados filtran `key is None` antes de llamar; 9 usos de `__dataGet` omiten `default`. | Simplificar el primer contrato junto con F1. No quitar `default` si se reutiliza para distinguir ausencia. Verificar claves vacías, anidadas, índices y objetos. |
| [VarDumper.__render](orionis/console/output/var_dumper.py#L435-L451) solo se llama con [`show_header=True`](orionis/console/output/var_dumper.py#L772). | Retirar el selector privado si no hay otro modo de salida. Conservar cabecera, formato y el [doble de prueba](tests/console/output/test_var_dumper.py#L47). |

No aparecieron sentencias inmediatamente posteriores a terminaciones incondicionales ni
condiciones `elif` literalmente repetidas en el barrido estructural. Esto no detecta todos
los caminos inalcanzables; el caso del compilador de F2 depende de los tipos producidos.

### L2 · Símbolos sin consumidor interno identificado

La búsqueda por identificador en código, stubs, pruebas públicas, configuración, plantillas,
manuales y herramientas solo encontró la definición de estas dos clases no decoradas:

- [SecretKey](orionis/foundation/config/session/helpers/secret_key.py#L6): su método delega en
  la biblioteca estándar; no figura en las [exportaciones de sesión](orionis/foundation/config/session/__init__.py#L11).
- [ProfileController](orionis/http/default/controllers/profile_controller.py#L19): no aparece
  en el [registro de rutas predeterminadas](orionis/http/routes/auth.py#L3-L22). No habilitar
  rutas nuevas para justificar su existencia.

**No borrar por este único indicio.** Comprobar imports directos publicados, nombres construidos,
proveedores y plantillas de proyectos consumidores. Si se admite el uso externo, documentar o deprecar
con sustituto y plazo; si no, retirar en un cambio aislado y comparar exportaciones, rutas y pruebas.
No eliminar `Configuration`, que tiene consumidores en pruebas, ni los manejadores de
[zona horaria](orionis/database/dialect.py#L550-L554) y [sesión SQL](orionis/database/dialect.py#L641-L645)
registrados por decorador. Una búsqueda de llamadas directas no ve esos registros.

### L3 · Duplicación verificable y falsos positivos

Se compararon cuerpos de funciones y métodos sin docstring inicial ni ubicaciones del AST,
excluyendo métodos especiales, declaraciones abstractas y sobrecargas. Se contaron sentencias
también dentro de bloques; el intervalo va de la primera a la última línea ejecutable del cuerpo.
Con al menos 6 sentencias y 10 líneas no hubo clones literales. Con 2 sentencias y 4 líneas,
**8 grupos idénticos, 18 cuerpos**. El inventario siguiente cubre esos ocho grupos.

| Cuerpos | Ubicación | Decisión |
|---|---|---|
| 3 `files` y 3 `directories` (2 grupos) | [GCS](orionis/storage/drivers/gcs.py#L1042-L1092), [S3](orionis/storage/drivers/s3.py#L1165-L1216), [Azure](orionis/storage/drivers/azure.py#L1096-L1145) | Compartir preparación de prefijo y listado solo si se conserva la llamada de cada SDK, cancelación, orden, raíz y recursión. Los filtros finales ya son comunes. |
| 2 `exists` | [Azure](orionis/storage/drivers/azure.py#L420-L440), [GCS](orionis/storage/drivers/gcs.py#L413) | Mantener adaptadores separados si el único ahorro es envolver una llamada nativa distinta. |
| 2 `__aclFor` | [GCS](orionis/storage/drivers/gcs.py#L248), [S3](orionis/storage/drivers/s3.py#L284) | Compartir la traducción solo con pruebas de visibilidad por proveedor. |
| 2 `url` | [Local](orionis/storage/drivers/local.py#L1405), [memoria](orionis/storage/drivers/memory.py#L842) | Comparar prefijos, codificación y ausencia de URL base antes de extraer. |
| 2 envoltorios de listeners | [Eventos de calendario](orionis/console/tasks/schedule.py#L315-L330) y [de tarea](orionis/console/tasks/schedule.py#L402-L417) | Reutilizar la invocación supervisada, conservando entidad, reporte de error y cancelación. |
| 2 `getAll` | [QueryParams](orionis/http/payload/estructures/query_params.py#L76), [FormData](orionis/http/payload/form_data.py#L139) | Conservar si la extracción complica los tipos: texto frente a texto o archivo. |
| 2 `_backendClass` | [Argon2](orionis/hashing/hashers/argon2_hasher.py#L177), [bcrypt](orionis/hashing/hashers/bcrypt_hasher.py#L160) | Mantener la carga diferida y los errores del proveedor. Ya existe un importador común; no crear otra capa solo para reducir líneas. |

Al numerar los `ast.Name` en minúscula por orden de recorrido (`ast.walk`) y sustituir los
literales de texto por una constante,
con 4 sentencias y 8 líneas surgieron **10 grupos candidatos, 37 cuerpos**. No sumar al
conteo literal: cambia la definición de similitud. Los más útiles son los
[7 días semanales](orionis/console/fluent/task.py#L2976-L3409) y 11 métodos
[`withConfig*`](orionis/foundation/application.py#L3105-L3174). Conservar métodos y tipos públicos;
extraer solo la validación y asignación comunes. [Inertia](orionis/foundation/application.py#L3325-L3382)
tiene reconciliación especial al restaurar el arranque y no es intercambiable.

Otros candidatos: [inspección de objetos SQL](orionis/console/commands/db/_inspection.py#L88),
[conversiones de configuración](orionis/environment/dynamic/caster.py#L778-L934)
y el envío de bytes o archivo temporal en [Azure](orionis/storage/drivers/azure.py#L476-L548).
En este último compartir solo la llamada de subida, no la propiedad ni el cierre del archivo.
Renombrar sin distinguir funciones puede incluso hacer parecer equivalentes `min` y `max`.
**No automatizar eliminaciones ni usar líneas borradas como indicador de éxito.**

## 6. Rendimiento: medidas, hipótesis y presupuestos

Las cifras son locales, no previsiones de producción ni mejoras ya conseguidas.
Cada propuesta debe compararse con el mismo intérprete, datos, estado de caché y número de
repeticiones, separando calentamiento, tiempo, memoria y perfilado. Los presupuestos son
**objetivos para futuros PR**, no resultados de esta revisión.

### R1 · P1 · Caché SQL: una coincidencia por colación provoca lecturas por clave

En una instancia de `CacheRepository`, [`await repository.getMany(keys)`](orionis/cache/repository.py#L263-L282)
prefija las claves y reconstruye un diccionario. Se midió `DatabaseCacheBackend.multiGet`,
que sí devuelve una lista ordenada. Usar la [prueba de colación](tests/cache/test_stores_database.py#L339-L356)
con SQLite en memoria y esta tabla:

```sql
CREATE TABLE cache (
    cache_key TEXT PRIMARY KEY COLLATE NOCASE,
    cache_value TEXT,
    expiration REAL
);
```

Guardar `lower` una vez. Pedir `lower` o `LOWER` y después `N − 1` claves distintas
inexistentes. Comprobar igual valor y ausencias; contar llamadas a `Connection.select`
sin incluir la preparación. Tiempos en milisegundos, mediana de 5 repeticiones.

| N | Coincidencia exacta: SELECT | ms | Coincidencia por colación: SELECT | ms |
|---:|---:|---:|---:|---:|
| 10 | 2 | 1,87 | 12 | 9,09 |
| 100 | 2 | 2,03 | 102 | 92,20 |
| 500 | 2 | 6,68 | 502 | 430,64 |

[`__readBatch`](orionis/cache/stores/database.py#L577-L655) obtiene filas y sondea las claves
no reconocidas en Python. Si **una** es equivalente según la base, ejecuta `get` para **cada**
clave no resuelta. Este caso cuesta `N + 2` lecturas aunque solo exista una fila.

Evaluar una relación de claves solicitadas con ordinal y unión por igualdad de la base
o una segunda lectura por subconjuntos acotados. No sustituir la colación por `lower()` en Python.
Respetar límites de parámetros por dialecto. **Objetivo:** como máximo 3 lecturas en este lote
de 500 en SQLite, no más de una cuando todas coinciden exactamente. Verificar lotes mayores,
orden, repetidas, objetos decodificados independientes, `None`, marcador de ausencia y borrado
condicional de expiradas frente a renovación concurrente. Extender el [contador existente](tests/cache/test_stores_database.py#L285-L337).

### R2 · P2 · Caché SQL: escritura secuencial

[`multiSet`](orionis/cache/stores/database.py#L658-L681) invoca [`set`](orionis/cache/stores/database.py#L318-L395)
por par. Con 100 claves nuevas se observaron **100 UPDATE + 100 INSERT**; al sobrescribirlas,
**100 UPDATE**. Son operaciones de datos, no un recuento de todas las sentencias de transacción.

Medir inserción con actualización por conflicto en lotes donde el dialecto lo admita y
conservar el camino compatible en los demás. Definir primero qué pasa ante fallo parcial,
claves repetidas y escritores concurrentes. Comparar `ttl=None`, caducidad inmediata, valores
nulos y valores serializados. Aceptar si las operaciones crecen por lote, no por elemento,
y no cambia el resultado observable. No sustituir una secuencia por 100 tareas simultáneas.

### R3 · P2 · `whereIn` y `whereNotIn`: un solo valor no hashable degrada todo el filtro

Filas `{"id": i}` para `i` en `[N, 2N)`. Candidatos `list(range(N))` o la misma lista con
el último elemento sustituido por `[]`. No hay coincidencias; se verificó también el complemento.
Mediana de 7 ejecuciones de `whereIn("id", candidatos)`, en milisegundos:

| N | Solo enteros | Una lista entre enteros |
|---:|---:|---:|
| 500 | 0,151 | 3,724 |
| 1.000 | 0,342 | 7,025 |
| 2.000 | 0,621 | 26,125 |
| 4.000 | 1,288 | 104,704 |
| 8.000 | 3,087 | 431,828 |

Al fallar `set(values)`, [ambos filtros](orionis/support/types/collection.py#L1266-L1359)
buscan linealmente en **todos** los candidatos por fila. Entre 4.000 y 8.000, duplicar la
entrada multiplicó el tiempo mixto por 4,12. Separar el índice de elementos hashables del
residuo, conservar la igualdad cruzada y por texto, y compartir el predicado entre ambos métodos.
Revisar el [precedente de `unique`](orionis/support/types/uniqueness.py#L16-L58), sin asumir
que su contrato coincide.

**Objetivo:** menos de 3 veces el tiempo al duplicar ese caso mixto y sin regresión significativa
en el homogéneo. Comparar con la implementación actual para `1` y `"1"`, listas, diccionarios,
campos ausentes, objetos con igualdad propia y candidatos no hashables. El peor caso con
todos los valores no indexables puede seguir siendo cuadrático. [Pruebas base](tests/support/types/test_collection.py#L646-L674).

### R4 · P2 · Copias al almacenar cuerpos HTTP

`BodyStream.read()` consume el flujo en un `bytearray` y luego lo convierte en `bytes`.
Para 2 MiB de entrada preconstruida, con 9 lecturas iniciales sobre instancias nuevas,
se midieron por separado la mediana temporal y el pico adicional de asignaciones Python.
La segunda lectura devolvió el mismo objeto y el flujo pudo reproducir los datos.

| Adaptador | Fragmentos | ms | Pico en KiB |
|---|---:|---:|---:|
| ASGI | 1 | 0,094 | 4.096,6 |
| ASGI | 16 | 1,592 | 4.208,6 |
| RSGI | 1 | 0,096 | 4.096,7 |
| RSGI | 16 | 1,546 | 4.208,7 |

Probar retener el primer fragmento si es `bytes` inmutable y crear el acumulador al llegar
el segundo. **No devolver el primero sin agotar el transporte.** Conservar los dos límites,
desconexión, cancelación, entrada vacía, fragmentos mutables y la ausencia de caché parcial.
Objetivo: reducir al menos a la mitad el pico adicional con un fragmento, sin penalizar
significativamente el caso fragmentado. [Código](orionis/http/payload/body.py#L185-L247)
y [pruebas de límites y repetición](tests/http/payload/test_body_limits.py#L133-L230).

### R5 · P3 · Compilación de rutas y OpenAPI

El [benchmark existente](benchmarks/openapi/run.py#L41-L138) usa un único manejador tipado,
contrasta el documento de una tabla nueva con el de una restaurada y repite una búsqueda
ya calentada sobre la misma URL. No mide peticiones HTTP completas.

| Rutas | Compilación, ms | Búsqueda en caché, µs | Generación, ms | Pico de generación, KiB |
|---:|---:|---:|---:|---:|
| 10 | 0,074 | 0,231 | 0,546 | 13 |
| 100 | 0,688 | 0,226 | 4,524 | 216 |
| 1.000 | 25,607 | 0,225 | 43,331 | 2.251 |

En un perfil independiente de 1.000 rutas, [construir expresiones de ruta](orionis/http/routes/route_compiler.py#L461-L515)
acumuló 0,105 de 0,139 s instrumentados. Medir arranque frío, restauración y tabla con
patrones distintos antes de añadir otra caché. En generación, [la inspección recursiva](orionis/http/openapi/privacy.py#L91-L134)
acumuló 0,064 de 0,111 s y 20.006 llamadas. Evaluar reutilizar **solo durante una generación**
la clasificación de claves repetidas, no el resultado dependiente del contenido. El
[constructor ya evita inspeccionar dos veces el mismo manejador](orionis/http/openapi/builder.py#L46-L78).

No eliminar comprobaciones ni retener ejemplos globalmente. Exigir igualdad del documento,
diagnósticos y exclusiones con manejadores compartidos y distintos. Descartar la optimización
si la mejora no supera la variabilidad. El [comparador HTTP](benchmarks/http_compare/METHODOLOGY.md)
precalienta solo Orionis; no usarlo para atribuir diferencias de arranque equivalente.

**Regla de aceptación común:** automatizar invariantes de resultados, consultas y asignaciones;
no fijar los milisegundos de esta máquina como puertas de CI. Para tiempos, alternar base y
candidato en un entorno estable, publicar medianas, dispersión, p95 con muestra suficiente,
memoria y datos de entrada. Detallar cuándo gana y cuándo pierde; retirar la variante si la
mejora no es repetible o exige romper el contrato.

## 7. Documentación para IA: precisión con menos contexto

### IA1 · Qué funciona y dónde se pierde información

La base ya existe: [AGENTS.md](AGENTS.md), [instrucciones de Copilot](.github/copilot-instructions.md),
[llms.txt](llms.txt), el [mapa](orionis/guidelines/INDEX.md), las guías de
[núcleo](orionis/guidelines/CORE.md) y [aplicación](orionis/guidelines/APPLICATION.md),
los resúmenes por componente y `orionis.guidelines`. No hace falta que cada cliente mantenga
otro manual ni cargar toda esa cadena en cada conversación.

El [lector](orionis/guidelines/__main__.py#L169-L212) informa versión y origen. Sin rango lee
el documento entero; `--lines` permite hasta 80 líneas inclusivas, **no** un máximo de tokens.
La [búsqueda](orionis/guidelines/search.py#L149-L249) es literal, con término de hasta
96 caracteres, hasta 5 secciones, extractos de 160 caracteres más contexto y hasta
3 declaraciones o ubicaciones. Una firma se corta a 384 caracteres. Sin `--module` busca
en manuales; con él agrega fuentes de ese componente. Reconoce métodos propios de clases
de nivel superior, no reconstruye toda la herencia, los alias ni el despacho dinámico.

**Barrido de fachadas.** En 24 stubs se contaron 348 declaraciones y 338 pares clase/método.
Excluidos `resolve` y `getFacadeAccessor`, quedan **290 operaciones**: 284 simples,
4 con tres sobrecargas y 2 con dos. Para cada nombre `Clase.método` se consultó
`find` con `support` y sin módulo en ambos idiomas.

| Indicador por idioma | ES | EN |
|---|---:|---:|
| Firma localizada en `support`, sin truncar ni perder sobrecargas | 290/290 | 290/290 |
| Coincidencia literal en el manual de `support` | 2/290 | 2/290 |
| Coincidencia en algún manual sin filtro de módulo | 129/290 | 129/290 |
| Sin coincidencia global literal | 161/290 | 161/290 |
| Bytes de salida de `find` en `support`: mediana / p95 / máximo | 130,5 / 283 / 520 | 130,5 / 271 / 520 |

Las dos coincidencias locales son `Cache.set` y `Storage.disk`. **161 búsquedas sin coincidencia
no equivalen a 161 API sin documentación.** Pueden aparecer sin calificador o bajo otro nombre.
Una declaración recuperada tampoco prueba que sea correcta: véase F7. El
[mapa ya describe cruces de componentes](orionis/guidelines/INDEX.md#L86-L95); una búsqueda aislada no los reúne.
Además, [la búsqueda en fuentes](orionis/guidelines/search.py#L230-L249) lee cada `.py` y `.pyi`
del componente. `Route.get` tuvo medianas de 6,82 ms en `support` y 41,51 ms en `http`
en 7 llamadas locales a `find`, sin arranque del proceso. Una respuesta breve no implica
una búsqueda barata. Medir por separado tiempo de consulta y volumen devuelto al modelo.

| Consulta | Distinción que la respuesta debe preservar |
|---|---|
| `Route.get` | `from orionis.support.facades import Route`. Tras [fijar la fachada](orionis/http/routes/provider.py#L39), `get(path, action=None)` devuelve `FluentRoute` sin `await` durante el registro. [Stub](orionis/support/facades/router.pyi#L157), [contrato](orionis/http/routes/contracts/router.py#L173), [implementación](orionis/http/routes/router.py#L374) y [uso](tests/http/routes/test_nested_routing.py#L457). |
| `Schema.validate` | [`from orionis.schemas import Schema`](orionis/schemas/__init__.py#L7-L14) declara el tipo y no ofrece `validate`. El [validador](orionis/schemas/validator.py#L30-L56) se importa con `from orionis.schemas.validator import Schema as Validator`; `await Validator.validate(payload, MySchema)` devuelve una instancia de `MySchema`. [Prueba](tests/schemas/test_validator.py#L175-L202). |
| `McpTestClient.stream` | Es un [generador asíncrono](orionis/test/clients/mcp.py#L180); se consume con `async for`, no con `await`. También es legítimo que un [contrato de `readStream`](orionis/storage/contracts/driver.py#L114) devuelva un iterador y la [implementación](orionis/storage/drivers/local.py#L842) sea un generador `async def`. |
| `Mail.send` | Preservar las tres [sobrecargas de fachada](orionis/support/facades/mail.pyi#L183-L242) y del [contrato](orionis/mail/contracts/manager.py#L214-L235). Una implementación más general no prueba incompatibilidad. |
| `Http.preload`, `Test.setDiscoveryRoot` | Hay métodos en [IHttpManager](orionis/http/client/contracts/manager.py#L34) e [ITestingEngine](orionis/test/contracts/engine.py#L16) sin declaración equivalente en esas fachadas. Decidir si son internos o públicos; no generarlos por inferencia. |

### IA2 · Calidad de ejemplos y coste observado

- Se analizaron **526 bloques Python** (241 EN, 244 ES, 41 de resúmenes). Todos admitieron
  análisis AST. Se contrastaron 1.173 importaciones locales, 271 combinaciones distintas.
  `from orionis import metadata` funciona como submódulo aunque no figure en `__all__`.
- En 927 llamadas con destino trazable y sin expansión de argumentos, incluidas 160 llamadas
  a 51 operaciones distintas de fachada, no se detectaron errores directos de aridad,
  argumentos nombrados ni corutinas directas abandonadas. **No se ejecutaron todos los ejemplos.**
- Ocho bloques con `await` de nivel superior no compilan como programa independiente.
  Están en [declaración de esquemas](orionis/schemas/docs/es/declaring-schemas.md) y
  [reglas de aplicación](orionis/schemas/docs/es/application-rules.md), en ambos idiomas.
  Algunos avisan de dependencias al inicio del capítulo; el aviso se pierde al recuperar solo el bloque.
- Los 152 pares de temas coinciden por ruta. Difieren los bloques Python de `http/openapi`,
  `schemas/declaring-schemas` y `schemas/validation-and-errors`. No implica que una traducción
  esté mal: comparar operaciones y resultados por ID de ejemplo, no exigir prosa idéntica.

Los temas EN suman 1.010.729 bytes; los ES, 1.097.756. Los 30 `llms.txt` de módulos
suman 151.045 bytes. Para dos tareas se comparó el tema ES completo con la firma en `support`,
la búsqueda en el módulo y un rango **que conserva importación y precondiciones**:

| Tarea y rango | Tema completo | Firma + búsqueda + rango numerado | Total dirigido | Menos bytes |
|---|---:|---:|---:|---:|
| `Route.get` · [routing.md](orionis/http/docs/es/routing.md), 3:31 | 7.502 | 140 + 606 + 1.576 | 2.322 | 69,0 % |
| `Queue.dispatch` · [api-reference.md](orionis/queues/docs/es/api-reference.md), 5:15 | 7.938 | 350 + 763 + 957 | 2.070 | 73,9 % |

Medida: `len(text.encode("utf-8"))` sobre `find` y el rango numerado del lector,
sin cabeceras, conversación, llamadas de herramienta ni lecturas adicionales de fuentes y pruebas.
**Son bytes, no tokens.** No se dispuso de un tokenizador fijado al modelo.
Son dos ejemplos de recuperación, no un porcentaje de ahorro universal ni una evaluación de respuestas de IA.
Acortar más `routing.md` a 15:31 bajaría el total a 1.221 bytes, pero perdería importación
y alcance. Esa reducción no sirve como objetivo de calidad.

### IA3 · Protocolo utilizable hoy

1. Distinguir **contribución al núcleo** de **aplicación consumidora**. En el núcleo usar
   este checkout; en una aplicación, su intérprete, versión bloqueada, configuración y pruebas.
   Comprobar la cabecera de versión y procedencia. No actualizar para consultar la documentación.
2. Elegir un idioma. Buscar el símbolo exacto en `support` si es fachada y el comportamiento
   en el componente real. Leer únicamente las líneas que incluyen importación, requisitos y uso.
3. Verificar exportación, firma y sobrecargas, implementación, proveedor, operación que requiere
   `await` y un llamador público. En una aplicación, contrastar el registro local correspondiente.
   Si falta evidencia o hay dos clases homónimas, exponer el conflicto en vez de inventar una llamada.
4. Sin shell, seguir los enlaces del [mapa](orionis/guidelines/INDEX.md) de esa versión.
   Si la búsqueda no encuentra `Route.inventedOperation`, no presentarlo como una API ni
   deducir de una sola búsqueda que no pueda existir una operación dinámica.

Comandos actuales del checkout; ejecutar solo el grupo de la tarea:

```sh
uv run --no-sync python -B -m orionis.guidelines --find Route.get --module support --lang es
uv run --no-sync python -B -m orionis.guidelines --find Route.get --module http --lang es
uv run --no-sync python -B -m orionis.guidelines http/docs/es/routing.md --lines 3:31
```

```sh
uv run --no-sync python -B -m orionis.guidelines --find Queue.dispatch --module support --lang es
uv run --no-sync python -B -m orionis.guidelines --find Queue.dispatch --module queues --lang es
uv run --no-sync python -B -m orionis.guidelines queues/docs/es/api-reference.md --lines 5:15
```

En una aplicación con uv y la dependencia ya instalada, aislar la consulta del directorio
actual, por ejemplo `uv run --no-sync python -I -B -m orionis.guidelines --find Queue.dispatch --module support --lang es`.
`-I` no sustituye la comprobación de la versión ni del origen.

### IA4 · Diseño propuesto: una ficha por operación, generada para cada revisión

**Propuesta, no una opción actual de la CLI.** Ampliar `orionis.guidelines` sin sustituir el
lector textual ni copiar manuales en cada cliente. Mantener una instrucción mínima compartida
que indique cómo identificar la versión, localizar una operación y actuar ante conflictos.
El índice se genera en la compilación, se distribuye por componente y se consulta bajo demanda.

| Dato de la ficha | Fuente y regla de validación |
|---|---|
| Identidad y versión | Ruta pública completa + miembro + variante de acceso. Incluir alias, versión, revisión, versión del formato y huella de los archivos de origen. Desambiguar clases homónimas. |
| Firma | Extraer parámetros posicionales, `*`, nombres, valores iniciales, genéricos y todas las sobrecargas del contrato y stub. Contrastar con implementación y herencia. No evaluar imports opcionales para indexar. |
| Ejecución | Distinguir función síncrona, corutina, resultado esperable, iterador asíncrono y gestor de contexto. Registrar retorno inmediato y resuelto, proveedor, fase, alcance y recursos necesarios. |
| Conducta | Efectos, restricciones, excepciones relevantes, requisito de aplicación o petición y un ejemplo mínimo validado. Texto localizado por ID común EN/ES; no duplicar firmas a mano. |
| Evidencia y confianza | Referencias a exportación, contrato, stub, código, proveedor, ejemplo y prueba. Marcar `verificado`, `conflicto` o `sin evidencia`. Un conflicto bloquea el ejemplo automático, no la consulta de fuentes. |

Ejemplo compacto de **salida propuesta** para una consulta en español, no una nueva API:

```text
orionis.support.facades.Queue.dispatch @ 1.22.0 / b656aff8 | verificado
from orionis.support.facades import Queue
dispatch(job: BaseJob, *, timeout: float | None=None, retry_after: float | None=None,
         backoff: float | tuple[float, ...] | list[float] | None=None, unique: bool | None=None,
         unique_id: str | int | None=None, unique_until_processing: bool | None=None) -> PendingDispatch
Ámbito: aplicación iniciada; QueueProvider ha fijado la fachada.
Llamada síncrona: prepara, no envía. Configurar antes de esperar.
await pending -> str: ID aceptado o activo. Esperas repetidas comparten el envío.
Uso async: pending = Queue.dispatch(job).onQueue("high"); job_id = await pending
Requiere: job es una instancia de orionis.queues.BaseJob; conexión configurada.
Errores: QueueConfigurationError si job no es válido; QueueDispatchError al mutar tras iniciar.
Evidencia: support/facades/queue.pyi:54; queues/manager.py:166; queues/provider.py:52;
           queues/pending.py:391; tests/queues/test_manager.py:814.
```

Fuentes: [firma](orionis/support/facades/queue.pyi#L54-L65), [contrato](orionis/queues/contracts/manager.py#L31-L42),
[gestor](orionis/queues/manager.py#L166-L223), [proveedor](orionis/queues/provider.py#L34-L52),
[operación diferida](orionis/queues/pending.py#L378-L438),
[fachada inicializada](tests/queues/test_manager.py#L794-L817) y [esperas concurrentes](tests/queues/test_pending.py#L85-L113).
El identificador compartido vale para **la misma** operación pendiente; no promete que dos
despachos independientes se dedupliquen sin una política de unicidad.

**Tamaño del prototipo:** el contenido de la ficha con su salto de línea final ocupa
1.034 bytes UTF-8 frente a los 2.070 de las tres lecturas de IA2 para `Queue.dispatch`
(50,0 % menos). La firma coincide en parámetros, tipos, valores iniciales y retorno con
el stub, excluido `cls`. Es una comparación de texto para una tarea, no una medición
de tokens ni del éxito de un agente usando la ficha.

**Recuperación progresiva:** primero la ficha exacta; después solo el ejemplo o requisito
que falte; por último extractos de la fuente si hay conflicto, herencia o una consulta compleja.
Resolver `support → componente` con el índice en vez de buscar dos veces. Deduplicar por ID y
huella, no cargar traducciones paralelas ni repetir un índice ya visto. Invalidar la caché por
versión, revisión, símbolo, idioma y formato. Si el índice está obsoleto, avisar y recurrir
al lector actual. No incluir rutas personales, variables de entorno, datos de aplicaciones ni
esta auditoría histórica en las respuestas ordinarias.

### IA5 · Cómo medir precisión y tokens antes de publicar

| Control propuesto | Criterio de aceptación |
|---|---|
| Contratos por versión | Empezar por las 290 operaciones y regenerar el inventario en cada versión. Cada operación debe tener ficha o exclusión justificada. Cero fichas «verificadas» con discrepancias de firma, sobrecarga, importación, espera o alcance. |
| Ejemplos | Etiquetar `autónomo`, `async`, `aplicación iniciada`, `petición` o `depende de otro bloque`. Compilar con su contexto explícito y ejecutar en entornos de prueba aislados. Comprobar resultado y error esperado, no solo sintaxis. |
| Distribución | Extender [pruebas del lector](tests/docs/test_agent_guidelines.py), [enlaces](tests/docs/test_component_links.py) y [distribución](tests/metadata/test_distribution.py). Comparar inventario y huellas en checkout, `sdist` y wheel. Instalar el wheel en entorno limpio y probar `-I` desde fuera del repositorio, sin arrancar la aplicación. |
| Recuperación | Consultar cada nombre de fachada en ES y EN, más casos de alias, homónimos, herencia, versiones incompatibles, opciones inexistentes y APIs sin evidencia. Medir acierto en primera posición, entre las tres primeras y abstención correcta. Exigir el primer resultado correcto para identificadores públicos inequívocos. |
| Código generado | Reservar tareas bilingües con pruebas ejecutables que no se limiten a copiar los ejemplos del manual. Evaluar import, firma, retorno, `await`/`async for`, alcance y resultado. Casos mínimos: `Route.get`, `Queue.dispatch`, `Schema.validate`, `Application.withRouting`, `Mail.send`, Inertia y flujos MCP. Ningún nombre inventado en los negativos de control. |
| Coste integral | Fijar modelo, tokenizador, versión, parámetros y corpus. Registrar por tarea entradas, salidas, mensajes de herramienta, reintentos y aciertos de caché. Publicar p50/p95, consultas y tokens totales divididos por tareas resueltas, incluyendo el gasto de fallos. Comparar con IA3, no solo con cargar un manual completo. |

**Meta inicial para un piloto**, no resultado medido: reducir al menos 30 % la mediana de
tokens de contexto y 20 % el p95 sin perder casos previamente correctos en el conjunto crítico.
Comparar por idioma y por tipo de tarea con ejecuciones repetidas. Fallar la publicación de una
ficha si invalida un ejemplo o contradice el runtime. En caso de regresión, volver a la búsqueda
textual de la misma versión. Las pruebas pueden garantizar propiedades del material distribuido,
no que cualquier modelo responda siempre correctamente.

## 8. Matriz de alcance

Todos los componentes pasaron por el inventario estático y la suite pública correspondiente.
`Py/tipos` cuenta archivos `.py/.pyi`; `Temas` excluye históricos y cuenta **por idioma**.
`Casos/omit.` incluye los omitidos en el total. La última columna indica hallazgos del informe
o una comprobación adicional **propuesta**, no una incidencia atribuida sin reproducción.

| Componente | Py/tipos | Temas | Casos/omit. | Hallazgo o siguiente comprobación |
|---|---:|---:|---:|---|
| aio | 2/0 | 3 | 76/0 | Cancelación durante cierre y reutilización del bucle. |
| auth | 64/0 | 8 | 434/0 | L2; contrastar rutas registradas y aislamiento entre peticiones. |
| background | 5/0 | 3 | 83/0 | F3; verificar ejecución única tras éxito y conducta ante desconexión. |
| cache | 22/0 | 5 | 246/0 | R1, R2, F8; repetir por colación y dialecto. |
| console | 186/0 | 6 | 1.642/1 | C4, L1, L3; unificar calendario y supervisión de listeners. |
| container | 23/0 | 5 | 264/0 | F7; contrastar fachada fijada, diferida y de alcance local. |
| database | 50/1 | 7 | 372/0 | F2, C2; comparar planes compuestos y resultados por motor. |
| encrypter | 5/0 | 4 | 59/0 | Mantener compatibilidad de formatos y errores entre versiones. |
| environment | 17/0 | 4 | 224/0 | L3; conservar distinción entre ausente, vacío, nulo y valor tipado. |
| failure | 15/0 | 4 | 191/0 | F8; observar una sola vez el fallo original si también falla un listener. |
| foundation | 184/0 | 8 | 288/0 | F7, F8, L3; arranque normal, compilado y configuración bloqueada. |
| hashing | 12/0 | 4 | 178/0 | L3; mantener imports diferidos y selección del proveedor. |
| http | 159/0 | 13 | 1.131/5 | F3, R4, R5; contrastar ambos transportes y estados sin contenido. |
| inertia | 32/0 | 1 | 85/0 | F7; opt-in, restauración y aislamiento por petición; falta navegador. |
| introspection | 30/0 | 4 | 792/0 | Separar firmas textuales de tipos resueltos en ejecución. |
| localization | 14/0 | 5 | 162/0 | F5; marcadores incompletos y texto literal en pluralización. |
| logging | 16/0 | 5 | 197/0 | Medir bloqueo, rotación simultánea y vaciado al cerrar. |
| mail | 28/0 | 5 | 198/1 | IA1; verificar las tres sobrecargas con adjuntos y transportes de prueba. |
| mcp | 43/0 | 7 | 197/0 | IA1; cierre temprano de iteradores y cancelación desde el cliente. |
| metadata | 2/0 | 3 | 39/0 | F8, IA5; comparar recursos de distribución y origen del lector. |
| orm | 95/2 | 8 | 518/0 | F1, F2, F8, C1 y C2; builders de tabla y de modelo. |
| queues | 31/0 | 5 | 208/21 | F4, IA4; ejecutar integraciones omitidas con infraestructura desechable. |
| realtime | 17/0 | 5 | 98/0 | Cierre de streams, desconexión y liberación de tareas pendientes. |
| schemas | 68/0 | 5 | 606/0 | IA1, IA2; resolver homónimos y ejecutar ejemplos con sus dependencias. |
| session | 16/0 | 5 | 277/1 | L2; contrastar actualizaciones concurrentes entre procesos. |
| storage | 30/0 | 5 | 301/1 | L3; conservar semántica de proveedores y cierre ante cancelación. |
| support | 69/24 | 5 | 1.023/0 | F1, F6, F7, C3, R3; fichas de fachada y colecciones. |
| test | 17/0 | 4 | 204/3 | Cliente MCP, raíz de descubrimiento y dobles con anotaciones reales. |
| view | 39/0 | 5 | 199/0 | Comparar carga fría y caché de plantillas, con y sin recarga. |
| vite | 17/0 | 1 | 36/0 | Comprobar una lectura por petición concurrente y renovación en la siguiente. |

El paquete auxiliar `guidelines` aporta 3 `.py` y la raíz de `orionis` otros 2.
Completan las 35 suites: `benchmarks` 56/0, `docs` 43/0 y los archivos raíz de
imports diferidos 11/0, ejemplo 2/0 y convenciones de nombres 5/0. Las integraciones
omitidas no se contabilizan como verificadas.

## 9. Plan de entrega

Cada fila es un frente de trabajo, **no un único PR grande**. Los responsables son áreas,
no asignaciones personales. Mantener un cambio de conducta por PR, con su prueba y sus manuales EN/ES.

| Frente | Responsable | Dependencia y condición de cierre |
|---|---|---|
| 1. Integridad de resultados | Support/ORM, Database, HTTP | F1, F2 y F3 en paralelo. Cada prueba debe fallar en el SHA auditado y pasar con el arreglo. Comparar controles y variantes de cada apartado. |
| 2. Coste de caché | Cache/Database | R1 independiente del frente 1. Fijar primero el contador y la igualdad del resultado. R2 en otro PR tras acordar atomicidad y compatibilidad por dialecto. |
| 3. Contratos públicos | Queues, Localization, Support, Foundation | F4, F5 y F7 independientes. F6 requiere decisión de compatibilidad sobre mutación. Registrar y resolver C1–C4 antes de cambiar sus resultados. |
| 4. Evidencia distribuida | Documentación, Metadata, responsables de cada módulo | Corregir F8 y etiquetar ejemplos. IA3 es aplicable ya. Prototipar IA4 con rutas, colas y esquemas; no declarar verificada la ficha de F7 hasta alinear los tipos. |
| 5. Limpieza | Mantenedores de cada componente | L1 junto a las regresiones que protegen esas rutas; L2 solo con evaluación de uso externo; L3 por familia con pruebas de equivalencia. No mezclar retiros con cambios funcionales. |
| 6. Rendimiento restante | Support, HTTP, OpenAPI | R3 después de fijar igualdad de filtros, R4 después de cubrir límites y desconexión. R5 solo si el perfil representativo confirma beneficio. |
| 7. Publicación de la ayuda para IA | Documentación, pruebas y distribución | Ampliar el piloto al inventario completo. Aceptar únicamente tras IA5, comparación de costes reales y verificación desde el wheel instalado. |

**Cierre por PR:** publicar entrada, observado/esperado, referencia a la prueba de regresión,
impacto de compatibilidad y medidas antes/después si aplica. Ejecutar la suite afectada,
Ruff sobre Python modificado y las integraciones del entorno que se afirma soportar.
Antes de publicar una versión, repetir la matriz pública, documentar omisiones y contrastar
ambos paquetes. Si cambia un resultado no acordado, falla un dialecto o empeora el coste
sin beneficio probado, revertir ese cambio aislado; no ocultarlo con una excepción genérica,
un valor predeterminado ni documentación que legitime accidentalmente el fallo.
