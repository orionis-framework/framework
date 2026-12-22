# ruff: noqa: PYI021
# Keep public facade methods documented alongside their static signatures.
"""Declare the typed facade for the debug dumper."""

from orionis.console.debug.contracts.dumper import IDumper
from orionis.container.facades.facade import Facade

class Debug(Facade):
    """Inspect runtime values in console and HTTP contexts."""

    @classmethod
    def getFacadeAccessor(cls) -> str:
        """Return the container key for the debug dumper.

        Returns
        -------
        str
            Binding alias ``x-orionis-IDumper``.
        """

    @classmethod
    async def resolve(cls, *args: object, **kwargs: object) -> IDumper:
        """Resolve the debug dumper from the application container.

        Parameters
        ----------
        *args : object
            Positional arguments passed to the container when resolving the service.
        **kwargs : object
            Named arguments passed to the container when resolving the service.

        Returns
        -------
        IDumper
            The debug dumper bound to the active application.
        """

    @classmethod
    def dd(
        cls,
        *args: object,
        show_types: bool = False,
        show_index: bool = False,
        expand_all: bool = True,
        max_depth: int | None = None,
        module_path: str | None = None,
        line_number: int | None = None,
        redirect_output: bool = False,
        insert_line: bool = False,
    ) -> None:
        """Display diagnostic values and stop execution.

        Parameters
        ----------
        *args : object
            Variables to dump.
        show_types : bool, optional
            Whether to show variable types. Default is False.
        show_index : bool, optional
            Whether to show index for each variable. Default is False.
        expand_all : bool, optional
            Whether to expand all nested structures. Default is True.
        max_depth : int | None, optional
            Maximum depth for expansion. Default is None.
        module_path : str | None, optional
            Source path for the header. HTTP defaults to the caller's filename.
        line_number : int | None, optional
            Line number of the call. Default is None.
        redirect_output : bool, optional
            Whether to redirect output. Default is False.
        insert_line : bool, optional
            Whether to insert a separating line before output. Default is False.

        Returns
        -------
        None
            The dump ends the command or interrupts the HTTP request.
        """

    @classmethod
    def dump(
        cls,
        *args: object,
        show_types: bool = False,
        show_index: bool = False,
        expand_all: bool = True,
        max_depth: int | None = None,
        module_path: str | None = None,
        line_number: int | None = None,
        redirect_output: bool = False,
        insert_line: bool = False,
    ) -> None:
        """Display diagnostic values and continue execution.

        Parameters
        ----------
        *args : object
            Variables to dump.
        show_types : bool, optional
            Whether to show variable types. Default is False.
        show_index : bool, optional
            Whether to show index for each variable. Default is False.
        expand_all : bool, optional
            Whether to expand all nested structures. Default is True.
        max_depth : int | None, optional
            Maximum depth for expansion. Default is None.
        module_path : str | None, optional
            Path of the calling module. Default is None.
        line_number : int | None, optional
            Line number of the call. Default is None.
        redirect_output : bool, optional
            Whether to redirect output. Default is False.
        insert_line : bool, optional
            Whether to insert a separating line before output. Default is False.

        Returns
        -------
        None
            Execution continues after the diagnostic output.
        """
