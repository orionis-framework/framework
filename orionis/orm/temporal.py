# ruff: noqa: TC001, TC002, TC003
# Keep annotations resolvable by model and database introspection.
"""Apply temporal casts and storage rules to models and SQL bindings."""

from __future__ import annotations
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, time, timezone
import pendulum
from orionis.orm.schema.column import ColumnDefinition
from orionis.orm.schema.types import ColumnType
from orionis.support.facades import DateTime


def cast_datetime(value: object) -> pendulum.DateTime:
    """
    Cast a raw value to ``datetime``.

    Parameters
    ----------
    value : typing.Any
        Datetime instance, ISO-8601 string, or POSIX timestamp.

    Returns
    -------
    ``pendulum.DateTime``
        Datetime in the application timezone.
    """
    if isinstance(value, (int, float)):
        return DateTime.fromTimestamp(value)
    if not isinstance(value, datetime):
        value = datetime.fromisoformat(str(value))
    return DateTime.fromDatetime(value)


def _cast_timestamp(value: object) -> pendulum.DateTime | bytes:
    """
    Interpret SQL TIMESTAMP values using their driver representation.

    Parameters
    ----------
    value : object
        Timestamp to normalize to the application time zone.

    Returns
    -------
    ``pendulum.DateTime`` or bytes
        Application-local datetime or SQL Server rowversion bytes.
    """
    return value if isinstance(value, bytes) else cast_datetime(value)


def cast_date(value: object) -> date:
    """
    Cast a raw value to ``date``.

    Parameters
    ----------
    value : typing.Any
        Date, datetime, or ISO-8601 string.

    Returns
    -------
    datetime.date
        Date representation of the value.

    Raises
    ------
    ValueError
        If the input string is not an ISO calendar date.
    """
    if isinstance(value, datetime):
        return DateTime.fromDatetime(value).date()
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value))
    except ValueError:
        return cast_datetime(value).date()


def cast_time(value: object) -> time:
    """
    Extract the application-local clock time from a dated instant.

    Parameters
    ----------
    value : object
        Time or timestamp to read as a local clock value.

    Returns
    -------
    datetime.time
        Local time component or the original time for a civil input.
    """
    if isinstance(value, time):
        return value
    if isinstance(value, datetime):
        return DateTime.fromDatetime(value).time()
    try:
        return time.fromisoformat(str(value))
    except ValueError:
        return cast_datetime(value).time()


def _cast_zoned_time(value: object) -> time:
    """
    Keep the offset in effect on the date of a full timestamp.

    Parameters
    ----------
    value : object
        Time or timestamp whose UTC offset must be preserved.

    Returns
    -------
    datetime.time
        Offset-bearing local clock time, or the supplied standalone time.
    """
    if isinstance(value, time):
        return value
    if not isinstance(value, datetime):
        try:
            return time.fromisoformat(str(value))
        except ValueError:
            pass
    local = cast_datetime(value)
    return local.time().replace(tzinfo=timezone(local.utcoffset()))


_TEMPORAL_CASTS: dict[ColumnType, Callable[[object], date | time | bytes]] = {
    ColumnType.DATETIME: cast_datetime,
    ColumnType.TIMESTAMP: _cast_timestamp,
    ColumnType.DATE: cast_date,
    ColumnType.TIME: cast_time,
}
"""Default model casts for temporal SQL column types."""

_TEXT_TYPES = frozenset(
    {
        ColumnType.CHAR,
        ColumnType.CLOB,
        ColumnType.NCHAR,
        ColumnType.NVARCHAR,
        ColumnType.STRING,
        ColumnType.TEXT,
        ColumnType.UNICODE,
        ColumnType.UNICODE_TEXT,
        ColumnType.VARCHAR,
    },
)
"""SQL text types that can store an explicitly requested temporal cast."""


@dataclass(frozen=True, slots=True)
class DateTimeStorage:
    """
    Bind a datetime according to its column's storage policy.

    Attributes
    ----------
    aware : bool
        Whether the column accepts a datetime with an offset.
    cast : collections.abc.Callable
        Convert input to the temporal type of the column in application time.
    as_text : bool
        Write ISO text when a model declares a temporal cast on a text column.
    """

    aware: bool
    cast: Callable[[object], date | time | bytes]
    as_text: bool = False

    @classmethod
    def forColumn(
        cls,
        column: ColumnDefinition,
        model_cast: Callable | None = None,
    ) -> DateTimeStorage | None:
        """
        Resolve temporal storage from the SQL type and optional model cast.

        Parameters
        ----------
        column : ColumnDefinition
            Column definition that determines the storage format.
        model_cast : Callable or None, optional
            Explicit conversion configured on the model, if any.

        Returns
        -------
        DateTimeStorage or None
            Applicable storage rule, or None for a non-temporal field.
        """
        cast = _TEMPORAL_CASTS.get(column.column_type)
        if column.column_type is ColumnType.TIME and column.timezone:
            cast = _cast_zoned_time
        if cast is not None:
            return cls(aware=column.timezone, cast=cast)
        if column.column_type in _TEXT_TYPES and model_cast in (
            cast_date,
            cast_datetime,
            cast_time,
        ):
            return cls(aware=True, cast=model_cast, as_text=True)
        return None

    def bind(self, value: object) -> object:
        """
        Prepare a temporal value for the driver, retaining SQL expressions.

        Parameters
        ----------
        value : typing.Any
            Temporal value, ISO text, POSIX timestamp or SQL expression.

        Returns
        -------
        typing.Any
            Value using the timezone representation accepted by the column.

        Raises
        ------
        ValueError
            If a string cannot be parsed as an ISO datetime.
        """
        if not isinstance(value, (date, time, str, int, float)):
            return value
        local = self.cast(value)
        if self.as_text and isinstance(local, (date, time)):
            return local.isoformat()
        if isinstance(local, datetime):
            clock = local.timetz()
            if not self.aware:
                clock = clock.replace(tzinfo=None)
            return datetime.combine(local.date(), clock)
        if isinstance(local, time) and not self.aware and local.tzinfo is not None:
            return local.replace(tzinfo=None)
        return local
