"""Represent the SQL ``TIMESTAMP`` type."""

from __future__ import annotations
from datetime import datetime
from orionis.orm.schema.column.definition import ColumnDefinition
from orionis.orm.schema.column.options import ColumnOptions
from orionis.orm.schema.types.column_type import ColumnType


class StrictTimestamp[TValue = datetime](ColumnDefinition[TValue]):
    """Represent the SQL ``TIMESTAMP`` type."""

    __slots__ = ()
    """Declare that this class introduces no additional instance slots."""

    def __init__(self, *, timezone: bool = False) -> None:
        """
        Construct a new TIMESTAMP.

        Parameters
        ----------
        timezone : bool, optional
            Whether the TIMESTAMP type should enable timezone support,
            if available on the target database.

        Returns
        -------
        None
            This method does not return a value.
        """
        super().__init__(ColumnType.TIMESTAMP, ColumnOptions(timezone=timezone))
