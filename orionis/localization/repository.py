# ruff: noqa: TC001
# Resolve loader and mapping annotations during runtime injection and inspection.
"""Cache translation maps in memory by locale."""

from __future__ import annotations
import math
from collections import OrderedDict
from dataclasses import dataclass
from threading import RLock
from time import monotonic
from typing import Self
from orionis.localization.contracts.loader import ITranslationLoader
from orionis.localization.contracts.repository import ITranslationRepository
from orionis.localization.loader import TranslationLoader
from orionis.localization.types import TranslationCatalog, TranslationMap
from orionis.localization.validators import validate_groups, validate_locale


@dataclass(slots=True)
class _GroupCache:
    """Keep one bounded selection of public groups apart from merged locale maps."""

    groups: tuple[str, ...]
    """Selected group names."""
    max_bytes: int | None
    """Maximum combined size of flat public keys and lines per language."""
    sources: dict[tuple[str, str], tuple[int, int]]
    """File versions by language and group."""
    lines: OrderedDict[str, TranslationMap]
    """Public lines by language before fallback."""
    locales: tuple[str, ...] | None = None
    """Sorted public languages shared across requests until the index changes."""
    stale: bool = False
    """Rediscover sources on the next lookup after a locale invalidation."""

    def refresh(self, loader: TranslationLoader) -> set[str]:
        """Discard cached lines for changed, added or deleted group files.

        Parameters
        ----------
        loader : TranslationLoader
            Loader that owns the configured language path.

        Returns
        -------
        set[str]
            Languages whose merged server maps also need invalidation.
        """
        current = loader.groupSources(self.groups)
        self.stale = False
        if current == self.sources:
            return set()
        changed = {
            source[0]
            for source in self.sources.keys() | current.keys()
            if self.sources.get(source) != current.get(source)
        }
        for locale in changed:
            self.lines.pop(locale, None)
        self.sources = current
        self.locales = None
        return changed


class TranslationRepository(ITranslationRepository):
    """
    Cache translations in memory by locale.

    Recently used locales are retained within a configurable capacity.
    Missing locales expire so newly created translation files can be found.

    Notes
    -----
    A reentrant lock protects cache and loader access across threads.
    :meth:`orionis.localization.TranslationRepository.get` returns the cached mapping
    itself, not a copy.
    """

    __slots__ = (
        "_cache",
        "_expires",
        "_groups",
        "_limit",
        "_loader",
        "_lock",
        "_negative_ttl",
    )
    """Declare the instance attribute slots reserved by this class."""

    def __init__(
        self: Self,
        loader: ITranslationLoader,
        *,
        max_locales: int = 256,
        negative_ttl: float = 30,
    ) -> None:
        """
        Initialize the repository with its translation loader.

        Parameters
        ----------
        loader : orionis.localization.contracts.ITranslationLoader
            Loader used to read translation sources on cache misses.
        max_locales : int
            Maximum retained locales, including empty results.
        negative_ttl : float
            Seconds to retain an empty result before retrying the loader.

        Returns
        -------
        None
            No return value.

        Raises
        ------
        ValueError
            If the capacity is not a positive integer or the negative-cache
            lifetime is nonfinite or negative.
        TypeError
            If the negative-cache lifetime is not numeric.
        """
        self._loader = loader
        """Loader used to read translation sources on cache misses."""
        if (
            isinstance(max_locales, bool)
            or not isinstance(max_locales, int)
            or max_locales < 1
        ):
            error_msg = "max_locales must be a positive integer."
            raise ValueError(error_msg)
        if not math.isfinite(negative_ttl) or negative_ttl < 0:
            error_msg = "negative_ttl must be finite and nonnegative."
            raise ValueError(error_msg)
        self._cache: OrderedDict[str, TranslationMap] = OrderedDict()
        """Cache policy or cached state used by this component."""
        self._groups: _GroupCache | None = None
        """Optional projection retaining file provenance across locale lookups."""
        self._expires: dict[str, float] = {}
        """Expiration deadline for the cached or protected value."""
        self._limit = max_locales
        """Maximum retained locales, including empty results."""
        self._negative_ttl = negative_ttl
        """Seconds to retain an empty result before retrying the loader."""
        self._lock = RLock()
        """Lock protecting concurrent access to shared state."""

    def get(self: Self, locale: str) -> TranslationMap:
        """
        Return the translation map for *locale*, loading it on demand.

        Parameters
        ----------
        locale : str
            Locale code whose translations are requested.

        Returns
        -------
        orionis.localization.types.TranslationMap
            Cached translation map for the locale. The mapping is the
            cached instance, not a copy.

        Raises
        ------
        orionis.localization.TranslationSyntaxException
            If a translation file contains invalid JSON.
        """
        with self._lock:
            if self.has(locale):
                self._cache.move_to_end(locale)
                return self._cache[locale]
            loaded = self._loader.load(locale)
            if len(self._cache) >= self._limit:
                oldest, _value = self._cache.popitem(last=False)
                self._expires.pop(oldest, None)
            self._cache[locale] = loaded
            if not loaded:
                self._expires[locale] = monotonic() + self._negative_ttl
            return loaded

    def catalog(
        self,
        groups: tuple[str, ...],
        locale: str,
        fallback: str,
        *,
        refresh: bool = False,
        max_bytes: int | None = None,
    ) -> TranslationCatalog:
        """Project only the selected group files into an isolated catalog.

        Parameters
        ----------
        groups : tuple[str, ``...``]
            Public group names in declared order.
        locale : str
            Preferred language.
        fallback : str
            Language providing missing lines.
        refresh : bool, optional
            Recheck file versions for local development.
        max_bytes : int or None, optional
            Bound the total bytes of public keys and lines per language.

        Returns
        -------
        TranslationCatalog
            A fresh projection with active lines taking priority over fallback.
        """
        groups = validate_groups(groups)
        languages = dict.fromkeys((validate_locale(fallback), validate_locale(locale)))
        loader = self._loader
        if not isinstance(loader, TranslationLoader):
            message = "Public catalogs require a group-aware translation loader."
            raise TypeError(message)
        with self._lock:
            cache = self._groups
            if cache is None or groups != cache.groups or cache.max_bytes != max_bytes:
                cache = _GroupCache(
                    groups,
                    max_bytes,
                    loader.groupSources(groups),
                    OrderedDict(),
                )
                self._groups = cache
            elif refresh or cache.stale:
                # Vite reloads the document without restarting the HTTP worker.
                for changed in cache.refresh(loader):
                    self._cache.pop(changed, None)
                    self._expires.pop(changed, None)
            if cache.locales is None:
                cache.locales = tuple(sorted({name for name, _ in cache.sources}))
            messages: TranslationMap = {}
            for language in languages:
                if language in cache.lines:
                    cache.lines.move_to_end(language)
                    messages.update(cache.lines[language])
                    continue
                selected = tuple(
                    group for group in groups if (language, group) in cache.sources
                )
                if not selected:
                    continue
                lines = loader.loadGroups(language, selected, max_bytes=max_bytes)
                if len(cache.lines) >= self._limit:
                    cache.lines.popitem(last=False)
                cache.lines[language] = lines
                messages.update(lines)
            return {
                "locale": locale,
                "locales": list(cache.locales),
                "messages": messages,
            }

    def has(self: Self, locale: str) -> bool:
        """
        Determine whether *locale* is already cached in memory.

        Parameters
        ----------
        locale : str
            Locale code to check.

        Returns
        -------
        bool
            True when the locale is present in the cache.
        """
        with self._lock:
            deadline = self._expires.get(locale)
            if deadline is not None and monotonic() >= deadline:
                self.forget(locale)
            return locale in self._cache

    def forget(self: Self, locale: str) -> bool:
        """
        Discard the cached translations for *locale*.

        Parameters
        ----------
        locale : str
            Locale code whose cache entry must be removed.

        Returns
        -------
        bool
            True when an entry was removed, False otherwise.
        """
        with self._lock:
            self._expires.pop(locale, None)
            removed = self._cache.pop(locale, None) is not None
            if self._groups is not None:
                removed |= self._groups.lines.pop(locale, None) is not None
                self._groups.stale = True
            return removed

    def flush(self: Self) -> None:
        """
        Discard every cached translation map.

        Returns
        -------
        None
            No return value.
        """
        with self._lock:
            self._cache.clear()
            self._expires.clear()
            self._groups = None

    def loadedLocales(self: Self) -> tuple[str, ...]:
        """
        Return the locales currently held in the cache.

        Returns
        -------
        tuple[str, ``...``]
            Unexpired locale codes, ordered from least to most recently used.
        """
        with self._lock:
            return tuple(locale for locale in tuple(self._cache) if self.has(locale))
