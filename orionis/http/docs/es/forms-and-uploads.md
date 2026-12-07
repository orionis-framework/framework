# Formularios y archivos subidos

Llama a `await request.form()` para `multipart/form-data` con un delimitador en `Content-Type`. Lee las partes de forma incremental y devuelve un `FormData`. Para `application/x-www-form-urlencoded`, usa `formUrlEncoded()` para tomar el último valor de cada nombre o `data()` para conservar los nombres repetidos como listas.

| Acceso | Resultado |
|---|---|
| `get(name, default)`, `form[name]` | Último valor de un nombre. Usa `get()` para indicar un valor predeterminado. |
| `getAll(name)` | Todos los textos y archivos de un nombre, en el orden de envío. |
| `fields`, `files` | Diccionarios que agrupan textos u objetos `UploadedFile` en listas por nombre de campo. |
| `allItems`, `multiItems()` | Secuencia ordenada de todos los pares nombre-valor, incluidos los repetidos. |

## Inspeccionar un adjunto

```python
from orionis.http import Request, response


async def inspect_attachment(request: Request):
    form = await request.form()
    with form:
        uploads = form.files.get("attachment", [])
        if len(uploads) != 1:
            return response.json({"message": "One attachment is required"}, 422)

        upload = uploads[0]
        return response.json(
            {
                "filename": upload.filename,
                "size": upload.size,
                "extension": upload.extension,
                "labels": form.fields.get("label", []),
            }
        )
```

Este manejador devuelve metadatos y etiquetas después de comprobar que se envió exactamente un archivo como `attachment`. Usa un bloque `with` síncrono o llama a `form.close()` si puedes liberar todos los archivos antes de que termine el manejador. El kernel cierra las subidas de la petición cuando acaba de procesar la respuesta, incluidas las tareas adjuntas. Si un flujo de salida o una tarea adjunta necesita el archivo, deja el formulario abierto hasta que el kernel lo cierre. Guarda una copia durante la petición si un trabajo independiente la necesita después de la limpieza.

## Leer y guardar archivos

`UploadedFile.filename` es un nombre saneado. `content_type` procede de la cabecera enviada y `extension` es el sufijo del nombre saneado, en minúsculas y con punto. Comprueba `size` y valida los bytes para el uso previsto. Genera tu propio nombre de almacenamiento y resuélvelo en un destino que la aplicación controle y donde tenga autorización para escribir. [Almacenamiento](../../../storage/docs/es/README.md)

`read()` carga el archivo completo desde el principio y `chunks(size)` lo lee por partes desde el inicio. `save(path)` lo copia por fragmentos y sobrescribe el archivo de destino si existe. El directorio padre debe existir previamente. Estos métodos son síncronos, así que delega las copias grandes si pueden bloquear el bucle de eventos. `replace(data)` sustituye los bytes de la subida y actualiza `size`. Cerrar el archivo libera el almacenamiento temporal que lo respalda.

## Límites multipart

Los archivos empiezan en memoria y pasan al almacenamiento temporal al superar el umbral de subida. El analizador cuenta por separado los bytes retenidos de campos y archivos en memoria y el total de bytes recibidos. Los contadores de memoria cubren los bytes del contenido y no miden la memoria del proceso. Las entradas truncadas o inválidas pueden impedir el análisis, y el analizador cierra las subidas parciales cuando falla.

| Ajuste en `config/http.py` | Valor inicial |
|---|---:|
| `HTTP_MAX_FILES` | 32 archivos |
| `HTTP_MAX_FIELDS` | 128 campos de texto |
| `HTTP_MAX_PART_SIZE` | 10 MiB por parte |
| `HTTP_MAX_FIELD_SIZE` | 1 MiB por campo de texto |
| `HTTP_MAX_PART_HEADER_SIZE` | 16 KiB de cabeceras por parte |
| `HTTP_UPLOAD_MEMORY_THRESHOLD` | 256 KiB por archivo antes de pasar a disco |
| `HTTP_MAX_MULTIPART_MEMORY_SIZE` | 8 MiB retenidos entre campos y archivos en memoria |

Un valor de cero en `HTTP_MAX_FILES` o `HTTP_MAX_FIELDS` impide ese tipo de parte. El límite total del cuerpo sigue aplicándose e incluye los delimitadores y cabeceras multipart. Dimensiona la memoria y el disco para las peticiones simultáneas. Consulta [los límites de la petición](requests-and-validation.md#leer-una-vez-y-definir-límites) y [la configuración](../../../../config/http.py).

Consulta la [referencia de la API HTTP](api-reference.md), [FormData](../../payload/form_data.py), [UploadedFile](../../payload/uploaded_file.py) y [el analizador multipart](../../payload/stream_parser.py). Las pruebas cubren [las subidas](../../../../tests/http/payload/test_uploaded_file.py), [el análisis incremental](../../../../tests/http/payload/test_stream_parser.py) y [los límites](../../../../tests/http/payload/test_body_limits.py).
