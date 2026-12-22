"""
Build the registered configuration sections on demand.

The registry also supplies the compatibility exports used by application code.
"""

from dataclasses import asdict
from importlib import import_module
from types import MappingProxyType

_CONFIG_ENTITIES: tuple[tuple[str, str, str], ...] = (
    (
        "app",
        "orionis.foundation.config.app.entities.app",
        "App",
    ),
    (
        "auth",
        "orionis.foundation.config.auth.entities.auth",
        "Auth",
    ),
    (
        "cache",
        "orionis.foundation.config.cache.entities.cache",
        "Cache",
    ),
    (
        "database",
        "orionis.foundation.config.database.entities.database",
        "Database",
    ),
    (
        "filesystems",
        "orionis.foundation.config.filesystems.entitites.filesystems",
        "Filesystems",
    ),
    (
        "hashing",
        "orionis.foundation.config.hashing.entities.hashing",
        "Hashing",
    ),
    (
        "http",
        "orionis.foundation.config.http.entitites.http",
        "HTTP",
    ),
    (
        "http_client",
        "orionis.foundation.config.http_client.entities.http_client",
        "HttpClientConfig",
    ),
    (
        "inertia",
        "orionis.foundation.config.inertia.entities.inertia",
        "InertiaConfig",
    ),
    (
        "logging",
        "orionis.foundation.config.logging.entities.logging",
        "Logging",
    ),
    (
        "mail",
        "orionis.foundation.config.mail.entities.mail",
        "Mail",
    ),
    (
        "mcp",
        "orionis.foundation.config.mcp.entities.mcp",
        "McpConfig",
    ),
    (
        "openapi",
        "orionis.foundation.config.openapi.entities.openapi",
        "OpenAPIConfig",
    ),
    (
        "queue",
        "orionis.foundation.config.queue.entities.queue",
        "Queue",
    ),
    (
        "realtime",
        "orionis.foundation.config.realtime.entities.realtime",
        "RealtimeConfig",
    ),
    (
        "scheduler",
        "orionis.foundation.config.scheduler.entities.scheduler",
        "Scheduler",
    ),
    (
        "session",
        "orionis.foundation.config.session.entities.session",
        "Session",
    ),
    (
        "testing",
        "orionis.foundation.config.testing.entities.testing",
        "Testing",
    ),
    (
        "view",
        "orionis.foundation.config.view.entities.view",
        "View",
    ),
    (
        "vite",
        "orionis.foundation.config.vite.entities.vite",
        "ViteConfig",
    ),
)
"""
Map built-in section names to their lazily imported configuration entities.
"""

CORE_CONFIG_SECTIONS = frozenset(key for key, _, _ in _CONFIG_ENTITIES)
"""
List the built-in sections required in a reusable bootstrap snapshot.
"""


def get_core_config_mapping(
    overrides: dict[str, dict[str, object]] | None = None,
) -> MappingProxyType:
    """
    Build and validate built-in sections from defaults and effective overrides.

    Parameters
    ----------
    overrides : dict[str, dict[str, object]] or None, optional
        Shallow section overrides merged from programmatic and discovered settings.
        Unknown application sections pass through unchanged.

    Returns
    -------
    types.MappingProxyType
        Read-only outer mapping containing newly created nested configuration
        dictionaries. Entity modules are imported on the first call.
    """
    settings = overrides or {}
    sections = {}
    for key, module, name in _CONFIG_ENTITIES:
        entity = getattr(import_module(module), name)
        if key in settings:
            sections[key] = entity(**settings[key]).toDict()
        else:
            sections[key] = asdict(entity())
    for key, value in settings.items():
        sections.setdefault(key, value)
    return MappingProxyType(sections)


def __getattr__(name: str) -> object:
    """
    Build and cache the compatibility configuration export on first access.

    Parameters
    ----------
    name : str
        Attribute requested from this module.

    Returns
    -------
    object
        Core configuration defaults or an exported entity class.

    Raises
    ------
    AttributeError
        If the attribute is not one of the declared exports.
    """
    if name == "CORE_CONFIG":
        value = get_core_config_mapping()
    else:
        for _, module, attribute in _CONFIG_ENTITIES:
            if name == attribute:
                value = getattr(import_module(module), attribute)
                break
        else:
            message = f"module {__name__!r} has no attribute {name!r}"
            raise AttributeError(message)
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    """
    List loaded attributes and configuration exports.

    Returns
    -------
    list[str]
        Sorted names including the deferred configuration defaults.
    """
    return sorted(
        globals().keys() | {"CORE_CONFIG"} | {name for _, _, name in _CONFIG_ENTITIES},
    )
