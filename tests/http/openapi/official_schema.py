"""Validate contracts against pinned official schemas without network retrieval."""

import json
from hashlib import sha256
from pathlib import Path
from jsonschema import Draft202012Validator
from referencing import Registry, Resource

_DIGESTS = {
    "schema-base": "8e432f0f148597960daa3aafa0c0030d8aae7538d32c217854a1e3aada595216",
    "schema": "f1f7ee38d431a7bb1082e4df2288dbe1d4d3f49081b497af249c07b77737fb43",
    "dialect": "9375b7042aa0b01848403f0a9ebf12a3425e01a9e24337ce12624f10fea73833",
    "meta": "f444d02ef7d36f30293983fad8118c823a3c70a49a8e5aa6f1afe21215e35417",
}


def validator() -> Draft202012Validator:
    """Pin the OpenAPI and JSON Schema dialect vocabulary for offline checks.

    Returns
    -------
    jsonschema.Draft202012Validator
        Validator with a local resource registry.
    """
    registry = Registry()
    sources = {}
    for key, digest in _DIGESTS.items():
        file = Path(__file__).with_name("official") / f"{key}.json"
        data = file.read_bytes().replace(b"\r\n", b"\n")
        if sha256(data).hexdigest() != digest:
            msg = f"Unexpected OpenAPI reference digest for {key}"
            raise ValueError(msg)
        source = sources[key] = json.loads(data)
        registry = registry.with_resource(source["$id"], Resource.from_contents(source))
    return Draft202012Validator(sources["schema-base"], registry=registry)
