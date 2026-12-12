# ruff: noqa: TC001
# Keep runtime annotations, guarded exits, and framework integration explicit.
"""Describe the identity and credential restrictions resolved by a guard."""

from dataclasses import dataclass
from orionis.auth.contracts.authenticatable import IAuthenticatable


@dataclass(frozen=True, slots=True, kw_only=True)
class GuardResult:
    """
    Carry the verified identity, guard name and credential restrictions.

    Attributes
    ----------
    identity : orionis.auth.contracts.IAuthenticatable
        Identity resolved from the presented credential.
    guard : str
        Name of the guard that resolved the identity.
    abilities : frozenset[str] | None
        Abilities restricting the presented credential, or ``None`` when
        the credential keeps the full authorization of the identity.
    credential_id : object | None
        Guard-specific credential identifier, such as a PAT row ID or JWT ``jti``.
    """

    identity: IAuthenticatable
    guard: str
    abilities: frozenset[str] | None = None
    credential_id: object | None = None
