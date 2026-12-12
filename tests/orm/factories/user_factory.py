"""Provide a stateful model factory for framework integration tests."""

from typing import Self
from orionis.orm.factories import Factory
from tests.fixtures.user import User


class UserFactory(Factory[User]):
    """Build active users with unique email addresses and an optional inactive state."""

    __slots__ = ()
    model = User
    """Generate and persist the schema-backed fixture model."""

    def definition(self) -> dict[str, object]:
        """Build public user attributes independently of database defaults.

        Returns
        -------
        dict[str, object]
            Generated name, unique email and active status.
        """
        return {
            "name": self.fake.name(),
            "email": self.fake.unique.email(),
            "active": True,
        }

    def inactive(self) -> Self:
        """Configure subsequent users as inactive.

        Returns
        -------
        Self
            Factory with the inactive state appended.
        """
        return self.state({"active": False})
