# Referencia de API de cifrado

[Índice del manual](README.md) · [English](../en/api-reference.md)

## Importaciones

| Interfaz | Módulo |
| --- | --- |
| `Encrypter` | [`orionis.encrypter`](../../__init__.py) |
| `IEncrypter` | [`orionis.encrypter.contracts`](../../contracts/__init__.py) |
| `Crypt` | [`orionis.support.facades`](../../../support/facades/__init__.py) |
| `EncrypterProvider` | [`orionis.encrypter.provider`](../../provider.py) |
| `Cipher` | [`orionis.foundation.config.app.enums`](../../../foundation/config/app/enums/__init__.py) |

## Encrypter e IEncrypter

```text
Encrypter(app: IApplication)
encrypt(plaintext: str) -> str
decrypt(payload: str) -> str
```

El constructor lee `app.config("app.key")` y `app.config("app.cipher")`. Pasa una aplicación que entregue la clave normalizada en bytes y el nombre canónico del algoritmo. La clave mide 16 bytes para `AES-128-GCM` y 32 bytes para `AES-256-GCM`. La guía de [configuración](configuration.md) detalla las representaciones de clave que admite el arranque de la aplicación.

`IEncrypter` declara ambas operaciones con las mismas firmas. Los dos métodos se ejecutan de forma síncrona. `encrypt()` cifra texto UTF-8 no vacío y devuelve un token Base64. `decrypt()` devuelve el texto UTF-8 autenticado. Consulta [Cifrar valores](encrypting-values.md) para ver el formato y los ejemplos.

| Constante de clase | Valor |
| --- | --- |
| `SUPPORTED_CIPHERS` | `frozenset({"AES-128-GCM", "AES-256-GCM"})` |
| `AES_128_KEY_SIZE` | 16 bytes |
| `AES_256_KEY_SIZE` | 32 bytes |
| `GCM_IV_SIZE` | 12 bytes |
| `GCM_TAG_SIZE` | 16 bytes |
| `CBC_IV_SIZE`, `PKCS7_BLOCK_SIZE` | 16 bytes cada una, conservadas para describir datos antiguos |

La instancia construye el cifrador AES-GCM con la clave recibida. Crea una instancia nueva para cambiar de clave o algoritmo. `Cipher` conserva valores CBC antiguos por compatibilidad. El cifrador acepta los dos valores de `SUPPORTED_CIPHERS`.

## Fachada Crypt y proveedor

```text
async Crypt.resolve(*args: object, **kwargs: object) -> IEncrypter
Crypt.encrypt(plaintext: str) -> str
Crypt.decrypt(payload: str) -> str
```

`Crypt.resolve()` espera la resolución del registro de `IEncrypter`. Una vez que el proveedor central fija la fachada, llama directamente a `Crypt.encrypt()` y `Crypt.decrypt()`. Para inyección, anota un parámetro con `IEncrypter` o usa `await app.make(IEncrypter)`. Consulta el [stub de la fachada](../../../support/facades/encrypter.pyi).

El proveedor central `EncrypterProvider` implementa estos hooks de ciclo de vida.

```text
register() -> None
async boot() -> None
```

`register()` registra `Encrypter` como singleton del contrato. `boot()` espera a que se fije la fachada para que las llamadas devuelvan el resultado síncrono directamente.

## Excepciones

| Operación | Condición | Excepción |
| --- | --- | --- |
| Construcción | Clave de un tipo distinto de `bytes`, como `str` o `bytearray` | `TypeError` |
| Construcción | Algoritmo no admitido o longitud incorrecta de la clave | `ValueError` |
| `encrypt()` | Argumento de otro tipo, cadena vacía o texto que no se puede codificar en UTF-8 | `TypeError` para otro tipo, `ValueError` para texto vacío o no codificable |
| `encrypt()` | Fallo durante el cifrado GCM o la creación del token | `RuntimeError("Encryption failed")` |
| `decrypt()` | Argumento de un tipo distinto de cadena | `TypeError` |
| `decrypt()` | Cadena vacía, Base64 o JSON malformado, campos ausentes o de tipo incorrecto, algoritmo distinto o longitud incorrecta del nonce | `ValueError` |
| `decrypt()` | Etiqueta nula, vacía o de longitud incorrecta tras decodificar, autenticación fallida o UTF-8 inválido tras autenticar | `RuntimeError("Decryption failed")` |

Las excepciones que envuelven un fallo conservan la causa en `__cause__`. En las respuestas de la aplicación, usa un mensaje que evite revelar el token o los detalles del fallo. Código y pruebas [implementación](../../encrypter.py), [contrato](../../contracts/encrypter.py) y [validación de tokens](../../../../tests/encrypter/test_payload_validation.py).
