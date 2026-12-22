"""Provide view operations.

Includes ``ViewException``, ``ViewRenderException``,
``ViewTemplateNotFoundException``, ``ViewRouteException``.
"""

from __future__ import annotations


class ViewException(Exception):
    """
    Represent view rendering and lookup failures.

    All specialised view exceptions inherit from this class, allowing
    callers to catch the entire view-exception hierarchy with a single
    ``except ViewException`` clause.
    """


class ViewRenderException(ViewException):
    """
    Report a template rendering failure.

    Typically wraps a Jinja2 ``TemplateError`` and preserves the
    original cause as the ``__cause__`` of the exception chain.
    """


class ViewTemplateNotFoundException(ViewException):
    """
    Report a missing template file.

    Wraps a Jinja2 ``TemplateNotFound`` and preserves the original
    cause as the ``__cause__`` of the exception chain.
    """


class ViewRouteException(ViewException):
    """
    Report a URL that the ``route()`` template global cannot build.

    Signals either an unknown route name or a path parameter left
    without a value.
    """
