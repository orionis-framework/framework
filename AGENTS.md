# Orionis framework

This is the framework source. Work from this checkout. Skip generated `docs/`,
local apps, virtual environments and private `tests/real_database/`. For a
consuming project follow its own instructions and the installed release.

- Check the public import in the package's `__init__.py`, then the declaration,
  implementation and a caller in the public tests. Verify parameter names,
  return type, how to await the result and which runtime scope is required.
  Check facade signatures in `orionis/support/facades/*.pyi`.
- Need a rule or example? Run one focused lookup from the root.
  `uv run --no-sync python -B -m orionis.guidelines --find unique_id --module queues --lang es`
  returns manual and code locations. Drop `--module queues` to discover a module,
  or see [the map](orionis/guidelines/INDEX.md). Read only the relevant lines,
  e.g. `orionis/queues/docs/es/jobs-and-dispatch.md` near the reported match.
  Start with `--operation Route.get` for exact overloads and scope notes.
  For a source search try `--find Route.get --module support`.
- Use [Core](orionis/guidelines/CORE.md) for the specific conventions or
  release checks you need and [Application](orionis/guidelines/APPLICATION.md)
  for consumer behavior. Skip unrelated chapters and translations.
- If evidence conflicts, trace the running code and record the mismatch.
  Never infer an import, command, option or directory from another framework.
  If you cannot verify a claim, say what is missing before proposing a change.

Preserve local edits, optional imports and runtime annotations. Keep secrets
out of logs. Use camelCase methods, snake_case functions and NumPy docstrings.
Update relevant tests and EN/ES manual topics for behavior changes.
Run `uv run --no-sync orionis tests --start-dir=tests/<module>` and
`uv run --no-sync ruff check` on changed Python files. Report gaps.
