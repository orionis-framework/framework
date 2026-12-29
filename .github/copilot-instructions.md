# Orionis framework

Follow [the repository instructions](../AGENTS.md). Use the source and public
tests in this checkout. For a focused lookup from the repository root run
`uv run --no-sync python -B -m orionis.guidelines --find Route.get --module support`.
Use `--operation Route.get` for its exact signatures and scope notes.
Without shell access start with [the source map](../orionis/guidelines/INDEX.md).

Verify the public import, signature, await behavior and scope against the
implementation, facade stubs and tests. Report missing evidence. Never guess
commands, options, project layouts or naming conventions from other frameworks.
Use camelCase methods, snake_case functions and NumPy docstrings. Preserve
runtime annotations and optional imports. Keep secrets out of output. Skip
generated `docs/` and private `tests/real_database/`. Run the affected public
tests and Ruff, and report checks you could not run.
