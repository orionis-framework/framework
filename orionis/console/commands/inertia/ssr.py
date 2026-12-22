"""Expose foreground renderer supervision through Reactor."""

from orionis.console.base.command import BaseCommand
from orionis.foundation.contracts.application import IApplication  # noqa: TC001


class _RendererCommand(BaseCommand):
    """Restrict local renderer operations to applications with Inertia routes."""

    timestamps = False
    """Let the renderer write its own startup output."""

    async def handle(self, app: IApplication) -> int:
        """
        Run the selected operation against this application's local supervisor.

        Parameters
        ----------
        app : orionis.IApplication
            Application that owns the Inertia routes and runtime storage.

        Returns
        -------
        int
            Zero on success, one for inactivity or a setup error, or the
            renderer's exit code if it exits unexpectedly.
        """
        if not app.routePages:
            self.error("Register Inertia routes before managing SSR.", timestamp=False)
            return 1

        from orionis.console.commands.inertia.renderer import manage  # noqa: PLC0415

        try:
            code, message = await manage(app, self.signature)
        except (OSError, ValueError) as error:
            self.error(f"Cannot manage Inertia SSR. {error}", timestamp=False)
            return 1
        if code:
            self.error(message, timestamp=False)
        else:
            self.info(message, timestamp=False)
        return code


class InertiaStartSsrCommand(_RendererCommand):
    """Run the application's Node renderer in the foreground."""

    signature = "inertia:start-ssr"
    """Start a single supervised renderer."""
    description = "Run the local Inertia SSR renderer in the foreground."
    """Describe the foreground process in the command list."""


class InertiaStopSsrCommand(_RendererCommand):
    """Request shutdown of the application's managed renderer."""

    signature = "inertia:stop-ssr"
    """Stop the supervised renderer."""
    description = "Stop the local Inertia SSR renderer started by Orionis."
    """Describe the stop request in the command list."""


class InertiaStatusCommand(_RendererCommand):
    """Check whether the application's renderer supervisor is running."""

    signature = "inertia:status"
    """Report local supervisor activity."""
    description = "Check whether Orionis is supervising a local Inertia renderer."
    """Describe the supervisor check in the command list."""
