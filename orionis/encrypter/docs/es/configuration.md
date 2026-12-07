# Clave y algoritmo de cifrado de la aplicación

## Configurar la aplicación

La plantilla `config/app.py` incorpora estos valores a la configuración validada de Foundation.

| Ajuste | Variable de entorno | Valores admitidos y predeterminado |
| --- | --- | --- |
| `app.cipher` | `APP_CIPHER` | `AES-128-GCM` o `AES-256-GCM`. El valor predeterminado es `AES-256-GCM`. |
| `app.key` | `APP_KEY` | Un secreto que, tras normalizarse, ocupa exactamente 16 bytes para AES-128-GCM o 32 bytes para AES-256-GCM. Si la clave resuelta es `None`, Foundation genera y persiste una clave. |

Usa una clave aleatoria con la representación `base64:` que produce Orionis. Foundation también admite texto no vacío, que codifica en UTF-8, y objetos `bytes` inmutables en la configuración programática. La validación comprueba la longitud en bytes tras normalizar la clave. El Base64 incorrecto o una longitud inválida provocan `ValueError`. Pasar de forma explícita una clave vacía o un tipo incompatible a la entidad de configuración provoca `TypeError`. El lector de variables de entorno trata una cadena vacía como ausente.

Foundation admite miembros del enum `Cipher` y sus nombres o valores equivalentes. Al normalizar cadenas elimina los espacios de los extremos e ignora la distinción entre mayúsculas y minúsculas. `Encrypter(app)` espera la cadena canónica del algoritmo y los bytes ya normalizados que devuelve `app.config()`. La configuración de aplicación rechaza los valores CBC antiguos antes de generar o persistir una clave. [Configuración de plantilla](../../../../config/app.py) · [Entidad de configuración](../../../foundation/config/app/entities/app.py) · [Referencia de API](api-reference.md)

## Generar y guardar una clave

Desde la raíz de un proyecto con el lanzador del repositorio, ejecuta el comando incorporado. La CLI instalada ejecuta la misma operación con `orionis key:generate`.

```shell
python -B reactor key:generate
```

El arranque de la aplicación puede generar la clave primero al resolver `app.key` como `None`. En ese caso, el comando informa que `APP_KEY` ya está configurada. El comando conserva una clave existente y finaliza con estado 0. La opción `--force` está desactivada por defecto y reemplaza la clave guardada cuando se indica. El comando genera una clave para el algoritmo configurado, escribe `APP_KEY` mediante `Env.set()` en el archivo dotenv de la aplicación y en el entorno del proceso actual, y devuelve el estado 1 si falla el guardado. [Código del comando](../../../console/commands/support/key_generate.py)

Si el proceso de aprovisionamiento gestiona el almacenamiento de secretos por separado, genera el valor en memoria con `SecureKeyGenerator.generate(cipher)`. Este ejemplo comprueba los dos tamaños de clave admitidos sin mostrar los valores generados.

```python
from base64 import b64decode

from orionis.environment.key.key_generator import SecureKeyGenerator


for cipher, size in (("AES-128-GCM", 16), ("AES-256-GCM", 32)):
    encoded_key = SecureKeyGenerator.generate(cipher)
    assert encoded_key.startswith("base64:")
    assert len(b64decode(encoded_key.removeprefix("base64:"), validate=True)) == size
```

Aprovisiona una clave y un algoritmo estables antes de iniciar los procesos que deben poder leer los mismos tokens. Guarda la clave en el gestor de secretos del despliegue y protege cualquier archivo dotenv o caché de arranque compilado que la contenga. [Generador de claves](../../../environment/key/key_generator.py) · [Caché de arranque](../../../foundation/docs/es/paths-and-caching.md)

## Activar un cambio de configuración

`Application.create()` carga la configuración y registra el proveedor del núcleo. El hook asíncrono de arranque fija `Crypt` al singleton de `IEncrypter`. Una aplicación sin servidor ni CLI puede completar ese arranque con `await app.boot()`. Una vez fijada la fachada, llama a `Crypt.encrypt()` y `Crypt.decrypt()` de forma síncrona. Consulta [Proteger y recuperar valores de aplicación](encrypting-values.md).

El singleton lee el algoritmo y la clave una sola vez al construir su objeto AES-GCM. Para adoptar una clave u otro algoritmo, despliega la configuración actualizada y reinicia los procesos afectados. Si la caché de arranque compilada está habilitada, incluye las fuentes de configuración modificadas en el plan de invalidación y vuelve a generar la caché cuando corresponda. Un singleton ya iniciado conserva la clave con la que arrancó aunque se actualice `APP_KEY` o la configuración en memoria. [Proveedor de cifrado](../../provider.py)

## Rotar la clave o migrar registros CBC

Cada instancia del servicio usa una sola clave y un solo algoritmo. El token guarda el nombre del algoritmo. La aplicación debe asociar cada registro con la versión de clave correspondiente. Antes de cambiar la clave o el algoritmo, identifica los registros cifrados y las copias de seguridad que todavía requieren la configuración anterior, conserva el secreto antiguo de forma segura y elige una migración o una estrategia de lectura por versión. En una migración, descifra con la configuración original, vuelve a cifrar con la configuración de destino y registra qué versión produjo cada token almacenado para poder reanudar el proceso. Coordina la migración con las aplicaciones que leen esos tokens.

El cifrado de aplicación actual acepta únicamente GCM. Para datos CBC anteriores, recupera registros confiables con la versión anterior del framework y su clave original en un proceso controlado sin exposición pública, verifica los registros con una fuente confiable independiente cuando sea posible y vuelve a cifrarlos con GCM. CBC carece de etiqueta de autenticación, por lo que descifrar correctamente un registro antiguo no acredita su integridad.

[Índice del módulo](README.md) · [English](../en/configuration.md)
