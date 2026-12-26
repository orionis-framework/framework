# Referencia de la API de localización

[Índice del módulo](README.md) · [English](../en/api-reference.md)

## Importaciones públicas

| Nombres | Importar desde |
| --- | --- |
| `InvalidLocaleException`, `LocalizationManager`, `TranslationException`, `TranslationFileNotFoundException`, `TranslationLoader`, `TranslationRepository`, `TranslationSyntaxException`, `Translator` | [`orionis.localization`](../../__init__.py) |
| `ILocalizationManager`, `ITranslationLoader`, `ITranslationRepository`, `ITranslator` | [`orionis.localization.contracts`](../../contracts/__init__.py) |
| `Lang` | [`orionis.support.facades`](../../../support/facades/__init__.py) |
| `TranslationMap` (`dict[str, str]`), `MissingKeyHandler` (`Callable[[str, str], str \| None]`) | [`orionis.localization.types`](../../types.py) |

## Translator y Lang

Los métodos siguientes son síncronos. Úsalos en un `ITranslator` inyectado, un `Translator` construido directamente o la fachada `Lang` tras el arranque. El constructor pertenece a la clase concreta.

```text
Translator(*, locale: str, fallback: str, loader: ITranslationLoader, repository: ITranslationRepository)
get(key: str, locale: str | None = None, **replace: object) -> str
has(key: str, locale: str | None = None, *, fallback: bool = True) -> bool
choice(key: str, count: int, locale: str | None = None, **replace: object) -> str
setLocale(locale: str) -> None
getLocale() -> str
availableLocales() -> tuple[str, ...]
catalog(groups: tuple[str, ...], locale: str | None = None, *, refresh: bool = False, max_bytes: int | None = None) -> TranslationCatalog
reload(locale: str | None = None) -> None
forget(locale: str) -> bool
flush() -> None
missing(handler: MissingKeyHandler | None) -> None
```

`get()` y `choice()` devuelven texto. `has()` comprueba si la clave existe en el catálogo y acepta `fallback=False` para limitar la búsqueda al idioma seleccionado. `locale=None` usa el idioma activo. Registra el manejador de claves ausentes con `missing(handler)` y retíralo con `missing(None)`. Consulta [la búsqueda y las reglas de pluralización](translating-content.md).

`catalog(("ui",))` devuelve una copia del [catálogo público](catalogs.md) que preparan el cargador de archivos y el repositorio nativos. El tipo `TranslationCatalog` de `orionis.localization.types` describe `locale: str`, `locales: list[str]` y `messages: dict[str, str]`. Usa `max_bytes` para limitar el tamaño total en UTF-8 de las claves planas y los valores de cada idioma antes de la serialización. Un `ITranslator` personalizado debe implementar este método opcional para ofrecer catálogos públicos. La implementación predeterminada del contrato lanza `NotImplementedError`.

`setLocale()` cambia el idioma activo compartido del traductor. Pasa `locale=` para traducir según la petición. `availableLocales()` consulta los recursos que detecta el cargador. `reload(locale)` invalida un diccionario y `reload(None)` o `flush()` invalida todos. Las siguientes consultas vuelven a cargar los datos necesarios. Consulta [idiomas y fechas](locales-and-dates.md).

```text
async resolve(*args: object, **kwargs: object) -> ITranslator
```

Usa `await Lang.resolve()` para obtener el `ITranslator` configurado. Las llamadas habituales de traducción en `Lang` son síncronas. El [stub de la fachada](../../../support/facades/lang.pyi) describe ambas formas de llamada.

## Cargador y repositorio

```text
TranslationLoader(path: Path)
load(locale: str) -> TranslationMap
availableLocales() -> tuple[str, ...]
```

`TranslationLoader` lee objetos JSON en UTF-8 y devuelve un `TranslationMap` plano. Devuelve un diccionario vacío si el idioma carece de archivos. El método `availableLocales()` del cargador basado en archivos devuelve los códigos ordenados. Consulta [las fuentes del catálogo](catalogs.md).

```text
TranslationRepository(loader: ITranslationLoader, *, max_locales: int = 256, negative_ttl: float = 30)
get(locale: str) -> TranslationMap
has(locale: str) -> bool
forget(locale: str) -> bool
flush() -> None
loadedLocales() -> tuple[str, ...]
```

`TranslationRepository.get()` devuelve el diccionario en caché. Trátalo como datos de solo lectura. `has()` comprueba la existencia de una entrada vigente sin cargarla. `loadedLocales()` enumera los idiomas vigentes, del menos al más reciente. `max_locales` admite enteros positivos y `negative_ttl` admite segundos finitos y no negativos. Consulta [los límites de caché y la invalidación](catalogs.md).

## Integración con la aplicación

```text
LocalizationManager(app: IApplication)
translator() -> ITranslator
```

`LocalizationManager.translator()` crea y conserva un traductor. Usa `app.locale`, `app.fallback_locale` y `app.language_path`. Durante el arranque, `LocalizationProvider` registra `ILocalizationManager`, vincula la instancia compartida con `ITranslator` y fija la fachada `Lang` a esa instancia. Para usar otra fuente o política de caché en un traductor independiente, implementa el contrato del cargador o del repositorio. Consulta [el proveedor](../../provider.py) y [la configuración del idioma](locales-and-dates.md).

## Excepciones y errores de entrada

| Error | Cuándo se produce |
| --- | --- |
| `InvalidLocaleException` | Un código de idioma incumple la sintaxis. Las cargas desde archivos y las operaciones del traductor que aceptan un idioma lo validan. |
| `TranslationSyntaxException` | Un archivo seleccionado contiene UTF-8 o JSON inválido, o la raíz JSON tiene un tipo distinto de objeto. |
| `TranslationFileNotFoundException` | Falta una fuente seleccionada al leerla o una coincidencia en un grupo no es un archivo. |
| `TranslationException` | Clase base de los errores de localización. También se produce si una ruta de catálogo seleccionada queda fuera de la raíz de idiomas. |

`TranslationRepository` lanza `ValueError` si la capacidad es inválida o el TTL es negativo o no finito. Un TTL que no sea numérico puede producir `TypeError`. Un catálogo ausente produce un diccionario vacío. Cuando falta una traducción se puede usar el idioma de respaldo, llamar al manejador o devolver la clave.
