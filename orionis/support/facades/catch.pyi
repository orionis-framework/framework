# ruff: noqa: PYI021
# Keep public facade methods documented alongside their static signatures.
"""Declare the typed facade for the failure handler."""

from orionis.container.facades.facade import Facade
from orionis.failure.contracts.catch import ICatch
from orionis.failure.entities.context import FailureContext, FailureReceipt
from orionis.http.adapters.request.contracts.transport import TransportAdapter
from orionis.http.request import Request
from orionis.http.responses import Response

class Catch(Facade):
    """Report exceptions and build HTTP error responses."""

    @classmethod
    def getFacadeAccessor(cls) -> str:
        """Return the container key for the failure handler.

        Returns
        -------
        str
            Binding alias ``x-orionis-ICatch``.
        """

    @classmethod
    async def resolve(cls, *args: object, **kwargs: object) -> ICatch:
        """Resolve the failure handler from the application container.

        Parameters
        ----------
        *args : object
            Positional arguments passed to the container when resolving the service.
        **kwargs : object
            Named arguments passed to the container when resolving the service.

        Returns
        -------
        ICatch
            The failure handler bound to the active application.
        """

    @classmethod
    async def capture(
        cls,
        exception: BaseException,
        *,
        context: FailureContext,
    ) -> FailureReceipt | None:
        """Observe an exception through the application's active failure runtime.

        Parameters
        ----------
        exception : BaseException
            Original exception instance to observe.
        context : FailureContext
            Immutable execution metadata for the failure.

        Returns
        -------
        FailureReceipt | None
            Delivery status, or ``None`` if no runtime is active or the exception
            represents cancellation or process control.
        """

    @classmethod
    async def exception(
        cls,
        exception: BaseException,
        request: Request | TransportAdapter | None = None,
    ) -> Response | None:
        """Handle an exception in the current kernel context.

        Parameters
        ----------
        exception : BaseException
            Original exception instance to handle.
        request : Request | TransportAdapter | None, optional
            HTTP request or transport adapter used for presentation, when available.

        Returns
        -------
        Response | None
            Presentation result, or ``None`` when no handling plan is selected, the
            kernel is neither console nor HTTP, or no response is produced.
        """
