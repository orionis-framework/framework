"""Validate contracts against pinned official schemas without network retrieval."""

import json
from hashlib import sha256
from pathlib import Path
from jsonschema import Draft202012Validator
from referencing import Registry, Resource

_DIGESTS_31 = {
    "schema-base": "1256f323406523ca05f00f873c2d6425147c0e9e62905b2afd373756cd885228",
    "schema": "4751a7777357b26b09a9a61b9addd08081de2e65cf80d3ae0df2b4cd931b2d7b",
    "dialect": "647f32dfff64949d5020a28ecd1af4ffeffb1e9c695f861a52255a8004e07460",
    "meta": "80706a9a404affedbf84ac4dc1328c9ce0d2a00804cdfc4d95c0ddd0053121dd",
}
_DIGESTS_32 = {
    "schema-base": "8e432f0f148597960daa3aafa0c0030d8aae7538d32c217854a1e3aada595216",
    "schema": "f1f7ee38d431a7bb1082e4df2288dbe1d4d3f49081b497af249c07b77737fb43",
    "dialect": "9375b7042aa0b01848403f0a9ebf12a3425e01a9e24337ce12624f10fea73833",
    "meta": "f444d02ef7d36f30293983fad8118c823a3c70a49a8e5aa6f1afe21215e35417",
}


def validator(version: str = "3.2.1") -> Draft202012Validator:
    """Pin the OpenAPI and JSON Schema dialect vocabulary for offline checks.

    Parameters
    ----------
    version : str
        OpenAPI version declared by the contract under test.

    Returns
    -------
    jsonschema.Draft202012Validator
        Validator with a local resource registry.

    Raises
    ------
    ValueError
        If the version is unsupported or a reference digest does not match.
    """
    directory = Path(__file__).with_name("official")
    if version == "3.1.0":
        directory /= "3.1"
        digests = _DIGESTS_31
    elif version == "3.2.1":
        digests = _DIGESTS_32
    else:
        msg = f"Unsupported OpenAPI reference version {version}"
        raise ValueError(msg)
    registry = Registry()
    sources = {}
    for key, digest in digests.items():
        file = directory / f"{key}.json"
        data = file.read_bytes().replace(b"\r\n", b"\n")
        if sha256(data).hexdigest() != digest:
            msg = f"Unexpected OpenAPI {version} reference digest for {key}"
            raise ValueError(msg)
        source = sources[key] = json.loads(data)
        registry = registry.with_resource(source["$id"], Resource.from_contents(source))
    return Draft202012Validator(sources["schema-base"], registry=registry)
