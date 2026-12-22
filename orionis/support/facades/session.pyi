# ruff: noqa: ANN401, N815, PYI021
# Match the session's property names and its arbitrary stored values.
"""Declare the typed facade for the session."""

from collections.abc import Mapping
from typing import Any, ClassVar
from orionis.container.facades.facade import ScopedFacade
from orionis.session.contracts.session import ISession

class Session(ScopedFacade):
    """Read and update session state within the active scope."""

    id: ClassVar[str | None]
    started: ClassVar[bool]
    dirty: ClassVar[bool]
    invalidated: ClassVar[bool]
    isNew: ClassVar[bool]
    wantsRegenerate: ClassVar[bool]

    @classmethod
    def getFacadeAccessor(cls) -> type[ISession]:
        """Return the container key for the session.

        Returns
        -------
        type[ISession]
            The ``ISession`` interface registered with the application.
        """

    @classmethod
    def scopedInstance(cls) -> ISession:
        """Return the service bound to the active scope.

        Returns
        -------
        ISession
            Request-local service instance.
        """

    @classmethod
    async def resolve(cls, *_args: object, **_kwargs: object) -> ISession:
        """Resolve the session bound to the current request scope.

        Parameters
        ----------
        *_args : object
            Ignored because the scope already owns the session.
        **_kwargs : object
            Ignored because the scope already owns the session.

        Returns
        -------
        ISession
            Session instance owned by the active scope.
        """

    @classmethod
    def get(cls, key: str, default: Any = None) -> Any:
        """Return the value for *key*, or *default* when absent.

        Parameters
        ----------
        key : str
            Session data key.
        default : Any, optional
            Fallback value returned when *key* is not found.

        Returns
        -------
        Any
            The stored value, or *default*.
        """

    @classmethod
    def put(cls, key: str, value: Any) -> None:
        """Store *value* under *key*, activating the session on the first call.

        Parameters
        ----------
        key : str
            Session data key.
        value : Any
            Value to store.  Must be JSON-serialisable when using the file backing
            store.

        Returns
        -------
        None
            The session stores the value under the selected key.
        """

    @classmethod
    def has(cls, key: str) -> bool:
        """Return ``True`` when *key* exists in the session data.

        Parameters
        ----------
        key : str
            Session data key.

        Returns
        -------
        bool
            ``True`` if the key is present.
        """

    @classmethod
    def forget(cls, key: str) -> None:
        """Remove *key* from session data (no-op when absent).

        Parameters
        ----------
        key : str
            Session data key to remove.

        Returns
        -------
        None
            The specified key is absent after the call.
        """

    @classmethod
    def clear(cls) -> None:
        """Remove all data from this session.

        Returns
        -------
        None
            Session data is cleared in the current scope.
        """

    @classmethod
    def flash(cls, key: str, value: Any) -> None:
        """Store *value* under *key* for exactly one subsequent request.

        Parameters
        ----------
        key : str
            Flash data key.
        value : Any
            Flash data value.  Must be JSON-serialisable.

        Returns
        -------
        None
            The value is available for the next request.
        """

    @classmethod
    def getFlash(cls, key: str, default: Any = None) -> Any:
        """Return the flash value for *key*.

        Parameters
        ----------
        key : str
            Flash data key.
        default : Any, optional
            Fallback value when the key is absent from both bags.

        Returns
        -------
        Any
            The flash value, or *default*.
        """

    @classmethod
    def flashInput(cls, values: Mapping[str, Any]) -> None:
        """Flash a submitted form payload so the next request can repopulate it.

        Parameters
        ----------
        values : Mapping[str, Any]
            Submitted payload to remember.

        Returns
        -------
        None
            The next request can read the submitted fields as old input.
        """

    @classmethod
    def getOldInput(cls, key: str, default: Any = None) -> Any:
        """Return the value submitted for *key* in the previous request.

        Parameters
        ----------
        key : str
            Form field name.
        default : Any, optional
            Fallback value when the field was not submitted.

        Returns
        -------
        Any
            The previously submitted value, or *default*.
        """

    @classmethod
    def flashErrors(cls, errors: Mapping[str, Any] | Exception) -> None:
        """Flash validation errors for the next request.

        Parameters
        ----------
        errors : Mapping[str, Any] | Exception
            Mapping of field to message(s), or a validation exception.

        Returns
        -------
        None
            The next request can read the field errors.
        """

    @classmethod
    def getErrors(cls) -> dict[str, list[str]]:
        """Return the validation errors flashed for this request.

        Returns
        -------
        dict[str, list[str]]
            Field-indexed error messages, empty when none were flashed.
        """

    @classmethod
    def setPreviousUrl(cls, url: str) -> None:
        """Remember the page the user is currently viewing.

        Parameters
        ----------
        url : str
            Absolute URL of the current page.

        Returns
        -------
        None
            The session records the URL for a subsequent redirect.
        """

    @classmethod
    def getPreviousUrl(cls, default: str | None = None) -> str | None:
        """Return the last page the user navigated to.

        Parameters
        ----------
        default : str | None, optional
            Fallback returned when no page has been recorded yet.

        Returns
        -------
        str | None
            The stored URL, or *default*.
        """

    @classmethod
    def regenerate(cls) -> None:
        """Request a session ID rotation (e.g. Immediately after login).

        Returns
        -------
        None
            The session is marked for identifier rotation.
        """

    @classmethod
    def invalidate(cls) -> None:
        """Mark the session for full deletion and clear in-memory data.

        Returns
        -------
        None
            The current session is marked for invalidation.
        """

    @classmethod
    def all(cls) -> dict[str, Any]:
        """Return a shallow copy of the current session data.

        Returns
        -------
        dict[str, Any]
            Copy of all session key-value pairs including internal flash bags.
        """
