# Permissions, roles and resource policies

A permission names a capability such as `posts.publish`. A role groups
permissions and can be assigned to an identity. A policy decides whether an
identity may perform an operation on a resource class or instance. Use a
permission to gate a capability and a policy when the decision also depends
on the resource.

## Prepare and populate authorization storage

Run `orionis auth:migrate` in the application to prepare Auth
storage. The command uses the default SQL connection and requires
enforced unique constraints. It creates or reuses five authorization tables,
along with the configured token and password reset tables. Existing tables are
kept as-is. Prepare the identity schema before assigning privileges to its
records. Populate data separately in an application seeder or trusted
administration operation. [Migrations and seeders](../../../database/docs/en/migrations-and-seeders.md#prepare-framework-storage-tables) · [Auth configuration](configuration.md)

| Table | What it stores |
| --- | --- |
| `permissions`, `roles` | Named permissions and roles, each with a unique name. |
| `model_has_permissions`, `model_has_roles` | Direct grants and role memberships, keyed by owner type and owner ID. |
| `role_has_permissions` | Permission grants to roles. |

The framework tests include an example administrator seeder. Define
your own seeder and provisioning rules for deployed administrators. A name
like `admin` or `full_access` has the meaning assigned by application checks
and policies. [Example seeder](../../../../tests/database/fixtures/seeders/s0000000001_create_admin_authorization.py)

### `PermissionRegistrar`

Import the registrar from `orionis.auth.authorization.registrar` and resolve
it through the container, which supplies `IQueryBuilder`. This example assumes
the auth tables exist and the caller supplies a trusted, persisted owner.

```python
from orionis.auth.authorization.registrar import PermissionRegistrar
from orionis.auth.contracts import IAuthorizable


async def make_editor(registrar: PermissionRegistrar, user: IAuthorizable) -> None:
    await registrar.grantToRole("editor", "posts.publish")
    await registrar.assignRole(user, "editor")
```

All eight registrar methods are asynchronous.

| Method | Result and effect |
| --- | --- |
| `createPermission(name: str) -> object` | Create a permission or return the existing row ID. |
| `createRole(name: str) -> object` | Create a role or return the existing row ID. |
| `givePermissionTo(authorizable: IAuthorizable, *permissions: str) -> None` | Grant direct permissions. Create missing permission names. |
| `revokePermissionFrom(authorizable: IAuthorizable, *permissions: str) -> None` | Detach direct permissions. Ignore unknown names. |
| `assignRole(authorizable: IAuthorizable, *roles: str) -> None` | Assign roles. Create missing role names. |
| `removeRole(authorizable: IAuthorizable, *roles: str) -> None` | Detach roles from this identity. Ignore unknown names. |
| `grantToRole(role: str, *permissions: str) -> None` | Link permissions to a role, creating missing rows. |
| `revokeFromRole(role: str, *permissions: str) -> None` | Detach permissions from a role. Ignore unknown names. |

New role and permission names must be non-empty strings of at most 255
characters with no surrounding whitespace. The `Authorizable` mixin from
`orionis.auth` implements `IAuthorizable`. Its `getAuthorizableId() -> object`
uses the ORM primary key or falls back to `id`. Its
`getAuthorizableType() -> str` uses `AUTHORIZABLE_TYPE`. With its default
value of `None`, the method derives the type from the qualified class path.
Choose a stable value before granting capabilities if
the class may move. Changes to the stored type require migrating existing
assignments. The owner type must be a non-empty string of at most 255
characters. IDs may be integers, strings or `uuid.UUID` values whose text is
non-empty and at most 255 characters. Invalid names and owner keys raise
`AuthException` during grant operations. Boolean IDs are invalid.

New rows in `permissions` and `roles` receive matching `created_at` and
`updated_at` values from the application's `DateTime` clock, using
`app.timezone`. This also applies to names created implicitly by
`grantToRole`, `assignRole` and `givePermissionTo`. Reusing a role or permission
does not change its timestamps or backfill existing `NULL` values. The three
association tables do not define timestamp columns.

Unique keys make repeated creation and attachment converge on the same row.
Each attempted insert has its own transaction or savepoint. When a failed
write can be confirmed as a duplicate, the operation succeeds. If the
confirmation query fails, the registrar reports that error through the
failure runtime and propagates the original `QueryException`. If several
grants must succeed as one unit, put them in a caller-owned transaction.
[Database transactions](../../../database/docs/en/transactions.md)

## Check authorization in a request

The default `IPermissionRepository.loadFor(authorizable)` reads roles, direct
permissions and permissions inherited from roles in one SQL `UNION` query.
It returns `(permissions, roles)` as two `frozenset[str]` values. Invalid
owner keys yield empty sets. The request's authentication context loads the
snapshot lazily and coordinates concurrent readers. An already-loaded
snapshot stays stable for that context, including after a write through the
registrar. The context returns an empty snapshot for guests, missing
repositories and closed or replaced contexts. `AuthProvider` binds
`IPermissionRepository` and `IAuthorizer` as shared services. The identity and
snapshot live in the request context. `IAuthorizer` takes that context as
the first argument of its evaluation methods. Replace the contracts before
dependent services resolve.

Use `from orionis.support.facades import Auth` in a booted application or
inject `IAuthManager` for the same request-aware methods.

| Method | Result |
| --- | --- |
| `await Auth.authorization() -> IAuthorizationSnapshot` | Get the current context's snapshot. |
| `await Auth.can(permission: str) -> bool` | Check a named permission. |
| `await Auth.cannot(permission: str) -> bool` | Negate `can`. |
| `await Auth.canAny(permissions: Iterable[str]) -> bool` | Check at least one permission. An empty iterable returns `False`. |
| `await Auth.canAll(permissions: Iterable[str]) -> bool` | Check every permission. For an authenticated context, an empty iterable returns `True`. Supply a non-empty collection for a capability requirement. |
| `await Auth.hasRole(role: str) -> bool` | Report identity membership. |
| `await Auth.authorize(permission: str) -> None` | Require the permission. Guests raise `AuthenticationException`. Denied identities raise `AuthorizationException`. |

The `can`, `canAny`, `canAll` and `hasRole` predicates return `False` for
guests. `AuthorizationSnapshot(permissions, roles, abilities=None)` accepts
iterables of strings and copies them to read-only sets. `permissions`
reports what the identity owns before credential restrictions. `can(permission)` requires
membership in that set and, if `abilities` is present, in the credential's
set. `abilities=None` keeps all identity permissions. An empty collection
denies all permission checks. `hasRole` reports the identity's roles even
when the credential is restricted.

```python
from orionis.auth import AuthorizationSnapshot

snapshot = AuthorizationSnapshot(
    permissions={"posts.read", "posts.publish"},
    roles={"editor"},
    abilities={"posts.read"},
)
assert snapshot.can("posts.read")
assert not snapshot.can("posts.publish")
assert snapshot.hasRole("editor")
```

### Protect an HTTP route

Import these classes from `orionis.auth.middleware` and attach a named
subclass with `.middleware(CanPublish)` in a registered route file. The
default HTTP kernel resolves the web session or API token before route
middleware runs. The authorization classes use that context.

```python
from orionis.auth.middleware import RequirePermissionMiddleware


class CanPublish(RequirePermissionMiddleware):
    permissions = ("posts.publish",)
```

| Middleware | Class attributes |
| --- | --- |
| `RequirePermissionMiddleware` | Set a non-empty `permissions` tuple. `requires_all=True` by default. Use `False` to require any permission. |
| `RequireRoleMiddleware` | Set a non-empty `roles` tuple. `requires_all=False` by default. A credential with an abilities set is denied here. Use a permission or policy gate for restricted credentials. |
| `RequirePolicyMiddleware` | Set `ability` and the `resource` class. The defaults are `""` and `None`. Use it for class-level abilities. |

Incomplete declarations raise `AuthConfigurationException`. A guest raises
`AuthenticationException` and a denied identity raises
`AuthorizationException`. The standard HTTP failure handler maps those last
two errors to 401 and 403, respectively. A policy lookup error can also
propagate. Use `AuthenticateSessionMiddleware` before these gates if a browser
route needs the configured login redirect. [Identity and session login](identity-and-session.md)

## Define a resource policy

Register a policy class per resource type during application boot. The
example provider resolves `IAuthorizer` from the container. Add
`ArticleAuthorization` to the application's provider list and call
`require_update` from a request handler after loading the article and before
modifying it.

```python
from dataclasses import dataclass

from orionis.auth import Policy
from orionis.auth.contracts import IAuthenticatable, IAuthorizer
from orionis.container.providers.service_provider import ServiceProvider
from orionis.support.facades import Auth


@dataclass
class Article:
    owner_id: int


class ArticlePolicy(Policy):
    def update(self, identity: IAuthenticatable, article: Article) -> bool:
        return identity.getAuthIdentifier() == article.owner_id


class ArticleAuthorization(ServiceProvider):
    async def boot(self) -> None:
        authorizer = await self.app.make(IAuthorizer)
        authorizer.registerPolicy(Article, ArticlePolicy)


async def require_update(article: Article) -> None:
    await Auth.authorizeResource("update", article)
```

| Method | Result |
| --- | --- |
| `Auth.registerPolicy(resource: type, policy: type[IPolicy]) -> None` | Synchronous after the facade is pinned during boot. Both arguments must be classes and the policy must implement `IPolicy`, or registration raises `TypeError`. A new registration for the same resource replaces the old one. |
| `await Auth.allows(ability: str, resource: object) -> bool` | Evaluate the policy against a resource instance or class. |
| `await Auth.denies(ability: str, resource: object) -> bool` | Negate `allows`. Policy lookup errors still propagate. |
| `await Auth.authorizeResource(ability: str, resource: object) -> None` | Require the policy to allow the operation, with the same guest and denial exceptions as `authorize`. |

The registry resolves the most specific registered resource class along the
method resolution order. It caches matches and misses with weak resource
keys, and explicit registrations retain their classes. Registration clears
the lookup cache. Each evaluation builds a fresh policy in the caller's
container scope, where it can receive constructor dependencies.

The evaluator first requires an identity, a public ability name and, for a
restricted credential, the exact ability in the credential's set. These
checks precede policy lookup and the hook. `before(identity, ability)` is
asynchronous and returns `True` to allow, `False` to deny, or `None` to call
the ability method with `(identity, resource)`. The method may be synchronous
or asynchronous and must return `True` to grant access. An identity change
during evaluation invalidates an otherwise positive decision.
`PolicyNotFoundException` reports an absent policy or an absent callable
ability when evaluation reaches that lookup. For a class-level check such as
`create`, pass the class or configure `RequirePolicyMiddleware` with the class.

[English index](README.md) · [Token abilities](personal-access-tokens.md) · [Registrar](../../authorization/registrar.py) · [Authorizer](../../authorization/authorizer.py) · [Snapshot tests](../../../../tests/auth/test_snapshot.py) · [Permissions tests](../../../../tests/auth/test_permissions.py) · [Policy tests](../../../../tests/auth/test_authorizer.py)
