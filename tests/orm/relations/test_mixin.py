# ruff: noqa: ARG002, PT009, PT027, SLF001
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
# Implement the fixed application-config fixture signature.
"""Exercise ``orionis.orm.relations.mixin``."""

from __future__ import annotations
from typing import TYPE_CHECKING, ClassVar
from unittest.mock import patch
from orionis.database.connection_manager import ConnectionManager
from orionis.orm import (
    Boolean,
    Integer,
    Model,
    RelationNotFoundException,
    String,
)
from orionis.orm.exceptions import MassAssignmentException
from orionis.orm.query_builder import QueryBuilder
from orionis.orm.resolver import ConnectionResolver
from orionis.orm.schema.table import TableDefinition
from orionis.support.facades.db import DB
from orionis.test import TestCase

if TYPE_CHECKING:
    from orionis.orm.relations import (
        BelongsToManyRelation,
        BelongsToRelation,
        HasManyRelation,
        HasOneRelation,
    )


class _StubApp:
    """Provide a minimal application stub exposing the database configuration."""

    __slots__ = ()

    def config(self, key: str) -> dict:
        """Run the config helper.

        Parameters
        ----------
        key : str
            Database setting requested while resolving the model connection.

        Returns
        -------
        dict
            An in-memory SQLite configuration without a table prefix.
        """
        return {
            "default": "sqlite",
            "connections": {
                "sqlite": {
                    "driver": "sqlite",
                    "database": ":memory:",
                    "prefix": "",
                },
            },
        }


def _pivot_table(name: str, first: str, second: str, *extra: str) -> TableDefinition:
    """Build a bare pivot table with two integer keys and optional extras.

    Parameters
    ----------
    name : str
        Name of the relation's pivot table.
    first : str
        First foreign key column.
    second : str
        Second foreign key column.
    *extra : str
        Arguments passed to the wrapped callable.

    Returns
    -------
    TableDefinition
        A pivot table with the two integer keys and any additional columns.
    """
    columns = {first: Integer(), second: Integer()}
    for extra_name in extra:
        columns[extra_name] = Integer().nullable()
    for key, column in columns.items():
        column.name = key
    return TableDefinition(name=name, columns=columns)


class Author(Model):
    """Expose the ``books`` and ``profile`` relations."""

    id = Integer().primary().autoIncrement()
    name = String()
    timestamps = False

    def books(self) -> HasManyRelation[Book]:
        """Return every book written by this author.

        Returns
        -------
        HasManyRelation[Book]
            The one-to-many relation linking this author to their books.
        """
        return self.hasMany(Book)

    def profile(self) -> HasOneRelation[AuthorProfile]:
        """Return this author's single profile row.

        Returns
        -------
        HasOneRelation[AuthorProfile]
            The one-to-one relation linking this author to their profile.
        """
        return self.hasOne(AuthorProfile)


class Book(Model):
    """Declare ``Book`` as a model with ``fillable``."""

    id = Integer().primary().autoIncrement()
    title = String()
    author_id = Integer().nullable()
    published = Boolean().nullable()
    timestamps = False

    fillable: ClassVar[list[str]] = ["title", "author_id", "published"]

    def author(self) -> BelongsToRelation[Author]:
        """Return the author owning this book.

        Returns
        -------
        BelongsToRelation[Author]
            The relation from this book to its author.
        """
        return self.belongsTo(Author)

    def tags(self) -> BelongsToManyRelation[Tag]:
        """Return every tag linked to this book through the pivot table.

        Returns
        -------
        BelongsToManyRelation[Tag]
            The many-to-many relation linking this book to its tags.
        """
        return self.belongsToMany(Tag)


class AuthorProfile(Model):
    """Declare ``AuthorProfile`` as a model with ``fillable``."""

    id = Integer().primary().autoIncrement()
    bio = String().nullable()
    author_id = Integer().nullable()
    timestamps = False

    fillable: ClassVar[list[str]] = ["bio", "author_id"]


class Tag(Model):
    """Expose the ``books`` relation."""

    id = Integer().primary().autoIncrement()
    name = String()
    timestamps = False

    def books(self) -> BelongsToManyRelation[Book]:
        """Return every book linked to this tag through the pivot table.

        Returns
        -------
        BelongsToManyRelation[Book]
            The many-to-many relation linking this tag to its books.
        """
        return self.belongsToMany(Book)


class Writer(Model):
    """Expose the ``articles`` relation."""

    writer_id = Integer().primary().autoIncrement()
    name = String()
    timestamps = False

    def articles(self) -> HasManyRelation[Article]:
        """Return every article written by this writer, using custom keys.

        Returns
        -------
        HasManyRelation[Article]
            The relation matching article writer_ref values to this writer's writer_id.
        """
        return self.hasMany(Article, foreign_key="writer_ref", local_key="writer_id")


class Article(Model):
    """Expose the ``writer`` relation."""

    id = Integer().primary().autoIncrement()
    title = String()
    writer_ref = Integer().nullable()
    timestamps = False

    def writer(self) -> BelongsToRelation[Writer]:
        """Return the writer owning this article, using custom keys.

        Returns
        -------
        BelongsToRelation[Writer]
            The writer relation keyed by the article's writer_ref and the owner's
            writer_id.
        """
        return self.belongsTo(Writer, foreign_key="writer_ref", owner_key="writer_id")


class Student(Model):
    """Expose the ``courses`` relation."""

    student_id = Integer().primary().autoIncrement()
    name = String()
    timestamps = False

    def courses(self) -> BelongsToManyRelation[Course]:
        """Return every course this student is enrolled in, via a custom pivot.

        Returns
        -------
        BelongsToManyRelation[Course]
            The student's course relation through the custom enrollment table.
        """
        return self.belongsToMany(
            Course,
            table="enrollments",
            foreign_pivot_key="student_ref",
            related_pivot_key="course_ref",
            parent_key="student_id",
            related_key="course_id",
        )


class Course(Model):
    """Expose the ``students`` relation."""

    course_id = Integer().primary().autoIncrement()
    name = String()
    timestamps = False

    def students(self) -> BelongsToManyRelation[Student]:
        """Return every student enrolled in this course, via a custom pivot.

        Returns
        -------
        BelongsToManyRelation[Student]
            The course's student relation through the custom enrollment table.
        """
        return self.belongsToMany(
            Student,
            table="enrollments",
            foreign_pivot_key="course_ref",
            related_pivot_key="student_ref",
            parent_key="course_id",
            related_key="student_id",
        )


class _RelationsTestCase(TestCase):
    """Provide a base test case wiring an isolated in-memory sqlite connection."""

    async def asyncSetUp(self) -> None:
        """Wire an isolated in-memory manager and create every table.

        Returns
        -------
        None
            No return value.
        """
        self._manager = ConnectionManager(_StubApp())
        self.enterContext(patch.object(ConnectionResolver, "_manager", self._manager))
        self.enterContext(
            patch.object(DB, "_pinned_instance", QueryBuilder(self._manager)),
        )
        self.addAsyncCleanup(self._manager.disconnect)
        connection = self._manager.connection()
        await connection.createTable(Author.__meta__.table)
        await connection.createTable(Book.__meta__.table)
        await connection.createTable(AuthorProfile.__meta__.table)
        await connection.createTable(Tag.__meta__.table)
        await connection.createTable(Writer.__meta__.table)
        await connection.createTable(Article.__meta__.table)
        await connection.createTable(Student.__meta__.table)
        await connection.createTable(Course.__meta__.table)
        await connection.createTable(
            _pivot_table("book_tag", "book_id", "tag_id", "featured"),
        )
        await connection.createTable(
            _pivot_table("enrollments", "student_ref", "course_ref"),
        )


class TestRelationConfigurationErrors(_RelationsTestCase):
    """Test relation configuration errors."""

    async def testUnknownRelationNameRaises(self) -> None:
        """Raise a clear error when an eager-loaded name does not exist.

        Validates ``RelationNotFoundException`` for a typo'd name.

        Returns
        -------
        None
            No return value.
        """
        await Author.create({"name": "Ana"})
        with self.assertRaises(RelationNotFoundException):
            await Author.query().withRelations("noSuchRelation").get()

    async def testNonRelationMethodRaises(self) -> None:
        """Raise a clear error when the named method is not a relationship.

        Validates ``RelationNotFoundException`` for a non-relation method.

        Returns
        -------
        None
            No return value.
        """
        await Book.create({"title": "One"})
        with self.assertRaises(RelationNotFoundException):
            await Book.query().withRelations("save").get()

    async def testMassAssignmentStillEnforcedThroughRelationCreate(self) -> None:
        """Enforce fillable/guarded rules when creating through a relation.

        Validates that ``create()`` on a relationship does not bypass
        the related model's mass-assignment rules.

        Returns
        -------
        None
            No return value.
        """
        author = await Author.create({"name": "Ana"})
        with self.assertRaises(MassAssignmentException):
            await author.books().create({"unknown_field": "x"})

    def testConcreteRelationsNeverExposeInstanceDictionaries(self) -> None:
        """Keep every relation's declared state in slots across its interfaces.

        Returns
        -------
        None
            No return value.
        """
        author = Author({"id": 1, "name": "author"})
        book = Book._newFromDatabase({"id": 1, "title": "book", "author_id": 1})
        relations = (author.books(), author.profile(), book.author(), book.tags())
        for relation in relations:
            self.assertFalse(hasattr(relation, "__dict__"), type(relation).__name__)
