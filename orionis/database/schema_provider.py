"""Register schema services when an application first requests them."""

from orionis.container.providers.deferrable_provider import DeferrableProvider
from orionis.container.providers.service_provider import ServiceProvider


class SchemaProvider(ServiceProvider, DeferrableProvider):
    """Defer the schema builder and model imports until schema resolution."""

    @classmethod
    def provides(cls) -> list[str]:
        """Identify the schema contract without importing its model types.

        Returns
        -------
        list[str]
            Fully qualified service key resolved by the container.
        """
        return ["orionis.database.contracts.schema.ISchema"]

    def register(self) -> None:
        """
        Bind the ``ISchema`` contract to the ``Schema`` implementation.

        A new instance is resolved on every request (transient lifetime),
        since ``Schema`` stores the explicit connection selection for
        subsequent schema operations.

        Returns
        -------
        None
            No return value.
        """
        from orionis.database.contracts.schema import ISchema  # noqa: PLC0415
        from orionis.database.schema.schema import Schema  # noqa: PLC0415

        self.app.transient(ISchema, Schema)
