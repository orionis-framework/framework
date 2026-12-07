# Cifrar y recuperar texto

Usa `Encrypter` para proteger texto que debas recuperar más adelante. Para almacenar contraseñas, usa el [servicio de hashing](../../../hashing/docs/es/README.md). Consulta la [configuración y el ciclo de vida de la clave](configuration.md) antes de almacenar tokens que deban seguir siendo legibles después de un despliegue.

## Probar el cifrado y el rechazo de modificaciones

Los métodos públicos reciben cadenas no vacías. Una prueba independiente puede pasar un doble de configuración con la clave normalizada como `bytes` y el algoritmo como cadena. El ejemplo genera claves efímeras para ambas variantes de AES-GCM. Inspecciona un token para cambiar un byte del texto cifrado y verifica que el descifrado falle.

```python
import base64
import json
from secrets import token_bytes
from typing import cast

from cryptography.exceptions import InvalidTag

from orionis.encrypter import Encrypter
from orionis.foundation.contracts.application import IApplication


class ConfigStub:
    def __init__(self, key: bytes, cipher: str) -> None:
        self.settings = {"app.key": key, "app.cipher": cipher}

    def config(self, name: str) -> object:
        return self.settings[name]


for cipher, key_size in (("AES-128-GCM", 16), ("AES-256-GCM", 32)):
    app = cast(IApplication, ConfigStub(token_bytes(key_size), cipher))
    encrypter = Encrypter(app)

    plaintext = "café"
    token = encrypter.encrypt(plaintext)
    assert encrypter.decrypt(token) == plaintext

    envelope = json.loads(base64.b64decode(token, validate=True))
    assert envelope["cipher"] == cipher
    modified = bytearray(base64.b64decode(envelope["value"], validate=True))
    modified[0] ^= 1
    envelope["value"] = base64.b64encode(modified).decode("ascii")
    tampered = base64.b64encode(json.dumps(envelope).encode("utf-8")).decode("ascii")

    try:
        encrypter.decrypt(tampered)
    except RuntimeError as error:
        assert isinstance(error.__cause__, InvalidTag)
    else:
        raise AssertionError("Tampered ciphertext was accepted")
```

## Usar el cifrado en una aplicación iniciada

Importa `Crypt` desde `orionis.support.facades`. El proveedor del núcleo registra `IEncrypter` como singleton y fija la fachada durante el arranque asíncrono. Después del arranque, `Crypt.encrypt()` y `Crypt.decrypt()` se llaman de forma síncrona. En un punto de entrada independiente de la aplicación, completa `await app.boot()` antes de usar esos métodos. `app.create()` registra los proveedores y deja pendientes sus funciones asíncronas de arranque. [Ciclo de vida de la aplicación](../../../foundation/docs/es/README.md)

Resuelve el servicio explícitamente con `await app.make(IEncrypter)` o `await Crypt.resolve()`. Los constructores y manejadores resueltos por el contenedor pueden declarar una dependencia de tipo `IEncrypter`. Llama a `encrypt()` y `decrypt()` de forma síncrona en el servicio resuelto. La función de ejemplo recibe una aplicación que ya completó su arranque.

```python
from orionis.encrypter.contracts import IEncrypter
from orionis.foundation.contracts.application import IApplication
from orionis.support.facades import Crypt


async def encryption_smoke_check(app: IApplication) -> None:
    token = Crypt.encrypt("booking-42")
    assert Crypt.decrypt(token) == "booking-42"

    encrypter = await app.make(IEncrypter)
    assert encrypter is await Crypt.resolve()
    assert encrypter.decrypt(token) == "booking-42"
```

`Stringable` usa la fachada, al igual que el controlador de registro predeterminado para proteger un identificador de usuario. Las funciones globales de las vistas resuelven `IEncrypter` en la aplicación y el estado de MCP recibe el contrato por inyección. [Stringable](../../../support/types/stringable.py) · [Controlador de registro](../../../http/default/controllers/register_controller.py) · [Funciones globales de vistas](../../../view/globals/bcrypt.py) · [Estado de MCP](../../../mcp/state.py)

## Almacenar y manejar los tokens

- Antes de cifrar, serializa los valores estructurados en un formato de texto no vacío, como JSON. El `str` resultante usa Base64 estándar y contiene un sobre JSON con `iv`, `value`, `tag` y `cipher`. Los campos binarios también usan Base64 estándar. Conserva el token completo al almacenarlo o transportarlo. JSON, ambas capas de Base64, el nonce y la etiqueta aumentan su tamaño.
- Cada cifrado genera un nonce nuevo de 12 bytes. El descifrado usa la etiqueta GCM de 16 bytes para autenticar el texto cifrado con la clave seleccionada y el nonce antes de decodificar el texto como UTF-8. El campo `cipher` debe coincidir con la configuración del servicio. Un token GCM compatible puede recuperarse con la clave y el algoritmo originales. Los tokens CBC anteriores se rechazan.
- El sobre carece de caducidad, identificador de clave y contexto asociado a la aplicación. Autoriza al solicitante y aplica las reglas de vigencia, reutilización y separación entre usuarios o cuentas en el límite de la aplicación. Evita registrar claves y texto en claro.
- Las llamadas son síncronas y cargan los valores completos en memoria. El singleton reutiliza un objeto `AESGCM` y cada operación tiene su propio nonce y datos temporales. Para archivos grandes, usa un diseño de cifrado autenticado por flujo. Crea una nueva instancia al cambiar la clave o el algoritmo.

## Gestionar errores

Pasa cadenas a ambos métodos. Los valores vacíos, el texto que no puede codificarse en UTF-8, Base64 o JSON malformados, un algoritmo distinto y un nonce de tamaño incorrecto fallan en la validación. El decodificador Base64 rechaza espacios y saltos de línea en el token y sus campos binarios. En un sobre con estructura válida, una etiqueta nula, vacía o de tamaño incorrecto produce `RuntimeError("Decryption failed")`. Este error también se produce si falla la autenticación GCM o la decodificación UTF-8 tras descifrar. Trata los tokens rechazados como entrada inválida y conserva las causas y trazas para diagnóstico interno. La [referencia de API](api-reference.md) distingue los errores de validación de los fallos criptográficos.

[Índice del módulo](README.md) · [English](../en/encrypting-values.md)
