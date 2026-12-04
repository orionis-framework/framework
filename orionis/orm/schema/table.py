# Resolve public dataclass field and constructor annotations at runtime.
# ruff: noqa: TC001
"""Framework-agnostic description of a database table."""

from __future__ import annotations
from dataclasses import dataclass, field
from orionis.orm.schema.column import ColumnDefinition
from orionis.orm.schema.constraints import (
    CompositeForeignKey,
    TableIndex,
    UniqueConstraint,
)


@dataclass(frozen=True, slots=True, eq=False)
class TableDefinition:
    """
    Framework-agnostic description of a database table.

    Built once per model by the metaclass and consumed by the database
    compiler to produce engine-specific SQL. It carries no reference to
    the underlying SQL toolkit.

    Attributes
    ----------
    name : str
        Logical table name without any connection prefix.
    columns : dict of str ``to`` orionis.orm.schema.column.ColumnDefinition
        Column definitions keyed by attribute name.
    primary_key : str
        Name of the primary key column, when it is a single column.
    schema : str or None
        Database schema owning the table, or ``None`` for the default.
    comment : str or None
        Descriptive comment rendered alongside the table DDL.
    composite_primary_key : tuple of str or None
        Column names forming a multi-column primary key. When set, it
        takes precedence over the single-column ``primary_key``.
    unique_constraints : tuple of orionis.orm.schema.constraints.UniqueConstraint
        Composite ``UNIQUE`` constraints spanning multiple columns.
    foreign_keys : tuple of orionis.orm.schema.constraints.CompositeForeignKey
        Multi-column foreign key constraints.
    indexes : tuple of orionis.orm.schema.constraints.TableIndex
        Composite indexes spanning multiple columns.
    """

    name: str
    columns: dict[str, ColumnDefinition] = field(default_factory=dict)
    primary_key: str = "id"
    schema: str | None = None
    comment: str | None = None
    composite_primary_key: tuple[str, ...] | None = None
    unique_constraints: tuple[UniqueConstraint, ...] = ()
    foreign_keys: tuple[CompositeForeignKey, ...] = ()
    indexes: tuple[TableIndex, ...] = ()

    def columnNames(self) -> tuple[str, ...]:
        """
        Return the declared column names in definition order.

        Returns
        -------
        tuple of str
            Ordered column names.
        """
        return tuple(self.columns)

    def hasColumn(self, name: str) -> bool:
        """
        Report whether a column is declared on the table.

        Parameters
        ----------
        name : str
            Column name to look up.

        Returns
        -------
        bool
            ``True`` when the column exists in the definition.
        """
        return name in self.columns


class TableProjection(TableDefinition):
    """Known column types for one query that selects part of a physical table."""

    __slots__ = ()
    """Use the existing table fields without introducing additional state."""
