"""Provide helpers for conditional value selection."""


def ternary[T, U](
    condition: bool,  # noqa: FBT001
    if_true: T,
    if_false: U,
) -> T | U:
    """Select one of two values without copying or calling it.

    Python evaluates both arguments before the call. Use a conditional
    expression when only the selected branch should be evaluated.

    Parameters
    ----------
    condition : bool
        Whether to select ``if_true``.
    if_true : ``T``
        Value to return when the condition is true.
    if_false : ``U``
        Value to return when the condition is false.

    Returns
    -------
    ``T`` or ``U``
        The selected value, unchanged.
    """
    return if_true if condition else if_false
