# ruff: noqa: PT009, PT027
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
"""Exercise ``orionis.logging.contracts.logger``."""

import inspect
import logging
from abc import ABC
from orionis.logging.contracts.logger import ILogger
from orionis.logging.logger import Logger
from orionis.test import TestCase

# Complete abstract surface published by the logging contract.
_ABSTRACT_MEMBERS = frozenset(
    {
        "close",
        "critical",
        "debug",
        "error",
        "getActiveChannel",
        "getActiveChannels",
        "getAvailableChannels",
        "getLogger",
        "info",
        "name",
        "reloadConfiguration",
        "switchChannel",
        "warning",
    },
)


class _CompleteLogger(ILogger):
    """Provide a fully implemented logger used to verify the contract surface."""

    @property
    def name(self) -> str:
        """Return the logger name.

        Returns
        -------
        str
            The logger name ``complete`` used by the full implementation.
        """
        return "complete"

    def info(self, _message: str) -> None:
        """Discard an informational message.

        Parameters
        ----------
        _message : str
            Informational text submitted to the logger.

        Returns
        -------
        None
            No return value.
        """

    def error(self, _message: str) -> None:
        """Discard an error message.

        Parameters
        ----------
        _message : str
            Error text submitted to the logger.

        Returns
        -------
        None
            No return value.
        """

    def warning(self, _message: str) -> None:
        """Discard a warning message.

        Parameters
        ----------
        _message : str
            Warning text submitted to the logger.

        Returns
        -------
        None
            No return value.
        """

    def debug(self, _message: str) -> None:
        """Discard a debug message.

        Parameters
        ----------
        _message : str
            Debug text submitted to the logger.

        Returns
        -------
        None
            No return value.
        """

    def critical(self, _message: str) -> None:
        """Discard a critical message.

        Parameters
        ----------
        _message : str
            Critical error text submitted to the logger.

        Returns
        -------
        None
            No return value.
        """

    def getLogger(self) -> logging.Logger:
        """Return a standard library logger.

        Returns
        -------
        logging.Logger
            The standard logger registered as ``orionis-contract-probe``.
        """
        return logging.getLogger("orionis-contract-probe")

    def reloadConfiguration(self) -> None:
        """Ignore the configuration reload request.

        Returns
        -------
        None
            No return value.
        """

    def switchChannel(self, _channel_name: str) -> bool:
        """Report a successful channel switch.

        Parameters
        ----------
        _channel_name : str
            Name of the requested logging channel.

        Returns
        -------
        bool
            True to signal that the requested channel was selected.
        """
        return True

    def close(self) -> None:
        """Ignore the shutdown request.

        Returns
        -------
        None
            No return value.
        """

    def getAvailableChannels(self) -> list[str]:
        """Return no configured channel.

        Returns
        -------
        list[str]
            An empty list because the stub has no configured channels.
        """
        return []

    def getActiveChannel(self) -> str | None:
        """Return no active channel.

        Returns
        -------
        str | None
            None because no logging channel is active.
        """
        return None

    def getActiveChannels(self) -> list[str]:
        """Return no active channel.

        Returns
        -------
        list[str]
            An empty list of active logging channels.
        """
        return []


class _IncompleteLogger(ILogger):
    """Provide a logger implementing a single member of the contract on purpose."""

    @property
    def name(self) -> str:
        """Return the logger name.

        Returns
        -------
        str
            The logger name ``incomplete`` used by the partial implementation.
        """
        return "incomplete"


class TestILoggerContract(TestCase):
    """Test i logger contract."""

    def testIsAnAbstractContract(self) -> None:
        """Expose the logger contract as a non instantiable abstraction.

        Validates that consumers can only depend on implementations bound in
        the container.

        Returns
        -------
        None
            No return value.
        """
        self.assertTrue(issubclass(ILogger, ABC))
        self.assertTrue(inspect.isabstract(ILogger))
        with self.assertRaises(TypeError):
            ILogger()

    def testDeclaresTheCompleteAbstractSurface(self) -> None:
        """Declare every member required from a logging implementation.

        Validates the public contract so that adding or removing a member is
        an explicit decision.

        Returns
        -------
        None
            No return value.
        """
        self.assertEqual(ILogger.__abstractmethods__, _ABSTRACT_MEMBERS)

    def testNameIsDeclaredAsAProperty(self) -> None:
        """Expose the service name as a read only property.

        Validates that implementations may shadow it with a plain class
        attribute without breaking the contract.

        Returns
        -------
        None
            No return value.
        """
        self.assertIsInstance(ILogger.__dict__["name"], property)

    def testEveryAbstractMemberIsDocumented(self) -> None:
        """Document every member of the contract.

        Validates that implementers always find the expected behaviour
        described in the abstraction itself.

        Returns
        -------
        None
            No return value.
        """
        for member in sorted(_ABSTRACT_MEMBERS):
            self.assertTrue(inspect.getdoc(getattr(ILogger, member)))

    def testIncompleteImplementationCannotBeInstantiated(self) -> None:
        """Reject an implementation missing part of the contract.

        Validates that the abstraction is enforced at instantiation time.

        Returns
        -------
        None
            No return value.
        """
        with self.assertRaises(TypeError):
            _IncompleteLogger()

    def testCompleteImplementationCanBeInstantiated(self) -> None:
        """Accept an implementation covering the whole contract.

        Validates that the declared surface is sufficient to build a usable
        logging service.

        Returns
        -------
        None
            No return value.
        """
        self.assertIsInstance(_CompleteLogger(), ILogger)

    def testFrameworkLoggerMatchesTheContractSignatures(self) -> None:
        """Keep the framework logger aligned with the contract signatures.

        Validates that every implemented member accepts exactly the parameters
        declared by the abstraction.

        Returns
        -------
        None
            No return value.
        """
        for member in sorted((_ABSTRACT_MEMBERS - {"name"}) | {"aclose"}):
            with self.subTest(member=member):
                expected = inspect.signature(getattr(ILogger, member), eval_str=True)
                actual = inspect.signature(getattr(Logger, member), eval_str=True)
                self.assertEqual(
                    list(actual.parameters.values())[1:],
                    list(expected.parameters.values())[1:],
                )
                self.assertEqual(actual.return_annotation, expected.return_annotation)
