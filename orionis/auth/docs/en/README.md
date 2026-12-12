# `orionis.auth` documentation

For a new application, start with configuration and storage. Use the identity
guide to select the guard and add controllers. Add permission or policy checks
to endpoints that require more than an authenticated identity.

| Guide | Use it to |
| --- | --- |
| [Configuration and storage](configuration.md) | Look up defaults, set model and credential options, and prepare framework tables. |
| [Identity and sessions](identity-and-session.md) | Define the identity model, start or end a browser session, and read the request's identity. |
| [Authorization](authorization.md) | Assign permissions and roles, protect routes, register policies, and interpret snapshots. |
| [Personal access tokens](personal-access-tokens.md) | Issue, restrict and revoke bearer credentials, and maintain stored token records. |
| [JWT access and rotating refresh](jwt.md) | Configure opt-in signed access without token lookups and persist single-use refresh families. |
| [Account recovery](account-recovery.md) | Configure remember-me, reset passwords, and integrate the default web routes and email verification. |
| [API reference](api-reference.md) | Look up facade signatures, public imports, injection contracts, and errors. |

The framework requires Python 3.14 or newer. Run facade and repository examples
in a booted Orionis application with the configured ORM model and the storage
required for the operation. Browser flows need web routes with sessions and
CSRF protection. Follow the prerequisites in each example.

[Main index](../README.md) · [Español](../es/README.md) · [Agent index](../llms.txt)

[HTTP](../../../http/docs/en/README.md) · [Sessions](../../../session/docs/en/README.md) · [ORM](../../../orm/docs/en/README.md)
