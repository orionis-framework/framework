# Manual de soporte

[Resumen del módulo](../README.es.md) · [English](../en/README.md) · [Índice para agentes](../llms.txt)

1. [Colecciones y cadenas](collections-and-strings.md): operaciones en memoria, mutación, retornos y conversión de texto.
2. [Entidades y estructuras](entities-and-structures.md): constructores dataclass, atributos adicionales, acceso a diccionarios, copias e instantáneas inmutables.
3. [Fachadas y utilidades](facades-and-runtime-utilities.md): importaciones, reloj de aplicación, diagnóstico, metaclases, temporizadores y número de workers.
4. [Concurrencia y cancelación](concurrency.md): `threaded`, ejecutores acotados y limpieza de trabajo asíncrono.

El framework requiere Python 3.14 o posterior. Support usa Pendulum para
fechas, dotty-dict para búsquedas en colecciones y psutil para consultar
memoria. Para DI y ámbitos de petición consulta [Container](../../../container/docs/es/README.md);
para validar entrada externa consulta [Schemas](../../../schemas/docs/es/README.md).
