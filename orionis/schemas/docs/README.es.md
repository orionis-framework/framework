# Schemas y validación

`orionis.schemas` convierte datos Python no confiables en registros tipados
o informa de los campos que no se pueden aceptar. El esquema declara la forma,
`msgspec` comprueba tipos y restricciones estructurales, y Orionis espera las
reglas de aplicación sobre valores compatibles, incluso en registros anidados.

**Construir no es validar.** Hereda de `Schema` de `orionis.schemas`. Para
validar entrada, importa `Schema as Validator` desde `orionis.schemas.validator`
y llama a `await Validator.validate(payload, MiSchema)`. `toDict()` convierte
valores existentes de forma síncrona; no los valida ni codifica como JSON.

| Tarea | Guía |
| --- | --- |
| Declarar campos, valores predeterminados, tipos anidados o coerción opcional | [Declaración de schemas](es/declaring-schemas.md) |
| Consultar importaciones, códigos de restricciones o firmas de metadatos | [Restricciones y referencia de API](es/constraints-and-reference.md) |
| Elegir una regla incluida o implementar una comprobación asíncrona | [Reglas de aplicación](es/application-rules.md) |
| Manejar fallos agrupados, revalidar instancias o integrar HTTP/RPC | [Validación y errores](es/validation-and-errors.md) |

[Manual en español](es/README.md) · [English manual](README.md) · [Índice para agentes](llms.txt)
