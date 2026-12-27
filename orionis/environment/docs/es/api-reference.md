# Referencia de API del entorno

[Índice del manual](README.md) · [English](../en/api-reference.md)

## Importaciones

| Nombre | Módulo |
| --- | --- |
| `Env`, `env` | [`orionis.environment`](../../__init__.py) |
| `IEnv` | [`orionis.environment.contracts.env`](../../contracts/env.py) |
| `DotEnv` | [`orionis.environment.core.dot_env`](../../core/dot_env.py) |
| `EnvironmentCaster` | [`orionis.environment.dynamic.caster`](../../dynamic/caster.py) |
| `IEnvironmentCaster` | [`orionis.environment.contracts.caster`](../../contracts/caster.py) |
| `EnvironmentValueType` | [`orionis.environment.enums`](../../enums/__init__.py) |
| `ValidateKeyName`, `ValidateTypes` | [`orionis.environment.validators`](../../validators/__init__.py) |
| `SecureKeyGenerator` | [`orionis.environment.key.key_generator`](../../key/key_generator.py) |
| `Cipher` | [`orionis.foundation.config.app.enums`](../../../foundation/config/app/enums/__init__.py) |

La raíz del paquete exporta `Env` y `env`. Las demás interfaces se importan desde sus módulos o subpaquetes.

## Env y env

```text
env(key: str, default: object | None = None) -> Any
Env.get(key: str, default: object | None = None) -> Any
Env.set(key: str, value: object, type_hint: str | EnvironmentValueType | None = None, *, only_os: bool = False) -> bool
Env.unset(key: str, *, only_os: bool = False) -> bool
Env.all() -> dict[str, Any]
Env.reload() -> bool
```

`Env` implementa `IEnv` con métodos de clase síncronos. `env()` delega en `Env.get()`.

Usa `Env.get()` directamente en los archivos de configuración editables. El tipo
de retorno es `Any` porque el valor almacenado determina el tipo en tiempo de
ejecución. El valor predeterminado solo se usa si falta la clave. Conserva la
anotación del campo y deja que la clase de configuración valide el valor leído.

| Operación | Resultado y alcance |
| --- | --- |
| `get()`, `env()` | Devuelven el valor interpretado del proceso actual o el valor predeterminado exacto si la clave está ausente. Un valor presente vacío o nulo puede interpretarse como `None`. |
| `set()` | Serializa el valor y devuelve `True` después de asignarlo. Por defecto actualiza el archivo seleccionado, su caché y el proceso. |
| `unset()` | Retira el valor y devuelve `True`, incluso si ya estaba ausente. |
| `all()` | Devuelve un diccionario nuevo con las entradas interpretadas de la instantánea del archivo. |
| `reload()` | Vuelve a leer el archivo seleccionado, actualiza la instantánea y devuelve `True` al completarse. Los fallos de recarga envueltos por `DotEnv` se propagan como `RuntimeError`. La fachada devuelve `False` si recibe directamente un `OSError` o `ValueError`, por ejemplo cuando el archivo es inaccesible en la primera inicialización. |

Pasa `only_os=True` para limitar `set()` o `unset()` al proceso actual después de la inicialización. La primera llamada a la fachada todavía puede cargar o crear el archivo. Consulta [Operaciones con dotenv](operations-and-reference.md) y la [implementación de la fachada](../../facade.py).

## DotEnv y selección de archivo

```text
DotEnv(path: str | None = None)
```

Usa el constructor directo para elegir una ruta explícita antes de la primera inicialización correcta del proceso. El valor predeterminado resuelve `.env` desde el directorio de trabajo en ese momento. Las llamadas posteriores a la fachada y al constructor comparten la instancia. `DotEnv` tiene los métodos de instancia `get()`, `set()`, `unset()`, `all()` y `reload()` con los mismos parámetros de la fachada. Su `reload()` devuelve `True` o lanza `RuntimeError`.

## Conversión tipada y validadores

```text
EnvironmentCaster(raw: object)
get() -> object
to(type_hint: str | EnvironmentValueType) -> str
parseTyped(value_str: str) -> object
supportedTypes() -> frozenset[str]
```

`IEnvironmentCaster` declara `get()` y `to()`. El constructor reconoce prefijos de tipo en cadenas. `get()` interpreta el tipo seleccionado o devuelve el valor sin tipo. `to()` selecciona una conversión en esa instancia y devuelve una cadena con prefijo. Pasa a `to()` un nombre de tipo en minúsculas o un miembro del enum. Usa `parseTyped()` con una cadena completa que incluya un prefijo reconocido.

`EnvironmentValueType` y `supportedTypes()` describen `base64`, `path`, `str`, `int`, `float`, `bool`, `list`, `dict`, `tuple` y `set`. Consulta [Configuración tipada](typed-configuration.md) para ver las reglas de inferencia y conversión y los ejemplos.

```text
ValidateKeyName(key: str) -> str
ValidateTypes(*, value: str | float | bool | list | dict | tuple | set, type_hint: str | EnvironmentValueType | None = None) -> str
```

`ValidateKeyName()` devuelve un nombre que coincide con `[A-Z][A-Z0-9_]*`. `ValidateTypes()` devuelve el tipo canónico cuando se indica uno o el nombre del tipo base admitido cuando debe inferirlo. El validador también acepta valores `int` en tiempo de ejecución.

## Generación de claves

```text
SecureKeyGenerator.generate(cipher: str | Cipher = Cipher.AES_256_GCM) -> str
```

`generate()` devuelve una clave aleatoria con prefijo `base64:` para el algoritmo solicitado. AES-128 usa 16 bytes y AES-256 usa 32 bytes. El generador acepta cadenas exactas o miembros de `Cipher`, incluidos los identificadores CBC antiguos. El cifrado de aplicación admite algoritmos GCM autenticados. La generación ocurre en memoria. Consulta la [manual de cifrado](../../../encrypter/docs/es/README.md) para aprovisionar o reemplazar `APP_KEY`.

## Errores

| Excepción | Causa habitual |
| --- | --- |
| `TypeError` | Clave pública de otro tipo, clase de valor incompatible con un tipo explícito en `Env.set()` o contenido incompatible con su prefijo. |
| `ValueError` | Nombre de clave inválido, conversión tipada fallida, Base64 inválido o valor que no se puede publicar en el entorno del proceso. |
| `RuntimeError` | Tipo desconocido en `Env.set()` o fallo envuelto por `DotEnv` durante la inicialización o la recarga. |
| `OSError` | Fallo de acceso al archivo o de persistencia. |

Usa los tipos de excepción para manejar fallos. El valor predeterminado de `get()` solo cubre la ausencia. Algunas excepciones conservan su causa para diagnóstico. Mantén las credenciales, las instantáneas completas del entorno y los valores sensibles fuera de los registros.
