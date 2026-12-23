"""Translate only input validation for page visits and validation-only probes."""

from __future__ import annotations

import inspect
from typing import TYPE_CHECKING

from orionis.http.responses import JSONResponse, RedirectResponse, Response
from orionis.inertia.http.navigation import page_target
from orionis.inertia.http.protocol import VisitError
from orionis.schemas import Schema
from orionis.schemas.exceptions.validation import ValidationException
from orionis.schemas.validator import Schema as Validator

if TYPE_CHECKING:
    from collections.abc import Callable
    from orionis.http.request import Request
    from orionis.inertia.http.visit import Visit

_MAX_FIELDS = 100
"""Maximum number of fields included in a validation failure."""
_MAX_SELECTOR = 128
"""Maximum number of input selectors accepted for a validation probe."""


def form_schema(action: Callable) -> type[Schema]:
    """
    Resolve the single input schema for a validation-only action at boot.

    Parameters
    ----------
    action : Callable
        Page action whose signature declares the form input.

    Returns
    -------
    type[Schema]
        The action's single schema class used for input validation.
    """
    schemas = [
        param.annotation
        for param in inspect.signature(action, eval_str=True).parameters.values()
        if isinstance(param.annotation, type) and issubclass(param.annotation, Schema)
    ]
    if len(schemas) != 1:
        message = "Precognition requires exactly one typed input schema."
        raise ValueError(message)
    return schemas[0]


def _errors(error: ValidationException) -> dict[str, list[str]]:
    """
    Project validation failures to public messages, never submitted input.

    Parameters
    ----------
    error : ValidationException
        Validation failure containing the field errors.

    Returns
    -------
    dict[str, list[str]]
        Public validation messages grouped by field name.
    """
    if len(error.errors) > _MAX_FIELDS:
        message = "Too many fields for a validation response."
        raise VisitError(message)
    return {
        key: [entry["message"] for entry in failures]
        for key, failures in error.errors.items()
        if failures
    }


def invalid(visit: Visit, error: ValidationException) -> Response:
    """
    Redirect validation errors to a registered local GET page.

    Parameters
    ----------
    visit : Visit
        Current page visit and its request state.
    error : ValidationException
        Validation failure containing the field errors.

    Returns
    -------
    Response
        A 303 redirect to the form's registered GET destination.
    """
    path = visit.returnPath()
    if not page_target(visit, path):
        message = "A page form needs an explicit GET target."
        raise VisitError(message)
    visit.addErrors({key: messages[0] for key, messages in _errors(error).items()})
    return RedirectResponse(path, status_code=303)


async def probe(request: Request, schema: type[Schema] | None) -> Response:
    """
    Run the same parser and rules as DI after auth, without invoking the action.

    Parameters
    ----------
    request : Request
        Incoming HTTP request being processed.
    schema : type[Schema] or None
        Input schema selected for validation.

    Returns
    -------
    Response
        A validation-only response reporting success, field errors or an invalid
        probe.
    """
    if schema is None:
        return Response(status_code=400)
    selected = request.headers.get("precognition-validate-only", "")
    selectors = tuple(item.strip() for item in selected.split(",") if item.strip())
    if len(selectors) > _MAX_SELECTOR:
        return Response(status_code=400)
    headers = {"Precognition": "true"}
    try:
        await Validator.validate(await request.data(), schema)
    except ValidationException as error:
        failures = {
            key: messages
            for key, messages in _errors(error).items()
            if not selectors
            or any(key == field or key.startswith(f"{field}.") for field in selectors)
        }
        if failures:
            return JSONResponse(
                content={"message": "Validation failed.", "errors": failures},
                status_code=422,
                headers=headers,
            )
    headers["Precognition-Success"] = "true"
    return Response(status_code=204, headers=headers)
