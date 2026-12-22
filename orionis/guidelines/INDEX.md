# Orionis agent guides

Use this index for Orionis work. The application's own instructions and
bootstrap describe what the project actually enables. These guides route you
to the framework APIs and conventions for the version you are changing or
using. Surface conflicts and version mismatches before relying on a reference.

## What to read before editing

| Task | Required reading |
| --- | --- |
| Building or maintaining an Orionis application | [Application](APPLICATION.md), then the affected components below. Verify APIs against the installed release and behavior against the project's bootstrap and tests. |
| Contributing to the framework distribution | [Core](CORE.md), then the affected components below. Inspect the contract, implementation and public tests in the current checkout. |
| Changing an API used by applications, a stock template or a generator | Read both [Core](CORE.md) and [Application](APPLICATION.md). Check the generated or consumer-facing result. |

## Find the component

Open the linked `llms.txt` for each affected component. It identifies supported
entry points, prerequisites and relevant topics. Follow the links to the
specific chapter or API reference, or use `en/README.md` or `es/README.md` for
the full topic list in the chosen language. Check imports and signatures
against the selected release.

| Task | Component reference |
| --- | --- |
| Bootstrap, config paths, environment values or release information | [Foundation](../foundation/docs/llms.txt) covers app lifecycle, paths and typed config. [Environment](../environment/docs/llms.txt) covers process and dotenv values. [Metadata](../metadata/docs/llms.txt) covers release information. |
| Service bindings, injection, facades or reflection | [Container](../container/docs/llms.txt) covers providers and lifetimes. [Support](../support/docs/llms.txt) covers facades and utilities. [Introspection](../introspection/docs/llms.txt) covers signatures and discovery. |
| Inertia pages, forms, partial visits and SSR | [Inertia](../inertia/docs/llms.txt) covers explicit registration, page responses and client integration. |
| Vite assets, development servers and manifests | [Vite](../vite/docs/llms.txt) covers the Jinja helpers, browser builds and native Inertia integration. |
| Routes, request bodies, middleware, responses, SSE or outbound requests | [HTTP](../http/docs/llms.txt). Choose server topics for request handling or the outbound client guide for `http_client` profiles. |
| Typed inputs, coercion, validation errors or domain rules | [Schemas](../schemas/docs/llms.txt) covers typed application data. [Database](../database/docs/llms.txt) covers DDL and migrations. |
| Authentication, permissions, sessions, passwords or reversible secrets | [Auth](../auth/docs/llms.txt) covers identities, guards, tokens and policies. [Session](../session/docs/llms.txt) covers browser state. [Hashing](../hashing/docs/llms.txt) covers passwords. [Encrypter](../encrypter/docs/llms.txt) covers text that must be recovered. |
| Model persistence, queries, relations, transactions or migrations | [ORM](../orm/docs/llms.txt) covers models, builders and factories. [Database](../database/docs/llms.txt) covers connections, dialects, transactions, migrations and seeders. |
| Work after a response, job dispatch or event-loop ownership | [Background](../background/docs/llms.txt) covers in-process callbacks. [Queues](../queues/docs/llms.txt) covers jobs and workers. [AIO](../aio/docs/llms.txt) covers event-loop entry points and scheduling awaitables. |
| CLI commands, generators or scheduled commands | [Console](../console/docs/llms.txt) for command registration, arguments and the scheduler. |
| WebSocket APIs, hub RPC or MCP | [HTTP](../http/docs/llms.txt) covers raw WebSocket routes. [Realtime](../realtime/docs/llms.txt) covers hubs, groups and streams. [MCP](../mcp/docs/llms.txt) covers tools, resources, prompts and transports. |
| Caching, files or uploads | [Cache](../cache/docs/llms.txt) covers regenerable values and source artifacts. [Storage](../storage/docs/llms.txt) covers files, object keys and disks. [HTTP](../http/docs/llms.txt) covers request parsing and temporary upload lifetime. |
| HTML templates, translation or email | [View](../view/docs/llms.txt) covers rendering. [Localization](../localization/docs/llms.txt) covers catalogs and locale. [Mail](../mail/docs/llms.txt) covers composition, transports and delivery results. |
| Observability, error policies or tests | [Logging](../logging/docs/llms.txt) covers log channels and delivery. [Failure](../failure/docs/llms.txt) covers failure observation and policies. [Test](../test/docs/llms.txt) covers discovery, injected cases and in-process MCP tests. |

## Opening a reference

- **Core checkout.** Follow links relative to the document containing them.
  Core source paths such as `orionis/foundation/core_config.py` and
  `tests/orm/test_package.py` are relative to the checkout root. Read the
  files on the branch being changed.
- **Installed application.** Use the project's existing interpreter. Start
  with the index and application guide, then open the needed component summary
  and topic. For example, for routing in Spanish:

  ```shell
  python -I -B -m orionis.guidelines INDEX.md
  python -I -B -m orionis.guidelines APPLICATION.md
  python -I -B -m orionis.guidelines http/docs/llms.txt
  python -I -B -m orionis.guidelines http/docs/es/routing.md
  ```

  Pass guide filenames as shown. For a component document, resolve its link
  relative to the document that contains it, then pass the resulting path
  relative to the `orionis` package, using forward slashes. For example,
  `../http/docs/llms.txt` from this index becomes `http/docs/llms.txt`.
  The `es/routing.md` link inside that summary becomes
  `http/docs/es/routing.md`. Keep the full path within the module's `docs/`
  directory. The first line reports the installed distribution version and
  the resource location. Application paths refer to the consuming project.
  For framework source files, inspect the matching installed code or checkout.
  Framework tests and repository configuration are available in the checkout.
- **If a document is missing.** Check the reader's reported release and
  origin. If a translated topic is absent, try its counterpart in the other
  language from the same release. If the component docs are not bundled with
  this release, use its matching checkout or versioned reference and flag any
  unverified API.
- **If the reader is unavailable.** Run
  `python -I -c "import sys; from importlib.metadata import distributions; print(sys.executable); print(next((d.version for d in distributions(name='orionis')), 'Orionis is absent from this interpreter.'))"`.
  Check the executable against the project's selected environment.
  Isolated mode skips user-site packages and `PYTHONPATH`. If the project
  intentionally uses a user-site installation, run both commands with `-P`
  in place of `-I` and confirm the printed origin belongs to that installation.
  If the diagnostic reports a version but the reader or guide is missing,
  report the version and missing resource. Keep dependency changes a separate
  decision. Use only sources identifiable with the project or its release.

Keep project-specific bootstrap, checks and constraints in the application's
root `AGENTS.md`, and point it to the installed index using the command above.
Use `@AGENTS.md` in `CLAUDE.md` to share the same instructions without copying
the framework guides. An assistant must open the selected references; naming
them or quoting the reader command does not load their content.
