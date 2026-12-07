# Relate and load models

[ORM index](README.md) | [API reference](api-reference.md) | [Español](../es/relationships.md)

Declare relationships as instance methods returning specialized builders.
They resolve the related class when called, not at class declaration.

| Method | Result of `await relation.getResults()` |
| --- | --- |
| `hasOne(related, foreign_key=None, local_key=None)` | Related model or `None`; the foreign key is on the related table. |
| `hasMany(related, foreign_key=None, local_key=None)` | `Collection` of related models; the foreign key is on the related table. |
| `belongsTo(related, foreign_key=None, owner_key=None)` | Owner model or `None`; the foreign key is on this model. |
| `belongsToMany(related, table=None, foreign_pivot_key=None, related_pivot_key=None, parent_key=None, related_key=None)` | `Collection` of related models linked through a pivot table. |

`related` is a concrete model class. `await relation` is shorthand for
`await relation.getResults()`. To compose more filters, call the method first,
then use the builder's clauses and await its terminal. `get()` always returns
a collection; `first()` returns one model or `None`.

## One-to-many and inverse relationships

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

After creating `teams` and `players` and bootstrapping the application:

```python
async def team_lineup(team_id: int):
    team = await Team.findOrFail(team_id)
    players = await team.players().orderBy("id").get()
    return team, players
```

For the inverse, `await player.team()` resolves the owner. `hasOne` does not
impose database uniqueness: a true one-to-one relationship needs a unique
constraint on its foreign key.

The default foreign key is the snake-case name of the owner class plus
`_id`: `Player.team_id` in both directions. The local or owner key defaults
to its primary key. Specify the parameters above for nonstandard names.
If the related class has no explicit connection, relationship and pivot
queries inherit the parent's read connection when available, otherwise its
configured connection name. An explicit connection on the related class
takes priority, even if it names the application default.

`await team.players().create(attributes)` sets `team_id` from the parent
(overriding a value passed in `attributes`), constructs the child and saves
it on the relationship's connection. The foreign key must be mass assignable
on the child. This method is available for `hasMany` and `hasOne` and returns
the model even on a save veto. Start with a saved parent; when you need to
detect a veto, construct and save the child explicitly on the correct
connection rather than relying on this convenience method.

## Load a list without N+1 queries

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

`withRelations("players")` fetches the relationship for the batch and matches
results by key. Keep the matching keys in any custom projection. The model
stores the result separately from its attributes: `relationLoaded(name)`
reports whether it was loaded, and `getRelation(name, default=None)` reads
it without querying. A stored `None` is a valid result for a singular
relationship. Calling `team.players()` constructs a new builder; `toDict()`
does not include the stored relationships.

`ModelQueryBuilder.load(*names)` is a synchronous alias of `withRelations`,
not an instance loader. Pass direct method names only: neither dotted paths
such as `"players.team"` nor restriction callbacks are supported. Invalid
names raise `RelationNotFoundException` when the query has results to load.

## Many-to-many relationships

The default pivot table combines the snake-case class names in alphabetical
order (`player_skill`). `foreign_pivot_key` and `related_pivot_key` default
to the respective class name plus `_id` (`player_id` and `skill_id`);
`parent_key` and `related_key` default to the models' primary keys.

With `players`, `skills` and `player_skill` migrated on the default
connection, replace the links to existing skills in one transaction:

```python
from orionis.support.facades import DB


async def replace_skills(player_id: int, skill_ids: list[int]):
    async with DB.transaction():
        player = await Player.findOrFail(player_id)
        return await player.skills().sync(skill_ids)
```

| Operation | Behavior |
| --- | --- |
| `await relation.attach(ids, attributes=None)` | Insert links and return a row count. Accepts an ID, model, iterable of either, or a dictionary of IDs to per-link attributes. Extra attributes cannot override the two pivot keys. |
| `await relation.detach(ids=None)` | Remove links and return a count. `None` removes every link for this parent, not the related rows. |
| `await relation.sync(ids)` / `await relation.toggle(ids)` | Take an iterable of IDs or models. Replace membership or invert the supplied links, returning `{"attached": [...], "detached": [...]}`. Existing pivot attributes are not updated by `sync()`. |
| `relation.wherePivot(column, value)` / `relation.wherePivot(column, operator, value)` | Filter pivot reads, not `attach`, `detach`, `sync` or `toggle`. |

The relationship resolves pivot membership before reading related rows; a
SELECT preview does not execute that lookup. Eager loading keeps the related
query's result order and does not multiply a related row merely because there
are duplicate links. Use a fresh relationship builder to observe external
changes to the pivot table.

There is no `updateExistingPivot()` method or implicit atomic synchronization:
`sync` and `toggle` read and write in separate steps. Use a
[transaction](../../../database/docs/en/transactions.md) on the relationship's
connection and enforce uniqueness on the two pivot keys. A relationship's
`delete()` targets **related model rows** and follows their deletion policy;
use `detach()` to change membership only.
