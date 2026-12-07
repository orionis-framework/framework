# Working on Orionis Framework

This repository builds the `orionis` Python distribution. Its sample application
exercises the core. For changes to what a new application contains, check its
separate skeleton.

Before editing, open the [guide index](orionis/guidelines/INDEX.md) **in this
checkout**. Read the [core guide](orionis/guidelines/CORE.md), then follow the
index to the affected component's `docs/llms.txt` and the specific topic or API
reference. For changes that affect applications, public APIs, stock templates
or generators, also read the [application guide](orionis/guidelines/APPLICATION.md).
Read the referenced files in this checkout so the guides, code and tests are
from the same revision. Preserve local changes and keep private fixtures and
credentials out of diffs, logs and builds.

Run the affected public tests and the repository's Ruff check. Follow the
component and release checks in the core guide when applicable. If a convention,
command or public API changes, update its guide or source reference in the same
change. Report the checks actually run and anything still unverified.
