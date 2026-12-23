# ruff: noqa: PT009
# Preserve native TestCase assertions for offline dialect checks.
"""Compile the JWT refresh schema against supported database dialects."""

from sqlalchemy.dialects import mssql
from orionis.auth.jwt.storage import build_jwt_tables
from orionis.database.compiler import SQLCompiler
from orionis.foundation.config.auth import Jwt
from orionis.test import TestCase


class TestJwtStorageSchema(TestCase):
    """Verify storage preserves the identifiers accepted by JWT configuration."""

    def testSqlServerCanStoreTheFullUnicodeIdentifier(self) -> None:
        """Preserve 255 supplementary characters in every profile and owner field.

        Returns
        -------
        None
            Verify the compiled national string type and its UTF-16 capacity.
        """
        family, _ = build_jwt_tables(Jwt())
        table = SQLCompiler(driver="sqlserver").compileCreateTable(family).element
        dialect = mssql.dialect()
        identifier = "\U0001f600" * 255
        required_units = len(identifier.encode("utf-16-le")) // 2
        for name in (
            "issuer",
            "audience",
            "client_id",
            "subject",
            "owner_type",
            "owner_id",
        ):
            with self.subTest(column=name):
                declaration = table.c[name].type.compile(dialect=dialect)
                self.assertRegex(declaration, r"^NVARCHAR\(\d+\)$")
                capacity = declaration.removeprefix("NVARCHAR(").removesuffix(")")
                self.assertGreaterEqual(int(capacity), required_units)
