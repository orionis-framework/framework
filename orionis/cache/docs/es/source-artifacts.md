# Caché de artefactos derivados de fuentes

Usa `FileBasedCache` para guardar un diccionario derivado de archivos
fuente, como la configuración compilada o los metadatos de rutas. Sus
métodos realizan operaciones de archivos síncronas y pueden usarse
durante el arranque sin iniciar un proveedor de caché. Para valores con
espacios de nombres y expiración por clave, usa un
[almacén de caché de aplicación](caching-values.md).

## API y reconstrucción

Importa `FileBasedCache` desde `orionis.cache` o desde su módulo de
definición, `orionis.cache.file_based_cache`. El constructor resuelve
`path` una vez y crea el directorio y sus padres si es necesario. `path`
debe ser un `Path` y `filename` una cadena. Un tipo inválido produce
`TypeError`. Un nombre vacío, `.`, `..`, una barra normal o inversa,
dos puntos o NUL producen `ValueError`. Usa
objetos `Path` absolutos para las fuentes monitoreadas, sobre todo si el
proceso cambia de directorio de trabajo.

```text
FileBasedCache(
    path: Path,
    filename: str,
    monitored_dirs: list[Path] | None = None,
    monitored_files: list[Path] | None = None,
)
FileBasedCache.get() -> dict | None
FileBasedCache.save(data: dict) -> tuple[int, str]
FileBasedCache.clear() -> bool
```

- `get()` devuelve el diccionario guardado, incluso si está vacío,
  cuando coinciden la versión y la huella de las fuentes. Un archivo
  ausente, vacío o ilegible, o un artefacto decodificado con una
  envoltura, metadatos o datos inválidos, devuelve `None`.
- `save(data)` acepta un diccionario de valores admitidos y devuelve
  `(FileBasedCache.CACHE_VERSION, source_hash)`. Omite la escritura
  cuando coinciden la versión y la huella y `Serializer.equivalent`
  determina que coinciden los valores codificados. La versión actual
  es `1`.
- `clear()` elimina el archivo y devuelve `True`, o `False` si ya no
  existe. Los demás errores del sistema de archivos se propagan.

Importa `IFileBasedCache` desde `orionis.cache.contracts` o
`orionis.cache.contracts.file_based_cache`. Define estos tres métodos
síncronos. `FileBasedCache` cumple la misma interfaz por su estructura.
Usa esa interfaz para proporcionar un sustituto y evita depender de
`isinstance(cache, IFileBasedCache)` con la clase incorporada.

Ante un fallo de caché, reconstruye con las entradas actuales, guarda el
resultado y usa el diccionario calculado. El ejemplo abre una instancia
nueva en cada consulta para observar un cambio en la fuente sin esperar
a que venza la memoización de la huella.

```python
from pathlib import Path
from tempfile import TemporaryDirectory

from orionis.cache import FileBasedCache


with TemporaryDirectory() as directory:
    root = Path(directory)
    source = root / "feature.py"
    source.write_text("VALUE = 1\n", encoding="utf-8")

    def artifact() -> FileBasedCache:
        return FileBasedCache(root / "compiled", "index", monitored_files=[source])

    def load_index() -> dict:
        cache = artifact()
        result = cache.get()
        if result is None:
            result = {"source_size": source.stat().st_size}
            version, fingerprint = cache.save(result)
            assert version == FileBasedCache.CACHE_VERSION
            assert fingerprint
        return result

    before = load_index()
    assert artifact().get() == before

    source.write_text("VALUE = 200\n", encoding="utf-8")
    assert artifact().get() is None
    assert load_index()["source_size"] > before["source_size"]
    assert artifact().clear() is True
    assert artifact().clear() is False
```

## Huellas y publicación

La búsqueda de `*.py` en los directorios monitoreados es recursiva.
Declara individualmente otras entradas, como `.env`, en `monitored_files`.
La huella ordena y deduplica las rutas resueltas, excluye el archivo de
caché e incluye ruta absoluta, hora de modificación en nanosegundos y
tamaño. Se omiten las entradas ausentes. Los cambios que conservan el
tamaño y la hora de modificación pueden pasar inadvertidos. Mover el
árbol de fuentes cambia las rutas registradas.

Cada instancia memoiza la huella durante 0,5 segundos y vuelve a leer el
archivo del artefacto con cada `get()`. El intervalo controla cuándo se
vuelven a recorrer las fuentes. El artefacto sigue siendo válido mientras
coincidan la versión y la huella. Si una fuente desaparece entre su
detección y la llamada a `stat()`, puede propagarse un error del sistema
de archivos. Reconstruye o reintenta cuando las fuentes estén estables.

La publicación escribe los datos en un archivo temporal único en el
mismo directorio y reemplaza el destino. Varias instancias con la misma
ruta y nombre pueden leer el resultado de otra. También pueden calcular
resultados distintos, en cuyo caso prevalece el último reemplazo
correcto. Coordina la compilación con los cambios de las fuentes si
pueden coincidir, para conservar la correspondencia entre el resultado
y la huella. La exclusión entre compilaciones y la durabilidad ante
interrupciones requieren su propia coordinación.

## Serialización tipada de artefactos

`Serializer`, en `orionis.cache.serializer`, codifica JSON con
marcadores de tipo. Admite primitivos y listas y diccionarios anidados,
`bytes`, `Path`, fechas y horas, `timedelta`, `Decimal`, `UUID`,
complejos, tuplas, sets, frozensets, enums, tipos y `MISSING`. Usa
claves de diccionario de tipo cadena y reserva `__type__` y `__value__`
para el serializador. Los valores de enums se codifican recursivamente.
Los enums y tipos deben poder importarse por su nombre cualificado
original, incluidas las definiciones anidadas que sean importables.

Para `datetime` y `time`, el formato conserva la `ZoneInfo` con nombre
y `fold` cuando están presentes. Los valores antiguos en formato ISO
se siguen leyendo con el desplazamiento codificado. `equivalent`
compara los valores codificados, por lo que el nombre de zona o el
`fold` puede distinguir fechas que de otro modo se compararían como
iguales.

```text
Serializer.equivalent(left: Any, right: Any) -> bool
Serializer.dumps(data: Any, indent: int | None = None) -> str
Serializer.loads(raw: str | bytes) -> Any
Serializer.dumpToFile(data: Any, file_path: Path) -> None
Serializer.loadFromFile(file_path: Path) -> Any
```

Guarda los artefactos serializados en un directorio de confianza. La
decodificación de tipos y enums puede importar módulos por nombre. El
formato carece de autenticación y cifrado. `loadFromFile` devuelve
`None` para archivos ausentes, vacíos o ilegibles y reporta otros
errores de lectura al runtime de fallos activo cuando está disponible.
Un JSON inválido produce `msgspec.DecodeError`, un marcador desconocido
produce `ValueError` y los nombres que ya no se pueden resolver pueden
producir `ImportError` o `AttributeError`. Tanto `get()` como `save()`
decodifican el contenido anterior. Si ese contenido no se puede
decodificar, puede ser necesario llamar a `clear()` antes de reconstruir
el artefacto.
`save()` sí puede reemplazar una envoltura malformada que se haya
decodificado. Serializar valores no admitidos produce `TypeError`.
Si llamas directamente a `dumpToFile`, crea primero el directorio padre.
En Windows, un error temporal de acceso, uso compartido o bloqueo durante
el reemplazo atómico permite hasta cinco reintentos con 155 ms de espera
acumulada. Si el error persiste, se propaga y el artefacto anterior se conserva.

## Uso dentro del framework

`Application.compile(path=None, invalidation_paths=None)` habilita el
estado de arranque compilado local. Su directorio predeterminado en la
aplicación es `storage/framework/cache`. El arranque de ejemplo elige
`storage/framework/bootstrap` y declara `.env` aparte de los
directorios monitoreados. El framework usa archivos distintos para la
configuración (`config`), los comandos de CLI (`commands`) y las rutas
compiladas (`routes`), incluidos los descriptores de rutas WebSocket y
Hub. Los metadatos de rutas tienen una comprobación adicional de versión
de formato. El despacho de métodos de Hub en Realtime tiene su propia
caché de metadatos en el proceso.
[Arranque de ejemplo](../../../../bootstrap/app.py) ·
[Despliegue y arranque](../../../foundation/docs/es/deployment-and-reference.md) ·
[Cargador de comandos](../../../console/core/loader.py) ·
[Cargador de rutas](../../../http/routes/loader.py) ·
[Despacho de Realtime](../../../realtime/metadata.py)

[Índice](README.md) · [Implementación](../../file_based_cache.py) ·
[Serializador](../../serializer.py) · [Pruebas de artefactos](../../../../tests/cache/test_artifact_regressions.py)
