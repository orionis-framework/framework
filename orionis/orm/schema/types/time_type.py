"""Store Python ``datetime.time`` values."""

from __future__ import annotations
from datetime import time
from orionis.orm.schema.column.definition import ColumnDefinition
from orionis.orm.schema.types.column_type import ColumnType


class Time[TValue = time](ColumnDefinition[TValue]):
    """Store Python ``datetime.time`` values."""

    __slots__ = ()
    """Declare that this class introduces no additional instance slots."""

    def __init__(self) -> None:
        """
        Initialize a time column definition.

        Returns
        -------
        None
            This method does not return a value.
        """
        super().__init__(ColumnType.TIME)
