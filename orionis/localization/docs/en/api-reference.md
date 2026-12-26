# Localization API reference

[Module index](README.md) · [Español](../es/api-reference.md)

## Public imports

| Names | Import from |
| --- | --- |
| `InvalidLocaleException`, `LocalizationManager`, `TranslationException`, `TranslationFileNotFoundException`, `TranslationLoader`, `TranslationRepository`, `TranslationSyntaxException`, `Translator` | [`orionis.localization`](../../__init__.py) |
| `ILocalizationManager`, `ITranslationLoader`, `ITranslationRepository`, `ITranslator` | [`orionis.localization.contracts`](../../contracts/__init__.py) |
| `Lang` | [`orionis.support.facades`](../../../support/facades/__init__.py) |
| `TranslationMap` (`dict[str, str]`), `MissingKeyHandler` (`Callable[[str, str], str \| None]`) | [`orionis.localization.types`](../../types.py) |

## Translator and Lang

The methods below are synchronous. Use them on an injected `ITranslator`, a directly constructed `Translator`, or the `Lang` facade after application startup. Only the constructor belongs to the concrete class.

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

`get()` and `choice()` return text. `has()` checks catalog membership and accepts `fallback=False` to limit the check to the selected locale. `locale=None` uses the active locale. Install a missing-key handler with `missing(handler)` or remove it with `missing(None)`. See [translation lookup and plural rules](translating-content.md).

`catalog(("ui",))` returns a fresh [public catalog](catalogs.md#share-public-messages) from the native file loader and repository. The `TranslationCatalog` type in `orionis.localization.types` describes `locale: str`, `locales: list[str]` and `messages: dict[str, str]`. Pass `max_bytes` to limit the total UTF-8 size of flat keys and values per language before serialization. A custom `ITranslator` must implement this optional method to support public catalogs. The default contract raises `NotImplementedError`.

`setLocale()` changes the translator's shared active locale. Pass `locale=` for request-specific text. `availableLocales()` asks the loader for discoverable resources. `reload(locale)` invalidates one map, and `reload(None)` or `flush()` discards all maps. Subsequent lookups reload data as needed. See [locales and dates](locales-and-dates.md).

```text
async resolve(*args: object, **kwargs: object) -> ITranslator
```

Use `await Lang.resolve()` to obtain the configured `ITranslator`. Ordinary translation calls on `Lang` are synchronous. The [facade stub](../../../support/facades/lang.pyi) describes both call shapes.

## Loader and repository

```text
TranslationLoader(path: Path)
load(locale: str) -> TranslationMap
availableLocales() -> tuple[str, ...]
```

`TranslationLoader` reads UTF-8 JSON objects and returns a flat `TranslationMap`. It returns an empty dictionary for a locale with no files. The default file-backed `availableLocales()` returns sorted codes. See [catalog sources](catalogs.md).

```text
TranslationRepository(loader: ITranslationLoader, *, max_locales: int = 256, negative_ttl: float = 30)
get(locale: str) -> TranslationMap
has(locale: str) -> bool
forget(locale: str) -> bool
flush() -> None
loadedLocales() -> tuple[str, ...]
```

`TranslationRepository.get()` returns the cached dictionary. Treat it as read-only. `has()` checks for an unexpired cache entry without loading it. `loadedLocales()` lists unexpired locales from least to most recently used. `max_locales` accepts positive integers and `negative_ttl` accepts finite nonnegative seconds. See [cache limits and invalidation](catalogs.md).

## Application integration

```text
LocalizationManager(app: IApplication)
translator() -> ITranslator
```

`LocalizationManager.translator()` creates and retains one translator. Its inputs are `app.locale`, `app.fallback_locale`, and `app.language_path`. During application startup, `LocalizationProvider` binds `ILocalizationManager`, binds the shared instance under `ITranslator`, and pins `Lang`. To supply another source or cache policy for a standalone translator, implement the loader or repository contract. Read the [provider](../../provider.py) and [locale configuration](locales-and-dates.md).

## Exceptions and input errors

| Error | When it applies |
| --- | --- |
| `InvalidLocaleException` | A locale value fails the syntax check. File-backed loads and translator operations that accept a locale validate it. |
| `TranslationSyntaxException` | A selected file has invalid UTF-8 or JSON, or the JSON root is not an object. |
| `TranslationFileNotFoundException` | A selected source is missing when read or a grouped match is not a file. |
| `TranslationException` | Common base for localization errors. It also covers selected catalog paths outside the configured language root. |

`TranslationRepository` raises `ValueError` for invalid capacity or a negative or nonfinite TTL. A nonnumeric TTL can raise `TypeError`. An absent catalog yields an empty map, while an absent translation can fall back, call the missing handler, or echo the key.
