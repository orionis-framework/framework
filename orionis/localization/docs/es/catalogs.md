# Catálogos de traducción y caché

El cargador estándar lee JSON en UTF-8 dentro del directorio de idiomas configurado. Cada archivo debe contener un objeto. `LocalizationManager` crea y conserva un traductor con su cargador y repositorio. La aplicación base obtiene `app.language_path` de `APP_LANGUAGE_PATH` y usa `resources/lang/` por defecto. Una ruta absoluta se usa directamente. Una ruta relativa se resuelve desde la raíz de la aplicación. Consulta la [configuración de la aplicación](../../../../config/app.py).

## Elegir la estructura de los catálogos

| Origen | Uso | Ejemplo |
| --- | --- | --- |
| `resources/lang/es.json` | Claves literales y traducciones prioritarias para el idioma. | `{"Welcome": "Bienvenido"}` genera la clave `Welcome`. |
| `resources/lang/es/cart.json` | Mensajes relacionados, agrupados por nombre de archivo. | `{"summary": {"title": "Carrito"}}` genera `cart.summary.title`. |

El cargador lee los archivos que coinciden con `*.json` directamente dentro del directorio del locale, en orden por nombre. Aplana los objetos anidados en claves separadas por puntos y al final incorpora el archivo del locale situado en la raíz. Si una clave aplanada coincide con una clave agrupada, prevalece la del archivo raíz. En ambas estructuras se aplanan los objetos anidados y los valores finales que no son cadenas se convierten con `str()` de Python. Guarda las traducciones como cadenas JSON para controlar el texto exacto.

`availableLocales()` devuelve una tupla ordenada de códigos con un archivo raíz o un archivo agrupado admisible. El descubrimiento comprueba los nombres y las ubicaciones de los recursos. Para verificar un catálogo, cárgalo y comprueba las claves requeridas. Los códigos admiten grupos de letras ASCII y dígitos separados por `-` o `_` y conservan su grafía original. Si falta el directorio de idiomas, el descubrimiento devuelve una tupla vacía. Un locale sin recursos se carga como `{}`.

El traductor consulta el locale solicitado y, si falta la clave, el idioma de respaldo configurado. Por ejemplo, una clave ausente en `es-CO` puede buscarse en `en` si ese es el respaldo configurado. Solo se consulta `es` si lo configuras explícitamente como respaldo. Consulta la [búsqueda de traducciones](translating-content.md).

## Compartir mensajes públicos

Usa `Lang.catalog(("ui",), locale="es")` para obtener una copia pública de los grupos seleccionados. El resultado contiene el idioma solicitado, una lista ordenada de idiomas con al menos un archivo seleccionado y las claves planas de `messages`. Si omites `locale`, el traductor usa su idioma activo. El idioma elegido tiene prioridad sobre el de respaldo configurado. Las variables y formas plurales se conservan.

Cada nombre selecciona un archivo como `es/ui.json`. Respeta las mayúsculas y minúsculas del grupo y usa la extensión `.json` en minúsculas en todas las plataformas. Los archivos raíz como `es.json`, otros grupos como `es/ui.private.json` y el manejador de claves ausentes quedan fuera del catálogo, incluso si alguna clave coincide. Los archivos públicos deben ser regulares, sin enlaces simbólicos ni físicos. Usa cadenas JSON en todos los valores finales. El cargador rechaza las claves JSON duplicadas, las colisiones entre claves anidadas y claves con puntos, así como los segmentos reservados `__proto__`, `prototype` y `constructor`.

Controla la lista de grupos desde el servidor. Cada mensaje de un archivo seleccionado puede llegar al navegador. El repositorio guarda la última selección de grupos por separado de los mapas combinados y aplica el mismo límite de idiomas. Los idiomas sin archivos seleccionados usan el respaldo sin ocupar espacio en la caché pública. `Lang.reload()`, `Lang.forget(locale)` y `Lang.flush()` también invalidan los datos públicos. Usa `refresh=True` en desarrollo local para detectar archivos nuevos, eliminados o modificados. Cuando detecta un cambio, el repositorio también invalida el mapa combinado de ese idioma en el servidor. Consulta las [páginas de Inertia](../../../inertia/docs/es/README.md#compartir-traducciones).

## Publicar cambios y actualizar un catálogo

El repositorio carga cada locale en la primera consulta y conserva en memoria el mapa aplanado. Los cambios en el archivo surten efecto después de expulsar o invalidar esa entrada. En una aplicación iniciada, usa `Lang.reload("es")` para invalidar un locale o `Lang.reload()` o `Lang.flush()` para invalidar todas las entradas. Estas llamadas descartan las entradas. La próxima consulta las lee y valida. Si el despliegue tiene varios procesos, actualiza o reinicia cada uno que pueda conservar un mapa antiguo. Para comprobar el despliegue o precargar un locale al arrancar, consulta una clave conocida y comprueba el resultado.

El ejemplo utiliza dos catálogos raíz y un archivo agrupado. Comprueba el respaldo, la prioridad de las fuentes y la recarga diferida.

```python
from pathlib import Path
from tempfile import TemporaryDirectory

from orionis.localization import TranslationLoader, TranslationRepository, Translator


with TemporaryDirectory() as directory:
    root = Path(directory)
    (root / "en").mkdir()
    (root / "en" / "cart.json").write_text(
        '{"summary": {"title": "Grouped title"}, "limit": 2}', encoding="utf-8"
    )
    (root / "en.json").write_text(
        '{"cart.summary.title": "Cart", "Welcome": "Welcome"}', encoding="utf-8"
    )
    spanish = root / "es.json"
    spanish.write_text('{"Welcome": "Bienvenido"}', encoding="utf-8")

    loader = TranslationLoader(root)
    repository = TranslationRepository(loader)
    translator = Translator(
        locale="es", fallback="en", loader=loader, repository=repository
    )

    assert loader.availableLocales() == ("en", "es")
    assert translator.get("cart.summary.title") == "Cart"
    assert translator.get("cart.limit") == "2"
    assert translator.get("Welcome") == "Bienvenido"

    spanish.write_text('{"Welcome": "Hola"}', encoding="utf-8")
    assert translator.get("Welcome") == "Bienvenido"
    translator.reload("es")
    assert translator.get("Welcome") == "Hola"
    assert repository.has("en")
```

## Límites de caché y fuentes personalizadas

El repositorio estándar `TranslationRepository(loader, *, max_locales=256, negative_ttl=30)` conserva hasta 256 mapas por instancia. Al insertar una entrada con la caché llena, expulsa la usada hace más tiempo. Una consulta con `get()` marca el locale consultado como el más reciente. `has()` revisa la caché sin cargar recursos ni cambiar ese orden. `loadedLocales()` devuelve las entradas vigentes desde la menos reciente hasta la más reciente.

Cada mapa vacío ocupa una entrada y vence después de `negative_ttl` segundos. Esto abarca tanto los recursos ausentes como los catálogos sin claves aplanadas, de modo que una primera clave nueva puede aparecer en una consulta posterior sin reiniciar. Un TTL de cero hace que el siguiente acceso vuelva a cargar el locale. Los mapas con contenido carecen de vencimiento por tiempo. `forget(locale)` indica si eliminó una entrada. `flush()` descarta los mapas y sus vencimientos.

El repositorio mantiene un bloqueo reentrante durante las operaciones de caché y las llamadas síncronas al cargador. Las primeras lecturas del mismo repositorio se serializan, incluso para distintos locales. `get()` devuelve el propio diccionario almacenado. Trátalo como de solo lectura o cópialo antes de editarlo. Un repositorio personalizado puede aplicar otra política de caché. Implementa `ITranslationLoader` y construye `Translator` directamente para usar otra fuente de catálogos. Consulta la [referencia de API](api-reference.md).

```python
from orionis.localization import TranslationRepository
from orionis.localization.contracts import ITranslationLoader


class MemoryLoader(ITranslationLoader):
    def load(self, locale: str) -> dict[str, str]:
        if locale in self.availableLocales():
            return {"locale": locale}
        return {}

    def availableLocales(self) -> tuple[str, ...]:
        return ("en", "es", "fr")


repository = TranslationRepository(MemoryLoader(), max_locales=2, negative_ttl=0)
assert not repository.has("en")
assert repository.get("en") == {"locale": "en"}
repository.get("es")
repository.get("en")
repository.get("fr")
assert repository.loadedLocales() == ("en", "fr")
assert not repository.has("es")
assert repository.get("de") == {}
assert not repository.has("de")
```

## Diagnosticar errores de carga

| Excepción | Cuándo ocurre |
| --- | --- |
| `InvalidLocaleException` | El código del locale incumple la sintaxis antes de que el cargador lea archivos. |
| `TranslationSyntaxException` | Un catálogo contiene UTF-8 inválido, JSON inválido o un valor raíz distinto de un objeto. |
| `TranslationFileNotFoundException` | Un recurso seleccionado desaparece antes o durante la lectura, o una coincidencia agrupada corresponde a algo distinto de un archivo. |
| `TranslationException` | Una ruta seleccionada se resuelve fuera del directorio de idiomas configurado. El descubrimiento omite las rutas externas. Se admiten enlaces dentro del directorio de idiomas. |

Los errores de carga se propagan a quien realizó la consulta. El respaldo se aplica a claves ausentes y mapas de locale vacíos. Otros errores del sistema de archivos, como una denegación de lectura, también pueden propagarse.

[Índice del módulo](README.md) · [English](../en/catalogs.md) · [Pruebas del cargador](../../../../tests/localization/test_loader.py) · [Pruebas de caché](../../../../tests/localization/test_cache_limits.py)
