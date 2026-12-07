# Idioma de la solicitud y formato de fechas

La configuración de idioma de la aplicación establece los valores iniciales del traductor y de la fachada de fechas durante el arranque. El idioma de traducción elige un catálogo, el idioma de fechas determina cómo se muestran nombres como los meses y la zona horaria IANA determina la fecha y la hora locales de un instante. Elige estos valores por separado cuando la aplicación atienda a usuarios de distintos idiomas o zonas horarias.

## Valores predeterminados de la aplicación

| Clave de configuración | Variable de entorno incluida | Valor inicial | Uso |
| --- | --- | --- | --- |
| `app.locale` | `APP_LOCALE` | `en` | Idioma inicial de `Lang` e idioma predeterminado de fechas en `DateTime`. |
| `app.fallback_locale` | `APP_FALLBACK_LOCALE` | `en` | Catálogo secundario al que se recurre cuando falta una clave. |
| `app.language_path` | `APP_LANGUAGE_PATH` | `resources/lang/` | Directorio de catálogos. El gestor resuelve una ruta relativa desde la raíz de la aplicación. |
| `app.timezone` | `APP_TIMEZONE` | `UTC` | Zona horaria IANA predeterminada de `DateTime`. |

Define los valores compartidos en `config/app.py` o en el arranque con `app.withConfigApp(...)`. La configuración incluida usa `en` como respaldo. Si el valor efectivo de respaldo está ausente o vacío al construir el traductor, el gestor usa el idioma activo inicial como respaldo.

El cargador de catálogos y el traductor aceptan letras y dígitos ASCII en grupos separados por `-` o `_`. Conservan el código tal como se recibe. `es-CO`, `es_CO` y `es` identifican catálogos distintos. Si falta una clave, solo se consulta el catálogo de respaldo configurado. Para usar un idioma base como `es`, selecciónalo explícitamente o configúralo como respaldo. Al configurar `app.locale`, elige un idioma que Pendulum también admita, porque el arranque usa el mismo valor para las fechas. Para un catálogo regional sin un idioma de fechas equivalente, mantén un valor predeterminado admitido y pasa el idioma de catálogo y el de fechas explícitamente en cada llamada. Consulta la [configuración incluida](../../../../config/app.py) y la [guía de catálogos](catalogs.md).

## Elegir el idioma de una solicitud

Orionis delega la elección del idioma en la aplicación. Convierte una preferencia guardada, un parámetro de ruta o una cabecera `Accept-Language` en un código admitido antes de pasarlo a `Lang.get()`, `Lang.has()` o `Lang.choice()`. `Lang.availableLocales()` enumera los catálogos encontrados. La aplicación puede ofrecer un subconjunto de esos códigos.

En una aplicación iniciada con los catálogos incluidos en inglés y español, pasa el valor elegido al renderizador en el contexto.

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

En Jinja, usa el idioma elegido para identificar el idioma del HTML y para cada traducción. El global `locale()` lee el idioma actual del traductor compartido y `locales()` enumera los catálogos encontrados.

```jinja
<html lang="{{ request_locale }}">
  <title>{{ page_title }}</title>
  <h1>{{ trans("Welcome", locale=request_locale) }}</h1>
</html>
```

`LocalizationProvider` vincula a la fachada el mismo traductor que la aplicación obtiene mediante `ITranslator`. `Lang.setLocale()` modifica su idioma activo compartido para las llamadas siguientes. El idioma de respaldo, la configuración de la aplicación y los valores de fechas se administran por separado. Pasa el idioma explícitamente para que solicitudes concurrentes puedan usar catálogos distintos. Recargar traducciones invalida las entradas de catálogo. Para aplicar un nuevo idioma, idioma de respaldo o directorio al traductor compartido, inicializa la aplicación con la nueva configuración. Consulta la [guía de traducción](translating-content.md) y los [globales de plantilla](../../../view/docs/es/template-language.md).

## Dar formato a fechas para un usuario

Importa `DateTime` desde `orionis.support.facades`. `DateTime.now()` y los globales `now()` y `today()` de Jinja usan la zona horaria de la aplicación. `DateTime.formatLocal(value, format_string)` usa la zona horaria y el idioma de la aplicación. Para un usuario en particular, pasa `tz=` a `DateTime.parse()` o a `DateTime.fromDatetime()` y llama a `.format(..., locale=...)` sobre la fecha de Pendulum obtenida. `DateTime.fromFormat()` y `DateTime.diffForHumans()` también admiten un idioma de fechas explícito.

Un valor con desplazamiento UTC representa un instante que Orionis convierte a la zona horaria elegida. Una fecha y hora sin desplazamiento representa la hora local en esa zona. Conserva el desplazamiento al mostrar o analizar un instante existente, ya que la conversión puede cambiar la fecha del calendario.

```python
from orionis.support.facades import DateTime

zone = "America/Bogota"
pattern = "D MMMM YYYY HH:mm"
local = DateTime.parse("2025-01-15T02:30:00+00:00", tz=zone)
label = local.format(pattern, locale="es")

assert label == "14 enero 2025 21:30"
assert DateTime.fromFormat(label, pattern, tz=zone, locale="es") == local
```

Cambiar `app.timezone` mediante la configuración en tiempo de ejecución actualiza la zona horaria predeterminada de la fachada de fechas. El argumento `locale=` que pases a la traducción o al formato de fechas afecta a esa llamada. Consulta la [guía de configuración](../../../foundation/docs/es/configuration.md), la [implementación de DateTime](../../../support/facades/datetime.py) y las [pruebas de fechas](../../../../tests/support/facades/test_datetime.py).

[Índice del módulo](README.md) · [API de localización](api-reference.md) · [English](../en/locales-and-dates.md)
