"""
Preserve Oracle timestamp instants across database session timezones.

Store the application offset and preserve instants across driver conversions.
"""

from __future__ import annotations
from datetime import UTC, datetime
from typing import TYPE_CHECKING
from sqlalchemy import TIMESTAMP, cast, func, literal_column
from sqlalchemy.types import TypeDecorator
from orionis.orm.temporal import cast_datetime
from orionis.support.facades.datetime import DateTime

if TYPE_CHECKING:
    from sqlalchemy.engine.interfaces import Dialect
    from sqlalchemy.sql.elements import BindParameter, ColumnElement


class OracleZonedTimestamp(TypeDecorator[datetime]):
    """
    Bind and read Oracle TIMESTAMP WITH TIME ZONE in the application zone.

    The driver binds Python datetimes without their offsets and returns
    timestamps without timezone metadata.
    """

    impl = TIMESTAMP(timezone=True)
    """Declare the underlying Oracle timestamp type with timezone support."""
    cache_ok = True
    """Allow SQLAlchemy to cache statements that use this stateless type."""

    def _bindValue(
        self,
        value: datetime | str | float | None,
        _dialect: Dialect,
    ) -> datetime | None:
        """
        Normalize an input instant before the driver discards its offset.

        Parameters
        ----------
        value : datetime.datetime or str or float or None
            Datetime, ISO text or epoch. Interpret naive inputs in the application zone.
        _dialect : ``sqlalchemy.engine.Dialect``
            Oracle dialect supplied by SQLAlchemy.

        Returns
        -------
        datetime.datetime or None
            UTC wall time, or None for SQL NULL.
        """
        if value is None:
            return None
        return cast_datetime(value).astimezone(UTC).replace(tzinfo=None)

    def _bindExpression(self, bindvalue: BindParameter) -> ColumnElement:
        """
        Store the application's numeric offset at the supplied instant.

        Parameters
        ----------
        bindvalue : ``sqlalchemy.sql.elements.BindParameter``
            UTC wall time passed to the timestamp driver variable.

        Returns
        -------
        ``sqlalchemy.sql.elements.ColumnElement``
            Oracle timestamp with its application offset and fractional seconds.
        """
        instant = func.from_tz(cast(bindvalue, TIMESTAMP()), literal_column("'+00:00'"))
        local = instant.op("AT TIME ZONE")(literal_column("SESSIONTIMEZONE"))
        # Thin-mode drivers cannot fetch region-encoded TSTZ values directly.
        # Persist the offset for this instant, including either side of a fold.
        mask = literal_column("""'YYYY-MM-DD"T"HH24:MI:SS.FF6TZH:TZM'""")
        return func.to_timestamp_tz(func.to_char(local, mask), mask)

    def _columnExpression(self, column: ColumnElement) -> ColumnElement:
        """
        Extract the UTC instant before the driver decodes an Oracle timestamp.

        Parameters
        ----------
        column : ``sqlalchemy.sql.elements.ColumnElement``
            Zoned timestamp, including values stored with nonzero offsets.

        Returns
        -------
        ``sqlalchemy.sql.elements.ColumnElement``
            UTC timestamp projection with the result processor attached.
        """
        return func.sys_extract_utc(column, type_=self)

    def _readValue(self, value: datetime | None, _dialect: Dialect) -> datetime | None:
        """
        Present an instant extracted by Oracle in the application timezone.

        Parameters
        ----------
        value : datetime.datetime or None
            UTC wall time returned by the driver.
        _dialect : ``sqlalchemy.engine.Dialect``
            Oracle dialect supplied by SQLAlchemy.

        Returns
        -------
        datetime.datetime or None
            Aware application datetime, or None for SQL NULL.
        """
        if value is None:
            return None
        return DateTime.fromDatetime(value.replace(tzinfo=UTC))

    process_bind_param = _bindValue
    bind_expression = _bindExpression
    column_expression = _columnExpression
    process_result_value = _readValue
