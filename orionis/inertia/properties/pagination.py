"""Adapt bounded, explicitly projected scroll data to Inertia metadata."""

from __future__ import annotations


def _cursor(value: object) -> bool:
    """
    Accept positive offsets or nonempty opaque cursors.

    Parameters
    ----------
    value : object
        Candidate page number or opaque cursor.

    Returns
    -------
    bool
        True for a positive integer or a nonempty string. Boolean values
        are excluded.
    """
    return (type(value) is int and value > 0) or (type(value) is str and bool(value))


def project_scroll(
    value: object,
    *,
    page_name: str,
    data_key: str,
    reset: bool,
) -> tuple[dict, dict]:
    """
    Adapt one selected scroll page without loading the ORM for plain data.

    A cursor envelope contains the collection, currentPage, previousPage
    and nextPage. A native Paginator must already contain public DTOs.

    Parameters
    ----------
    value : object
        A native paginator of public items or an explicit cursor envelope.
    page_name : str
        Query parameter used for the next or previous page.
    data_key : str
        Name of the collection field in the projected page.
    reset : bool
        Whether the client should replace its existing scroll state.

    Returns
    -------
    tuple[dict, dict]
        Projected data and navigation metadata for the supplied page.

    Raises
    ------
    TypeError
        If the input is neither a paginator nor a cursor envelope.
    ValueError
        If the collection is missing or the page cursors are inconsistent.
    """
    if type(value) is dict:
        data = value
        current = value.get("currentPage")
        previous = value.get("previousPage")
        following = value.get("nextPage")
    else:
        from orionis.orm.collections.paginator import Paginator  # noqa: PLC0415

        if not isinstance(value, Paginator):
            msg = "Inertia scroll requires a Paginator or an explicit cursor envelope."
            raise TypeError(msg)
        current = value.page
        previous = current - 1 if value.hasPrevious else None
        following = current + 1 if value.hasNext else None
        data = {data_key: list(value.items)}
    if type(data.get(data_key)) is not list or not _cursor(current):
        msg = "Inertia scroll requires a list and a valid current page."
        raise ValueError(msg)
    for cursor in (previous, following):
        if cursor is not None and (
            type(cursor) is not type(current) or not _cursor(cursor)
        ):
            msg = "Inertia scroll neighbors must be consistent with the current page."
            raise ValueError(msg)
    return data, {
        "pageName": page_name,
        "previousPage": previous,
        "nextPage": following,
        "currentPage": current,
        "reset": reset,
    }
