# Orionis agent guides

Read this index for every task. These guides describe the Orionis APIs and
contributor conventions that accompany this release. Follow the user's
instructions, the repository's local rules and its security constraints.
Surface any conflict before acting on the affected instruction.

## What to read before editing

| Task | Required reading |
| --- | --- |
| Building or maintaining an Orionis application | [Application](APPLICATION.md). Start with the application's own bootstrap and configuration. Its enabled routes, providers and test commands depend on the project. |
| Contributing to the framework distribution | [Core](CORE.md). Inspect the contract, implementation and tests in the current checkout. |
| Changing an API used by applications, a stock template or a generator | Read both [Core](CORE.md) and [Application](APPLICATION.md). Check the generated or consumer-facing result. |

For routing, validation, persistence, queues and app testing, the application
guide points to code examples and the relevant subsystem manual. For contracts,
imports, typing, generators, database dialects and HTTP adapters, the core guide
identifies the tests that enforce those conventions. For another subsystem,
its `docs/en/README.md` in the matching core checkout lists topics. For example,
scheduled commands are covered in `orionis/console/docs/en/task-scheduling.md`,
and WebSocket groups in `orionis/realtime/docs/en/groups-and-deployment.md`.

## Opening a reference

- **Core checkout.** Open Markdown links relative to the file you are reading
  under `orionis/guidelines/`. Source paths such as
  `orionis/foundation/core_config.py` and `tests/orm/test_package.py` are
  relative to the checkout root. Use the files on the branch being changed.
- **Installed application.** With the project's existing interpreter selected,
  run `python -I -B -m orionis.guidelines INDEX.md`. Read each linked guide by
  passing its filename to that same command, for example
  `python -I -B -m orionis.guidelines APPLICATION.md`. The first line reports
  the installed distribution version and the resource read. Application paths
  refer to the consuming project. References explicitly identified as core
  source, tests or subsystem manuals can be inspected in a matching core
  checkout when available.
- **If the reader is unavailable.** Run
  `python -I -c "import sys; from importlib.metadata import distributions; print(sys.executable); print(next((d.version for d in distributions(name='orionis')), 'Orionis is absent from this interpreter.'))"`.
  Check the executable against the project's selected environment.
  Isolated mode skips user-site packages and `PYTHONPATH`. If the project
  intentionally uses a user-site installation, run both commands with `-P`
  in place of `-I` and confirm the printed origin belongs to that installation.
  If the diagnostic reports a version but the reader or guide is missing,
  report the version and missing resource. Keep dependency changes a separate
  decision. Use only sources identifiable with the project or its release.

Reading a link requires opening the file or running the reader. Applications
can keep their own instructions and link to this procedure from their root
`AGENTS.md`; their `CLAUDE.md` can import it with `@AGENTS.md`.
