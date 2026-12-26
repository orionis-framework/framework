# ruff: noqa: ARG002
# Keep rule interface parameter names compatible with keyword callers.
"""Ensure a value is greater than or equal to a sibling field."""

from orionis.schemas.rules.measure import at_most, measure
from orionis.schemas.rule import Rule


class GreaterThanOrEqualField(Rule):
    """
    Ensure a value is greater than or equal to a sibling field.

    Both values are compared using the same size semantics: numbers by
    magnitude, strings and collections by length, and uploaded files by
    their size in kilobytes.
    """

    __slots__ = ("_other_field",)
    """Declare the instance attribute slots reserved by this class."""

    __message__ = "Value must be greater than or equal to the compared field."
    """
    Error text for message: ``Value must be greater than or equal to the compared
    field.``.
    """
    __code__ = "gte"
    """Code identifier: ``gte``."""

    def __init__(self, other_field: str, *, message: str | None = None) -> None:
        """
        Initialize the rule with the field to compare against.

        Parameters
        ----------
        other_field : str
            Name of the sibling field holding the lower bound.
        message : str | None, optional
            Override message used when validation fails.

        Returns
        -------
        None
            No return value.
        """
        super().__init__(message=message)
        self._other_field: str = other_field
        """Name of the sibling field holding the lower bound."""

    async def enforce(
        self,
        field: str,
        value: object,
        instance: object,
    ) -> bool:
        """
        Validate a field value against the compared field.

        Parameters
        ----------
        field : str
            Field name associated with the value.
        value : object
            Value to validate.
        instance : object
            Schema instance holding the compared field.

        Returns
        -------
        bool
            Return ``True`` when the value passes validation.
        """
        size = measure(value)
        bound = measure(getattr(instance, self._other_field, None))

        # Leave unmeasurable values to the type layer, which reports them.
        if size is None or bound is None:
            return True

        return at_most(bound, size)
