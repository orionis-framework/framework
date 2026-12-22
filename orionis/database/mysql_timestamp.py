"""Preserve zoned MySQL TIMESTAMP instants across repeated local times."""

from __future__ import annotations
from decimal import Decimal
from typing import TYPE_CHECKING
from sqlalchemy import Numeric, String, func
from sqlalchemy.dialects.mysql import TIMESTAMP
from sqlalchemy.types import TypeDecorator
from orionis.orm.temporal import cast_datetime
from orionis.support.facades.datetime import DateTime

if TYPE_CHECKING:
    from collections.abc import Callable
    from datetime import datetime
    from sqlalchemy.engine.interfaces import Dialect
    from sqlalchemy.sql.elements import ColumnElement


class _TimestampEpoch(TypeDecorator):
    """Bind and read exact microsecond epochs used in SQL expressions."""

    impl = Numeric(20, 6)
    """SQL decimal type returned by UNIX_TIMESTAMP for fractional seconds."""
    cache_ok = True
    """Allow caching statements that use the fixed epoch representation."""

    def _bindValue(self, value: object, _dialect: Dialect) -> Decimal | None:
        """
        Bind a temporal value as Unix seconds.

        Parameters
        ----------
        value : object
            Python value to encode for the database driver.
        _dialect : ``Dialect``
            SQLAlchemy dialect supplied by the driver.

        Returns
        -------
        decimal.Decimal or None
            Seconds with microsecond precision, or None for SQL NULL.
        """
        if value is None:
            return None
        moment = cast_datetime(value)
        return Decimal(moment.int_timestamp) + Decimal(moment.microsecond).scaleb(-6)

    def _readValue(self, value: Decimal | None, _dialect: Dialect) -> datetime | None:
        """
        Convert the database's epoch value to a local datetime.

        Parameters
        ----------
        value : Decimal or None
            Raw column value returned by the driver.
        _dialect : ``Dialect``
            SQLAlchemy dialect supplied by the driver.

        Returns
        -------
        datetime.datetime or None
            The stored instant expressed in the application timezone.
        """
        return DateTime.fromTimestamp(float(value)) if value is not None else None

    process_bind_param = _bindValue
    process_result_value = _readValue


class MySQLZonedTimestamp(TypeDecorator):
    """Write local offsets and read TIMESTAMP(6) without DBAPI offset loss."""

    impl = TIMESTAMP(fsp=6)
    """MySQL TIMESTAMP preserving six digits of fractional seconds."""
    cache_ok = True
    """Allow caching statements that use the fixed timestamp type."""

    def _bindValue(self, value: object, dialect: Dialect) -> str | None:
        """
        Format a parameter for the connected server version.

        Parameters
        ----------
        value : object
            Python value to encode for the database driver.
        dialect : ``Dialect``
            SQLAlchemy dialect of the active connection.

        Returns
        -------
        str or None
            Local SQL datetime text, including its offset when supported.
        """
        if value is None:
            return None
        local = cast_datetime(value)
        # MySQL 8.0.19 introduced offset-bearing datetime literals. Other
        # server versions accept the application's wall time on this session.
        if getattr(dialect, "is_mariadb", False) or (
            dialect.server_version_info or ()
        ) < (8, 0, 19):
            local = local.replace(tzinfo=None)
        return local.isoformat(sep=" ", timespec="microseconds")

    def _literalProcessor(self, dialect: Dialect) -> Callable[[object], str]:
        """
        Compose the timestamp formatter with dialect-specific SQL quoting.

        Parameters
        ----------
        dialect : ``Dialect``
            SQLAlchemy dialect of the active connection.

        Returns
        -------
        collections.abc.Callable
            A renderer for literal SQL values.
        """
        quote = String().literal_processor(dialect)
        return lambda value: quote(self._bindValue(value, dialect))

    @staticmethod
    def asInstant(column: ColumnElement) -> ColumnElement:
        """
        Compare and select the stored instant, including either side of a fold.

        Parameters
        ----------
        column : ``ColumnElement``
            Timestamp expression to compare by instant.

        Returns
        -------
        ``sqlalchemy.sql.elements.ColumnElement``
            Numeric SQL expression for the timestamp and its microseconds.
        """
        return func.unix_timestamp(column, type_=_TimestampEpoch())

    process_bind_param = _bindValue
    literal_processor = _literalProcessor
    column_expression = asInstant
