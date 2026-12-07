# Request locales and date formatting

The application locale seeds the translator and the date facade during startup. A translation locale selects a catalog, a date locale selects how names such as months are rendered, and an IANA timezone selects the local calendar and clock time for an instant. Choose these values independently when an application serves users in several languages or timezones.

## Application defaults

| Configuration key | Stock environment variable | Default | Use |
| --- | --- | --- | --- |
| `app.locale` | `APP_LOCALE` | `en` | Initial locale of `Lang` and default date locale for `DateTime`. |
| `app.fallback_locale` | `APP_FALLBACK_LOCALE` | `en` | Secondary translation catalog when a key is missing. |
| `app.language_path` | `APP_LANGUAGE_PATH` | `resources/lang/` | Catalog directory. The manager resolves a relative path against the application root. |
| `app.timezone` | `APP_TIMEZONE` | `UTC` | Default IANA timezone used by `DateTime`. |

Set shared defaults in `config/app.py` or in bootstrap with `app.withConfigApp(...)`. The stock configuration defaults the fallback to `en`. If the effective fallback setting is absent or empty when the manager constructs the translator, the manager uses its initial active locale as the fallback.

The translation loader and translator accept ASCII letters and digits grouped with `-` or `_`. They preserve the locale code as supplied. `es-CO`, `es_CO`, and `es` identify separate catalogs. When a key is missing, only the configured fallback catalog is consulted. To use a base language such as `es`, select it explicitly or configure it as the fallback. When setting `app.locale`, choose a locale that Pendulum also supports, since bootstrap configures date handling with the same value. For a regional catalog without a corresponding date locale, keep a supported application default and use explicit catalog and date locales at the call site. See the [stock app configuration](../../../../config/app.py) and [catalog guide](catalogs.md).

## Choose a locale for one request

Orionis leaves locale selection to the application. Resolve a saved preference, a route parameter, or an `Accept-Language` header to a supported code before passing it to `Lang.get()`, `Lang.has()`, or `Lang.choice()`. `Lang.availableLocales()` lists discovered catalogs. The application can further restrict which codes it offers.

In a booted application with the stock English and Spanish catalogs, pass the chosen value to the renderer as part of the context.

```python
from orionis.support.facades import Lang


def checkout_context(preferred_locale: str) -> dict[str, str]:
    request_locale = preferred_locale if preferred_locale in {"en", "es"} else "en"
    return {
        "request_locale": request_locale,
        "page_title": Lang.get("Welcome", locale=request_locale),
    }


assert checkout_context("es")["page_title"] == "Bienvenido"
assert checkout_context("unknown")["request_locale"] == "en"
```

In Jinja, use the chosen locale for the HTML language and for each translation. The `locale()` global reads the shared translator's current locale, and `locales()` exposes catalog discovery.

```jinja
<html lang="{{ request_locale }}">
  <title>{{ page_title }}</title>
  <h1>{{ trans("Welcome", locale=request_locale) }}</h1>
</html>
```

`LocalizationProvider` pins the same translator that callers receive through `ITranslator`. `Lang.setLocale()` changes its shared active locale for subsequent callers. It leaves the configured fallback, application configuration and date defaults independent. Keep per-request choices explicit so concurrent requests can use different catalogs. Reloading translations invalidates catalog entries. To apply a new configured locale, fallback or language path to the shared translator, initialize the application with the new settings. See [translating content](translating-content.md) and [template globals](../../../view/docs/en/template-language.md).

## Format dates for a user

Import `DateTime` from `orionis.support.facades`. `DateTime.now()` and the Jinja globals `now()` and `today()` use the application timezone. `DateTime.formatLocal(value, format_string)` uses the application timezone and locale. For an individual user, select `tz=` in `DateTime.parse()` or `DateTime.fromDatetime()` and call `.format(..., locale=...)` on the resulting Pendulum datetime. `DateTime.fromFormat()` and `DateTime.diffForHumans()` also accept an explicit date locale.

An input with a UTC offset represents an instant that Orionis converts to the selected timezone. A datetime without an offset represents wall-clock time in the selected timezone. Preserve an incoming offset when displaying or parsing an existing instant, since conversion can shift the calendar date.

```python
from orionis.support.facades import DateTime

zone = "America/Bogota"
pattern = "D MMMM YYYY HH:mm"
local = DateTime.parse("2025-01-15T02:30:00+00:00", tz=zone)
label = local.format(pattern, locale="es")

assert label == "14 enero 2025 21:30"
assert DateTime.fromFormat(label, pattern, tz=zone, locale="es") == local
```

Changing `app.timezone` through the runtime configuration updates the date facade's default timezone. A request-specific `locale=` passed to translation or date formatting is confined to that call. See the [application configuration guide](../../../foundation/docs/en/configuration.md), the [DateTime implementation](../../../support/facades/datetime.py), and the [framework's date tests](../../../../tests/support/facades/test_datetime.py).

[Module index](README.md) · [Localization API](api-reference.md) · [Español](../es/locales-and-dates.md)
