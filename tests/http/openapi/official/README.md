# OpenAPI test references

Unmodified JSON resources from the OpenAPI Initiative under the [Apache License 2.0](LICENSE.txt).

## OpenAPI 3.2.1

- [schema-base](https://spec.openapis.org/oas/3.2/schema-base/2026-11-12) validates a document and its embedded schemas.
- [schema](https://spec.openapis.org/oas/3.2/schema/2026-11-12) validates the document structure.
- [dialect](https://spec.openapis.org/oas/3.2/dialect/2026-02-26) and [meta](https://spec.openapis.org/oas/3.2/meta/2026-02-26) define the OpenAPI vocabulary.

## OpenAPI 3.1.0

Use `validator("3.1.0")` to select the references in `3.1/`.

- [schema-base](https://spec.openapis.org/oas/3.1/schema-base/2026-11-05) validates a document and its embedded schemas.
- [schema](https://spec.openapis.org/oas/3.1/schema/2026-11-05) validates the document structure.
- [dialect](https://spec.openapis.org/oas/3.1/dialect/2024-11-10) and [meta](https://spec.openapis.org/oas/3.1/meta/2024-11-10) define the OpenAPI vocabulary.

## Integrity

The test helper checks the SHA-256 of each file using LF line endings. JSON Schema Draft 2020-12 resources come from the locked development dependencies. Update these files and their digests together after reviewing a new specification revision. The application never fetches schemas.
