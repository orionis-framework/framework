# Sesiones HTTP de Orionis

Conserva datos pequeños de un navegador entre peticiones web. La cookie
contiene el identificador, no el contenido de la sesión. Los datos flash
están disponibles durante una petición posterior; los registros permanentes
de negocio deben guardarse en otro lugar.

El middleware web restaura un registro o vincula un `ISession` nuevo que
aún no tiene ID. Los handlers leen y modifican su estado de forma síncrona.
Al preparar la respuesta, el middleware aplica el flash pendiente y el
seguimiento de navegación. El gestor guarda los datos en memoria, archivo,
caché o base de datos y emite la cookie cuando corresponde. El controlador
no llama a `save()`.

| Tarea | Guía |
| --- | --- |
| Guardar preferencias, repoblar formularios o mostrar un aviso | [Estado y flash](es/state-and-flash.md) |
| Elegir un driver, preparar la tabla SQL o tratar peticiones concurrentes | [Almacenamiento y concurrencia](es/stores-and-concurrency.md) |
| Configurar cookies, plazos de renovación y rotación de ID | [Configuración y seguridad](es/configuration-and-security.md) |
| Consultar importaciones, firmas, retornos y señales de fallo | [Referencia de API](es/api-reference.md) |

[Manual en español](es/README.md) · [English manual](README.md) · [Índice para agentes](llms.txt)
