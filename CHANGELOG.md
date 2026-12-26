# Changelog

## 1.20.0 (unreleased)

### Inertia and localization

- Allow applications to share selected public JSON translation groups with
  Inertia pages. Sharing is disabled by default. Enable it with
  `INERTIA_TRANSLATIONS` and list approved groups in `INERTIA_TRANSLATION_GROUPS`.
  See the [English guide](orionis/inertia/docs/en/README.md#share-translations)
  or [Spanish guide](orionis/inertia/docs/es/README.md).
- Match public catalog filenames exactly across platforms, reject duplicate
  JSON keys and refresh server-side translations when catalogs change in
  development. Preserve fallback translations when the cache is full.

### Security and reliability

- Validate the complete HTTP authority when enforcing an allowed-host list.
  Check the form media type before reading a CSRF token from the body and
  discard the previous token when the user signs out.
- Keep broadcasts tied to the original connection when an identifier is reused.
- Create session files exclusively with private permissions on POSIX. Leave
  unrelated temporary files intact on collisions and after local file uploads.
- Reject bcrypt passwords over 72 UTF-8 bytes consistently with the updated
  password backend. Verification returns `False` and creation raises `ValueError`.
- Handle non-comparable decimal values during schema validation.
- Cancel and await the remaining pagination query when its sibling fails.

### Performance and compatibility

- Read database cache keys in batches of up to 500 while retaining input order
  and database collation behavior. Allow file cache additions to replace
  expired or malformed entries under the same lock.
- Skip Python literal parsing for simple configuration names.
- Refresh Python dependencies and the Vue and Svelte test clients. Include the
  new Faker provider methods in typed factory views.
- Run public and minimal installation checks on Intel and Apple Silicon Macs
  in addition to Linux and Windows. Verify the wheel from outside the checkout.
- Test all three Inertia adapters on macOS, Linux and Windows. Prevent a
  deferred response from racing the initial mount of the React test client.

### Upgrade notes

Python 3.14 or newer is required. Resolve the updated dependency ranges before
starting an application. Check integrations that pin earlier versions of
`cryptography`, `httpx` or `pwdlib`. On Intel Macs, allow for native builds of
dependencies that do not publish compatible wheels.
