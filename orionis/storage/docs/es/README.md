# Manual de Storage

[Resumen del módulo](../README.es.md) · [English](../en/README.md) · [Índice para agentes](../llms.txt)

1. [Archivos y directorios](files-and-directories.md): rutas, metadatos, copias y listados.
2. [Streams y uploads](streaming-and-uploads.md): tamaños de bloque, uso de memoria, propiedad de recursos y publicación.
3. [Discos y drivers](disks-and-drivers.md): configuración, dependencias, permisos y fábricas de drivers.
4. [Referencia de API](api-reference.md): puntos de entrada públicos y operaciones síncronas y asíncronas.

Se requiere Python 3.14 o posterior. Los ejemplos de memoria y directorios
temporales no necesitan credenciales ni arrancar la aplicación. La fachada
utiliza la configuración `filesystems`; las operaciones en la nube necesitan
además el SDK, la configuración del servicio y los permisos correspondientes.
