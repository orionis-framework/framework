# ruff: noqa: FBT003, S105, SLF001, TC001, TC003
# Keep runtime injection types, the password field name, and SQL boolean values.
"""Resolve identities from an Orionis model declared in configuration."""

import importlib
from uuid import UUID
from orionis.auth.contracts.authenticatable import IAuthenticatable
from orionis.auth.contracts.identity_provider import IIdentityProvider
from orionis.auth.exceptions import IdentityProviderException
from orionis.database.contracts.connection_manager import IConnectionManager
from orionis.foundation.contracts.application import IApplication
from orionis.hashing.contracts.hash_manager import IHashManager
from orionis.orm.schema.types.column_type import ColumnType
from collections.abc import Mapping
import orionis.orm as _orm

# Fallbacks applied when the configuration section is absent.
_DEFAULT_MODEL: str = "app.models.user.User"
"""Fallbacks applied when the configuration section is absent."""
_DEFAULT_USERNAME: str = "email"
"""Default username identifier: ``email``."""
_DEFAULT_PASSWORD: str = "password"
"""Submitted credential field holding the plaintext password."""
_INTEGER_KEY_TYPES = frozenset(
    {
        ColumnType.BIG_INTEGER,
        ColumnType.INTEGER,
        ColumnType.SMALL_INTEGER,
        ColumnType.BIGINT,
        ColumnType.INT,
        ColumnType.SMALLINT,
    },
)
"""Column types restored to integer keys before identity lookup."""
_MAX_IDENTIFIER_LENGTH = 255
"""Maximum character count accepted in a stored identity key."""
_MAX_PASSWORD_LENGTH = 4096
"""Maximum submitted password character count before invoking the hasher."""


class ModelIdentityProvider(IIdentityProvider):
    """
    Resolve identities from an Orionis model declared in configuration.

    The model class is never imported at module load time. Its dotted
    path travels through ``config/auth.py``, which keeps the framework
    free of any dependency on application code and allows any model to
    play the role of the authenticatable identity.

    Notes
    -----
    **Concurrency**

    The provider is stateless apart from the memoised model class, which
    is a pure function of the configuration. A concurrent first import
    may resolve the same class twice with no observable difference.
    """

    __slots__ = (
        "__hasher",
        "__model",
        "__model_path",
        "__username_field",
    )
    """Declare the instance attribute slots reserved by this class."""

    def __init__(self, app: IApplication, hasher: IHashManager) -> None:
        """
        Initialise the provider from the authentication configuration.

        Parameters
        ----------
        app : orionis.IApplication
            Application exposing the ``auth.identity`` configuration.
        hasher : orionis.hashing.contracts.IHashManager
            Hashing service used to verify submitted passwords.

        Returns
        -------
        None
            No return value.
        """
        self.__model_path: str = app.config("auth.identity.model") or _DEFAULT_MODEL
        """Import path of the configured authenticatable model."""
        self.__username_field: str = (
            app.config("auth.identity.username") or _DEFAULT_USERNAME
        )
        """Model field used to locate an identity by username."""
        self.__hasher = hasher
        """Hashing service used to verify submitted passwords."""
        self.__model: type[_orm.Model] | None = None
        """Cached concrete identity model, resolved on the first lookup."""

    def model(self) -> type[_orm.Model]:
        """
        Return the model class backing the authenticated identity.

        Returns
        -------
        type[orionis.orm.Model]
            Model class resolved from the configured dotted path.

        Raises
        ------
        orionis.auth.IdentityProviderException
            When the path cannot be imported or the resolved class is not a
            concrete Orionis model implementing
            :class:`orionis.auth.contracts.IAuthenticatable`.
        """
        resolved = self.__model
        if resolved is not None:
            return resolved

        module_path, _, class_name = self.__model_path.rpartition(".")
        try:
            module = importlib.import_module(module_path)
            resolved = getattr(module, class_name)
        except (ImportError, AttributeError, ValueError) as exc:
            error_msg = (  # NOSONAR(S1110) - Preserve multiline grouping.
                f"Unable to import the authenticatable model '{self.__model_path}'."
            )
            raise IdentityProviderException(error_msg) from exc

        if (
            not isinstance(resolved, type)
            or not issubclass(resolved, _orm.Model)
            or resolved.__meta__ is None
            or not issubclass(resolved, IAuthenticatable)
        ):
            error_msg = (
                f"The authenticatable model '{self.__model_path}' must "
                f"be a concrete Orionis Model implementing IAuthenticatable."
            )
            raise IdentityProviderException(error_msg)

        self.__model = resolved
        return resolved

    async def retrieveById(
        self,
        identifier: object,
        *,
        manager: IConnectionManager | None = None,
    ) -> IAuthenticatable | None:
        """
        Retrieve a model by its primary key on the selected connection.

        Parameters
        ----------
        identifier : object
            Value previously returned by ``getAuthIdentifier()``.
        manager : orionis.database.contracts.IConnectionManager or None, optional
            Manager owning the caller's credential transaction on the model
            connection. By default, use the application's ORM resolver.

        Returns
        -------
        orionis.auth.contracts.IAuthenticatable | None
            Matching identity, or ``None`` when the key is invalid or no row matches.
        """
        if identifier is None:
            return None

        model = self.model()
        primary_key = model.__meta__.primary_key
        identifier = self.__normalizeIdentifier(identifier)
        if identifier is None:
            return None
        query = model.query()
        if manager is not None:
            query._bindConnectionManager(
                manager,
                connection=manager.connection(model.connection),
            )
        return await query.where(primary_key, identifier).first()

    def __normalizeIdentifier(self, identifier: object) -> object | None:
        """
        Restore a stored scalar key to the model column's native type.

        Parameters
        ----------
        identifier : object
            Value obtained from a session or a token owner column.

        Returns
        -------
        object | None
            Native integer, UUID or string, or None for an invalid key.
        """
        if (
            not isinstance(identifier, (int, str, UUID))
            or isinstance(identifier, bool)
            or (
                isinstance(identifier, int)
                and int.bit_length(identifier) > _MAX_IDENTIFIER_LENGTH * 4
            )
            or not str(identifier)
            or len(str(identifier)) > _MAX_IDENTIFIER_LENGTH
        ):
            return None
        metadata = self.model().__meta__
        column = metadata.columns[metadata.primary_key]
        try:
            if column.column_type in _INTEGER_KEY_TYPES:
                return int(identifier)
            if column.column_type is ColumnType.UUID:
                identifier = UUID(str(identifier))
                return identifier if column.as_uuid else str(identifier)
        except ValueError, TypeError:
            return None
        return str(identifier)

    async def retrieveByCredentials(
        self,
        credentials: Mapping[str, object],
    ) -> IAuthenticatable | None:
        """
        Retrieve an identity matching the public credential.

        Parameters
        ----------
        credentials : collections.abc.Mapping[str, object]
            Submitted credentials. Only the configured username field is
            read; the secret is deliberately ignored here.

        Returns
        -------
        orionis.auth.contracts.IAuthenticatable | None
            Matching identity, or ``None`` when no identity matches.
        """
        username = credentials.get(self.__username_field)
        if not isinstance(username, str) or not username:
            return None

        model = self.model()
        return await model.query().where(self.__username_field, username).first()

    async def updateRememberToken(
        self,
        identity: IAuthenticatable,
        expected: str | None,
        token: str | None,
    ) -> bool:
        """
        Compare and replace an identity's remember token atomically.

        Parameters
        ----------
        identity : orionis.auth.contracts.IAuthenticatable
            Identity whose remember token should be updated.
        expected : str | None
            Current token expected in storage, or ``None`` if it is absent.
        token : str | None
            Replacement token, or ``None`` to revoke the current token.

        Returns
        -------
        bool
            True if exactly one eligible identity row was updated; otherwise,
            False.
        """
        model = self.model()
        if "remember_token" not in model.__meta__.columns:
            return False
        query = (
            model.query()
            .where(
                identity.getAuthIdentifierName(),
                identity.getAuthIdentifier(),
            )
            .where(identity.AUTH_PASSWORD, identity.getAuthPassword())
        )
        if expected is None:
            query.whereNull("remember_token")
        else:
            query.where("remember_token", expected)
        if token is not None:
            query.where("active", True)
        return await query.update({"remember_token": token}) == 1

    async def validateCredentials(
        self,
        identity: IAuthenticatable | None,
        credentials: Mapping[str, object],
    ) -> bool:
        """
        Verify the submitted password against the stored hash.

        The hashing module burns its cost on a worker thread, so the event
        loop stays free. Unknown identities still perform password hashing
        work. This reduces account enumeration signals without promising
        exact timing equality across hash algorithms or historical cost
        settings. Backend input errors are treated as invalid credentials.

        Parameters
        ----------
        identity : orionis.auth.contracts.IAuthenticatable | None
            Identity returned by ``retrieveByCredentials()``.
        credentials : collections.abc.Mapping[str, object]
            Submitted credentials.

        Returns
        -------
        bool
            True only when the password matches the stored hash.
        """
        password = credentials.get(_DEFAULT_PASSWORD)
        if (
            not isinstance(password, str)
            or not password
            or len(password) > _MAX_PASSWORD_LENGTH
        ):
            return False

        try:
            stored = identity.getAuthPassword() if identity is not None else ""
            if not stored:
                await self.__hasher.make(password)
                return False
            return await self.__hasher.check(password, stored)
        except ValueError:
            return False
