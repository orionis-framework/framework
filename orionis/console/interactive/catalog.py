"""
Index visible console commands and resolve argument parsers on demand.

Search public metadata before importing a command's argument definitions.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import PureWindowsPath
from typing import TYPE_CHECKING
from unicodedata import combining, normalize

from orionis.console.args.argument import Argument
from orionis.console.core.reactor import Reactor, _command_labels, _is_internal

if TYPE_CHECKING:
    from collections.abc import Collection
    from orionis.console.core.contracts.reactor import IReactor
    from orionis.console.core.loader import Loader

_PROJECT = frozenset({"application_class", "application_route"})
"""
Group command classes and fluent routes registered by the project.
"""
_ORIGINS = _PROJECT | {"core", "unknown"}
"""
Restrict displayed origins to recognized registration types.
"""


@dataclass(frozen=True, slots=True)
class Entry:
    """
    Describe a visible command without holding a reference to its handler.

    Identify the effective registration by its origin and relative source path.
    """

    signature: str
    """
    Identify the effective command in the registry.
    """
    description: str
    """
    Preserve the original wording and language of the command.
    """
    origin: str
    """
    Distinguish built-in, application and unknown registrations.
    """
    source: str = ""
    """
    Show a relative source path when the registration provides one.
    """


def _source(value: str) -> str:
    """
    Keep relative registration paths portable across terminals.

    Parameters
    ----------
    value : str
        Path from the effective registration or a custom reactor.

    Returns
    -------
    str
        Forward-slash path or an empty string for unknown or external paths.
    """
    if not value:
        return ""
    path = PureWindowsPath(value)
    if path.anchor or ".." in path.parts:
        return ""
    return path.as_posix()


def _fold(text: str) -> str:
    """
    Normalize a public label for case- and accent-insensitive matching.

    Parameters
    ----------
    text : str
        Signature, command description or search query.

    Returns
    -------
    str
        Case-folded text without combining marks.
    """
    text = text.casefold()
    if text.isascii():
        return text
    return "".join(char for char in normalize("NFD", text) if not combining(char))


def _rank(query: str, name: str, description: str, alias: str) -> int | None:
    """
    Rank command names and aliases before descriptions.

    Parameters
    ----------
    query : str
        Normalized text to locate.
    name : str
        Normalized command signature.
    description : str
        Normalized public description.
    alias : str
        Effective alternate signature, if any.

    Returns
    -------
    int or None
        Ascending relevance rank or no match.
    """
    if not query or query in (name, alias):
        return 0
    if name.startswith(query) or alias.startswith(query):
        return 1
    if query in name or query in alias:
        return 2
    if query in description:
        return 3
    return None


class Catalog:
    """
    Search one session's effective registrations without invoking commands.

    Resolve aliases against the registrations visible to this session.
    """

    def __init__(
        self,
        entries: dict[str, Entry],
        *,
        loader: Loader | None = None,
        arguments: dict[str, object] | None = None,
    ) -> None:
        """
        Index the public text of each command once for the session.

        Parameters
        ----------
        entries : dict[str, Entry]
            Effective command registrations keyed by signature.
        loader : Loader or None, optional
            Built-in resolver for individual command parsers.
        arguments : dict[str, object] or None, optional
            Argument declarations supplied by an alternate reactor.

        Returns
        -------
        None
            Keep command resolution separate from keyboard searches.
        """
        self.entries = entries
        """
        Index visible commands by their effective signature.
        """
        self._loader = loader
        """
        Resolve built-in command parsers lazily when available.
        """
        self._arguments = arguments or {}
        """
        Cache parser metadata supplied by alternate dispatchers.
        """
        alias = self.resolve("tests")
        self._index = [
            (
                entry,
                _fold(entry.signature),
                _fold(entry.description),
                "tests" if entry.signature == alias and alias == "test" else "",
            )
            for entry in entries.values()
        ]
        """
        Normalize searchable labels once per session.
        """

    def resolve(self, signature: str) -> str:
        """
        Resolve the tests alias only when no exact registration exists.

        Parameters
        ----------
        signature : str
            Requested command name.

        Returns
        -------
        str
            Effective name or the original signature if unknown.
        """
        if (
            signature == "tests"
            and "tests" not in self.entries
            and "test" in self.entries
        ):
            return "test"
        return signature

    def search(
        self,
        query: str,
        scope: str = "all",
        favorites: Collection[str] = (),
    ) -> list[Entry]:
        """
        Filter the catalogue by origin, favorites and public command text.

        Parameters
        ----------
        query : str
            Signature, alias or description fragment.
        scope : str, optional
            One of ``all``, ``core``, ``project`` or ``favorites``.
        favorites : collections.abc.Collection[str], optional
            Pinned signatures in the current session.

        Returns
        -------
        list[Entry]
            Matches by relevance, then pinned status and alphabetical name.
        """
        needle = _fold(query.strip())
        pinned = set(favorites)
        matches = []
        for entry, name, description, alias in self._index:
            favorite = entry.signature in pinned
            if (
                (scope == "core" and entry.origin != "core")
                or (scope == "project" and entry.origin not in _PROJECT)
                or (scope == "favorites" and not favorite)
            ):
                continue
            rank = _rank(needle, name, description, alias)
            if rank is not None:
                matches.append((rank, not favorite, entry.signature))
        matches.sort()
        return [self.entries[signature] for _, _, signature in matches]

    async def parser(self, signature: str) -> argparse.ArgumentParser | None:
        """
        Resolve the selected command without parsing or executing it.

        Parameters
        ----------
        signature : str
            Visible signature or supported alias.

        Returns
        -------
        argparse.ArgumentParser or None
            Selected parser, if available. Resolution failures propagate to
            the selected command's detail view.
        """
        name = self.resolve(signature)
        if name not in self.entries:
            return None
        if self._loader is not None:
            command = await self._loader.get(name)
            arguments = command.args if command else None
        else:
            arguments = self._arguments.get(name)
        if isinstance(arguments, argparse.ArgumentParser):
            return arguments
        if isinstance(arguments, list) and all(
            isinstance(argument, Argument) for argument in arguments
        ):
            parser = argparse.ArgumentParser(prog=name, allow_abbrev=False)
            for argument in arguments:
                argument.addToParser(parser)
            self._arguments[name] = parser
            return parser
        return None


async def load_catalog(reactor: IReactor) -> Catalog:
    """
    Collect visible commands from the same registry used by the CLI list.

    Parameters
    ----------
    reactor : IReactor
        Dispatcher selected by the running console application.

    Returns
    -------
    Catalog
        Session index with deferred parser lookup for the built-in loader.
    """
    loader = reactor.catalogLoader() if type(reactor) is Reactor else None
    entries = {}
    if loader is not None:
        for signature, description in await _command_labels(reactor):
            origin, source = loader.commandOrigin(signature)
            entries[signature] = Entry(signature, description, origin, _source(source))
        return Catalog(entries, loader=loader)

    arguments = {}
    for command in await reactor.info():
        signature = command["signature"]
        if _is_internal(signature):
            continue
        origin = command.get("origin", "unknown")
        entries[signature] = Entry(
            signature,
            command["description"],
            origin if origin in _ORIGINS else "unknown",
            _source(command.get("source", "")),
        )
        arguments[signature] = command.get("arguments")
    return Catalog(entries, arguments=arguments)
