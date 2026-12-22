"""Group the orm exceptions components and public imports."""

from __future__ import annotations


class OrmException(Exception):
    """Represent ORM failures."""


class OrmConfigurationException(OrmException):
    """Report use of the ORM before initialization completes."""


class ModelNotFoundException(OrmException):
    """Report a required model lookup that found no records."""


class MassAssignmentException(OrmException):
    """Report a bulk assignment that violates the model's assignment rules."""


class InvalidQueryException(OrmException):
    """Report invalid query builder arguments."""


class RelationNotFoundException(OrmException):
    """Report a relationship name that the model cannot resolve."""


class ScopeNotFoundException(OrmException):
    """Report a query scope missing from the model."""


__all__ = [
    "InvalidQueryException",
    "MassAssignmentException",
    "ModelNotFoundException",
    "OrmConfigurationException",
    "OrmException",
    "RelationNotFoundException",
    "ScopeNotFoundException",
]
