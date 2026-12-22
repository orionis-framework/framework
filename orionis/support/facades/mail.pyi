# ruff: noqa: PYI021
# Keep public facade methods documented alongside their static signatures.
"""Declare the typed facade for the mail manager."""

from collections.abc import Mapping
from typing import overload
from orionis.container.facades.facade import Facade
from orionis.mail.contracts.manager import IMailManager
from orionis.mail.entities.address import Address
from orionis.mail.entities.attachment import Attachment
from orionis.mail.entities.content import Content
from orionis.mail.entities.result import MailResult
from orionis.mail.mailable import Mailable
from orionis.mail.pending import PendingMail
from orionis.mail.types import MessageCallback, Recipients, TransportFactory

class Mail(Facade):
    """Compose and deliver messages through configured transports."""

    @classmethod
    def getFacadeAccessor(cls) -> type[IMailManager]:
        """Return the container key for the mail manager.

        Returns
        -------
        type[IMailManager]
            The ``IMailManager`` interface registered with the application.
        """

    @classmethod
    async def resolve(cls, *args: object, **kwargs: object) -> IMailManager:
        """Resolve the mail manager from the application container.

        Parameters
        ----------
        *args : object
            Positional arguments passed to the container when resolving the service.
        **kwargs : object
            Named arguments passed to the container when resolving the service.

        Returns
        -------
        IMailManager
            The mail manager bound to the active application.
        """

    @classmethod
    def mailer(cls, name: str) -> PendingMail:
        """Start an independent chain selecting a named mailer.

        Parameters
        ----------
        name : str
            Configuration name, not a transport driver name.

        Returns
        -------
        PendingMail
            A synchronous chain with lazy transport resolution.
        """

    @classmethod
    def fromAddress(
        cls,
        address: str | Address,
        name: str | None = None,
    ) -> PendingMail:
        """Start an independent chain with exactly one sender.

        Parameters
        ----------
        address : str | Address
            From header and transport sender.
        name : str | None, optional
            Optional display name, valid only with a string address.

        Returns
        -------
        PendingMail
            A synchronous chain without I/O.
        """

    @classmethod
    def to(cls, addresses: Recipients, name: str | None = None) -> PendingMail:
        """Start an independent chain with primary recipients.

        Parameters
        ----------
        addresses : Recipients
            Single mailbox or list/tuple of mailboxes.
        name : str | None, optional
            Display name for a single string mailbox only.

        Returns
        -------
        PendingMail
            A synchronous independent chain.
        """

    @classmethod
    def cc(cls, addresses: Recipients, name: str | None = None) -> PendingMail:
        """Start an independent chain with carbon-copy recipients.

        Parameters
        ----------
        addresses : Recipients
            Single mailbox or list/tuple of mailboxes.
        name : str | None, optional
            Display name for a single string mailbox only.

        Returns
        -------
        PendingMail
            A synchronous independent chain.
        """

    @classmethod
    def bcc(cls, addresses: Recipients, name: str | None = None) -> PendingMail:
        """Start an independent chain with hidden recipients.

        Parameters
        ----------
        addresses : Recipients
            Single mailbox or list/tuple of mailboxes.
        name : str | None, optional
            Display name for a single string mailbox only.

        Returns
        -------
        PendingMail
            A synchronous independent chain.
        """

    @classmethod
    def replyTo(cls, addresses: Recipients, name: str | None = None) -> PendingMail:
        """Start an independent chain with reply destinations.

        Parameters
        ----------
        addresses : Recipients
            Single mailbox or list/tuple of mailboxes.
        name : str | None, optional
            Display name for a single string mailbox only.

        Returns
        -------
        PendingMail
            A synchronous independent chain.
        """

    @classmethod
    def subject(cls, value: str) -> PendingMail:
        """Start an independent chain with a literal subject.

        Parameters
        ----------
        value : str
            Subject without control characters.

        Returns
        -------
        PendingMail
            A synchronous independent chain.
        """

    @classmethod
    def attach(cls, attachment: Attachment) -> PendingMail:
        """Start an independent chain with a deferred attachment.

        Parameters
        ----------
        attachment : Attachment
            Storage attachment declaration.

        Returns
        -------
        PendingMail
            A synchronous independent chain.
        """

    @overload
    @classmethod
    async def send(cls, mailable: Mailable | type[Mailable], /) -> MailResult:
        """Send a reusable mail declaration through the configured transport.

        Parameters
        ----------
        mailable : Mailable | type[Mailable]
            Message class or instance defining the complete mail declaration.

        Returns
        -------
        MailResult
            Confirmed acceptance, partial acceptance, or file storage.
        """

    @overload
    @classmethod
    async def send(
        cls,
        view: str,
        /,
        data: Mapping[str, object] | None = None,
        callback: MessageCallback | None = None,
    ) -> MailResult:
        """Render and send an HTML template with optional message customization.

        Parameters
        ----------
        view : str
            HTML template name to render with the supplied data.
        data : Mapping[str, object] | None, optional
            Template variables used to render the HTML view.
        callback : MessageCallback | None, optional
            Synchronous or asynchronous message configurator.

        Returns
        -------
        MailResult
            Confirmed acceptance, partial acceptance, or file storage.
        """

    @overload
    @classmethod
    async def send(
        cls,
        content: Content,
        /,
        *,
        callback: MessageCallback | None = None,
    ) -> MailResult:
        """Send explicit message content with optional customization.

        Parameters
        ----------
        content : Content
            Explicit plain-text or HTML content to deliver.
        callback : MessageCallback | None, optional
            Synchronous or asynchronous message configurator.

        Returns
        -------
        MailResult
            Confirmed acceptance, partial acceptance, or file storage.
        """

    @classmethod
    async def raw(
        cls,
        text: str,
        callback: MessageCallback | None = None,
    ) -> MailResult:
        """Send literal plain text without template interpretation.

        Parameters
        ----------
        text : str
            Literal text, possibly empty.
        callback : MessageCallback | None, optional
            Optional operation-local configurator.

        Returns
        -------
        MailResult
            Transport outcome.
        """

    @classmethod
    async def html(
        cls,
        html: str,
        callback: MessageCallback | None = None,
    ) -> MailResult:
        """Send literal HTML without template interpretation.

        Parameters
        ----------
        html : str
            Literal HTML, possibly empty.
        callback : MessageCallback | None, optional
            Optional operation-local configurator.

        Returns
        -------
        MailResult
            Transport outcome.
        """

    @classmethod
    def extend(cls, driver: str, factory: TransportFactory) -> None:
        """Register a transport factory for a custom mail driver.

        Parameters
        ----------
        driver : str
            Unique transport implementation name.
        factory : TransportFactory
            Callable receiving the application and the normalized configuration and
            returning an IMailTransport or an awaitable of one.

        Returns
        -------
        None
            The transport factory is available for lazy driver resolution.
        """
