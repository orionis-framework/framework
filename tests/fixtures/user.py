"""Provide a versioned user schema and identity for framework integration tests."""

from typing import ClassVar
from orionis.auth import Authenticatable, Authorizable, MustVerifyEmail
from orionis.orm import Model
from orionis.orm.schema.table import TableDefinition
from orionis.orm.schema.types import BigInteger, Boolean, DateTime, String

USERS_V1 = TableDefinition(
    name="users",
    columns={
        "id": BigInteger().primary().autoIncrement(),
        "name": String(255),
        "email": String(255).unique(),
        "email_verified_at": DateTime().nullable(),
        "password": String(255),
        "remember_token": String(100).nullable(),
        "active": Boolean().default(value=True),
        "created_at": DateTime().nullable(),
        "updated_at": DateTime().nullable(),
    },
)
"""Define the historical users table independently of the active model."""


class User(Model, Authenticatable, Authorizable, MustVerifyEmail):
    """Exercise schema-backed attributes, password hashing and authorization."""

    table_definition = USERS_V1
    """Bind the model to the original identity schema."""
    casts: ClassVar[dict[str, str]] = {
        "active": "bool",
        "email_verified_at": "datetime",
    }
    """Hydrate status and verification time using their model types."""
    hidden: ClassVar[list[str]] = ["password", "remember_token"]
    """Exclude credentials from the public representation."""
    fillable: ClassVar[list[str]] = ["name", "email", "password", "active"]
    """Allow assignment to the fields supplied by factories and seeders."""
