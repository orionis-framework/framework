# Query, update, and paginate

## Choose models or tables

`Article.query()` and class entry points such as `Article.where(...)` create fresh builders returning models. `DB.table("articles")` creates a builder returning dictionaries. They share a query language, but raw table queries do not apply model scopes, events, hidden attributes, or soft deletion. A gateway obtained from a particular connection manager keeps that manager and its selected connection; another application's global resolver does not replace that ownership.

`DB.table(name)` reads temporal column types from the database when the query runs. Writes, filters and result rows use the timezone from `config/app.py` for datetimes. A `DATE` or `TIME` keeps its calendar day or clock time. You can also pass a `TableDefinition` to supply the column types explicitly. On SQLite, text and untyped result columns keep their native representation. Handwritten SQL follows the database engine’s rules.

`toSql()` is synchronous and shows the logical query. At execution, the builder looks up each named table on the checked-out connection. It reuses that information for subsequent queries in the same transaction until an operation can change the catalog or search path. A wildcard uses the database’s visible columns in their native order. A hidden column that the database allows you to name can be requested explicitly. The executed SQL may therefore contain column conversions or a longer projection than the preview.

A binary column read by name keeps its native representation. Use a model or an explicit `TableDefinition` with `PickleType` to deserialize trusted pickle data.

Clauses are synchronous. Await only the terminal: `await query.get()`, rather than `await query.where(...)`. This plan can be inspected without a connection:

```python
from orionis.orm import Integer, Model, String


class Article(Model):
    id = Integer().primary().autoIncrement()
    title = String(180)
    status = String(30)
    timestamps = False


base = Article.where("status", "published")
recent = base.clone().whereContains("title", "Orionis").orderBy("id", "desc").limit(10)
assert recent.toPlan().limit_value == 10
assert len(base.toPlan().wheres) == 1
```

Builders mutate their own state: use `clone()` when branching and do not share one builder between concurrent tasks.

## Compose safe filters

`where("status", "published")` means equality; `where("id", ">", 10)` supplies an operator. A callback groups conditions:

```python
async def search_articles():
    return await (
        Article.where("status", "published")
        .where(
            lambda group: group.whereContains("title", "Python").orWhere(
                "title", "Orionis"
            )
        )
        .whereIn("id", [1, 2, 3])
        .orderBy("id")
        .get()
    )
```

Run this function inside a booted application with the `articles` table. Other predicates include `whereNull`, `whereNotNull`, `whereBetween`, `whereNotBetween`, `whereNotIn`, `whereColumn`, `whereExists`/`whereNotExists` subqueries, and `whereLike`, `whereILike`, `whereStartsWith`, `whereEndsWith`, `whereRegexpMatch`. Regex support differs by dialect.

Model subqueries used in `IN`, `EXISTS`, joins, scalar projections, or unions apply their global scopes and soft-delete policy on a clone. Explicit `withoutGlobalScopes` and `withTrashed` choices are preserved; preparing the subquery does not mutate the original builder.

Values are bound as parameters. `whereRaw`, `selectRaw`, and `havingRaw` accept trusted SQL and bindings; they do not safely interpolate arbitrary text. Allowlist column names, operators, and ordering received from requests.

## Inspect SQL

`toSql(*, literal_binds=False) -> str` is synchronous and uses the selected connection's dialect and table prefix. It requires a booted application or a configured `ConnectionResolver`, but does not create an engine or open database connections. The table does not need to exist to compile its SQL.

```python
query = Article.where("status", "published").whereIn("id", [1, 2]).limit(10)
sql = query.toSql()
debug_sql = query.toSql(literal_binds=True)
```

It also works with `DB.table(...)` and directly from a model class, such as `Article.toSql()`. By default it keeps dialect-dependent placeholders and expands `IN` parameters. Global scopes and the soft-delete filter are applied on a clone: inspecting does not modify the original builder.

`literal_binds=True` includes values escaped by the dialect for debugging. **It may expose sensitive data**, and some types, such as JSON or custom values, have no literal representation and raise `QueryException`. Do not use literal output as a replacement for parameterized execution.

The output describes the current plan's SELECT. It does not anticipate changes made by a later terminal or additional relationship or pagination queries, and it does not compile writes.

## Project, join, and group

This application fragment produces a report over existing raw tables:

```python
from orionis.support.facades import DB


async def articles_by_author():
    return await (
        DB.table("articles", alias="a")
        .join("authors", "a.author_id", "=", "u.id", alias="u")
        .select("u.id", "u.name")
        .selectRaw("COUNT(*) AS article_count")
        .groupBy("u.id", "u.name")
        .havingRaw("COUNT(*) > :minimum", {"minimum": 1})
        .orderBy("u.id")
        .get()
    )
```

`leftJoin`, `rightJoin`, `fullJoin`, `crossJoin`, `joinSub`, and their variants cover other forms, subject to backend support. Qualify names to avoid ambiguity. `select`, `addSelect`, `selectSub`, `distinct`, `union`, and `unionAll` extend projections. Include the primary and relationship keys when selecting models that will later be saved or related.

## Results and pagination

| Async terminal | Result |
|---|---|
| `get()` | `Collection` of models or dictionaries. |
| `first()` / `find(key)` | One result or `None`. |
| `firstOrFail()` / `findOrFail(key)` | Model or missing-result error; model builders only. |
| `value(column)` / `pluck(column)` | One value or a collection of values. |
| `count`, `exists`, `doesntExist` | Integer or boolean. |
| `min`, `max`, `avg`, `sum` | Aggregate; `sum` returns 0 without results. |
| `paginate(page=1, per_page=15)` | `Paginator` containing items and metadata. |

`limit`, `offset`, `take`, `skip`, and `forPage` compose bounds without executing. Use deterministic ordering, including a unique key, for stable pages. `Paginator` exposes `items`, `total`, `page`, `perPage`, `lastPage`, `hasNext`, `hasPrevious`, and `toDict()`/`toJson()`. `exists()` preserves explicit projections, unions, grouping, and `having`. `sum`, `min`, `max`, and `avg` over a union operate on its projected rows; project the target column in each branch. Count and fetch are two queries: outside transactions they may observe different changes and run concurrently; inside they run sequentially. Page and page size must be positive integers.

## Writes and locks

`await DB.table("articles").insert({...})` returns `InsertResult` and also accepts a list of rows. `update(values)` and `delete()` return counts. **Without filters they affect every row**. Do not assume `limit()` bounds writes: update/delete plans use conditions, rather than read pagination.

Rows in one `insert()` call may supply different columns. An omitted field uses its default, while an explicit `None` binds SQL `NULL`. The batch preserves input order and reports the affected row count. On transactional tables, a failure rolls back the batch. On Redshift the builder sends a single statement with `DEFAULT` for omitted cells.

Bulk writes do not hydrate each model or run its `fillable`, mutators, or instance events. Use instances when those rules are required. Model builders maintain update timestamps and soft-delete policy; raw tables do not.

Use `lockForUpdate()` and `sharedLock()` inside a [transaction](../../../database/docs/en/transactions.md), subject to backend support. Redshift rejects them. Bounded queries materialize results; this API does not promise cursor streaming. Composition failures raise `InvalidQueryException`; SQL compilation/execution failures come from the database layer.
