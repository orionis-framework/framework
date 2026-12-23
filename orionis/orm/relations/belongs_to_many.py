# ruff: noqa: ANN401, PLR0913, SLF001, TC001
# Preserve dynamic pivot identities, explicit keys, and private connection state.
# Retain runtime annotations for the relation interface.
"""Link models through an intermediate pivot table."""

import orionis.orm as _orm
import asyncio
from collections import defaultdict
from collections.abc import Iterable, Sequence
from typing import Any, Self
from orionis.orm.contracts.belongs_to_many_relation import IBelongsToManyRelation
from orionis.orm.metaclass import snake_case
from orionis.orm.query.raw_builder import RawQueryBuilder
from orionis.orm.relations.relation import Relation
from orionis.orm.schema.table import TableProjection
from orionis.support.types.collection import Collection
from orionis.orm.query.expressions import AggregateFunction, WhereClause


class BelongsToManyRelation[TRelated: _orm.Model](
    Relation[TRelated, Collection[TRelated]],
    IBelongsToManyRelation[TRelated],
):
    """
    Link models through an intermediate pivot table.

    Mirrors Eloquent's ``BelongsToMany``, with one deliberate difference:
    instead of compiling a single ``JOIN`` against the pivot table (which
    would require the SQL compiler to alias projected columns to avoid
    name collisions between both tables -- a feature it does not have
    yet), this relationship resolves in two steps:

    1. Query the pivot table for the related keys linked to the parent
       key(s) involved (:class:`orionis.orm.query.raw_builder.RawQueryBuilder`, since
       the pivot table
       has no model).
    2. Query the related model table with ``whereIn(related_key, ids)``,
       reusing the regular, fully hydrated
       :class:`orionis.orm.query.ModelQueryBuilder` machinery.

    Composite pivot keys are out of scope: like the rest of the ORM,
    every key involved is a single column.
    """

    __slots__ = (
        "_foreign_pivot_key",
        "_parent_key",
        "_parent_keys",
        "_pivot_constraint",
        "_pivot_wheres",
        "_prepare_lock",
        "_prepared",
        "_related_key",
        "_related_map",
        "_related_pivot_key",
        "_table",
    )
    """Declare the instance attribute slots reserved by this class."""

    def __init__(
        self,
        parent: _orm.Model,
        related: type[TRelated],
        table: str | None,
        foreign_pivot_key: str | None,
        related_pivot_key: str | None,
        parent_key: str | None,
        related_key: str | None,
    ) -> None:
        """
        Bind the relationship.

        Parameters
        ----------
        parent : orionis.orm.Model
            Model instance the relationship is accessed from.
        related : type of orionis.orm.Model
            Model class the relationship targets.
        table : str or None
            Pivot table name; defaults to both model names in
            snake_case, singular, joined by ``"_"`` in alphabetical
            order (for instance ``role_user``).
        foreign_pivot_key : str or None
            Pivot column referencing the parent; defaults to
            ``snake_case(ParentClass) + "_id"``.
        related_pivot_key : str or None
            Pivot column referencing the related row; defaults to
            ``snake_case(RelatedClass) + "_id"``.
        parent_key : str or None
            Column on the parent matched against ``foreign_pivot_key``;
            defaults to the parent's primary key.
        related_key : str or None
            Column on the related table matched against
            ``related_pivot_key``; defaults to the related model's
            primary key.

        Returns
        -------
        None
            No return value.
        """
        parent_cls = type(parent)
        self._table = table or self._defaultPivotTable(parent_cls, related)
        """
        Pivot table name; defaults to both model names in snake_case, singular,
        joined by ``"_"`` in alphabetical order (for instance ``role_user``).
        """
        self._foreign_pivot_key = (
            foreign_pivot_key or f"{snake_case(parent_cls.__name__)}_id"
        )
        """
        Pivot column referencing the parent; defaults to ``snake_case(ParentClass) +
        "_id"``.
        """
        self._related_pivot_key = (
            related_pivot_key or f"{snake_case(related.__name__)}_id"
        )
        """
        Pivot column referencing the related row; defaults to
        ``snake_case(RelatedClass) + "_id"``.
        """
        self._parent_key = parent_key or parent_cls.__meta__.primary_key
        """
        Column on the parent matched against ``foreign_pivot_key``; defaults to the
        parent's primary key.
        """
        self._related_key = related_key or related.__meta__.primary_key
        """
        Column on the related table matched against ``related_pivot_key``; defaults
        to the related model's primary key.
        """
        self._parent_keys: tuple[Any, ...] = ()
        """Parent identifiers participating in the relation query."""
        self._pivot_wheres: list[tuple[str, tuple[Any, ...]]] = []
        """Predicates applied to the relation pivot table."""
        self._related_map: dict[Any, list[Any]] = {}
        """Related models indexed for assignment to their parent objects."""
        self._pivot_constraint: WhereClause | None = None
        """Constraint used to scope the pivot-table query."""
        self._prepare_lock: asyncio.Lock | None = None
        """Lock coordinating one-time preparation of the relation query."""
        self._prepared = False
        """Prepared flag used by ``BelongsToManyRelation``."""
        super().__init__(parent, related)

    @staticmethod
    def _defaultPivotTable(
        parent_cls: type[_orm.Model],
        related: type[_orm.Model],
    ) -> str:
        """
        Derive the conventional pivot table name for two model classes.

        Parameters
        ----------
        parent_cls : type of orionis.orm.Model
            Parent model class.
        related : type of orionis.orm.Model
            Related model class.

        Returns
        -------
        str
            Both class names in snake_case, alphabetically joined by
            ``"_"``.
        """
        names = sorted((snake_case(parent_cls.__name__), snake_case(related.__name__)))
        return "_".join(names)

    # ── Relation template methods ────────────────────────────────────────────

    def addConstraints(self) -> None:
        """
        Capture the parent key used to resolve the pivot rows.

        The pivot query itself is deferred to
        :meth:`orionis.orm.relations.BelongsToManyRelation.get`/other
        terminals, since resolving it requires an awaited query the
        constructor cannot perform.

        Returns
        -------
        None
            No return value.
        """
        value = getattr(self._parent, self._parent_key)
        self._parent_keys = (value,) if value is not None else ()

    def addEagerConstraints(self, models: Sequence[_orm.Model]) -> None:
        """
        Capture every parent key involved in an eager-loaded batch.

        Parameters
        ----------
        models : sequence of orionis.orm.Model
            Parent instances being eager loaded together.

        Returns
        -------
        None
            No return value.
        """
        keys = {
            value
            for model in models
            if (value := getattr(model, self._parent_key)) is not None
        }
        self._invalidatePivot()
        self._parent_keys = tuple(keys)
        self._eager_keys_empty = not keys
        """Whether eager loading has no parent keys to query."""

    def _pivotQuery(self) -> RawQueryBuilder:
        """
        Build a model-less query targeting the pivot table.

        Returns
        -------
        orionis.orm.query.raw_builder.RawQueryBuilder
            Fresh builder bound to the pivot table and the connection
            the relationship runs on.
        """
        builder = RawQueryBuilder()
        if self._connection_name is not None:
            builder.connection(self._connection_name)
        builder._resolved_connection = self._resolved_connection
        builder._connection_manager = self._connection_manager
        return builder.table(self._table)

    def _pivotKeyQuery(self) -> RawQueryBuilder:
        """Prepare a lookup that only reads the two pivot keys.

        Returns
        -------
        orionis.orm.query.raw_builder.RawQueryBuilder
            Key lookup with known model types, or the subclass's custom query.
        """
        builder = self._pivotQuery()
        # Custom builders can reference additional pivot columns or another table.
        if type(self)._pivotQuery is not BelongsToManyRelation._pivotQuery:
            return builder
        parent = self._parent.__meta__.table.columns.get(self._parent_key)
        related = self._model.__meta__.table.columns.get(self._related_key)
        if parent is None or related is None:
            return builder
        target = builder.toPlan().table
        return builder.table(
            TableProjection(
                name=target.name,
                schema=target.schema,
                columns={
                    self._foreign_pivot_key: parent,
                    self._related_pivot_key: related,
                },
            ),
        )

    async def getResults(self) -> Collection[TRelated]:
        """
        Retrieve every related row linked to the parent instance.

        Returns
        -------
        orionis.support.types.Collection
            Related models; empty when the parent has no key or no
            pivot row links it to anything.
        """
        return await self.get()

    def match(
        self,
        models: Sequence[_orm.Model],
        results: Collection[TRelated],
        name: str,
    ) -> None:
        """
        Attach the matching related rows to each parent instance.

        Parameters
        ----------
        models : sequence of orionis.orm.Model
            Parent instances being eager loaded together.
        results : orionis.support.types.Collection
            Related rows produced by ``getEager``.
        name : str
            Relationship name the results are stored under.

        Returns
        -------
        None
            No return value.
        """
        parents_by_related: dict[Any, set[Any]] = defaultdict(set)
        for parent_key, related_keys in self._related_map.items():
            for related_key in related_keys:
                parents_by_related[related_key].add(parent_key)
        grouped: dict[Any, list[TRelated]] = defaultdict(list)
        for row in results:
            for parent_key in parents_by_related.get(
                getattr(row, self._related_key),
                (),
            ):
                grouped[parent_key].append(row)
        for model in models:
            parent_value = getattr(model, self._parent_key)
            model.setRelation(name, Collection(grouped.get(parent_value)))

    # ── Pivot resolution ──────────────────────────────────────────────────

    async def _prepare(self) -> bool:
        """
        Resolve the pivot rows once and constrain the query to their ids.

        Idempotent: repeated terminal calls on the same relationship
        instance reuse the first resolution instead of re-querying the
        pivot table.

        Returns
        -------
        bool
            ``True`` when at least one related id was found.
        """
        if self._prepared:
            return bool(self._related_map)
        if self._prepare_lock is None:
            self._prepare_lock = asyncio.Lock()
        async with self._prepare_lock:
            if not self._prepared:
                mapping = await self._resolvePivotMap()
                related_ids = {
                    related_id for ids in mapping.values() for related_id in ids
                }
                self.whereIn(self._related_key, related_ids)
                self._pivot_constraint = self._plan.wheres[-1]
                self._related_map = mapping
                self._prepared = True
        return bool(self._related_map)

    def _invalidatePivot(self) -> None:
        """
        Discard the resolved pivot rows and generated membership clause.

        Returns
        -------
        None
            No return value.
        """
        constraint = self._pivot_constraint
        if constraint is not None:
            self._plan.wheres = [
                clause for clause in self._plan.wheres if clause is not constraint
            ]
        self._pivot_constraint = None
        self._related_map = {}
        self._prepared = False

    def clone(self) -> Self:
        """
        Copy query clauses and pivot filters into an independent builder.

        Returns
        -------
        typing.Self
            Independent relationship builder with copied query state.
        """
        duplicate = super().clone()
        duplicate._pivot_wheres = self._pivot_wheres.copy()
        duplicate._prepare_lock = None
        return duplicate

    async def _resolvePivotMap(self) -> dict[Any, list[Any]]:
        """
        Query the pivot table for the rows linking the captured parents.

        Returns
        -------
        dict
            Related ids grouped by the parent key that links to them.
        """
        if not self._parent_keys:
            return {}
        builder = self._pivotQuery() if self._pivot_wheres else self._pivotKeyQuery()
        builder.select(self._foreign_pivot_key, self._related_pivot_key)
        builder.whereIn(self._foreign_pivot_key, self._parent_keys)
        for column, args in self._pivot_wheres:
            builder.where(column, *args)
        rows = await builder.get()

        mapping: dict[Any, list[Any]] = defaultdict(list)
        foreign_key = self._foreign_pivot_key
        related_key = self._related_pivot_key
        for row in rows:
            mapping[row[foreign_key]].append(row[related_key])
        return mapping

    # ── Terminals resolving the pivot table before the related query ───────

    async def get(self) -> Collection[TRelated]:
        """
        Execute the query and hydrate every linked related row.

        Returns
        -------
        orionis.support.types.Collection
            Collection of hydrated related model instances.
        """
        if not await self._prepare():
            return Collection([])
        return await super().get()

    async def first(self) -> TRelated | None:
        """
        Execute the query and hydrate only the first linked related row.

        Returns
        -------
        orionis.orm.Model or None
            First linked related model, or ``None`` without matches.
        """
        if not await self._prepare():
            return None
        return await super().first()

    async def _aggregate(
        self,
        function: AggregateFunction,
        column: str,
    ) -> Any:
        """
        Constrain an aggregate query to the resolved pivot membership.

        Parameters
        ----------
        function : orionis.orm.query.AggregateFunction
            Aggregate operation to perform.
        column : str
            Related-model column passed to the aggregate operation.

        Returns
        -------
        typing.Any
            Result returned by the query builder's aggregate operation.
        """
        await self._prepare()
        return await super()._aggregate(function, column)

    async def update(self, values: dict[str, Any]) -> int:
        """
        Update related records linked through the pivot table.

        Parameters
        ----------
        values : dict of str ``to`` typing.Any
            Column values to apply to the linked related records.

        Returns
        -------
        int
            Number of related records updated.
        """
        await self._prepare()
        return await super().update(values)

    async def delete(self) -> int:
        """
        Delete related records linked through the pivot table.

        Returns
        -------
        int
            Number of linked related records deleted.
        """
        await self._prepare()
        return await super().delete()

    async def forceDelete(self) -> int:
        """
        Permanently delete records linked through the pivot table.

        Returns
        -------
        int
            Number of linked related records permanently deleted.
        """
        await self._prepare()
        return await super().forceDelete()

    async def exists(self) -> bool:
        """
        Report whether at least one related row is linked.

        Returns
        -------
        bool
            ``True`` when a linked related row exists.
        """
        if not await self._prepare():
            return False
        return await super().exists()

    # ── Pivot filtering ──────────────────────────────────────────────────────

    def wherePivot(
        self,
        column: str,
        *args: Any,
    ) -> Self:
        """
        Filter the pivot rows considered by this relationship query.

        Parameters
        ----------
        column : str
            Pivot table column name.
        *args : typing.Any
            Either the bound value, or an operator followed by a value.

        Returns
        -------
        orionis.orm.relations.BelongsToManyRelation
            The same relationship, enabling fluent chaining.
        """
        self._invalidatePivot()
        self._pivot_wheres.append((column, args))
        return self

    # ── Pivot mutation ───────────────────────────────────────────────────────

    async def attach(
        self,
        ids: Any,
        attributes: dict[str, Any] | None = None,
    ) -> int:
        """
        Link the parent to the given related records via the pivot table.

        Parameters
        ----------
        ids : typing.Any
            A related id, model instance, iterable of either, or a
            mapping of id (or model) to per-row pivot attributes.
        attributes : dict or None, optional
            Extra pivot column values applied to every inserted row when
            ``ids`` is not already a mapping.

        Returns
        -------
        int
            Number of pivot rows inserted.
        """
        parent_value = getattr(self._parent, self._parent_key)
        rows: list[dict[str, Any]] = []
        if isinstance(ids, dict):
            for key, extra in ids.items():
                rows.append(
                    {
                        **extra,
                        self._foreign_pivot_key: parent_value,
                        self._related_pivot_key: self._extractId(key),
                    },
                )
        else:
            rows.extend(
                {
                    **(attributes or {}),
                    self._foreign_pivot_key: parent_value,
                    self._related_pivot_key: related_id,
                }
                for related_id in self._normalizeIds(ids)
            )
        if not rows:
            return 0
        builder = self._pivotQuery()
        result = await builder.insert(rows)
        self._invalidatePivot()
        return result.row_count

    async def detach(self, ids: Any = None) -> int:
        """
        Unlink the parent from the given related records.

        Parameters
        ----------
        ids : typing.Any, optional
            A related id, model instance, or iterable of either;
            ``None`` detaches every related record currently linked.

        Returns
        -------
        int
            Number of pivot rows deleted.
        """
        parent_value = getattr(self._parent, self._parent_key)
        builder = self._pivotQuery()
        builder.where(self._foreign_pivot_key, parent_value)
        if ids is not None:
            id_list = self._normalizeIds(ids)
            if not id_list:
                return 0
            builder.whereIn(self._related_pivot_key, id_list)
        result = await builder.delete()
        self._invalidatePivot()
        return result

    async def sync(self, ids: Iterable[Any]) -> dict[str, list[Any]]:
        """
        Attach exactly the given records, detaching every other one.

        Parameters
        ----------
        ids : collections.abc.Iterable
            Related ids or model instances that must remain attached.

        Returns
        -------
        dict of str ``to`` list
            ``"attached"`` and ``"detached"`` related id lists.
        """
        target = set(self._normalizeIds(ids))
        current = set(await self._currentRelatedIds())
        to_attach = target - current
        to_detach = current - target
        if to_detach:
            await self.detach(list(to_detach))
        if to_attach:
            await self.attach(list(to_attach))
        return {
            "attached": sorted(to_attach, key=str),
            "detached": sorted(to_detach, key=str),
        }

    async def toggle(self, ids: Iterable[Any]) -> dict[str, list[Any]]:
        """
        Attach ids not currently linked, detach ids that already are.

        Parameters
        ----------
        ids : collections.abc.Iterable
            Related ids or model instances to toggle.

        Returns
        -------
        dict of str ``to`` list
            ``"attached"`` and ``"detached"`` related id lists.
        """
        id_list = self._normalizeIds(ids)
        current = set(await self._currentRelatedIds())
        to_attach = [related_id for related_id in id_list if related_id not in current]
        to_detach = [related_id for related_id in id_list if related_id in current]
        if to_detach:
            await self.detach(to_detach)
        if to_attach:
            await self.attach(to_attach)
        return {"attached": to_attach, "detached": to_detach}

    async def _currentRelatedIds(self) -> list[Any]:
        """
        Query the pivot table for the related ids currently linked.

        Returns
        -------
        list
            Related ids currently linked to the parent instance.
        """
        parent_value = getattr(self._parent, self._parent_key)
        builder = self._pivotKeyQuery()
        builder.where(self._foreign_pivot_key, parent_value)
        builder.select(self._related_pivot_key)
        rows = await builder.get()
        return [row[self._related_pivot_key] for row in rows]

    def _normalizeIds(self, ids: Any) -> list[Any]:
        """
        Normalize a scalar, model, or iterable of either into id values.

        Parameters
        ----------
        ids : typing.Any
            A related id, model instance, or iterable of either.

        Returns
        -------
        list
            Related id values.
        """
        if isinstance(ids, Iterable) and not isinstance(ids, (str, bytes, dict)):
            return [self._extractId(item) for item in ids]
        return [self._extractId(ids)]

    def _extractId(self, item: Any) -> Any:
        """
        Extract the related key value from a scalar or model instance.

        Parameters
        ----------
        item : typing.Any
            Related id, or a model instance to read the related key from.

        Returns
        -------
        typing.Any
            Related id value.
        """
        if isinstance(item, _orm.Model):
            return getattr(item, self._related_key)
        return item
