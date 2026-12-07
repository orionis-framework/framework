# Hashing de contraseñas

Guarda el valor codificado que devuelve `make()` y verifica las credenciales con `check()`. Después de una comprobación correcta, usa `needsRehash()` para decidir si debes generar un reemplazo y persistirlo desde la aplicación.

## Por dónde empezar

| Objetivo | Guía |
| --- | --- |
| Generar y comprobar un hash, actualizar costes o gestionar registros de distintos algoritmos | [Almacenamiento de contraseñas](password-storage.md) |
| Configurar el driver, entender la capacidad de ejecución o usar un ejecutor propio | [Configuración](configuration.md) |
| Consultar una importación, firma, valor de retorno o excepción | [Referencia de API](api-reference.md) |

## Componentes y requisitos

- `HashManager` implementa `IHashManager` y delega en el driver configurado. El proveedor central registra un singleton y fija la fachada `Hash` durante el arranque asíncrono.
- `Argon2Hasher` y `BcryptHasher` implementan `IHasher`. `make()` y `check()` son asíncronos. La selección del driver y `needsRehash()` son síncronos en el servicio resuelto.
- El ejecutor predeterminado limita el hashing y la verificación de ambos drivers dentro de un mismo proceso. Los parámetros del hash determinan el trabajo de cada operación.

Orionis requiere Python 3.14 o posterior y declara `pwdlib[argon2,bcrypt]` como dependencia base. Consulta el [manifiesto de dependencias](../../../../pyproject.toml). Usa los drivers concretos para trabajo aislado o resuelve la fachada después del arranque de la aplicación.

Manuales relacionados [autenticación](../../../auth/docs/es/README.md) · [cifrado](../../../encrypter/docs/es/README.md).

[Portada en español](../README.es.md) · [Índice bilingüe](../README.md) · [English](../en/README.md) · [llms.txt](../llms.txt)
