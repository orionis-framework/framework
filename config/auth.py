from __future__ import annotations
from dataclasses import dataclass, field
from orionis.environment import Env
from orionis.foundation.config.auth import (
    Auth,
    Guards,
    Identity,
    Jwt,
    PasswordReset,
    RememberAuth,
    SessionAuth,
    Tokens,
)


@dataclass(frozen=True, kw_only=True)
class BootstrapAppAuth(Auth):
    """Set application defaults for session, personal access token and JWT guards."""

    # ----------------------------------------------------------------------------------
    # default : Guards | str, optional
    # --- Guard applied when a middleware or a facade call does not name one.
    # --- Defaults to the value of the 'AUTH_GUARD' environment variable or
    # --- Guards.SESSION.
    # ----------------------------------------------------------------------------------
    default: Guards | str = field(
        default_factory=lambda: Env.get("AUTH_GUARD", Guards.SESSION),
    )

    # ----------------------------------------------------------------------------------
    # api_guard : Guards | str, optional
    # --- Bearer guard for API routes. Individual routes may select their own guard.
    # ----------------------------------------------------------------------------------
    api_guard: Guards | str = field(
        default_factory=lambda: Env.get("AUTH_API_GUARD", Guards.TOKEN),
    )

    # ----------------------------------------------------------------------------------
    # identity : Identity | dict, optional
    # --- Model backing the authenticated identity, plus the attributes used to look it
    # --- up and to verify the submitted password. Defaults to the value of the
    # --- 'AUTH_MODEL' environment variable or 'app.models.user.User'.
    # ----------------------------------------------------------------------------------
    identity: Identity | dict = field(
        default_factory=lambda: Identity(
            model=Env.get("AUTH_MODEL", "app.models.user.User"),
            username=Env.get("AUTH_USERNAME", "email"),
        ),
    )

    # ----------------------------------------------------------------------------------
    # session : SessionAuth | dict, optional
    # --- Session guard used by the web routes. Defaults to the values of the
    # --- 'AUTH_REDIRECT_TO' and 'AUTH_HOME' environment variables or '/login' and
    # --- '/home'.
    # ----------------------------------------------------------------------------------
    session: SessionAuth | dict = field(
        default_factory=lambda: SessionAuth(
            key=Env.get("AUTH_SESSION_KEY", "_auth_identifier"),
            redirect_to=Env.get("AUTH_REDIRECT_TO", "/login"),
            home=Env.get("AUTH_HOME", "/home"),
        ),
    )

    # ----------------------------------------------------------------------------------
    # tokens : Tokens | dict, optional
    # --- Personal access token guard used by the API routes. Defaults to the value of
    # --- the 'AUTH_TOKEN_EXPIRATION' environment variable or None.
    # ----------------------------------------------------------------------------------
    tokens: Tokens | dict = field(
        default_factory=lambda: Tokens(
            table=Env.get("AUTH_TOKEN_TABLE", "personal_access_tokens"),
            expiration=Env.get("AUTH_TOKEN_EXPIRATION", None),
            secret_bytes=Env.get("AUTH_TOKEN_SECRET_BYTES", 40),
        ),
    )

    # ----------------------------------------------------------------------------------
    # jwt : Jwt | dict, optional
    # --- Reads AUTH_JWT_* for each omitted setting. To enable, configure the trusted
    # --- issuer, audience, client and public PEM paths. Issuers need a private key.
    # ----------------------------------------------------------------------------------
    jwt: Jwt | dict = field(
        default_factory=lambda: Jwt(
            enabled=Env.get("AUTH_JWT_ENABLED", False),
            issuer=Env.get("AUTH_JWT_ISSUER", ""),
            audience=Env.get("AUTH_JWT_AUDIENCE", ""),
            client_id=Env.get("AUTH_JWT_CLIENT_ID", ""),
            algorithm=Env.get("AUTH_JWT_ALGORITHM", "PS256"),
            public_keys=Env.get("AUTH_JWT_PUBLIC_KEYS", {}),
            private_key=Env.get("AUTH_JWT_PRIVATE_KEY", None),
            active_kid=Env.get("AUTH_JWT_ACTIVE_KID", None),
            access_ttl=Env.get("AUTH_JWT_ACCESS_TTL", 300),
            leeway=Env.get("AUTH_JWT_LEEWAY", 30),
            refresh_ttl=Env.get("AUTH_JWT_REFRESH_TTL", 2592000),
            refresh_idle_ttl=Env.get("AUTH_JWT_REFRESH_IDLE_TTL", 604800),
            allowed_scopes=Env.get("AUTH_JWT_ALLOWED_SCOPES", ()),
            connection=Env.get("AUTH_JWT_CONNECTION", None),
            families_table=Env.get("AUTH_JWT_FAMILIES_TABLE", "jwt_refresh_families"),
            refresh_table=Env.get("AUTH_JWT_REFRESH_TABLE", "jwt_refresh_tokens"),
        ),
    )

    # ----------------------------------------------------------------------------------
    # passwords : PasswordReset | dict, optional
    # --- Link lifetime in minutes, resend delay in seconds and token table.
    # --- The reset link origin comes from request.baseUrl.
    # ----------------------------------------------------------------------------------
    passwords: PasswordReset | dict = field(
        default_factory=lambda: PasswordReset(
            expiration=Env.get("AUTH_PASSWORD_RESET_EXPIRATION", 60),
            throttle=Env.get("AUTH_PASSWORD_RESET_THROTTLE", 60),
            table=Env.get("AUTH_PASSWORD_RESET_TABLE", "password_reset_tokens"),
        ),
    )

    # ----------------------------------------------------------------------------------
    # remember : RememberAuth | dict, optional
    # --- Persistent login is opt-in at login and uses an HttpOnly, host-only cookie.
    # --- Defaults to the values of the 'AUTH_REMEMBER_LIFETIME' and
    # --- 'AUTH_REMEMBER_SECURE' environment variables or 43200 and True.
    # ----------------------------------------------------------------------------------
    remember: RememberAuth | dict = field(
        default_factory=lambda: RememberAuth(
            cookie=Env.get("AUTH_REMEMBER_COOKIE", "orionis_remember"),
            lifetime=Env.get("AUTH_REMEMBER_LIFETIME", 43200),
            secure=Env.get("AUTH_REMEMBER_SECURE", True),
        ),
    )
