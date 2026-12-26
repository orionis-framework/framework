"""Define types for localization."""

from __future__ import annotations
from collections.abc import Callable
from typing import TypedDict

# Callable is imported at runtime so the aliases below stay introspectable.

# Flat mapping of translation key to translated text for a single locale.
type TranslationMap = dict[str, str]
"""Flat mapping of translation key to translated text for a single locale."""


class TranslationCatalog(TypedDict):
    """Describe a projection of selected groups for a single locale."""

    locale: str
    """Language selected for this lookup."""
    locales: list[str]
    """Languages with at least one of the selected groups."""
    messages: TranslationMap
    """Flat public lines after applying fallback for missing keys."""


# In-memory cache mapping each locale code to its translation map.
type LocaleCache = dict[str, TranslationMap]
"""In-memory cache mapping each locale code to its translation map."""

# Handler invoked when a translation key is missing; receives the key and
# the locale, and may return a replacement line or ``None``.
type MissingKeyHandler = Callable[[str, str], str | None]
"""
Handler invoked when a translation key is missing; receives the key and the locale,
and may return a replacement line or ``None``.
"""
