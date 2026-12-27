# ruff: noqa: TC001, TC003
# Resolve public path and mapping annotations during runtime introspection.
"""Load translation sources from the configured language path."""

from __future__ import annotations
import json
from pathlib import Path
from stat import S_ISREG
from sys import maxsize
import msgspec
from orionis.localization.contracts.loader import ITranslationLoader
from orionis.localization.exceptions import (
    InvalidLocaleException,
    TranslationException,
    TranslationFileNotFoundException,
    TranslationSyntaxException,
)
from orionis.localization.types import TranslationMap
from orionis.localization.validators import validate_groups, validate_locale

_JSON_GLOB = "*.json"
"""Match JSON translation files within a language directory."""


def _public_object(fields: list[tuple[str, object]]) -> dict[str, object]:
    """Check JSON object members before flattening a public group.

    Parameters
    ----------
    fields : list[tuple[str, object]]
        Decoded members in source order, including duplicate names.

    Returns
    -------
    dict[str, object]
        Public members indexed by their unique names.

    Raises
    ------
    TranslationSyntaxException
        If the decoded names collide within this object.
    """
    result = dict(fields)
    if len(result) != len(fields):
        message = "Duplicate key in public translation group."
        raise TranslationSyntaxException(message)
    return result


def _remaining_bytes(remaining: int, key: str, line: str) -> int:
    """Deduct the UTF-8 size of one public translation from its byte budget.

    Parameters
    ----------
    remaining : int
        Bytes still available for this language.
    key : str
        Full dot-notated translation key.
    line : str
        Translated text.

    Returns
    -------
    int
        Bytes available for subsequent entries.

    Raises
    ------
    TranslationSyntaxException
        If the entry contains invalid Unicode or exceeds the budget.
    """
    try:
        remaining -= len(key.encode()) + len(line.encode())
    except UnicodeEncodeError as exc:
        message = "Public translation contains invalid Unicode."
        raise TranslationSyntaxException(message) from exc
    if remaining < 0:
        message = "Public translation groups exceed the byte limit."
        raise TranslationSyntaxException(message)
    return remaining


class TranslationLoader(ITranslationLoader):
    """
    Load translation sources from the configured language path.

    The loader reads root JSON files (``{path}/{locale}.json``) whose
    keys are the literal source texts, and grouped JSON files
    (``{path}/{locale}/{group}.json``) flattened with dot notation such
    as ``validation.required``. Server lookups use ``msgspec``, while public
    groups check for duplicate JSON keys during decoding. The repository
    owns the cache.

    Notes
    -----
    Translation files are read as raw bytes and decoded as UTF-8 JSON.
    A source stored in any other encoding raises
    :class:`orionis.localization.TranslationSyntaxException`, like any other unusable
    payload.
    """

    __slots__ = ("_path",)
    """Declare the instance attribute slots reserved by this class."""

    def __init__(self, path: Path) -> None:
        """
        Initialize the loader with the language directory.

        Parameters
        ----------
        path : pathlib.Path
            Absolute directory containing the translation sources.

        Returns
        -------
        None
            No return value.
        """
        self._path = path.resolve()
        """Absolute directory containing the translation sources."""

    def load(self, locale: str) -> TranslationMap:
        """
        Load every translation available for *locale*.

        Grouped files are merged first and root JSON entries are merged
        last so literal-text keys take precedence on collision.

        Parameters
        ----------
        locale : str
            Locale code whose translation sources must be read.

        Returns
        -------
        orionis.localization.types.TranslationMap
            Flat mapping of translation key to translated text. An
            empty mapping is returned when no source exists.

        Raises
        ------
        orionis.localization.InvalidLocaleException
            If the locale code is malformed or contains path components.
        orionis.localization.TranslationException
            If a source resolves outside the configured language directory.
        orionis.localization.TranslationSyntaxException
            If a translation file is not UTF-8 encoded, contains
            invalid JSON, or its root element is not an object.
        """
        locale = validate_locale(locale)
        translations: TranslationMap = {}

        # Merge grouped files flattened as "group.nested.key" entries.
        directory = self.__resolveSource(self._path / locale)
        if directory.is_dir():
            for file in sorted(directory.glob(_JSON_GLOB)):
                self.__flatten(self.__readFile(file), file.stem, translations)

        # Merge the root JSON file whose keys are literal source texts.
        root_file = self.__resolveSource(self._path / f"{locale}.json")
        if root_file.is_file():
            for key, value in self.__readFile(root_file).items():
                if isinstance(value, dict):
                    self.__flatten(value, key, translations)
                else:
                    translations[key] = value if isinstance(value, str) else str(value)

        return translations

    def __publicVersion(self, file: Path) -> tuple[int, int] | None:
        """Identify a regular public file with a single unaliased location.

        Parameters
        ----------
        file : pathlib.Path
            Candidate group file inside the configured language directory.

        Returns
        -------
        tuple[int, int] or None
            Modification time and byte length, or None for an ineligible source.
        """
        if file.resolve() != file:
            return None
        try:
            stat = file.lstat()
        except FileNotFoundError:
            return None
        if stat.st_nlink != 1 or not S_ISREG(stat.st_mode):
            return None
        return stat.st_mtime_ns, stat.st_size

    def groupSources(
        self,
        groups: tuple[str, ...],
    ) -> dict[tuple[str, str], tuple[int, int]]:
        """Discover exact public group files without following aliases.

        Parameters
        ----------
        groups : tuple[str, ``...``]
            Selected JSON filename stems.

        Returns
        -------
        dict[tuple[str, str], tuple[int, int]]
            Modification time and size by locale and group.
        """
        groups = validate_groups(groups)
        sources = {}
        if not groups or not self._path.is_dir():
            return sources
        for directory in self._path.iterdir():
            try:
                locale = validate_locale(directory.name)
            except InvalidLocaleException:
                continue
            if directory.resolve() != directory or not directory.is_dir():
                continue
            for file in directory.glob(_JSON_GLOB, case_sensitive=True):
                if (
                    file.stem in groups
                    and (version := self.__publicVersion(file)) is not None
                ):
                    sources[locale, file.stem] = version
        return sources

    def loadGroups(
        self,
        locale: str,
        groups: tuple[str, ...],
        *,
        max_bytes: int | None = None,
    ) -> TranslationMap:
        """Load selected JSON groups independently of locale overrides.

        Parameters
        ----------
        locale : str
            Language directory to read.
        groups : tuple[str, ``...``]
            Public group names without extensions.
        max_bytes : int or None, optional
            Limit the total UTF-8 bytes of flat keys and lines for this language.

        Returns
        -------
        TranslationMap
            Flat lines originating exclusively from the selected files.

        Raises
        ------
        TranslationException
            If a link redirects the selected source.
        TranslationSyntaxException
            If the source contains invalid JSON or ambiguous public lines.
        """
        directory = self._path / validate_locale(locale)
        remaining = maxsize if max_bytes is None else max_bytes
        lines: TranslationMap = {}
        for group in validate_groups(groups):
            file = directory / f"{group}.json"
            if self.__publicVersion(file) is None:
                message = "Public translation groups require a regular, unlinked file."
                raise TranslationException(message)
            remaining = self.__flatten(
                self.__readFile(file, public=True),
                group,
                lines,
                remaining=remaining,
            )
        return lines

    def availableLocales(self) -> tuple[str, ...]:
        """
        Discover every locale with at least one translation source.

        Returns
        -------
        tuple[str, ``...``]
            Sorted valid locale codes from sources resolving within the
            language directory. External links are omitted.
        """
        if not self._path.is_dir():
            return ()

        # Collect locales from both root JSON files and grouped folders.
        locales: set[str] = set()
        for entry in self._path.iterdir():
            if not entry.resolve().is_relative_to(self._path):
                continue
            is_root_file = entry.is_file() and entry.suffix == ".json"
            locale = entry.stem if is_root_file else entry.name
            try:
                validate_locale(locale)
            except InvalidLocaleException:
                continue
            if is_root_file or (
                entry.is_dir()
                and any(
                    file.resolve().is_relative_to(self._path) and file.is_file()
                    for file in entry.glob(_JSON_GLOB)
                )
            ):
                locales.add(locale)

        return tuple(sorted(locales))

    def __readFile(self, file: Path, *, public: bool = False) -> dict[str, object]:
        """
        Decode a single UTF-8 translation file.

        Parameters
        ----------
        file : pathlib.Path
            Absolute path of the JSON file to decode.
        public : bool, optional
            Reject duplicate object keys before projecting public lines.

        Returns
        -------
        dict[str, object]
            Decoded JSON object.

        Raises
        ------
        orionis.localization.TranslationFileNotFoundException
            If the file does not exist.
        orionis.localization.TranslationSyntaxException
            If the payload is not UTF-8 encoded, is invalid JSON, or
            its root element is not an object.
        """
        file = self.__resolveSource(file)
        # Guard against missing entries and non-file sources.
        if not file.is_file():
            error_msg = f"Translation file not found: {file}"
            raise TranslationFileNotFoundException(error_msg)

        try:
            raw = file.read_bytes()
            decoded = (
                json.loads(raw.decode(), object_pairs_hook=_public_object)
                if public
                else msgspec.json.decode(raw)
            )
        except FileNotFoundError as exc:
            error_msg = f"Translation file not found: {file}"
            raise TranslationFileNotFoundException(error_msg) from exc
        except (msgspec.DecodeError, ValueError, RecursionError) as exc:
            error_msg = f"Invalid JSON in translation file: {file} ({exc})"
            raise TranslationSyntaxException(error_msg) from exc

        # The root element of every translation file must be an object.
        if not isinstance(decoded, dict):
            error_msg = f"Translation file must contain a JSON object: {file}"
            raise TranslationSyntaxException(error_msg)

        return decoded

    def __resolveSource(self, source: Path) -> Path:
        """Resolve a source inside the configured language directory.

        Parameters
        ----------
        source : pathlib.Path
            Candidate directory or JSON file, including symbolic links.

        Returns
        -------
        pathlib.Path
            Resolved source within the configured directory.

        Raises
        ------
        orionis.localization.TranslationException
            If the source resolves outside the language directory.
        """
        resolved = source.resolve()
        if not resolved.is_relative_to(self._path):
            error_msg = (
                f"Translation source is outside the language directory: {source}"
            )
            raise TranslationException(error_msg)
        return resolved

    def __flatten(
        self,
        payload: dict[str, object],
        prefix: str,
        target: TranslationMap,
        *,
        remaining: int | None = None,
    ) -> int | None:
        """
        Flatten a nested translation object into dot-notated keys.

        Parameters
        ----------
        payload : dict[str, object]
            Nested translation object to flatten.
        prefix : str
            Dot-notated prefix accumulated so far.
        target : orionis.localization.types.TranslationMap
            Mutable mapping receiving the flattened entries.
        remaining : int or None, optional
            Public line budget or None for the ordinary server catalog.

        Returns
        -------
        int or None
            Remaining public bytes or None for the server catalog.
        """
        for key, value in payload.items():
            compound = f"{prefix}.{key}"
            if remaining is not None and (
                compound in target
                or not isinstance(value, (str, dict))
                or any(
                    name in {"__proto__", "prototype", "constructor"}
                    for name in key.split(".")
                )
            ):
                message = "Invalid, duplicate or non-string public translation."
                raise TranslationSyntaxException(message)
            if isinstance(value, dict):
                remaining = self.__flatten(value, compound, target, remaining=remaining)
            else:
                line = value if isinstance(value, str) else str(value)
                if remaining is not None:
                    remaining = _remaining_bytes(remaining, compound, line)
                target[compound] = line
        return remaining
