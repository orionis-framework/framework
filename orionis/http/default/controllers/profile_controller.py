# ruff: noqa: BLE001, TC001
# Keep runtime reflection annotations and intentionally deferred imports.
# Preserve error ownership, cleanup, and non-recursive failure reporting.
"""Handle built-in profile and password-management endpoints."""

from typing import TYPE_CHECKING, cast
from orionis.auth.contracts.identity_provider import IIdentityProvider
from orionis.auth.contracts.manager import IAuthManager
from orionis.hashing.contracts.hash_manager import IHashManager
from orionis.failure.runtime import capture
from orionis.http import HTMLResponse, RedirectResponse, response
from orionis.http.base import BaseController
from orionis.http.default.schemas.change_password import ChangePasswordSchema

if TYPE_CHECKING:
    from orionis.orm import Model


class ProfileController(BaseController):
    """Handle built-in profile and password-management endpoints."""

    async def index(self, auth: IAuthManager) -> HTMLResponse:
        """
        Render the profile page with the authenticated account data.

        Parameters
        ----------
        auth : orionis.auth.contracts.IAuthManager
            Authentication service holding the identity resolved for the
            current request.

        Returns
        -------
        orionis.http.HTMLResponse
            Rendered profile page exposing only public account attributes.
        """
        identity = cast("Model", auth.user())

        # Hand the template a minimal projection of the account.
        return await response.view(
            "profile.index",
            user={
                "name": identity.name,
                "email": identity.email,
            },
        )

    async def changePassword(
        self,
        payload: ChangePasswordSchema,
        auth: IAuthManager,
        identities: IIdentityProvider,
        hashing: IHashManager,
    ) -> RedirectResponse:
        """
        Verify the current secret, save a hash and rotate the active session.

        Credential verification uses the same provider as login. Hashing runs
        off the event loop; submitted passwords are never flashed or logged.
        Only the identity established by authentication middleware is updated.

        Parameters
        ----------
        payload : orionis.http.default.schemas.change_password.ChangePasswordSchema
            Validated payload; invalid submissions never reach this method.
        auth : orionis.auth.contracts.IAuthManager
            Authentication service owning the identity of the current request.
        identities : orionis.auth.contracts.IIdentityProvider
            Identity provider used to verify the submitted current password.
        hashing : orionis.hashing.contracts.IHashManager
            Hash manager used to derive the stored password hash.

        Returns
        -------
        orionis.http.RedirectResponse
            Redirect back to the profile page, carrying either a field error
            or a success message.
        """
        # Every outcome of this action returns to the same page.
        redirect_to: str = "/profile"

        # Update only the identity established by the authentication layer.
        identity = auth.user()

        # Verify the current password off the event loop, as login does.
        valid: bool = await identities.validateCredentials(
            identity=identity,
            credentials={"password": payload.current_password},
        )

        # Reject the change without disclosing anything about the stored hash.
        if not valid or identity is None:
            return response.redirect(redirect_to).withErrors(
                {
                    "current_password": "The current password is incorrect.",
                },
            )

        # Hash off the event loop and persist the new credential.
        user = cast("Model", identity)
        try:
            user.password = await hashing.make(payload.password)
            user.remember_token = None
            saved: bool = await user.save()
        except Exception as error:
            # Never send ORM parameters, password hashes or backend errors back.
            await capture(error, flow="http", phase="password.update")
            saved = False

        # Report a generic failure when the new hash could not be stored.
        if not saved:
            return response.redirect(redirect_to).withErrors(
                {
                    "password": "The password could not be updated. Please try again.",
                },
            )

        # The session guard rotates both the session identifier and CSRF token.
        await auth.login(identity)

        # Confirm the change with a flash message on the profile page.
        return response.redirect(redirect_to).withFlash(
            "success",
            "Your password has been updated.",
        )
