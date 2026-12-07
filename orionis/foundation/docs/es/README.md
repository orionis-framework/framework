# Fundamentos de Orionis

Importa `Application` desde `orionis`. La aplicación es un contenedor con opciones de arranque, configuración mutable en ejecución, rutas con nombre y puntos de entrada por protocolo. La mayoría de los proyectos la configuran en `bootstrap/app.py` y dejan el arranque al servidor HTTP o al comando de consola.

## Por dónde empezar

| Objetivo | Guía |
| --- | --- |
| Instalar la distribución o elegir una plantilla | [Instalación](installation.md) |
| Preparar el arranque y ejecutar una aplicación sin servidor | [Primeros pasos](getting-started.md) |
| Consultar el estado de arranque, registrar callbacks o cerrar recursos | [Ciclo de vida](application-lifecycle.md) |
| Combinar fuentes de configuración o cambiar ajustes en ejecución | [Configuración](configuration.md) |
| Resolver directorios, compilar el arranque o invalidar una instantánea | [Rutas y caché](paths-and-caching.md) |
| Ejecutar los puntos de entrada HTTP o de consola y diagnosticar el arranque | [Despliegue](deployment-and-reference.md) |
| Consultar una firma, una propiedad o un contrato | [Referencia de API](api-reference.md) |

## Componentes y requisitos

- `Application` implementa `IApplication` y extiende el contenedor de inyección. `create()` carga la configuración y registra los servicios de carga inmediata. `boot()` también completa su arranque asíncrono y adquiere la responsabilidad por el runtime sin servidor.
- El registro de configuración elige una entidad tipada para cada sección nativa y separa los cambios en ejecución de la instantánea de arranque.
- `Directory` proporciona una interfaz tipada para consultar las rutas resueltas. La compilación opcional persiste metadatos de arranque y permite reutilizarlos mientras las fuentes supervisadas sigan siendo válidas.

Orionis requiere Python 3.14 o posterior. Pasa la raíz del proyecto de forma explícita si el código puede ejecutarse desde otro directorio. Usa un punto de entrada HTTP compatible para iniciar el kernel HTTP y llama a `aclose()` para cerrar el ciclo adquirido con `boot()` sin servidor.

Manuales relacionados [entorno](../../../environment/docs/es/README.md) · [contenedor](../../../container/docs/es/README.md) · [HTTP](../../../http/docs/es/README.md) · [consola](../../../console/docs/es/README.md).

[Auditoría documental histórica](documentation-audit.md) · [Portada en español](../README.es.md) · [Índice bilingüe](../README.md) · [English](../en/README.md) · [llms.txt](../llms.txt)
