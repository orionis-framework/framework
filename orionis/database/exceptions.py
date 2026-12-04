"""Provide database operations.

Includes ``DatabaseException``, ``ConnectionNotFoundException``,
``MigrationNotFoundException``, ``MissingDatabaseDependencyException``.
"""

from __future__ import annotations
import re


def oracle_error_code(error: BaseException) -> str | None:
    """
    Extract public Oracle codes from a driver error and its explicit causes.

    Parameters
    ----------
    error : BaseException
        SQLAlchemy or DBAPI exception from an Oracle operation.

    Returns
    -------
    str or None
        Distinct structured codes in causal order, or None if none are present.
    """
    original = getattr(error, "orig", error)
    seen: set[int] = set()
    codes: list[str] = []
    while isinstance(original, BaseException) and id(original) not in seen:
        seen.add(id(original))
        if original.args:
            code = getattr(original.args[0], "full_code", None)
            if isinstance(code, str) and re.fullmatch(
                r"DP[IY]-\d{4}|ORA-\d{5}", code, flags=re.ASCII,
            ) and code not in codes:
                codes.append(code)
        original = original.__cause__
    return ", ".join(codes) or None


def database_error_label(error: BaseException) -> str:
    """
    Describe a driver failure without rendering its message or bound parameters.

    Parameters
    ----------
    error : BaseException
        Exception raised during a database operation.

    Returns
    -------
    str
        Exception class name with the public Oracle codes, when available.
    """
    name = type(error).__name__
    codes = oracle_error_code(error)
    return f"{name}: {codes}" if codes else name


class DatabaseException(Exception):
    """Base exception for all database-related errors."""


class ConnectionNotFoundException(DatabaseException):
    """Raised when a connection name is not present in the configuration."""


class MigrationNotFoundException(DatabaseException):
    """Raised when a recorded migration has no matching migration file."""


class MissingDatabaseDependencyException(DatabaseException):
    """Raised when a driver requires an optional package that is not installed."""


class QueryException(DatabaseException):
    """Raised when a statement fails to compile or execute."""


class TransactionException(DatabaseException):
    """Raised when transaction control methods are used incorrectly."""


class UnsupportedDriverException(DatabaseException):
    """Raised when a connection references a driver with no implementation."""
