# Relacionar y cargar modelos

[Índice del ORM](README.md) | [Referencia de API](api-reference.md) | [English](../en/relationships.md)

Declara las relaciones como métodos de instancia que devuelven builders
especializados. Resuelven la clase relacionada al llamar al método, no
al declarar la clase.

| Método | Resultado de `await relation.getResults()` |
| --- | --- |
| `hasOne(related, foreign_key=None, local_key=None)` | Modelo relacionado o `None`; la clave foránea está en la tabla relacionada. |
| `hasMany(related, foreign_key=None, local_key=None)` | `Collection` de modelos relacionados; la clave foránea está en la tabla relacionada. |
| `belongsTo(related, foreign_key=None, owner_key=None)` | Modelo propietario o `None`; la clave foránea está en este modelo. |
| `belongsToMany(related, table=None, foreign_pivot_key=None, related_pivot_key=None, parent_key=None, related_key=None)` | `Collection` de modelos vinculados por una tabla pivote. |

`related` es una clase de modelo concreta. `await relation` equivale
a `await relation.getResults()`. Para añadir filtros, llama al método y
compón las cláusulas antes de esperar el terminal. `get()` siempre devuelve
una colección; `first()` devuelve un modelo o `None`.

## Uno a muchos y relación inversa

```python
from __future__ import annotations

from typing import ClassVar
from orionis.orm import (
    BelongsToManyRelation,
    BelongsToRelation,
    HasManyRelation,
    Integer,
    Model,
    String,
)


class Skill(Model):
    id = Integer().primary().autoIncrement()
    name = String(120)
    timestamps = False


class Team(Model):
    id = Integer().primary().autoIncrement()
    name = String(120)
    timestamps = False
    fillable: ClassVar[list[str]] = ["name"]

    def players(self) -> HasManyRelation[Player]:
        return self.hasMany(Player)


class Player(Model):
    id = Integer().primary().autoIncrement()
    team_id = Integer().nullable()
    name = String(120)
    timestamps = False
    fillable: ClassVar[list[str]] = ["team_id", "name"]

    def team(self) -> BelongsToRelation[Team]:
        return self.belongsTo(Team)

    def skills(self) -> BelongsToManyRelation[Skill]:
        return self.belongsToMany(Skill, table="player_skill")
```

Después de crear `teams` y `players` y arrancar la aplicación:

```python
async def team_lineup(team_id: int):
    team = await Team.findOrFail(team_id)
    players = await team.players().orderBy("id").get()
    return team, players
```

Para la inversa, `await player.team()` recupera el propietario. `hasOne`
no impone unicidad en la base: una relación realmente uno a uno necesita
una restricción única en su clave foránea.

La clave foránea predeterminada es el nombre de la clase propietaria en
snake case más `_id`: `Player.team_id` en ambas direcciones. La clave local
o propietaria es su clave primaria por defecto. Para otros nombres indica
los parámetros de la tabla anterior. Si la clase relacionada no declara
conexión explícita, las consultas de relación y pivote heredan la conexión
de lectura del padre, si la hay, o su nombre de conexión configurado.
Una conexión explícita del modelo relacionado tiene prioridad, aunque sea
la predeterminada de la aplicación.

`await team.players().create(attributes)` asigna `team_id` desde el padre
(reemplaza el valor recibido en `attributes`), construye el hijo y lo guarda
en la conexión de la relación. La clave foránea debe admitir asignación
masiva en el hijo. El método está disponible para `hasMany` y `hasOne` y
devuelve el modelo incluso ante un veto. Parte de un padre guardado; si
necesitas detectar el veto, construye y guarda el hijo explícitamente en
la conexión correcta en vez de depender de este método de conveniencia.

## Cargar una lista sin N+1

```python
async def roster():
    teams = await Team.withRelations("players").orderBy("id").get()
    return [
        {
            "team": team.name,
            "players": [p.toDict() for p in team.getRelation("players")],
        }
        for team in teams
    ]
```

`withRelations("players")` obtiene la relación para todo el lote y
empareja resultados por clave. Conserva esas claves en proyecciones
personalizadas. El modelo guarda el resultado aparte de sus atributos:
`relationLoaded(name)` comprueba si se cargó y `getRelation(name, default=None)`
lo lee sin consultar. Un `None` almacenado es válido en una relación
singular. `team.players()` construye otro builder; `toDict()` no incluye
las relaciones guardadas.

`ModelQueryBuilder.load(*names)` es un alias síncrono de `withRelations`,
no un cargador de instancias. Pasa solo nombres directos: no admite rutas
como `"players.team"` ni callbacks de restricción. Un nombre inválido
provoca `RelationNotFoundException` cuando hay resultados sobre los que
cargar relaciones.

## Muchos a muchos

El nombre de la tabla pivote combina los nombres de las clases en snake
case y orden alfabético (`player_skill`). `foreign_pivot_key` y
`related_pivot_key` usan el nombre de su clase más `_id` (`player_id` y
`skill_id`); `parent_key` y `related_key` usan sus claves primarias.

Con `players`, `skills` y `player_skill` migradas en la conexión
predeterminada, reemplaza los vínculos a habilidades existentes en una
transacción:

```python
from orionis.support.facades import DB


async def replace_skills(player_id: int, skill_ids: list[int]):
    async with DB.transaction():
        player = await Player.findOrFail(player_id)
        return await player.skills().sync(skill_ids)
```

| Operación | Comportamiento |
| --- | --- |
| `await relation.attach(ids, attributes=None)` | Inserta vínculos y devuelve un recuento. Acepta un ID, un modelo, un iterable de ambos o un diccionario de ID a atributos por vínculo. Los atributos adicionales no pueden sobrescribir las dos claves pivote. |
| `await relation.detach(ids=None)` | Elimina vínculos y devuelve un recuento. `None` elimina todos los vínculos de este padre, no las filas relacionadas. |
| `await relation.sync(ids)` / `await relation.toggle(ids)` | Reciben un iterable de IDs o modelos. Reemplazan los vínculos o invierten los indicados y devuelven `{"attached": [...], "detached": [...]}`. `sync()` no actualiza atributos de los vínculos existentes. |
| `relation.wherePivot(column, value)` / `relation.wherePivot(column, operator, value)` | Filtra lecturas de la tabla pivote, no `attach`, `detach`, `sync` ni `toggle`. |

La relación consulta primero la tabla pivote y después las filas relacionadas.
La vista previa de un SELECT no ejecuta esa búsqueda. La carga anticipada
respeta el orden de la consulta relacionada y no multiplica una fila
relacionada por tener vínculos duplicados. Usa un builder de relación nuevo
para ver cambios externos en la tabla pivote.

No hay `updateExistingPivot()` ni sincronización atómica implícita:
`sync` y `toggle` leen y escriben en pasos separados. Usa una
[transacción](../../../database/docs/es/transactions.md) en la conexión de
la relación y aplica una restricción única a las dos claves pivote.
`delete()` sobre la relación afecta **filas del modelo relacionado** y
respeta su política de eliminación; usa `detach()` para quitar solo vínculos.
