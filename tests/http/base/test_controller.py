# ruff: noqa: PT009
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
"""Exercise ``orionis.http.base.controller``."""

from orionis.http.base.controller import BaseController
from orionis.test import TestCase


class TestBaseController(TestCase):
    """Test the BaseController marker class."""

    def testIsInstantiable(self) -> None:
        """Verify that BaseController can be instantiated without arguments.

        Confirms the class has no required constructor parameters and
        does not raise on creation.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        instance = BaseController()
        self.assertIsInstance(instance, BaseController)

    def testSubclassInheritsFromBaseController(self) -> None:
        """Verify that a subclass of BaseController passes an issubclass check.

        Confirms that the inheritance hierarchy is correctly established.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """

        class _MyController(BaseController):
            """Implement ``BaseController`` with ``index``."""

            def index(self) -> str:
                """Return the controller action result.

                Returns
                -------
                str
                    The index action's success marker ``ok``.
                """
                return "ok"

        self.assertTrue(issubclass(_MyController, BaseController))
        instance = _MyController()
        self.assertIsInstance(instance, BaseController)

    def testBaseControllerHasNoPublicMethods(self) -> None:
        """Verify that BaseController exposes no public instance methods.

        Confirms the marker-class contract by asserting that no user-
        defined methods are present on the class.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        public_methods = [
            name for name in dir(BaseController) if not name.startswith("_")
        ]
        self.assertEqual(public_methods, [])

    def testSubclassMethodsAreAccessible(self) -> None:
        """Verify that methods defined on a subclass are accessible.

        Confirms that extending BaseController does not interfere with
        method resolution in user-defined controllers.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """

        class _UserController(BaseController):
            """Implement ``BaseController`` with ``show``."""

            def show(self) -> str:
                """Return the user action result.

                Returns
                -------
                str
                    The user action's marker ``user``.
                """
                return "user"

        ctrl = _UserController()
        self.assertEqual(ctrl.show(), "user")
