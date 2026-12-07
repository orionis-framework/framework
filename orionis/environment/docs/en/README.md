# Environment configuration

`Env` and `env()` let application configuration read typed values from the process environment. Use `Env.set()` and `Env.unset()` to update the current process and, by default, the selected dotenv file.

## Where to start

| Goal | Guide |
| --- | --- |
| Read defaults, use explicit type prefixes, or preserve text that looks like a literal | [Typed configuration](typed-configuration.md) |
| Select a dotenv file, understand precedence, or apply external edits | [Dotenv operations](operations-and-reference.md) |
| Check an import, signature, return value, or exception | [API reference](api-reference.md) |

## Components and prerequisites

- `Env` and `env()` delegate to a shared `DotEnv` instance. Its first successful initialization chooses the backing file, normally `.env` in the current working directory.
- `Env.get()` reads current process values. `Env.all()` parses the cached entries from the selected file.
- `EnvironmentCaster` converts typed values. Foundation can use `SecureKeyGenerator` to provision application encryption keys.

Orionis requires Python 3.14 or later and includes `python-dotenv`. The effective version bounds are in the [dependency manifest](../../../../pyproject.toml). These operations are synchronous and can run before application bootstrap. Run file examples in isolated processes with a disposable dotenv file.

See [application configuration](../../../foundation/docs/en/README.md) and [encryption manual](../../../encrypter/docs/en/README.md).

[Module index](../README.md) · [Español](../es/README.md) · [llms.txt](../llms.txt)
