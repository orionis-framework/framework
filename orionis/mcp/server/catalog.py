# ruff: noqa: TC001
# Resolve catalog declarations and constructor annotations at runtime.
"""Hide catalog tools behind bounded search_tools and execute_tools tools."""

from dataclasses import dataclass
import orionis.mcp.server.primitives as primitives_module


@dataclass(frozen=True, slots=True, init=False)
class ToolCatalog:
    """Hide catalog tools behind bounded search_tools and execute_tools tools."""

    tools: tuple[type[primitives_module.Tool], ...]
    """Tool classes available through the catalog operations."""
    search_name: str
    """Public tool name for searching the catalog."""
    execute_name: str
    """Public tool name for invoking a catalog entry."""

    def __init__(
        self,
        *tools: type[primitives_module.Tool],
        search_name: str = "search_tools",
        execute_name: str = "execute_tools",
    ) -> None:
        """
        Store definitions without resolving instances or inspecting handlers.

        Parameters
        ----------
        *tools : type[orionis.mcp.Tool]
            Tool classes available through the catalog operations.
        search_name : str
            Public tool name for searching the catalog.
        execute_name : str
            Public tool name for invoking a catalog entry.

        Returns
        -------
        None
            The catalog retains the tool classes and public operation names.
        """
        object.__setattr__(self, "tools", tools)
        object.__setattr__(self, "search_name", search_name)
        object.__setattr__(self, "execute_name", execute_name)
