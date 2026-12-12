# ruff: noqa: TC003
# Keep the context-manager traceback annotation available at runtime.
"""Define the asynchronous database transaction context contract."""

from __future__ import annotations
from abc import ABC, abstractmethod
from types import TracebackType
from typing import Literal


class ITransaction(ABC):
    """
    Define entry and exit operations for a database transaction.

    Entering the context begins a transaction (or a savepoint when one is
    already active); leaving it commits on success and rolls back when an
    exception escapes the block.
    """

    __slots__ = ()
    """Declare that this class introduces no additional instance slots."""

    @abstractmethod
    async def __aenter__(self) -> ITransaction:
        """
        Begin the transaction and enter the context.

        Returns
        -------
        orionis.database.contracts.ITransaction
            The active transaction context.

        Raises
        ------
        orionis.database.TransactionException
            If the transaction cannot be started.
        """

    @abstractmethod
    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> Literal[False]:
        """
        Finalize the transaction when leaving the context.

        Parameters
        ----------
        exc_type : type of BaseException or None
            Exception class raised inside the block, if any.
        exc : BaseException or None
            Exception instance raised inside the block, if any.
        traceback : types.TracebackType or None
            Traceback associated with the exception, if any.

        Returns
        -------
        typing.Literal[False]
            Propagate exceptions raised inside the transaction block.
        """
