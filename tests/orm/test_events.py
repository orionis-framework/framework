# ruff: noqa: ARG002, FBT003, PT009, PT027, SLF001
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
# Keep established public and external protocol names and signatures.
# Exercise required hook signatures, synthetic secrets, and declared column names.
"""Exercise ``orionis.orm.events``."""

from __future__ import annotations
from typing import ClassVar
import tests.orm.test_state as state_fixtures
from orionis.database.connection_manager import ConnectionManager
from orionis.orm import DateTime, Integer, Model, String
from orionis.orm.exceptions import OrmException
from orionis.orm.resolver import ConnectionResolver
from orionis.orm.schema.types import Boolean, Uuid
from orionis.test import TestCase


class _StubApp:
    """Provide a minimal application stub exposing the database configuration."""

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


class Account(Model):
    """Provide a model exercising soft deletes, scopes, accessors, and events."""

    table = "accounts"
    timestamps = False
    soft_deletes = True
    appends: ClassVar[list[str]] = ["display_name"]

    id = Integer().primary().autoIncrement()
    first_name = String()
    last_name = String()
    role = String().nullable()
    secret = String().nullable()
    active = Boolean()
    deleted_at = DateTime()

    hidden: ClassVar[list[str]] = ["secret"]

    def getDisplayNameAttribute(self, value: object) -> str:
        """Expose the full name as a computed attribute.

        Parameters
        ----------
        value : object
            Stored attribute value ignored in favor of the account name fields.

        Returns
        -------
        str
            The stored first and last names joined by a space.
        """
        first = self._attributes.get("first_name")
        last = self._attributes.get("last_name")
        return f"{first} {last}"

    def getRoleAttribute(self, value: object) -> str:
        """Return the stored role uppercased.

        Parameters
        ----------
        value : object
            Role value read from the model attributes.

        Returns
        -------
        str
            The uppercase role or an empty string when the value is None.
        """
        return str(value).upper() if value is not None else ""

    def setSecretAttribute(self, value: object) -> str:
        """Store the secret reversed instead of verbatim.

        Parameters
        ----------
        value : object
            Plain value passed to the custom attribute mutator.

        Returns
        -------
        str
            The reversed text assigned to the model's secret attribute.
        """
        return str(value)[::-1]

    @classmethod
    def scopeActive(cls, query: object) -> object:
        """Restrict the query to active accounts.

        Parameters
        ----------
        query : object
            Query builder receiving the active-account filter.

        Returns
        -------
        object
            The query restricted to active accounts.
        """
        return query.where("active", True)

    @classmethod
    def scopeOfRole(cls, query: object, role: str) -> object:
        """Restrict the query to a given role.

        Parameters
        ----------
        query : object
            Query builder receiving the role constraint.
        role : str
            Role name required by the scope.

        Returns
        -------
        object
            The query restricted to accounts with the specified role.
        """
        return query.where("role", role)


class Token(Model):
    """Provide a model using a client-generated UUID primary key."""

    table = "tokens"
    timestamps = False
    incrementing = False
    uuids = True

    id = Uuid().primary()
    label = String()


class _ModelFeatureTestCase(TestCase):
    """Provide a shared fixture creating the schema and cleaning class-level state."""

    async def asyncSetUp(self) -> None:
        """Wire an isolated in-memory manager and create the tables.

        Returns
        -------
        None
            No return value.
        """
        self.addCleanup(
            setattr,
            ConnectionResolver,
            "_manager",
            ConnectionResolver._manager,
        )
        self._manager = ConnectionManager(_StubApp())
        self.addAsyncCleanup(self._manager.disconnect)
        for model in (Account, Token):
            for state in (model.__meta__.events, model.__meta__.global_scopes):
                self.addCleanup(state.update, state.copy())
                self.addCleanup(state.clear)
        ConnectionResolver.setManager(self._manager)
        connection = self._manager.connection()
        await connection.createTable(Account.__meta__.table)
        await connection.createTable(Token.__meta__.table)

    async def seed(self) -> None:
        """Insert the reference accounts shared by several tests.

        Returns
        -------
        None
            No return value.
        """
        await Account.create(
            {
                "first_name": "Ada",
                "last_name": "Lovelace",
                "role": "admin",
                "secret": "abc",
                "active": True,
            },
        )
        await Account.create(
            {
                "first_name": "Ben",
                "last_name": "Stone",
                "role": "guest",
                "secret": "xyz",
                "active": False,
            },
        )


class TestModelEvents(_ModelFeatureTestCase):
    """Exercise lifecycle events dispatched around persistence operations."""

    async def testCreateDispatchesTheCreationEvents(self) -> None:
        """Dispatch the saving/creating/created/saved chain.

        Validates the insert event order.

        Returns
        -------
        None
            No return value.
        """
        fired: list[str] = []
        for event in ("saving", "creating", "created", "saved"):
            Account.registerEvent(event, lambda _model, name=event: fired.append(name))
        await Account.create({"first_name": "Ada", "last_name": "L", "active": True})
        self.assertEqual(fired, ["saving", "creating", "created", "saved"])

    async def testUpdateDispatchesTheUpdateEvents(self) -> None:
        """Dispatch the saving/updating/updated/saved chain.

        Validates the update event order.

        Returns
        -------
        None
            No return value.
        """
        await self.seed()
        fired: list[str] = []
        for event in ("updating", "updated"):
            Account.registerEvent(event, lambda _model, name=event: fired.append(name))
        account = await Account.query().firstOrFail()
        account.first_name = "Grace"
        await account.save()
        self.assertEqual(fired, ["updating", "updated"])

    async def testDeleteDispatchesTheDeleteEvents(self) -> None:
        """Dispatch the deleting/deleted chain.

        Validates the delete event order.

        Returns
        -------
        None
            No return value.
        """
        await self.seed()
        fired: list[str] = []
        for event in ("deleting", "deleted"):
            Account.registerEvent(event, lambda _model, name=event: fired.append(name))
        account = await Account.query().firstOrFail()
        await account.delete()
        self.assertEqual(fired, ["deleting", "deleted"])

    async def testRestoreDispatchesTheRestoreEvents(self) -> None:
        """Dispatch the restoring/restored chain.

        Validates the soft delete restore events.

        Returns
        -------
        None
            No return value.
        """
        await self.seed()
        fired: list[str] = []
        for event in ("restoring", "restored"):
            Account.registerEvent(event, lambda _model, name=event: fired.append(name))
        account = await Account.query().firstOrFail()
        await account.delete()
        await account.restore()
        self.assertEqual(fired, ["restoring", "restored"])

    async def testBeforeEventCanVetoTheOperation(self) -> None:
        """Abort a write when a listener returns ``False``.

        Validates the halting semantics of the "before" events.

        Returns
        -------
        None
            No return value.
        """
        Account.registerEvent("creating", lambda _model: False)
        account = Account({"first_name": "Ada", "last_name": "L", "active": True})
        self.assertFalse(await account.save())
        self.assertEqual(await Account.count(), 0)

    async def testAsyncListenersAreAwaited(self) -> None:
        """Await coroutine listeners.

        Validates support for async listeners.

        Returns
        -------
        None
            No return value.
        """
        fired: list[str] = []

        async def listener(model: Account) -> None:
            """Record the model received by the event listener.

            Parameters
            ----------
            model : Account
                Account supplied by the model event.

            Returns
            -------
            None
                No return value.
            """
            fired.append(model.first_name)

        Account.registerEvent("created", listener)
        await Account.create({"first_name": "Ada", "last_name": "L", "active": True})
        self.assertEqual(fired, ["Ada"])

    async def testRetrievedIsDispatchedOnHydration(self) -> None:
        """Dispatch ``retrieved`` for every hydrated model.

        Validates the read-side event.

        Returns
        -------
        None
            No return value.
        """
        await self.seed()
        seen: list[int] = []
        Account.registerEvent("retrieved", lambda model: seen.append(model.id))
        await Account.get()
        self.assertEqual(len(seen), 2)

    async def testObserverRegistersEveryMatchingMethod(self) -> None:
        """Register a whole observer class at once.

        Validates ``observe``.

        Returns
        -------
        None
            No return value.
        """
        fired: list[str] = []

        class _Observer:
            """Provide ``creating`` and ``created`` on the ``_Observer`` fixture."""

            def creating(self, _model: Account) -> None:
                """Record the model creation event.

                Parameters
                ----------
                _model : Account
                    Account awaiting insertion.

                Returns
                -------
                None
                    No return value.
                """
                fired.append("creating")

            def created(self, _model: Account) -> None:
                """Record the completed model creation event.

                Parameters
                ----------
                _model : Account
                    Account supplied after insertion.

                Returns
                -------
                None
                    No return value.
                """
                fired.append("created")

        Account.observe(_Observer)
        await Account.create({"first_name": "Ada", "last_name": "L", "active": True})
        self.assertEqual(fired, ["creating", "created"])

    def testUnsupportedEventIsRejected(self) -> None:
        """Reject an event name outside the supported set.

        Validates the registration guard.

        Returns
        -------
        None
            No return value.
        """
        with self.assertRaises(OrmException):
            Account.registerEvent("exploding", lambda _model: None)


class TestModelEventInheritance(TestCase):
    """Exercise instance persistence using an overridable connection resolver."""

    async def testInheritedListenersRunOncePerRegistration(self) -> None:
        """Preserve explicit duplicates without multiplying inherited listeners.

        Returns
        -------
        None
            No return value.
        """

        class _Ancestor(state_fixtures._Record):
            """Derive ``_Ancestor`` from ``state_fixtures._Record``."""


        seen = []
        listener = seen.append
        _Ancestor.registerEvent("saving", listener)
        _Ancestor.registerEvent("saving", listener)

        class _Left(_Ancestor):
            """Derive ``_Left`` from ``_Ancestor``."""


        class _Right(_Ancestor):
            """Derive ``_Right`` from ``_Ancestor``."""


        class _Diamond(_Left, _Right):
            """Derive ``_Diamond`` from ``_Left``."""


        class _Descendant(_Diamond):
            """Derive ``_Descendant`` from ``_Diamond``."""


        record = _Descendant()
        await record.fireEvent("saving")
        self.assertEqual(seen, [record, record])

    async def testFlushedListenersStayAbsentFromDescendants(self) -> None:
        """Keep cleared inherited listeners out of newly declared descendants.

        Returns
        -------
        None
            No return value.
        """

        class _Ancestor(state_fixtures._Record):
            """Derive ``_Ancestor`` from ``state_fixtures._Record``."""


        _Ancestor.registerEvent("saving", lambda _model: False)

        class _Parent(_Ancestor):
            """Derive ``_Parent`` from ``_Ancestor``."""


        _Parent.flushEvents("saving")

        class _Descendant(_Parent):
            """Derive ``_Descendant`` from ``_Parent``."""


        self.assertTrue(await _Descendant().fireEvent("saving"))
        self.assertFalse(await _Ancestor().fireEvent("saving"))

    async def testListenersRegisteredDuringDispatchWaitUntilNextEvent(self) -> None:
        """Dispatch an immutable listener snapshot while registration changes.

        Returns
        -------
        None
            No return value.
        """

        class _Observed(state_fixtures._Record):
            """Derive ``_Observed`` from ``state_fixtures._Record``."""


        seen = []

        def register_during_dispatch(record: Model) -> None:
            """Append the next listener during an existing dispatch.

            Parameters
            ----------
            record : Model
                Saved model whose class receives the additional listener.

            Returns
            -------
            None
                No return value.
            """
            seen.append("first")
            type(record).registerEvent("saved", lambda _model: seen.append("next"))

        _Observed.registerEvent("saved", register_during_dispatch)
        await _Observed().fireEvent("saved")
        self.assertEqual(seen, ["first"])
        await _Observed().fireEvent("saved")
        self.assertEqual(seen, ["first", "first", "next"])
