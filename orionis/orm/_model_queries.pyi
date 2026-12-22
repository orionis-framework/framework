# ruff: noqa: ANN401, PYI021
# Column values, expressions and registered scope arguments are dynamic.
# pyright: reportGeneralTypeIssues=false
# ModelMeta binds these methods only to Model subclasses. A generic receiver
# preserves each subclass on the builder returned by its class-level calls.
"""Declare the query methods delegated by model classes."""

from collections.abc import Callable, Iterable
from typing import Any
from orionis.orm.collections.paginator import Paginator
from orionis.orm.model import Model
from orionis.orm.query.builder import ModelQueryBuilder
from orionis.orm.query.join_clause import JoinClause
from orionis.orm.schema.table import TableDefinition
from orionis.support.types.collection import Collection

class _ModelQueryMeta(type):
    """Start model queries while preserving the concrete model type."""

    def toSql(cls, *, literal_binds: bool = False) -> str:
        """Render the current SELECT query without executing or mutating it.

        Parameters
        ----------
        literal_binds : bool, optional
            Include values for debugging when their types support SQL literals.
            Literal output may expose sensitive information.

        Returns
        -------
        str
            SQL for the selected connection dialect, including active model filters.
        """

    def select[TModel: Model](
        cls: type[TModel],
        *columns: str,
    ) -> ModelQueryBuilder[TModel]:
        """Restrict the query projection to the given columns.

        Parameters
        ----------
        *columns : str
            Column names to project. Empty selects every column.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def addSelect[TModel: Model](
        cls: type[TModel],
        *columns: str,
    ) -> ModelQueryBuilder[TModel]:
        """Append columns to the current projection.

        Parameters
        ----------
        *columns : str
            Column names to add to the projection.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def selectRaw[TModel: Model](
        cls: type[TModel],
        sql: str,
        bindings: dict[str, Any] | None = None,
        alias: str | None = None,
    ) -> ModelQueryBuilder[TModel]:
        """Append a raw SQL fragment to the projection.

        Parameters
        ----------
        sql : str
            SQL fragment using named ``:param`` placeholders.
        bindings : dict[str, Any] | None, optional
            Values bound to the placeholders of the fragment.
        alias : str | None, optional
            Name the fragment is projected under.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def selectSub[TModel: Model](
        cls: type[TModel],
        query: Any,
        alias: str,
    ) -> ModelQueryBuilder[TModel]:
        """Append a scalar subquery to the projection under an alias.

        Parameters
        ----------
        query : Any
            Callable receiving a fresh builder, another builder, or a ready-made
            select plan.
        alias : str
            Name the projected value is exposed under.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def distinct[TModel: Model](cls: type[TModel]) -> ModelQueryBuilder[TModel]:
        """Collapse duplicate rows from the query results.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def where[TModel: Model](
        cls: type[TModel],
        column: Any,
        *args: Any,
    ) -> ModelQueryBuilder[TModel]:
        """Add an AND-combined filtering condition.

        Parameters
        ----------
        column : Any
            Column name, mapping of equality pairs, or a callable receiving a nested
            builder whose conditions are grouped in parentheses.
        *args : Any
            Either the bound value, or an operator followed by a value.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def orWhere[TModel: Model](
        cls: type[TModel],
        column: Any,
        *args: Any,
    ) -> ModelQueryBuilder[TModel]:
        """Add an OR-combined filtering condition.

        Parameters
        ----------
        column : Any
            Column name, mapping of equality pairs, or grouping callable.
        *args : Any
            Either the bound value, or an operator followed by a value.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def whereIn[TModel: Model](
        cls: type[TModel],
        column: str,
        values: Any,
    ) -> ModelQueryBuilder[TModel]:
        """Filter rows whose column value belongs to the given set.

        Parameters
        ----------
        column : str
            Column name to filter by.
        values : Any
            Accepted values, or a subquery producing them.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def orWhereIn[TModel: Model](
        cls: type[TModel],
        column: str,
        values: Any,
    ) -> ModelQueryBuilder[TModel]:
        """Add an OR-combined set-membership condition.

        Parameters
        ----------
        column : str
            Column name to filter by.
        values : Any
            Accepted values, or a subquery producing them.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def whereNotIn[TModel: Model](
        cls: type[TModel],
        column: str,
        values: Any,
    ) -> ModelQueryBuilder[TModel]:
        """Filter rows whose column value is outside the given set.

        Parameters
        ----------
        column : str
            Column name to filter by.
        values : Any
            Rejected values, or a subquery producing them.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def orWhereNotIn[TModel: Model](
        cls: type[TModel],
        column: str,
        values: Any,
    ) -> ModelQueryBuilder[TModel]:
        """Add an OR-combined set-exclusion condition.

        Parameters
        ----------
        column : str
            Column name to filter by.
        values : Any
            Rejected values, or a subquery producing them.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def whereNull[TModel: Model](
        cls: type[TModel],
        column: str,
    ) -> ModelQueryBuilder[TModel]:
        """Filter rows whose column value is ``NULL``.

        Parameters
        ----------
        column : str
            Column name to filter by.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def orWhereNull[TModel: Model](
        cls: type[TModel],
        column: str,
    ) -> ModelQueryBuilder[TModel]:
        """Add an OR-combined ``IS NULL`` condition.

        Parameters
        ----------
        column : str
            Column name to filter by.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def whereNotNull[TModel: Model](
        cls: type[TModel],
        column: str,
    ) -> ModelQueryBuilder[TModel]:
        """Filter rows whose column value is not ``NULL``.

        Parameters
        ----------
        column : str
            Column name to filter by.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def orWhereNotNull[TModel: Model](
        cls: type[TModel],
        column: str,
    ) -> ModelQueryBuilder[TModel]:
        """Add an OR-combined ``IS NOT NULL`` condition.

        Parameters
        ----------
        column : str
            Column name to filter by.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def whereBetween[TModel: Model](
        cls: type[TModel],
        column: str,
        bounds: Iterable[Any],
    ) -> ModelQueryBuilder[TModel]:
        """Filter rows whose column value lies between two boundaries.

        Parameters
        ----------
        column : str
            Column name to filter by.
        bounds : Iterable[Any]
            Lower and upper boundaries in that order.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def whereNotBetween[TModel: Model](
        cls: type[TModel],
        column: str,
        bounds: Iterable[Any],
    ) -> ModelQueryBuilder[TModel]:
        """Filter rows whose column value lies outside two boundaries.

        Parameters
        ----------
        column : str
            Column name to filter by.
        bounds : Iterable[Any]
            Lower and upper boundaries in that order.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def whereLike[TModel: Model](
        cls: type[TModel],
        column: str,
        pattern: str,
    ) -> ModelQueryBuilder[TModel]:
        """Filter rows whose column value matches an SQL LIKE pattern.

        Parameters
        ----------
        column : str
            Column name to filter by.
        pattern : str
            SQL LIKE pattern, using ``%`` and ``_`` wildcards.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def whereNotLike[TModel: Model](
        cls: type[TModel],
        column: str,
        pattern: str,
    ) -> ModelQueryBuilder[TModel]:
        """Filter rows not matching an SQL LIKE pattern.

        Parameters
        ----------
        column : str
            Column name to filter by.
        pattern : str
            SQL LIKE pattern, using ``%`` and ``_`` wildcards.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def whereILike[TModel: Model](
        cls: type[TModel],
        column: str,
        pattern: str,
    ) -> ModelQueryBuilder[TModel]:
        """Filter rows matching a case-insensitive SQL LIKE pattern.

        Parameters
        ----------
        column : str
            Column name to filter by.
        pattern : str
            SQL LIKE pattern, using ``%`` and ``_`` wildcards.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def whereNotILike[TModel: Model](
        cls: type[TModel],
        column: str,
        pattern: str,
    ) -> ModelQueryBuilder[TModel]:
        """Filter rows not matching a case-insensitive LIKE pattern.

        Parameters
        ----------
        column : str
            Column name to filter by.
        pattern : str
            SQL LIKE pattern, using ``%`` and ``_`` wildcards.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def whereStartsWith[TModel: Model](
        cls: type[TModel],
        column: str,
        value: str,
    ) -> ModelQueryBuilder[TModel]:
        """Filter rows whose column value starts with the given text.

        Parameters
        ----------
        column : str
            Column name to filter by.
        value : str
            Literal prefix to match.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def whereEndsWith[TModel: Model](
        cls: type[TModel],
        column: str,
        value: str,
    ) -> ModelQueryBuilder[TModel]:
        """Filter rows whose column value ends with the given text.

        Parameters
        ----------
        column : str
            Column name to filter by.
        value : str
            Literal suffix to match.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def whereContains[TModel: Model](
        cls: type[TModel],
        column: str,
        value: str,
    ) -> ModelQueryBuilder[TModel]:
        """Filter rows whose column value contains the given text.

        Parameters
        ----------
        column : str
            Column name to filter by.
        value : str
            Literal substring to match.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def whereRegexpMatch[TModel: Model](
        cls: type[TModel],
        column: str,
        pattern: str,
    ) -> ModelQueryBuilder[TModel]:
        """Filter rows whose column value matches a regular expression.

        Parameters
        ----------
        column : str
            Column name to filter by.
        pattern : str
            Regular expression pattern.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def whereColumn[TModel: Model](
        cls: type[TModel],
        first: str,
        operator: str,
        second: str,
    ) -> ModelQueryBuilder[TModel]:
        """Compare two columns of the query against each other.

        Parameters
        ----------
        first : str
            Left-hand column reference, optionally qualified.
        operator : str
            Comparison operator relating both sides.
        second : str
            Right-hand column reference, optionally qualified.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def orWhereColumn[TModel: Model](
        cls: type[TModel],
        first: str,
        operator: str,
        second: str,
    ) -> ModelQueryBuilder[TModel]:
        """Add an OR-combined comparison between two columns.

        Parameters
        ----------
        first : str
            Left-hand column reference, optionally qualified.
        operator : str
            Comparison operator relating both sides.
        second : str
            Right-hand column reference, optionally qualified.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def whereRaw[TModel: Model](
        cls: type[TModel],
        sql: str,
        bindings: dict[str, Any] | None = None,
    ) -> ModelQueryBuilder[TModel]:
        """Add an AND-combined raw SQL condition.

        Parameters
        ----------
        sql : str
            SQL fragment using named ``:param`` placeholders.
        bindings : dict[str, Any] | None, optional
            Values bound to the placeholders of the fragment.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def orWhereRaw[TModel: Model](
        cls: type[TModel],
        sql: str,
        bindings: dict[str, Any] | None = None,
    ) -> ModelQueryBuilder[TModel]:
        """Add an OR-combined raw SQL condition.

        Parameters
        ----------
        sql : str
            SQL fragment using named ``:param`` placeholders.
        bindings : dict[str, Any] | None, optional
            Values bound to the placeholders of the fragment.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def whereExists[TModel: Model](
        cls: type[TModel],
        query: Any,
    ) -> ModelQueryBuilder[TModel]:
        """Keep rows for which a correlated subquery returns any row.

        Parameters
        ----------
        query : Any
            Callable receiving a fresh builder, another builder, or a ready-made
            select plan.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def orWhereExists[TModel: Model](
        cls: type[TModel],
        query: Any,
    ) -> ModelQueryBuilder[TModel]:
        """Add an OR-combined ``EXISTS`` condition.

        Parameters
        ----------
        query : Any
            Subquery source producing the correlated rows.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def whereNotExists[TModel: Model](
        cls: type[TModel],
        query: Any,
    ) -> ModelQueryBuilder[TModel]:
        """Keep rows for which a correlated subquery returns no row.

        Parameters
        ----------
        query : Any
            Subquery source producing the correlated rows.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def orWhereNotExists[TModel: Model](
        cls: type[TModel],
        query: Any,
    ) -> ModelQueryBuilder[TModel]:
        """Add an OR-combined ``NOT EXISTS`` condition.

        Parameters
        ----------
        query : Any
            Subquery source producing the correlated rows.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def join[TModel: Model](
        cls: type[TModel],
        table: str | TableDefinition,
        first: str | Callable[[JoinClause], object] | None = None,
        operator: str | None = None,
        second: str | None = None,
        *,
        alias: str | None = None,
    ) -> ModelQueryBuilder[TModel]:
        """Add an INNER JOIN to the query.

        Parameters
        ----------
        table : str | TableDefinition
            Table name to join, or its full definition.
        first : str | Callable[[JoinClause], object] | None, optional
            Left-hand column of the ON condition, or a callable receiving a join
            clause to declare several conditions.
        operator : str | None, optional
            Comparison operator relating both sides.
        second : str | None, optional
            Right-hand column of the ON condition.
        alias : str | None, optional
            Alias the joined table is referred to by.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def leftJoin[TModel: Model](
        cls: type[TModel],
        table: str | TableDefinition,
        first: str | Callable[[JoinClause], object] | None = None,
        operator: str | None = None,
        second: str | None = None,
        *,
        alias: str | None = None,
    ) -> ModelQueryBuilder[TModel]:
        """Add a LEFT OUTER JOIN to the query.

        Parameters
        ----------
        table : str | TableDefinition
            Table name to join, or its full definition.
        first : str | Callable[[JoinClause], object] | None, optional
            Left-hand column of the ON condition, or a join callable.
        operator : str | None, optional
            Comparison operator relating both sides.
        second : str | None, optional
            Right-hand column of the ON condition.
        alias : str | None, optional
            Alias the joined table is referred to by.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def rightJoin[TModel: Model](
        cls: type[TModel],
        table: str | TableDefinition,
        first: str | Callable[[JoinClause], object] | None = None,
        operator: str | None = None,
        second: str | None = None,
        *,
        alias: str | None = None,
    ) -> ModelQueryBuilder[TModel]:
        """Add a RIGHT OUTER JOIN to the query.

        Parameters
        ----------
        table : str | TableDefinition
            Table name to join, or its full definition.
        first : str | Callable[[JoinClause], object] | None, optional
            Left-hand column of the ON condition, or a join callable.
        operator : str | None, optional
            Comparison operator relating both sides.
        second : str | None, optional
            Right-hand column of the ON condition.
        alias : str | None, optional
            Alias the joined table is referred to by.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def fullJoin[TModel: Model](
        cls: type[TModel],
        table: str | TableDefinition,
        first: str | Callable[[JoinClause], object] | None = None,
        operator: str | None = None,
        second: str | None = None,
        *,
        alias: str | None = None,
    ) -> ModelQueryBuilder[TModel]:
        """Add a FULL OUTER JOIN to the query.

        Parameters
        ----------
        table : str | TableDefinition
            Table name to join, or its full definition.
        first : str | Callable[[JoinClause], object] | None, optional
            Left-hand column of the ON condition, or a join callable.
        operator : str | None, optional
            Comparison operator relating both sides.
        second : str | None, optional
            Right-hand column of the ON condition.
        alias : str | None, optional
            Alias the joined table is referred to by.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def crossJoin[TModel: Model](
        cls: type[TModel],
        table: str | TableDefinition,
        *,
        alias: str | None = None,
    ) -> ModelQueryBuilder[TModel]:
        """Add a CROSS JOIN to the query.

        Parameters
        ----------
        table : str | TableDefinition
            Table name to join, or its full definition.
        alias : str | None, optional
            Alias the joined table is referred to by.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def joinSub[TModel: Model](
        cls: type[TModel],
        query: Any,
        alias: str,
        first: str | Callable[[JoinClause], object] | None = None,
        operator: str | None = None,
        second: str | None = None,
    ) -> ModelQueryBuilder[TModel]:
        """Join a subquery as a derived table with an INNER JOIN.

        Parameters
        ----------
        query : Any
            Subquery source producing the derived table.
        alias : str
            Name the derived table is referred to by.
        first : str | Callable[[JoinClause], object] | None, optional
            Left-hand column of the ON condition, or a join callable.
        operator : str | None, optional
            Comparison operator relating both sides.
        second : str | None, optional
            Right-hand column of the ON condition.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def leftJoinSub[TModel: Model](
        cls: type[TModel],
        query: Any,
        alias: str,
        first: str | Callable[[JoinClause], object] | None = None,
        operator: str | None = None,
        second: str | None = None,
    ) -> ModelQueryBuilder[TModel]:
        """Join a subquery as a derived table with a LEFT OUTER JOIN.

        Parameters
        ----------
        query : Any
            Subquery source producing the derived table.
        alias : str
            Name the derived table is referred to by.
        first : str | Callable[[JoinClause], object] | None, optional
            Left-hand column of the ON condition, or a join callable.
        operator : str | None, optional
            Comparison operator relating both sides.
        second : str | None, optional
            Right-hand column of the ON condition.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def rightJoinSub[TModel: Model](
        cls: type[TModel],
        query: Any,
        alias: str,
        first: str | Callable[[JoinClause], object] | None = None,
        operator: str | None = None,
        second: str | None = None,
    ) -> ModelQueryBuilder[TModel]:
        """Join a subquery as a derived table with a RIGHT OUTER JOIN.

        Parameters
        ----------
        query : Any
            Subquery source producing the derived table.
        alias : str
            Name the derived table is referred to by.
        first : str | Callable[[JoinClause], object] | None, optional
            Left-hand column of the ON condition, or a join callable.
        operator : str | None, optional
            Comparison operator relating both sides.
        second : str | None, optional
            Right-hand column of the ON condition.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def orderBy[TModel: Model](
        cls: type[TModel],
        column: str,
        direction: str = "asc",
    ) -> ModelQueryBuilder[TModel]:
        """Add an ordering rule to the query.

        Parameters
        ----------
        column : str
            Column to sort by.
        direction : str, optional
            ``"asc"`` or ``"desc"``. Defaults to ascending.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def latest[TModel: Model](
        cls: type[TModel],
        column: str | None = None,
    ) -> ModelQueryBuilder[TModel]:
        """Order the query by a timestamp column in descending order.

        Parameters
        ----------
        column : str | None, optional
            Column to sort by. Defaults to the creation timestamp.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def oldest[TModel: Model](
        cls: type[TModel],
        column: str | None = None,
    ) -> ModelQueryBuilder[TModel]:
        """Order the query by a timestamp column in ascending order.

        Parameters
        ----------
        column : str | None, optional
            Column to sort by. Defaults to the creation timestamp.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def groupBy[TModel: Model](
        cls: type[TModel],
        *columns: str,
    ) -> ModelQueryBuilder[TModel]:
        """Add grouping columns to the query.

        Parameters
        ----------
        *columns : str
            Columns to group by.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def having[TModel: Model](
        cls: type[TModel],
        column: Any,
        *args: Any,
    ) -> ModelQueryBuilder[TModel]:
        """Add a post-grouping condition to the query.

        Parameters
        ----------
        column : Any
            Column name, mapping of equality pairs, or grouping callable.
        *args : Any
            Either the bound value, or an operator followed by a value.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def orHaving[TModel: Model](
        cls: type[TModel],
        column: Any,
        *args: Any,
    ) -> ModelQueryBuilder[TModel]:
        """Add an OR-combined post-grouping condition to the query.

        Parameters
        ----------
        column : Any
            Column name, mapping of equality pairs, or grouping callable.
        *args : Any
            Either the bound value, or an operator followed by a value.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def havingRaw[TModel: Model](
        cls: type[TModel],
        sql: str,
        bindings: dict[str, Any] | None = None,
    ) -> ModelQueryBuilder[TModel]:
        """Add a raw SQL post-grouping condition.

        Parameters
        ----------
        sql : str
            SQL fragment using named ``:param`` placeholders.
        bindings : dict[str, Any] | None, optional
            Values bound to the placeholders of the fragment.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def limit[TModel: Model](
        cls: type[TModel],
        value: int,
    ) -> ModelQueryBuilder[TModel]:
        """Limit the number of rows returned by the query.

        Parameters
        ----------
        value : int
            Maximum number of rows, must not be negative.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def offset[TModel: Model](
        cls: type[TModel],
        value: int,
    ) -> ModelQueryBuilder[TModel]:
        """Skip the given number of rows before returning results.

        Parameters
        ----------
        value : int
            Number of rows to skip, must not be negative.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def take[TModel: Model](
        cls: type[TModel],
        value: int,
    ) -> ModelQueryBuilder[TModel]:
        """Limit the number of rows returned by the query.

        Parameters
        ----------
        value : int
            Maximum number of rows, must not be negative.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def skip[TModel: Model](
        cls: type[TModel],
        value: int,
    ) -> ModelQueryBuilder[TModel]:
        """Skip rows before returning the query results.

        Parameters
        ----------
        value : int
            Number of rows to skip, must not be negative.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def forPage[TModel: Model](
        cls: type[TModel],
        page: int,
        per_page: int = 15,
    ) -> ModelQueryBuilder[TModel]:
        """Limit the query to a single page of results.

        Parameters
        ----------
        page : int
            Page number starting at 1.
        per_page : int, optional
            Number of items per page. Defaults to 15.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def lockForUpdate[TModel: Model](
        cls: type[TModel],
    ) -> ModelQueryBuilder[TModel]:
        """Lock the selected rows against concurrent writes.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def sharedLock[TModel: Model](cls: type[TModel]) -> ModelQueryBuilder[TModel]:
        """Lock the selected rows in shared mode.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def union[TModel: Model](
        cls: type[TModel],
        query: Any,
    ) -> ModelQueryBuilder[TModel]:
        """Append another query's rows, collapsing duplicates.

        Parameters
        ----------
        query : Any
            Subquery source whose rows are appended.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def unionAll[TModel: Model](
        cls: type[TModel],
        query: Any,
    ) -> ModelQueryBuilder[TModel]:
        """Append another query's rows, keeping duplicates.

        Parameters
        ----------
        query : Any
            Subquery source whose rows are appended.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    async def count(cls, column: str = "*") -> int:
        """Count the rows matched by the query.

        Parameters
        ----------
        column : str, optional
            Column to count. ``"*"`` counts every matching row.

        Returns
        -------
        int
            Number of matching rows.
        """

    async def exists(cls) -> bool:
        """Report whether the query matches at least one row.

        Returns
        -------
        bool
            ``True`` when a matching row exists.
        """

    async def doesntExist(cls) -> bool:
        """Report whether the query matches no rows.

        Returns
        -------
        bool
            ``True`` when no matching row exists.
        """

    async def max(cls, column: str) -> Any:
        """Return the maximum value of a column among matching rows.

        Parameters
        ----------
        column : str
            Column to aggregate.

        Returns
        -------
        Any
            Maximum value, or ``None`` without matches.
        """

    async def min(cls, column: str) -> Any:
        """Return the minimum value of a column among matching rows.

        Parameters
        ----------
        column : str
            Column to aggregate.

        Returns
        -------
        Any
            Minimum value, or ``None`` without matches.
        """

    async def avg(cls, column: str) -> float | None:
        """Return the average value of a column among matching rows.

        Parameters
        ----------
        column : str
            Column to aggregate.

        Returns
        -------
        float | None
            Average value, or ``None`` without matches.
        """

    async def sum(cls, column: str) -> Any:
        """Return the sum of a column among matching rows.

        Parameters
        ----------
        column : str
            Column to aggregate.

        Returns
        -------
        Any
            Sum of the values, or ``0`` without matches.
        """

    def withRelations[TModel: Model](
        cls: type[TModel],
        *names: str,
    ) -> ModelQueryBuilder[TModel]:
        """Load the specified relationships with each model.

        Parameters
        ----------
        *names : str
            Relationship method names declared on the model.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def load[TModel: Model](
        cls: type[TModel],
        *names: str,
    ) -> ModelQueryBuilder[TModel]:
        """Load the specified relationships with the query results.

        Parameters
        ----------
        *names : str
            Relationship method names declared on the model.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def withoutGlobalScope[TModel: Model](
        cls: type[TModel],
        name: str,
    ) -> ModelQueryBuilder[TModel]:
        """Disable one global scope for this query.

        Parameters
        ----------
        name : str
            Name the global scope was registered under.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def withoutGlobalScopes[TModel: Model](
        cls: type[TModel],
        *names: str,
    ) -> ModelQueryBuilder[TModel]:
        """Disable several global scopes, or every one of them.

        Parameters
        ----------
        *names : str
            Scope names to disable. Empty disables all of them.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def scope[TModel: Model](
        cls: type[TModel],
        name: str,
        *args: Any,
        **kwargs: Any,
    ) -> ModelQueryBuilder[TModel]:
        """Apply a local scope by name.

        Parameters
        ----------
        name : str
            Scope name, without the ``scope`` prefix.
        *args : Any
            Positional arguments forwarded to the scope.
        **kwargs : Any
            Keyword arguments forwarded to the scope.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def withTrashed[TModel: Model](cls: type[TModel]) -> ModelQueryBuilder[TModel]:
        """Include soft deleted rows in the query results.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def onlyTrashed[TModel: Model](cls: type[TModel]) -> ModelQueryBuilder[TModel]:
        """Restrict the query to soft deleted rows.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    def withoutTrashed[TModel: Model](
        cls: type[TModel],
    ) -> ModelQueryBuilder[TModel]:
        """Exclude soft-deleted rows from the query results.

        Returns
        -------
        ModelQueryBuilder[TModel]
            A query builder bound to the calling model class.
        """

    async def get[TModel: Model](cls: type[TModel]) -> Collection[TModel]:
        """Execute the query and hydrate every matching row.

        Returns
        -------
        Collection[TModel]
            Collection of hydrated model instances.
        """

    async def value(cls, column: str) -> Any:
        """Return a single column value of the first matching row.

        Parameters
        ----------
        column : str
            Column whose value is returned.

        Returns
        -------
        Any
            Column value, or ``None`` without matches.
        """

    async def pluck(cls, column: str) -> Collection[Any]:
        """Return one column of every matching row.

        Parameters
        ----------
        column : str
            Column whose values are collected.

        Returns
        -------
        Collection[Any]
            Collection of column values.
        """

    async def paginate[TModel: Model](
        cls: type[TModel],
        page: int = 1,
        per_page: int = 15,
    ) -> Paginator[TModel]:
        """Execute the query returning a length-aware page of results.

        Parameters
        ----------
        page : int, optional
            Page number starting at 1. Defaults to the first page.
        per_page : int, optional
            Number of items per page. Defaults to 15.

        Returns
        -------
        Paginator[TModel]
            Page of hydrated models with pagination metadata.
        """
