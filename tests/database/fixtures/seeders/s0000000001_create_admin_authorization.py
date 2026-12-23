"""Seed an isolated account and its authorization relationships in a transaction."""

from orionis.auth.authorization.registrar import PermissionRegistrar  # noqa: TC001
from orionis.database.seeders.seeder import Seeder
from orionis.support.facades import Hash
from tests.fixtures.user import User


class CreateAdminAuthorizationSeeder(Seeder):
    """Grant an administrator role to a newly seeded account."""

    def __init__(self, registrar: PermissionRegistrar) -> None:
        """Bind the registrar used by this seeder.

        Parameters
        ----------
        registrar : PermissionRegistrar
            Repository-backed role and permission service.

        Returns
        -------
        None
            Retain the registrar for the seeding transaction.
        """
        self._registrar = registrar

    async def run(self) -> None:
        """Persist the user, role, permission and pivot records together.

        Returns
        -------
        None
            Seed the account on the connection selected by the runner.
        """
        await self._registrar.createRole("admin")
        await self._registrar.createPermission("full_access")
        await self._registrar.grantToRole("admin", "full_access")
        administrator = await User.create(
            {
                "name": "Fixture Admin",
                "email": "admin@example.com",
                "active": True,
                "password": await Hash.make("seeder fixture input"),
            },
        )
        await self._registrar.assignRole(administrator, "admin")
