# Contributing to Orionis

Fork the repository and start a topic branch from the latest `1.x`. Open your pull
request against `1.x` for current framework development. Include a regression test
for fixes and update the English and Spanish guides when behavior changes.
Do not commit local credentials, application files or private database fixtures.

## Before requesting review

Run the public tests for the affected module and check formatting locally.

```shell
uv sync --locked --extra jwt --extra pgsql --extra oracle --extra redshift --extra debugger --group docs --group benchmark
uv run --no-sync orionis tests --start-dir=tests/http
uv run --no-sync ruff check .
uv run --no-sync ruff format --check .
```

Replace `tests/http` with the affected public test directory. List all public
suites with `uv run --no-sync python -B .github/scripts/run_tests.py --list`.
For changes to repository automation, also run
`node --test .github/scripts/*.test.cjs`.

## How a pull request is accepted

- GitHub runs the mandatory Linux and Windows suites, quality checks, distributed
  tests and browser integrations on pull requests to `1.x` and `master`. macOS
  is optional. First-time contributors may need a maintainer to approve the
  workflow run. This is separate from approving the code.
- A push to `1.x` opens or updates the synchronization pull request to `master`.
  The pull request runs the test matrix once. Retargeting a pull request reruns
  the tests. Editing its title or description leaves running tests alone.
- External contributions need successful tests and a maintainer's review and
  merge. New commits invalidate stale approvals. Use a draft while work is in
  progress.
- A tested, ready pull request authored by a repository maintainer or administrator
  can merge automatically. The private Orionis App also handles its own internal
  `1.x` to `master` synchronization. An external fork with the same branch name
  receives no special access.
- If the target branch advances during testing, update your topic branch and
  run the suites again before merging.
- We check open pull requests daily. After **more than 30 days since the last
  update**, including on drafts, we close the request with a comment and keep
  its branch. Reopen it when you are ready to continue.

## Maintainer notes

Keep the reviewers in [CODEOWNERS](CODEOWNERS) in sync with repository maintainers.
When changing mandatory jobs, update the list in
[the merge policy](scripts/merge-maintainer-pr.cjs) and both branch rules.
The administrator exception on `1.x` is reserved for direct release pushes with
`orionis.sh`. Use the normal review process for external changes.

Run pull request code only in read-only jobs. The merge workflow reads the
default branch's policy and checks the tested revision again before merging.
Do not grant the App to fork workflows or run code supplied by a contributor
with the App's credentials.
