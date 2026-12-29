# Traducir el contenido de la aplicación

Usa `Lang` en una aplicación Orionis iniciada o inyecta `ITranslator` desde `orionis.localization.contracts` en un controlador o servicio. El proveedor de localización registra un traductor compartido y fija la fachada durante el arranque. La traducción, la comprobación de claves y la selección de plurales son síncronas. Para construir un traductor fuera del arranque, proporciona un cargador y un repositorio como en el ejemplo independiente.

## Consultar mensajes

Usa una clave estable como `cart.items` para mensajes agrupados o una clave literal como `Welcome` para texto de interfaz. El ejemplo siguiente usa los catálogos en inglés y español que incorpora Orionis.

```python
from orionis.support.facades import Lang

assert Lang.get("Welcome", locale="es") == "Bienvenido"
assert Lang.has("Welcome", locale="es", fallback=False)
```

`get(key, locale=None, **replace)` consulta primero el idioma solicitado o el idioma activo compartido. Después consulta el idioma de respaldo configurado si difiere del solicitado. El traductor usa el valor registrado aunque sea una cadena vacía. Si la clave falta en ambos catálogos, `get()` usa la cadena devuelta por el manejador opcional de claves ausentes o devuelve la clave original. En todos los casos la interpolación se aplica a la cadena resultante.

Usa `has(key, locale=..., fallback=False)` para comprobar si la clave está en el catálogo del idioma solicitado. El valor predeterminado `fallback=True` también consulta el catálogo de respaldo. `has()` consulta los catálogos sin llamar al manejador de claves ausentes.

Pasa `locale=` para elegir el idioma de cada solicitud. Reserva `setLocale()` y el registro del manejador para el ciclo de vida de la aplicación, porque modifican el traductor compartido. Consulta [Idiomas y fechas](locales-and-dates.md) para elegir el idioma y [Catálogos y caché](catalogs.md) para cargar recursos y publicar cambios.

## Interpolar valores y registrar claves ausentes

Usa argumentos con nombre para completar los marcadores. El valor de `name` se convierte con `str()` y sustituye a `:name` tal como se recibió, a `:Name` con `str.capitalize()` y a `:NAME` con `str.upper()`. Los nombres coincidentes más largos tienen prioridad, los marcadores sin valor conservan su texto y el texto insertado se conserva literalmente.

Los nombres admiten letras, dígitos y guiones bajos. Si solo pasas `name="Ada"`, `:name_full, :name!` se convierte en `:name_full, Ada!`. La misma regla se aplica al plural.

Registra `missing(handler)` en un traductor para recibir la clave y el idioma solicitado después de consultar los catálogos. Devuelve una cadena para proporcionar un mensaje o `None` para conservar la clave. Retira el manejador con `missing(None)`. Procura que el manejador sea rápido y evita llamar a traducción recursivamente desde él.

```python
from orionis.localization import TranslationRepository, Translator
from orionis.localization.contracts import ITranslationLoader


class MemoryLoader(ITranslationLoader):
    messages = {
        "en": {"greeting": "Hello :name_full (:NAME / :Name / :name)"},
        "es": {"greeting.empty": ""},
    }

    def load(self, locale: str) -> dict[str, str]:
        return self.messages.get(locale, {}).copy()

    def availableLocales(self) -> tuple[str, ...]:
        return tuple(sorted(self.messages))


loader = MemoryLoader()
translator = Translator(
    locale="es",
    fallback="en",
    loader=loader,
    repository=TranslationRepository(loader),
)
assert (
    translator.get("greeting", name="ada", name_full=":name")
    == "Hello :name (ADA / Ada / ada)"
)
assert translator.has("greeting")
assert not translator.has("greeting", fallback=False)
assert translator.get("greeting.empty") == ""

translator.missing(lambda key, locale: f"[{locale}] {key}")
assert translator.get("missing.key", locale="es-CO") == "[es-CO] missing.key"
assert not translator.has("missing.key", locale="es-CO")
translator.missing(None)
assert translator.get("missing.key", locale="es-CO") == "missing.key"
```

## Seleccionar una forma plural

Usa `choice(key, count, locale=..., **replace)` con una cantidad entera. El traductor divide el mensaje con `|` y prueba las condiciones explícitas en el orden escrito. El prefijo `{0}` exige una coincidencia exacta, `[2,5]` incluye ambos extremos y `*` indica un extremo abierto. Coloca el comodín `{*}` después de los selectores específicos. Si ninguna condición coincide, el traductor quita los prefijos de los selectores y elige el primer segmento cuando el valor es `1` o solo hay un segmento. Para otras cantidades usa el segundo. Escribe selectores explícitos si un catálogo necesita más de dos formas por posición.

El traductor recorta los espacios del segmento elegido y sustituye `:count` automáticamente. Los selectores comparan la cantidad original, así que valida los valores que no sean enteros antes de llamar a `choice()`. El ejemplo usa mensajes plurales literales. Usa el mismo formato en el valor de una clave de catálogo como `cart.items`.

```python
from orionis.support.facades import Lang

line = "{0} No items|{1} One item|[2,5] :count items|{*} Many items"
assert Lang.choice(line, 0, locale="en") == "No items"
assert Lang.choice(line, 4, locale="en") == "4 items"
assert Lang.choice(line, 12, locale="en") == "Many items"
assert Lang.choice("One item|:count items", 3, locale="en") == "3 items"
```

## Traducir en plantillas Jinja

El proveedor de vistas registra `trans` y su alias `__` para `get()`, además de `choice` para plurales. Pasa a la plantilla un `request_locale` validado y úsalo explícitamente en los auxiliares. El ejemplo usa la traducción de `Welcome` incluida en el catálogo español y recibe `display_name` y `quantity` del contexto de renderizado.

```jinja
<form aria-label="{{ __('Welcome', locale=request_locale) }}">
  <p>{{ trans("Hello :name", locale=request_locale, name=display_name) }}</p>
  <p>{{ choice("One item|:count items", quantity, locale=request_locale) }}</p>
</form>
```

El traductor devuelve cadenas de texto. Jinja aplica el escape HTML al resultado completo cuando `view.autoescape` está habilitado, como ocurre por defecto. Mantén el escape activo para las traducciones que incorporan valores de usuarios. Los auxiliares como `locale()` devuelven el idioma activo del traductor. Consulta [Plantillas de vistas](../../../view/docs/es/README.md) e [Idiomas y fechas](locales-and-dates.md).

Consulta la [referencia de API](api-reference.md), el [traductor](../../translator.py) y los [auxiliares de plantillas](../../../view/globals/lang.py). Las pruebas cubren la [interpolación literal](../../../../tests/localization/test_translation_regressions.py), las [reglas de traducción](../../../../tests/localization/test_translator.py) y la [integración con la fachada y las plantillas](../../../../tests/localization/test_integration.py).

[Índice del módulo](README.md) · [English](../en/translating-content.md)
