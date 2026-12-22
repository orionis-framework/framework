"""Represent the main configuration for Orionis Framework startup."""

from __future__ import annotations
from dataclasses import dataclass, field
from orionis.foundation.config.app.entities.app import App
from orionis.foundation.config.auth.entities.auth import Auth
from orionis.foundation.config.cache.entities.cache import Cache
from orionis.foundation.config.database.entities.database import Database
from orionis.foundation.config.filesystems.entitites.filesystems import Filesystems
from orionis.foundation.config.hashing.entities.hashing import Hashing
from orionis.foundation.config.http.entitites.http import HTTP
from orionis.foundation.config.http_client.entities.http_client import HttpClientConfig
from orionis.foundation.config.inertia.entities.inertia import InertiaConfig
from orionis.foundation.config.logging.entities.logging import Logging
from orionis.foundation.config.mail.entities.mail import Mail
from orionis.foundation.config.mcp.entities.mcp import McpConfig
from orionis.foundation.config.openapi.entities.openapi import OpenAPIConfig
from orionis.foundation.config.queue.entities.queue import Queue
from orionis.foundation.config.realtime.entities.realtime import RealtimeConfig
from orionis.foundation.config.scheduler.entities.scheduler import Scheduler
from orionis.foundation.config.session.entities.session import Session
from orionis.foundation.config.testing.entities.testing import Testing
from orionis.foundation.config.view.entities.view import View
from orionis.foundation.config.vite.entities.vite import ViteConfig
from orionis.support.entities.base import BaseEntity

# Dispatch table: maps each field name to its expected concrete type.
_SECTION_MAP: tuple[tuple[str, type], ...] = (
    ("app", App),
    ("auth", Auth),
    ("cache", Cache),
    ("database", Database),
    ("filesystems", Filesystems),
    ("http", HTTP),
    ("http_client", HttpClientConfig),
    ("inertia", InertiaConfig),
    ("logging", Logging),
    ("mail", Mail),
    ("mcp", McpConfig),
    ("openapi", OpenAPIConfig),
    ("queue", Queue),
    ("realtime", RealtimeConfig),
    ("session", Session),
    ("hashing", Hashing),
    ("scheduler", Scheduler),
    ("view", View),
    ("vite", ViteConfig),
    ("testing", Testing),
)
"""Dispatch table: maps each field name to its expected concrete type."""


@dataclass(frozen=True, kw_only=True, init=False)
class Configuration(BaseEntity):
    """
    Represent the main configuration for Orionis Framework startup.

    Attributes
    ----------
    app : orionis.foundation.config.app.App | dict, optional
        Application configuration settings.
    auth : orionis.foundation.config.auth.Auth | dict, optional
        Authentication configuration settings.
    cache : orionis.foundation.config.cache.Cache | dict, optional
        Cache configuration settings.
    database : orionis.foundation.config.database.Database | dict, optional
        Database configuration settings.
    filesystems : orionis.foundation.config.filesystems.Filesystems | dict, optional
        Filesystem configuration settings.
    logging : orionis.foundation.config.logging.Logging | dict, optional
        Logging configuration settings.
    mail : orionis.foundation.config.mail.Mail | dict, optional
        Mail configuration settings.
    hashing : orionis.foundation.config.hashing.Hashing | dict, optional
        Password hashing configuration settings.
    scheduler : orionis.foundation.config.scheduler.Scheduler | dict, optional
        Scheduled task configuration settings.
    view : orionis.foundation.config.view.View | dict, optional
        Template rendering configuration settings.
    vite : orionis.foundation.config.vite.ViteConfig | dict, optional
        Browser build paths and private development marker settings.
    http : orionis.foundation.config.http.HTTP | dict, optional
        HTTP configuration settings.
    http_client : HttpClientConfig | dict, optional
        Outbound HTTP destination policy, connection pools and operation limits.
    inertia : orionis.foundation.config.inertia.InertiaConfig | dict, optional
        Native page assets, rendering and browser options.
    openapi : orionis.foundation.config.openapi.OpenAPIConfig | dict, optional
        OpenAPI specification revision and public API information.
    queue : orionis.foundation.config.queue.Queue | dict, optional
        Queue configuration settings.
    realtime : orionis.realtime.config.RealtimeConfig | dict, optional
        Realtime invocation, message and broadcast limits.
    session : orionis.foundation.config.session.Session | dict, optional
        Session configuration settings.
    testing : orionis.foundation.config.testing.Testing | dict, optional
        Testing configuration settings.
    mcp : orionis.mcp.config.McpConfig | dict, optional
        MCP protocol limits and trusted browser origins.

    Returns
    -------
    None
        This class does not return a value upon instantiation.

    Raises
    ------
    TypeError
        If any configuration section is initialized with an invalid type.
    """

    app: App | dict = field(
        default_factory=App,
        metadata={
            "description": "Application configuration settings.",
            "default": lambda: App().toDict(),
        },
    )

    mcp: McpConfig | dict = field(
        default_factory=McpConfig,
        metadata={
            "description": "MCP protocol limits and trusted browser origins.",
            "default": lambda: McpConfig().toDict(),
        },
    )

    auth: Auth | dict = field(
        default_factory=Auth,
        metadata={
            "description": "Authentication configuration settings.",
            "default": lambda: Auth().toDict(),
        },
    )

    cache: Cache | dict = field(
        default_factory=Cache,
        metadata={
            "description": "Cache configuration settings.",
            "default": lambda: Cache().toDict(),
        },
    )

    database: Database | dict = field(
        default_factory=Database,
        metadata={
            "description": "Database configuration settings.",
            "default": lambda: Database().toDict(),
        },
    )

    filesystems: Filesystems | dict = field(
        default_factory=Filesystems,
        metadata={
            "description": "Filesystem configuration settings.",
            "default": lambda: Filesystems().toDict(),
        },
    )

    http: HTTP | dict = field(
        default_factory=HTTP,
        metadata={
            "description": "HTTP configuration settings.",
            "default": lambda: HTTP().toDict(),
        },
    )

    http_client: HttpClientConfig | dict = field(
        default_factory=HttpClientConfig,
        metadata={
            "description": "Outbound HTTP integrations and resource limits.",
            "default": lambda: HttpClientConfig().toDict(),
        },
    )

    inertia: InertiaConfig | dict = field(
        default_factory=InertiaConfig,
        metadata={
            "description": "Native Inertia page configuration.",
            "default": lambda: InertiaConfig().toDict(),
        },
    )

    logging: Logging | dict = field(
        default_factory=Logging,
        metadata={
            "description": "Logging configuration settings.",
            "default": lambda: Logging().toDict(),
        },
    )

    mail: Mail | dict = field(
        default_factory=Mail,
        metadata={
            "description": "Mail configuration settings.",
            "default": lambda: Mail().toDict(),
        },
    )

    openapi: OpenAPIConfig | dict = field(
        default_factory=OpenAPIConfig,
        metadata={
            "description": "OpenAPI specification and public API information.",
            "default": lambda: OpenAPIConfig().toDict(),
        },
    )

    queue: Queue | dict = field(
        default_factory=Queue,
        metadata={
            "description": "Queue configuration settings.",
            "default": lambda: Queue().toDict(),
        },
    )

    realtime: RealtimeConfig | dict = field(
        default_factory=RealtimeConfig,
        metadata={
            "description": "Realtime configuration settings.",
            "default": lambda: RealtimeConfig().toDict(),
        },
    )

    session: Session | dict = field(
        default_factory=Session,
        metadata={
            "description": "Session configuration settings.",
            "default": lambda: Session().toDict(),
        },
    )

    testing: Testing | dict = field(
        default_factory=Testing,
        metadata={
            "description": "Testing configuration settings.",
            "default": lambda: Testing().toDict(),
        },
    )

    hashing: Hashing | dict = field(
        default_factory=Hashing,
        metadata={
            "description": "Password hashing configuration settings.",
            "default": lambda: Hashing().toDict(),
        },
    )

    scheduler: Scheduler | dict = field(
        default_factory=Scheduler,
        metadata={
            "description": "Scheduled task configuration settings.",
            "default": lambda: Scheduler().toDict(),
        },
    )

    view: View | dict = field(
        default_factory=View,
        metadata={
            "description": "Template rendering configuration settings.",
            "default": lambda: View().toDict(),
        },
    )

    vite: ViteConfig | dict = field(
        default_factory=ViteConfig,
        metadata={
            "description": "Vite build paths and private development settings.",
            "default": lambda: ViteConfig().toDict(),
        },
    )

    def __post_init__(self) -> None:
        """
        Validate and convert configuration attributes to their entity types.

        Returns
        -------
        None
            This method does not return a value.
        """
        # Call parent post-init for base validation
        super().__post_init__()

        # Single dispatch to validate and convert each section attribute
        for _attr, _cls in _SECTION_MAP:
            _val = getattr(self, _attr)
            if isinstance(_val, dict):
                object.__setattr__(self, _attr, _cls(**_val))
            elif not isinstance(_val, _cls):
                error_msg = (
                    f"Invalid type for '{_attr}': expected {_cls.__name__} or dict, "
                    f"got {type(_val).__name__}"
                )
                raise TypeError(error_msg)
