# Configuración del entorno

`Env` y `env()` permiten leer valores tipados del entorno del proceso desde la configuración de una aplicación. Usa `Env.set()` y `Env.unset()` para actualizar el proceso actual y, por defecto, el archivo dotenv seleccionado.

## Por dónde empezar

| Objetivo | Guía |
| --- | --- |
| Leer valores predeterminados, usar prefijos de tipo o conservar texto que parece un literal | [Configuración tipada](typed-configuration.md) |
| Elegir un archivo dotenv, entender la precedencia o aplicar ediciones externas | [Operaciones con dotenv](operations-and-reference.md) |
| Consultar una importación, firma, valor de retorno o excepción | [Referencia de API](api-reference.md) |

## Componentes y requisitos

- `Env` y `env()` delegan en una instancia compartida de `DotEnv`. Su primera inicialización correcta fija el archivo, normalmente `.env` en el directorio de trabajo.
- `Env.get()` lee los valores actuales del proceso. `Env.all()` interpreta las entradas en caché del archivo seleccionado.
- `EnvironmentCaster` convierte valores tipados. Foundation puede usar `SecureKeyGenerator` para aprovisionar claves de cifrado de la aplicación.

Orionis requiere Python 3.14 o posterior e incluye `python-dotenv`. Consulta el [manifiesto de dependencias](../../../../pyproject.toml) para ver las versiones admitidas. Estas operaciones son síncronas y pueden ejecutarse antes del arranque de la aplicación. Ejecuta los ejemplos de archivo en procesos aislados con un dotenv desechable.

Consulta la [configuración de la aplicación](../../../foundation/docs/es/README.md) y la [manual de cifrado](../../../encrypter/docs/es/README.md).

[Portada en español](../README.es.md) · [Índice bilingüe](../README.md) · [English](../en/README.md) · [llms.txt](../llms.txt)
