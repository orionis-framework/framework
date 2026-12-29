"""Detect credentials and private examples in the documentation and page title."""

import re

_CREDENTIAL = re.compile(
    r"(?i)\b(?:bearer|basic)\s+[A-Za-z0-9+/._=-]{6,}"
    r"|-----BEGIN [^\n]*PRIVATE KEY-----|\b(?:AKIA[A-Z0-9]{16}|gh[pousr]_[\w]{20,})"
    r"|\beyJ[\w-]+\.[\w-]+\.[\w-]+|\bsk-[A-Za-z0-9_-]{16,}"
    r"|https?://[^/\s]+@"
    r"|(?:api[_-]?key|(?:access[_-]?|refresh[_-]?)?token|password|secret"
    r"|x-amz-signature|signature|client[_-]?secret)\s*[:=]\s*\S+"
    r"|\b(?:set-cookie|cookie|authorization):\s*\S+",
)
"""Detect credentials even inside a configured public contact address."""
_SECRET = re.compile(_CREDENTIAL.pattern + r"|\b[\w.+-]+@[\w.-]+\.[a-z]{2,}\b")
"""Detect common credentials and personal identifiers in published strings."""
_SENSITIVE = re.compile(
    r"(?i)^(?:password|passphrase|secret|authorization|cookie|set-cookie|token|"
    r"(?:client|(?:x-)?api|private)[_-]?(?:key|secret)|(?:refresh|access)[_-]?token"
    r"|x-amz-signature|signature)$",
)
"""Names whose sample values must remain private."""


def _has_sample(node: object, components: dict, visited: set[str]) -> bool:
    """
    Detect examples under optional branches and recursive local references.

    Parameters
    ----------
    node : object
        Value or schema fragment to inspect for sample data.
    components : dict
        Component schemas used to resolve local references.
    visited : set[str]
        Reference paths already inspected during traversal.

    Returns
    -------
    bool
        Whether a protected field could display a sample value.
    """
    if isinstance(node, list):
        return any(_has_sample(part, components, visited) for part in node)
    if not isinstance(node, dict):
        return False
    if node.get("examples") or node.get("enum") or "const" in node:
        return True
    reference = node.get("$ref")
    if isinstance(reference, str) and reference not in visited:
        visited.add(reference)
        model = reference.removeprefix("#/components/schemas/")
        if _has_sample(components.get(model), components, visited):
            return True
    return any(_has_sample(part, components, visited) for part in node.values())


def _sensitive_field(
    key: str,
    value: object,
    *,
    example: bool,
    components: dict,
    classified: dict[str, bool],
) -> bool:
    """
    Detect credentials in keys and sample values under protected names.

    Parameters
    ----------
    key : str
        Field name to check against protected names.
    value : object
        Field contents to inspect for exposed data.
    example : bool
        Whether the current node contains sample data.
    components : dict
        Component schemas used to resolve local references.
    classified : dict of str to bool
        Protected field names classified during this inspection only.

    Returns
    -------
    bool
        Whether the field itself exposes private information.
    """
    protected = classified.get(key)
    if protected is None:
        if _SECRET.search(key):
            return True
        protected = _SENSITIVE.fullmatch(key) is not None
        classified[key] = protected
    return protected and (
        (example and value is not None) or _has_sample(value, components, set())
    )


def sensitive(
    data: object,
    *,
    example: bool = False,
    components: dict | None = None,
    public_contact: dict | None = None,
) -> bool:
    """
    Inspect contract data and distinguish schema names from sample values.

    Parameters
    ----------
    data : object
        Contract fragment to inspect before publication.
    example : bool, optional
        Whether the current node contains sample data.
    components : dict or None, optional
        Component schemas used to resolve local references.
    public_contact : dict or None, optional
        Public contact information allowed in the API metadata.

    Returns
    -------
    bool
        Whether credentials or other protected examples were detected.
    """
    return _inspect(
        data,
        {},
        example=example,
        components=components,
        public_contact=public_contact,
    )


def _inspect(
    data: object,
    classified: dict[str, bool],
    *,
    example: bool,
    components: dict | None,
    public_contact: dict | None = None,
) -> bool:
    """
    Reuse key classifications while checking each value in its own context.

    Parameters
    ----------
    data : object
        Contract fragment to inspect.
    classified : dict of str to bool
        Field classifications shared by descendants of the current document.
    example : bool
        Whether this fragment contains sample data.
    components : dict or None
        Component schemas used to resolve local references.
    public_contact : dict or None, optional
        Root contact allowed to publish an email address.

    Returns
    -------
    bool
        Whether the fragment exposes private information.
    """
    if isinstance(data, str):
        return bool(_SECRET.search(data))
    if isinstance(data, (tuple, list)):
        return any(
            _inspect(item, classified, example=example, components=components)
            for item in data
        )
    if not isinstance(data, dict):
        return False
    if components is None:
        components = data.get("components", {}).get("schemas", {})
        public_contact = data.get("info", {}).get("contact")
    if (
        isinstance(data.get("name"), str)
        and _SENSITIVE.fullmatch(data["name"])
        and _has_sample(data.get("schema"), components, set())
    ):
        return True
    for key, value in data.items():
        # Only the validated root Info Object can opt into publishing an email.
        if (
            data is public_contact
            and key == "email"
            and isinstance(value, str)
            and not _CREDENTIAL.search(value)
        ):
            continue
        if _sensitive_field(
            key,
            value,
            example=example,
            components=components,
            classified=classified,
        ) or _inspect(
            value,
            classified,
            example=example or key == "examples",
            components=components,
            public_contact=public_contact,
        ):
            return True
    return False
