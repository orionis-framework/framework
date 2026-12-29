# Query, update, and paginate

[ORM index](README.md) | [API reference](api-reference.md) | [Español](../es/querying.md)

## Choose models or tables

`Article.query()` and class entry points such as `Article.where(...)` create fresh builders returning models. `DB.table("articles")` creates a builder returning dictionaries. They share a query language, but raw table queries do not apply model casts, scopes, lifecycle events, serialization rules or soft deletes. A raw query keeps the manager that created its gateway and the selected connection; installing a different global resolver does not reroute it. See [connection selection](api-reference.md#configuration-and-connection-ownership).

`DB.table(name)` reads temporal column types from the database when the query runs. Writes, filters and result rows use the timezone from `config/app.py` for datetimes. A `DATE` or `TIME` keeps its calendar day or clock time. You can also pass a `TableDefinition` to supply the column types explicitly. On SQLite, text and untyped result columns keep their native representation. Handwritten SQL follows the database engine’s rules.

At execution, Database can reflect each named table on the checked-out connection. It reuses catalog metadata on that checkout, invalidating it when an operation may change the catalog or search path. A wildcard uses the database's visible columns in their native order. A column omitted from `*` can still be requested if the engine allows it. The executed SQL can therefore include conversions or a longer projection than the preview.

A binary column read by name keeps its native representation. Use a model or an explicit `TableDefinition` with `PickleType` to deserialize trusted pickle data.

Clauses are synchronous. Await the terminal: `await query.get()`, not
`await query.where(...)`. With `Article` from the
[model example](models-and-attributes.md#define-an-entity), inspect the plan
without a connection:

```python
base = Article.where("status", "published")
recent = base.clone().whereContains("title", "Orionis").orderBy("id", "desc").limit(10)
assert recent.toPlan().limit_value == 10
assert len(base.toPlan().wheres) == 1
```

`toPlan()` returns the live plan assembled so far, not a detached snapshot or
the final SQL. Use fluent methods to change it. Builders mutate their state:
clone before branching, do not share a builder between concurrent tasks, and
start fresh if you need different scopes or deletion visibility after execution.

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

Run this function inside a booted application with the `articles` table. Other predicates include `whereNull(column)`, `whereNotNull(column)`, `whereBetween(column, bounds)`, `whereNotBetween(column, bounds)`, `whereNotIn(column, values)`, `whereColumn(first, operator, second)`, `whereExists(query)`/`whereNotExists(query)`, `whereLike`, `whereILike`, `whereStartsWith`, `whereEndsWith` and `whereRegexpMatch`. Group alternatives with a synchronous callback; its return value is not used. Regex support differs by dialect.

Model subqueries used in `IN`, `EXISTS`, joins, scalar projections, or unions apply their global scopes and soft-delete policy on a clone. Explicit `withoutGlobalScopes` and `withTrashed` choices are preserved; preparing the subquery does not mutate the original builder.

Values are bound as parameters. `whereRaw(sql, bindings=None)`,
`selectRaw(sql, bindings=None, alias=None)` and `havingRaw(sql, bindings=None)` accept
trusted SQL and a bindings dictionary; they do not safely interpolate
arbitrary SQL. Allowlist column names, operators and ordering from requests.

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

This application fragment produces a report over `articles.author_id` and
`authors.id`/`authors.name` in a booted application:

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

`leftJoin`, `rightJoin`, `fullJoin`, `crossJoin`, `joinSub` and its left/right
variants cover other forms, subject to backend support. A join can take a
synchronous `ON` callback using `on` and `orOn` instead of a single comparison.
Qualify names to avoid ambiguity. `select`, `addSelect`, `selectSub`,
`distinct`, `union` and `unionAll` extend projections. Include the primary and
relationship keys when selecting models that will later be saved or related.

## Results and pagination

| Async terminal | Result |
|---|---|
| `get()` | `Collection` of all selected models or dictionaries. |
| `first()` | First model or row dictionary, or `None`. |
| `find(key)` | Model by primary key or `None`; not available on table builders. |
| `firstOrFail()` / `findOrFail(key)` | Model or `ModelNotFoundException`; model builders only. |
| `value(column)` / `pluck(column)` | One value or `None` / `Collection` of values. |
| `count(column="*")` / `exists()` / `doesntExist()` | `int` / `bool` / `bool`. |
| `min(column)` / `max(column)` / `avg(column)` / `sum(column)` | Minimum or maximum (or `None`), `float` or `None` for average, sum or `0`. |
| `paginate(page=1, per_page=15)` | `Paginator` with a `Collection` of items and page metadata. |

`limit`, `offset`, `take`, `skip` and `forPage(page, per_page=15)` compose
bounds without executing. Use a deterministic order that includes a unique
key for stable pages. `first()` respects the offset and returns `None` for
`limit(0)` without changing the builder. Aggregates and `exists()` ignore
the outer ordering, limit and offset. Each appended `union` or `unionAll`
branch keeps its own ordering and bounds.

With `distinct`, `groupBy`, `having` or a union, aggregates operate on the
projected rows. `count()` counts rows and `count("name")` skips null names.
On a grouped query without an explicit projection, only the grouping
columns are available. Project any other aggregate input under an alias.
For example, `await DB.table("orders").groupBy("user_id").selectRaw("SUM(total)", alias="spent").avg("spent")`
returns the average amount spent per user. A missing projected column
raises `QueryException`. For unions, project compatible columns in each branch.

`paginate` sets the builder's bounds. Page and page size must be positive
integers. Count and fetch are separate queries and may observe different
changes. Table builders run them sequentially. Model builders run them
concurrently outside a transaction, sequentially inside it. If either
concurrent query fails, pagination cancels and waits for the remaining
query before propagating the error. `Paginator`
exposes the properties `items`, `total`, `page`, `perPage`, `lastPage`,
`hasNext` and `hasPrevious`, and methods `toDict()` and `toJson(**kwargs)`.
An empty result still has `lastPage == 1`; `len(paginator)` counts page items,
not total rows.

## Read in bounded batches

Use `async for batch in query.chunks(size=1000)` on a model or table builder,
not `await query.chunks(...)`. `chunks` applies the query's policies on a clone,
honors its limit and offset, and yields `Collection` batches using the normal
`get()` path. Model casts, retrieved events and eager loading still run for
each batch. Use an explicit deterministic order, preferably including a
unique key. Missing ordering raises `InvalidQueryException`; an invalid
size raises `ValueError` when iteration starts.

Each read materializes its batch and releases the query's resources before
yielding, except for the connection held by an enclosing transaction. Close
the iterator on early exit:

```python
from contextlib import aclosing


async def first_article_batch():
    query = Article.query().orderBy("id")
    async with aclosing(query.chunks(size=1000)) as batches:
        return await anext(batches, None)
```

This is `LIMIT`/`OFFSET` paging, not a server-side cursor. Deep pages can
cost more, concurrent writes can shift results without an appropriate
snapshot, and retained batches and related rows still use memory.

## Writes and locks

`await DB.table("articles").insert(values)` takes one dictionary or a list
of dictionaries and returns an `InsertResult` with `row_count` and
`last_insert_id`. The key is available only for a single row when the driver
provides one. `await query.update(values)` and `await query.delete()`
return counts. Without a predicate they can affect the entire table
(subject to model filters). `limit()` and `offset()` do not bound writes.

Rows in one `insert()` call may supply different columns. An omitted
field uses its default; passing `None` is not the same as omitting it
(the column type controls its null representation). Mixed-column
batches preserve input order and run transactionally on backends that
support it. Redshift uses one statement with `DEFAULT` for omitted cells.
`insert([])` and `update({})` raise `InvalidQueryException`.

Bulk writes do not hydrate models or run instance `fillable`, mutators or
events. Model bulk updates can add a managed update timestamp; their update
and delete paths use model filters. A model builder's `insert()` performs a
table insert with storage conversions, not model creation: it does not apply
query filters or generate the instance's timestamps or UUID.

Use `lockForUpdate()` and `sharedLock()` for reads inside a
[transaction](../../../database/docs/en/transactions.md), subject to backend
support. Redshift rejects them. See the [error reference](api-reference.md#errors-and-failure-signals)
to distinguish builder validation from database compilation and execution.
