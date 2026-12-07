# Orionis Storage

`orionis.storage` lee, escribe y transfiere contenido binario mediante discos
con nombre. La aplicación selecciona un disco y trabaja con referencias a
archivos o directorios. El driver ejecuta las operaciones sobre archivos
locales, memoria, Amazon S3, Azure Blob Storage o Google Cloud Storage.

Selecciona el disco y construye las referencias de forma síncrona. Usa
`await` para operaciones como `put()` y `read()`, `async for` para leer por
bloques y `async with` para un archivo abierto. Una ruta lógica no es una
ruta del sistema operativo ni una URL pública. Las URL firmadas y los
cambios de visibilidad dependen del driver.

| Tarea | Guía |
| --- | --- |
| Guardar archivos, consultar metadatos o listar un directorio | [Archivos y directorios](es/files-and-directories.md) |
| Transferir datos grandes o guardar una carga multipart | [Streams y uploads](es/streaming-and-uploads.md) |
| Configurar la fachada, los SDK, la visibilidad o un driver propio | [Discos y drivers](es/disks-and-drivers.md) |
| Consultar importaciones, firmas, retornos y excepciones | [Referencia de API](es/api-reference.md) |

[Manual en español](es/README.md) · [English manual](README.md) · [Índice para agentes](llms.txt)
