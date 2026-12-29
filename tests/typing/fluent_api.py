"""Check the inferred types of public fluent APIs and resolved services."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path
    from typing import assert_type
    from orionis import Application as BootstrapApplication
    from orionis import IApplication
    from orionis.aio import Loop
    from orionis.auth import JwtTokenPair
    from orionis.auth.contracts import IJwtTokenService
    from orionis.auth.contracts.authenticatable import IAuthenticatable
    from orionis.cache.locks.lock import CacheLock
    from orionis.console.enums.events import TaskEvent
    from orionis.console.fluent.contracts.task import ITask
    from orionis.environment.core.dot_env import DotEnv
    from orionis.hashing.hashers.argon2_hasher import Argon2Hasher
    from orionis.http import Request, Response, response
    from orionis.http.payload.uploaded_file import UploadedFile
    from orionis.http.routes.fluent import FluentRoute
    from orionis.inertia import IInertia
    from orionis.introspection.reflection import Reflection
    from orionis.orm import Model, String
    from orionis.orm.factories.factory import Factory
    from orionis.queues import BaseJob, PendingDispatch
    from orionis.realtime.hub import HubContext
    from orionis.schemas import Schema
    from orionis.schemas.validator import Schema as Validator
    from orionis.support.facades import (
        Application,
        Cache,
        Hash,
        Inertia,
        Queue,
        Reactor,
        Route,
        Schedule,
        View,
    )
    from orionis.support.types.collection import Collection
    from orionis.support.types.stringable import Stringable
    from orionis.test.clients.mcp import McpTestResponse
    from orionis.view.pending import PendingView

    class Customer(Model):
        """Supply the model type used by the fluent typing checks."""

        name = String()

    class Registration(Schema):
        """Declare ``email`` as a schema field."""

        email: str

    async def check_queries(customer: Customer, factory: Factory[Customer]) -> None:
        """
        Preserve model types across fluent queries and transformations.

        Parameters
        ----------
        customer : Customer
            Model instance used to check attributes and relation types.
        factory : Factory[Customer]
            Factory used to check single and collection result types.

        Returns
        -------
        None
            Assert the inferred types of model and collection operations.
        """
        assert_type(customer.name, str | None)
        assert_type(String[str]().defaultRaw("'draft'").nullable(), String[str])
        assert_type(await Customer.findOrFail(1), Customer)
        assert_type(await Customer.where("id", 1).firstOrFail(), Customer)
        assert_type(customer.fill({"name": "Ana"}), Customer)
        assert_type(await customer.hasOne(Customer), Customer | None)
        assert_type(await customer.hasMany(Customer), Collection[Customer])
        page = await Customer.query().paginate()
        assert_type(page.items[0], Customer)
        customers = Collection([customer])
        assert_type(customers.filter(lambda c: c.name is not None)[0], Customer)
        assert_type(customers.map(lambda c: c.name or "").first(), str | None)
        assert_type(customers[:1], Collection[Customer])
        assert_type(customers.get(0), Customer | None)
        assert_type(next(factory.iterMake()), Customer)
        assert_type(factory.count(2).make(), Customer | Collection[Customer])

    async def check_dispatch(job: BaseJob) -> None:
        """
        Preserve the awaitable type through timing and uniqueness setters.

        Parameters
        ----------
        job : BaseJob
            Serializable application job.

        Returns
        -------
        None
            Assert the types of timing options, uniqueness and the result.
        """
        pending = Queue.dispatch(job, timeout=180, retry_after=210, backoff=240)
        assert_type(pending, PendingDispatch)
        assert_type(
            pending.timeout(10).retryAfter(30).backoff((5, 10)),
            PendingDispatch,
        )
        assert_type(await pending.onQueue("reports"), str)
        assert_type(job.uniqueId(), str | int | None)
        assert_type(Queue.dispatch(job, unique_id="report:42"), PendingDispatch)
        assert_type(
            Queue.dispatch(
                job,
                unique=True,
                unique_id=42,
                unique_until_processing=True,
            ),
            PendingDispatch,
        )
        assert_type(Queue.dispatch(job).unique("abc").onQueue("high"), PendingDispatch)
        assert_type(await Queue.dispatch(job).uniqueUntilProcessing(0), str)
        assert_type(await Queue.dispatch(job).unique(enabled=False), str)

    async def check_services(app: IApplication, request: Request) -> None:
        """
        Preserve service types through resolution, validation and deferred views.

        Parameters
        ----------
        app : IApplication
            Application used to check service resolution and path types.
        request : Request
            Request used to check reflection, headers and parsed form types.

        Returns
        -------
        None
            Assert the inferred types of service and request operations.
        """
        assert_type(
            BootstrapApplication().withRouting(
                docs="/docs",
                inertia=["routes/pages.py"],
            ),
            BootstrapApplication,
        )
        assert_type(
            await Application.withRouting(docs="/docs", inertia="routes/pages.py"),
            IApplication,
        )
        assert_type(app.withConfigVite(build_directory="web"), IApplication)
        assert_type(
            await Application.withConfigVite(dev_origin="https://vite.example.test"),
            IApplication,
        )
        assert_type(app.withConfigInertia(auto_build=False), IApplication)
        assert_type(await Application.withConfigInertia(root_view="app"), IApplication)
        assert_type(await Inertia.resolve(), IInertia)
        assert_type(Inertia.share({"title": "Home"}), IInertia)
        assert_type(await Inertia.render("Home", clear_history=True), Response)
        assert_type(Inertia.flash("notice", "Saved").redirect("/"), Response)
        assert_type(
            Inertia.withErrors({"name": "Required"}).back(fallback="/"),
            Response,
        )
        assert_type(app.withConfigOpenAPI(spec_version="3.1.0"), IApplication)
        assert_type(
            await Application.withConfigOpenAPI(info={"summary": "Reports"}),
            IApplication,
        )
        assert_type(await app.make(DotEnv), DotEnv)
        assert_type(await app.build(DotEnv), DotEnv)
        assert_type(await Application.make(DotEnv), DotEnv)
        assert_type(await Loop.execute(DotEnv), DotEnv)
        assert_type(Reflection.instance(request).getInstance(), Request)
        assert_type(DotEnv(), DotEnv)
        assert_type(app.path("storage"), Path)
        assert_type(app.path("custom_location"), Path | None)
        registration = await Validator.validate({}, Registration)
        assert_type(registration.email, str)
        assert_type(response.schema(registration, status_code=201), Registration)
        assert_type(View.make("login").withCookie("key", "value"), PendingView)
        assert_type((await Cache.resolve()).store().lock("key"), CacheLock)
        assert_type(Hash.driver("argon2").setMemory(65536), Argon2Hasher)
        assert_type(request.headers.getAll(), dict[str, list[str]])
        assert_type((await request.formUrlEncoded())["name"], str)
        assert_type((await request.form()).files["photo"][0], UploadedFile)
        assert_type(Route.export()["routes"][0]["path"], str)
        assert_type(Route.get("/reports").authGuard("jwt"), FluentRoute)
        assert_type(
            Route.get("/reports").document(visibility="public", security=()),
            FluentRoute,
        )
        tokens = await app.make(IJwtTokenService)
        assert_type(await tokens.issue(abilities=("reports.read",)), JwtTokenPair)
        assert_type((await Reactor.info())[0]["signature"], str)
        result = Stringable("name").when(condition=True, callback=lambda s: s.slug())
        assert_type(result, Stringable)

    async def check_events(context: HubContext, response: McpTestResponse) -> None:
        """
        Verify declared field types for task events, identities and MCP messages.

        Parameters
        ----------
        context : HubContext
            Hub context used to check the authenticated identity type.
        response : McpTestResponse
            MCP response used to check notification field types.

        Returns
        -------
        None
            Assert the inferred types of scheduled tasks and message fields.
        """
        task = Schedule.command("backup").on(
            TaskEvent.EXECUTED,
            lambda event: assert_type(event.signature, str),
        )
        assert_type(task, ITask)
        assert_type((await Schedule.info())[0]["start_date"], str | None)
        assert_type(context.user, IAuthenticatable | None)
        assert_type(response.notifications[0]["method"], str)
