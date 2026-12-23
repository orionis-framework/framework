# Orionis framework

Use this checkout. Start with the symbol and its tests. Skip generated `docs/`,
local apps, virtual environments and private `tests/real_database/`.

- Know the API? Search `orionis/<module>/` and `tests/<module>/` for the
  definition and callers. Check facade signatures in `orionis/support/facades/*.pyi`.
- Need a rule or example? Run one focused lookup from the root.
  `uv run --no-sync python -B -m orionis.guidelines --find unique_id --module queues --lang es`
  returns manual and code locations. Drop `--module queues` to discover a module,
  or see [the map](orionis/guidelines/INDEX.md). Read only the relevant lines,
  e.g. `orionis/queues/docs/es/jobs-and-dispatch.md` near the reported match.
- Use [Core](orionis/guidelines/CORE.md) for the specific conventions or
  release checks you need and [Application](orionis/guidelines/APPLICATION.md)
  for consumer behavior. Skip unrelated chapters and translations.

Preserve local edits, optional imports and runtime annotations. Keep secrets
out of logs. Use camelCase methods, snake_case functions and NumPy docstrings.
Update relevant tests and EN/ES manual topics for behavior changes.
Run `uv run --no-sync orionis tests --start-dir=tests/<module>` and
`uv run --no-sync ruff check` on changed Python files. Report gaps.
