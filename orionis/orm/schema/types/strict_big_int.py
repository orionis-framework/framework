"""Represent the SQL ``BIGINT`` type."""

from __future__ import annotations
from orionis.orm.schema.column.definition import ColumnDefinition
from orionis.orm.schema.types.column_type import ColumnType


class StrictBigInt[TValue = int](ColumnDefinition[TValue]):
    """Represent the SQL ``BIGINT`` type."""

    __slots__ = ()
    """Declare that this class introduces no additional instance slots."""

    def __init__(self) -> None:
        """
        Initialize a BIGINT column definition.

        Returns
        -------
        None
            This method does not return a value.
        """
        super().__init__(ColumnType.BIGINT)
