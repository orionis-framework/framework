# Cifrado de aplicaciones

Usa `orionis.encrypter` cuando la aplicación deba recuperar un texto almacenado. Cada instancia de `Encrypter` usa una clave y un algoritmo configurados. Cada cifrado genera un nonce nuevo y guarda la etiqueta de autenticación en el token.

## Por dónde empezar

| Objetivo | Guía |
| --- | --- |
| Proteger y recuperar un valor, almacenar tokens o gestionar errores de descifrado | [Cifrar valores](encrypting-values.md) |
| Configurar `APP_KEY` y `APP_CIPHER`, iniciar el proveedor o rotar una clave | [Configuración](configuration.md) |
| Consultar una importación, firma, constante o excepción | [Referencia de API](api-reference.md) |

## Componentes y requisitos

- `Encrypter` implementa `IEncrypter` con los métodos síncronos `encrypt()` y `decrypt()`.
- La configuración de la aplicación normaliza la clave a bytes. La construcción directa lee la clave normalizada y el nombre canónico del algoritmo.
- `EncrypterProvider` registra un singleton y fija `Crypt` durante el arranque asíncrono para que los métodos de la fachada puedan llamarse de forma síncrona.

Orionis requiere Python 3.14 o posterior e instala `cryptography` y `msgspec` como dependencias base. Consulta el [manifiesto de dependencias](../../../../pyproject.toml) para ver las versiones admitidas en este checkout.

Consulta el [arranque de la aplicación](../../../foundation/docs/es/README.md) y el [hashing de contraseñas](../../../hashing/docs/es/README.md).

[Portada en español](../README.es.md) · [Índice bilingüe](../README.md) · [English](../en/README.md) · [llms.txt](../llms.txt)
