# Translation catalogs and cache

The standard loader reads UTF-8 JSON under the configured language directory. Every file must contain an object. `LocalizationManager` creates and retains one translator with a loader and repository. The stock application reads `app.language_path` from `APP_LANGUAGE_PATH`, defaulting to `resources/lang/`. An absolute path is used directly and a relative path is resolved against the application root. See [application configuration](../../../../config/app.py).

## Choose a catalog layout

| Source | Purpose | Example |
| --- | --- | --- |
| `resources/lang/es.json` | Literal keys and locale-wide overrides. | `{"Welcome": "Bienvenido"}` yields the key `Welcome`. |
| `resources/lang/es/cart.json` | Related messages grouped by filename. | `{"summary": {"title": "Carrito"}}` yields `cart.summary.title`. |

The loader reads matching `*.json` files immediately inside the locale directory in sorted filename order. It flattens nested objects into dotted keys, then merges the root locale file last. A root entry wins when its flattened key collides with a grouped key. The loader flattens nested objects in either file layout and converts non-string leaves with Python's `str()`. Store translation lines as JSON strings to control the exact text.

`availableLocales()` reports a sorted tuple of locale codes with a root file or an eligible grouped file. Discovery checks resource names and locations. To verify that a locale is usable, load it and check your required keys. Codes accept ASCII letters and digits in groups separated by `-` or `_`; the original spelling is retained. A missing language directory produces an empty discovery result, and a locale with no sources loads as `{}`.

The translator checks the requested locale and then the configured fallback if a key is absent. For example, a missing key in `es-CO` can reach `en` when `en` is configured as fallback. It tries `es` only if configured explicitly as the fallback. See [translation lookup](translating-content.md).

## Share public messages

Use `Lang.catalog(("ui",), locale="es")` for a public copy of the selected groups. The result contains the requested locale, a sorted list of languages with at least one selected file, and flat `messages`. If you omit `locale`, the translator uses its active language. The selected language takes priority over the configured fallback. Placeholders and plural forms stay intact.

Each name selects one file such as `es/ui.json`. Match the group name exactly and use the lowercase `.json` extension on every platform. Root files such as `es.json`, other groups such as `es/ui.private.json`, and missing-key callbacks cannot contribute lines, even when a key matches. Public files must be regular files without symbolic links or hard links. Use JSON strings for every leaf. The loader rejects duplicate JSON keys, collisions between nested and dotted keys and the reserved segments `__proto__`, `prototype` and `constructor`.

Keep the group list under server control. Every line in a selected file can reach the browser. The repository caches the most recent group selection separately from its merged maps and applies the same language capacity. Languages without selected files use the fallback without occupying a public cache slot. `Lang.reload()`, `Lang.forget(locale)` and `Lang.flush()` invalidate public data too. Pass `refresh=True` in local development to check for added, removed or modified files. A detected change also invalidates the merged server map for that language. See [Inertia pages](../../../inertia/docs/en/README.md#share-translations).

## Publish changes and refresh a catalog

The repository loads a locale on its first lookup and keeps the flattened map in memory. File edits take effect after the entry is evicted or invalidated. In a booted app, use `Lang.reload("es")` to invalidate one locale or `Lang.reload()` or `Lang.flush()` to invalidate all entries. These calls discard entries. The next lookup performs the actual read and validation. In a multi-worker deployment, refresh or restart each worker that may hold an old map. Use a lookup for a known key and inspect the result if you want to check deployment or warm a locale at startup.

The following example uses two root catalogs and one grouped file. It verifies fallback, source precedence, and lazy refresh.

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

## Cache limits and custom sources

The default `TranslationRepository(loader, *, max_locales=256, negative_ttl=30)` stores up to 256 locale maps per repository. An insertion at capacity evicts the least recently used entry. A successful `get()` refreshes that locale's recency. `has()` checks the cache without loading or updating recency. `loadedLocales()` reports unexpired entries from least to most recently used.

Each empty map occupies a slot and expires after `negative_ttl` seconds. This covers both absent resources and catalogs with no flattened keys, so adding a first key can become visible on a later read without a restart. A zero TTL makes the next access retry the loader. Nonempty maps have no time-based expiry. `forget(locale)` returns whether it removed an entry. `flush()` clears the maps and their expiration records.

The repository holds a reentrant lock during cache operations and synchronous loader calls. Cold reads through the same repository serialize, including reads for different locales. `get()` returns the cached dictionary itself. Treat it as read-only or copy it before editing. A custom repository can provide a different cache policy. Implement `ITranslationLoader` and construct `Translator` directly to use a different catalog source. See the [API reference](api-reference.md).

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

## Diagnose loading errors

| Exception | When to expect it |
| --- | --- |
| `InvalidLocaleException` | A locale code fails syntax validation before the file loader reads it. |
| `TranslationSyntaxException` | A catalog contains invalid UTF-8, invalid JSON, or a non-object root. |
| `TranslationFileNotFoundException` | A selected source disappears before or during the read, or a grouped match is not a file. |
| `TranslationException` | A selected path resolves outside the configured language directory. Discovery omits external paths. Links within the language directory remain supported. |

Loading errors propagate to the caller. Fallback handles absent translation keys and empty locale maps. Other filesystem errors, such as a denied file read, can also propagate.

[Module index](README.md) · [Español](../es/catalogs.md) · [Loader tests](../../../../tests/localization/test_loader.py) · [Cache tests](../../../../tests/localization/test_cache_limits.py)
