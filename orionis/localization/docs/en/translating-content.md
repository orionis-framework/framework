# Translate application content

Use `Lang` in a booted Orionis application or inject `ITranslator` from `orionis.localization.contracts` into a controller or service. The localization provider binds a shared translator and pins the facade during boot. Translation, existence checks, and plural selection are synchronous. To construct a translator outside application boot, supply a loader and repository as in the standalone example below.

## Look up messages

Use a stable key such as `cart.items` for grouped messages, or a literal key such as `Welcome` for interface text. The next example expects the English and Spanish catalogs shipped with Orionis.

```python
from orionis.support.facades import Lang

assert Lang.get("Welcome", locale="es") == "Bienvenido"
assert Lang.has("Welcome", locale="es", fallback=False)
```

`get(key, locale=None, **replace)` checks the requested locale or the shared active locale first. It then checks the configured fallback if it differs from the target. The translator uses a key's stored value even when it is the empty string. When both catalogs lack the key, `get()` uses the string returned by the optional missing-key handler, or the original key. Interpolation applies to the resulting string in every case.

Use `has(key, locale=..., fallback=False)` to test whether the target catalog contains a key. The default `fallback=True` also checks the configured fallback. `has()` checks catalog membership and leaves the missing-key handler untouched.

Pass `locale=` for request-specific choices. Keep `setLocale()` and missing-key handler registration at application lifecycle boundaries because they mutate the shared translator. See [Locales and dates](locales-and-dates.md) for selection and [Catalogs and caching](catalogs.md) for loading resources and publishing updates.

## Replace placeholders and report missing keys

Use named keyword arguments to fill placeholders. A value for `name` is converted with `str()` and replaces `:name` as supplied, `:Name` with `str.capitalize()`, and `:NAME` with `str.upper()`. Longer matching names take precedence, unspecified placeholders stay as written, and inserted text is never expanded as another placeholder.

Placeholder names consist of letters, digits and underscores. With only `name` defined, `:name_full, :name!` becomes `:name_full, Ada!` for `name="Ada"`. The same rule applies to plural forms.

Register `missing(handler)` on a translator to receive the key and the requested locale after catalog lookup. Return a string to supply a line or `None` to let the key pass through. Remove the handler with `missing(None)`. Keep application handlers quick and avoid calling translation recursively from them.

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

## Select a plural form

Use `choice(key, count, locale=..., **replace)` with an integer quantity. The translator splits the resolved line at `|` and tries explicit conditions in written order. A leading `{0}` matches exactly, `[2,5]` includes both endpoints, and a `*` range endpoint is open. Place the catch-all `{*}` after specific selectors. If no condition matches, the translator strips selector prefixes and uses the first segment for a count of `1` or for a single segment. Other counts use the second segment. Write explicit selectors when a catalog needs more than two positional forms.

The selected segment is trimmed and receives the automatic `:count` replacement. Selectors compare the original quantity, so validate non-integer input before calling `choice()`. The example supplies literal plural lines. Use the same format for the value behind a catalog key such as `cart.items`.

```python
from orionis.support.facades import Lang

line = "{0} No items|{1} One item|[2,5] :count items|{*} Many items"
assert Lang.choice(line, 0, locale="en") == "No items"
assert Lang.choice(line, 4, locale="en") == "4 items"
assert Lang.choice(line, 12, locale="en") == "Many items"
assert Lang.choice("One item|:count items", 3, locale="en") == "3 items"
```

## Translate in Jinja templates

The view provider registers `trans` and its alias `__` for `get()`, plus `choice` for plurals. Pass a validated `request_locale` to the template and use it explicitly with these helpers. The example expects the shipped Spanish translation for `Welcome`, and accepts `display_name` and `quantity` from the render context.

```jinja
<form aria-label="{{ __('Welcome', locale=request_locale) }}">
  <p>{{ trans("Hello :name", locale=request_locale, name=display_name) }}</p>
  <p>{{ choice("One item|:count items", quantity, locale=request_locale) }}</p>
</form>
```

The translator returns plain strings. Jinja's HTML autoescape applies to the whole result when `view.autoescape` is enabled, as it is by default. Keep autoescape enabled for translated text with user-provided replacements. Template helpers such as `locale()` report the active translator locale. See [View templates](../../../view/docs/en/README.md) and [Locales and dates](locales-and-dates.md).

See the [API reference](api-reference.md), the [translator](../../translator.py), and the [template globals](../../../view/globals/lang.py). Tests cover [literal interpolation](../../../../tests/localization/test_translation_regressions.py), [translation rules](../../../../tests/localization/test_translator.py), and [facade and template integration](../../../../tests/localization/test_integration.py).

[Module index](README.md) · [Español](../es/translating-content.md)
