"""
Read exact declarations and focused usage notes in the selected language.

Avoid starting the application or treating a type stub as runtime proof.
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING
from orionis.guidelines.catalog import (
    FACADE,
    FORMAT,
    declarations,
    exports,
    revision,
    source,
)
from orionis.metadata import VERSION

if TYPE_CHECKING:
    from importlib.resources.abc import Traversable

_COMPONENTS = {
    "Application": "foundation",
    "Catch": "failure",
    "Crypt": "encrypter",
    "DB": "orm",
    "Debug": "console",
    "Hash": "hashing",
    "Lang": "localization",
    "Log": "logging",
    "Queue": "queues",
    "Reactor": "console",
    "Route": "http",
    "Schedule": "console",
    "Schema": "database",
}
"""
Connect facade names to manuals when lowercasing the name is insufficient.
"""

_VALIDATOR = "orionis.schemas.validator.Schema.validate"
"""
Identify the validator independently of the schema base and database facade.
"""

_BOOTSTRAP = "orionis.Application.withRouting"
"""
Identify the application instance method available during bootstrap.
"""

_STREAM = "orionis.test.clients.mcp.McpTestClient.stream"
"""
Identify the asynchronous generator on an MCP client instance.
"""

_MAIL_SEND = "Mail.send"
"""
Identify the three mail overloads independently of their implementation.
"""

_ROUTING = "Application.withRouting"
"""
Identify the short routing name shared by both public imports.
"""

_DIRECT = {
    _VALIDATOR: ("schemas/validator.py", "Schema", "schemas"),
    _BOOTSTRAP: ("foundation/application.py", "Application", "foundation"),
    _STREAM: ("test/clients/mcp.py", "McpTestClient", "test"),
}
"""
Map non-facade operations to their exact implementation and manual.
"""

_ALIASES = {
    "Validator.validate": _VALIDATOR,
    "Schema.validate": _VALIDATOR,
    "McpTestClient.stream": _STREAM,
    "orionis.foundation.application.Application.withRouting": _BOOTSTRAP,
}
"""
Accept short names only for explicitly supported non-facade operations.
"""

_CONTRACTS = {
    "Route.get": ("http/routes/contracts/router.py", "IRouter"),
    "Queue.dispatch": ("queues/contracts/manager.py", "IQueueManager"),
    _MAIL_SEND: ("mail/contracts/manager.py", "IMailManager"),
    "Inertia.render": ("inertia/contracts/inertia.py", "IInertia"),
    _ROUTING: ("foundation/contracts/application.py", "IApplication"),
    _BOOTSTRAP: ("foundation/contracts/application.py", "IApplication"),
}
"""
Cross-check contextual guidance against the corresponding public contract.
"""

_NOTES = {
    "Route.get": (
        (
            "During route registration, RouterProvider has pinned Route. "
            "Call Route.get('/items', handler) synchronously to obtain a FluentRoute."
        ),
        (
            "Durante el registro, RouterProvider ya fijó Route. "
            "Route.get('/items', handler) devuelve FluentRoute de forma síncrona."
        ),
        (
            "http/routes/contracts/router.py · http/routes/router.py · "
            "http/routes/provider.py · tests/http/routes/test_nested_routing.py"
        ),
    ),
    "Queue.dispatch": (
        (
            "After QueueProvider boots, use a BaseJob and a configured connection. "
            "Prepare synchronously, then await the pending operation for a str ID. "
            "Repeated awaits share one dispatch. Invalid job: QueueConfigurationError. "
            "Mutation after dispatch starts: QueueDispatchError."
        ),
        (
            "Con QueueProvider iniciado, usa un BaseJob y una conexión configurada. "
            "Prepara de forma síncrona y espera la operación para obtener el ID str. "
            "Varias esperas comparten un envío. Job inválido: QueueConfigurationError. "
            "Modificar tras iniciar: QueueDispatchError."
        ),
        (
            'pending = Queue.dispatch(job).onQueue("high")\njob_id = await pending\n'
            "queues/contracts/manager.py · queues/manager.py · queues/provider.py · "
            "queues/pending.py · tests/queues/test_manager.py · "
            "tests/queues/test_pending.py"
        ),
    ),
    _ROUTING: (
        (
            "Facade: await deferred dispatch when unpinned. A pinned service exposes "
            "its method directly. Configure the instance before create(). "
            "A booted application rejects configuration changes."
        ),
        (
            "Fachada: usa await en el despacho diferido sin instancia fijada. "
            "Una instancia fijada expone su método directamente. "
            "Configura la instancia antes de create(). Una aplicación iniciada "
            "rechaza cambios de configuración."
        ),
        (
            "container/facades/meta.py · foundation/contracts/application.py · "
            "tests/typing/fluent_api.py"
        ),
    ),
    _BOOTSTRAP: (
        (
            "Before create(), app.withRouting(docs='/docs', inertia='routes/pages.py') "
            "returns the same application synchronously."
        ),
        (
            "Antes de create(), llama a app.withRouting(docs='/docs', "
            "inertia='routes/pages.py') sin await. Devuelve la misma aplicación."
        ),
        (
            "foundation/contracts/application.py · "
            "tests/foundation/test_application_config.py"
        ),
    ),
    _VALIDATOR: (
        (
            "Declare MySchema with orionis.schemas.Schema. Its base and the database "
            "facade do not declare validate. Await validation to obtain MySchema or "
            "handle ValidationException."
        ),
        (
            "Declara MySchema con orionis.schemas.Schema. Ni esa base ni la fachada "
            "de base de datos declaran validate. Espera la validación para obtener "
            "MySchema o maneja ValidationException."
        ),
        (
            "result = await Validator.validate(payload, MySchema)\n"
            "schemas/__init__.py · tests/schemas/test_validator.py"
        ),
    ),
    _STREAM: (
        (
            "Inside an active test application, consume the asynchronous generator "
            "with async for event in client.stream(method). Do not await the iterator."
        ),
        (
            "En una aplicación de prueba activa, recorre el generador asíncrono con "
            "async for event in client.stream(method). No uses await sobre el iterador."
        ),
        "tests/test/clients/test_mcp.py",
    ),
    _MAIL_SEND: (
        (
            "Await one of the three overloads on a configured mail service. "
            "Sending uses the selected transport. Use a fake in tests."
        ),
        (
            "Usa await con una de las tres sobrecargas del servicio de correo "
            "configurado. El envío usa el transporte elegido. Usa un doble en pruebas."
        ),
        (
            "mail/contracts/manager.py · mail/manager.py · mail/pending.py · "
            "tests/mail/test_integration.py"
        ),
    ),
    "Inertia.render": (
        (
            "Enable Inertia routes and await Inertia.render('Reports') inside "
            "the current request. Never retain the scoped instance across requests."
        ),
        (
            "Habilita las rutas de Inertia y usa await Inertia.render('Reports') en "
            "la petición activa. No compartas la instancia entre peticiones."
        ),
        (
            "inertia/contracts/inertia.py · inertia/inertia.py · "
            "tests/inertia/test_integration.py"
        ),
    ),
}
"""
Pair contextual usage notes with public evidence under shared symbol IDs.
"""


def _lookup(
    root: Traversable,
    path: str,
    owner: str,
    member: str,
) -> tuple[list[str], str, bool]:
    """
    Select one member from a matching index or parse its current source.

    Parameters
    ----------
    root : ``Traversable``
        Installed or checkout package.
    path : str
        Validated package-relative declaration path.
    owner : str
        Exact class name.
    member : str
        Exact member name.

    Returns
    -------
    tuple
        Overloads, source revision and whether a packaged record was stale.
    """
    text = source(root, path)
    digest = revision(text)
    stale = False
    if path.endswith(".pyi"):
        try:
            record = json.loads(source(root, f"guidelines/operations/{owner}.json"))
            if (
                record["format"] == FORMAT
                and record["owner"] == owner
                and record["source"] == path
                and record["version"] == VERSION
                and record["revision"] == digest
            ):
                lines = record["methods"][member]
                if (
                    isinstance(lines, list)
                    and lines
                    and all(
                        isinstance(line, str) and line.partition(" ")[0].isdigit()
                        for line in lines
                    )
                ):
                    return lines, digest, False
            stale = True
        except FileNotFoundError:
            pass
        except ValueError, TypeError, KeyError:
            stale = True
    return declarations(text, owner).get(member, []), digest, stale


def _matches(root: Traversable, symbol: str, lines: list[str]) -> bool:
    """
    Compare overloads before displaying a contextual example.

    Parameters
    ----------
    root : ``Traversable``
        Package root.
    symbol : str
        Facade member or direct public identity.
    lines : list of str
        Bound signatures from the selected source.

    Returns
    -------
    bool
        Whether the corresponding contract allows the documented call.
    """
    if symbol not in _CONTRACTS:
        return True
    path, owner = _CONTRACTS[symbol]
    member = symbol.rpartition(".")[2]
    expected = declarations(source(root, path), owner).get(member, [])
    signatures = [line.partition(" ")[2] for line in expected]
    if symbol == _MAIL_SEND:
        # The contract ends with a general implementation of its overloads.
        signatures = signatures[:-1]
    if symbol == _ROUTING:
        # Deferred facade calls wrap the synchronous instance result.
        signatures = [
            value.replace(" -> Self", " -> Awaitable[IApplication]")
            for value in signatures
        ]
    return signatures == [line.partition(" ")[2] for line in lines]


def _guidance(
    root: Traversable,
    symbol: str,
    lines: list[str],
    lang: str,
) -> str:
    """
    Select localized usage notes only when signatures agree.

    Parameters
    ----------
    root : ``Traversable``
        Package root for contract checks.
    symbol : str
        Exact contextual operation identifier.
    lines : list of str
        Declared signatures from the selected package.
    lang : str
        Manual language.

    Returns
    -------
    str
        Usage with its references or a reason to inspect the sources.
    """
    if symbol not in _NOTES:
        return (
            "Comprueba el servicio, el ámbito y el uso de await en la implementación."
            if lang == "es"
            else "Confirm the service binding, scope and await behavior in source."
        )
    if not _matches(root, symbol, lines):
        contract, _ = _CONTRACTS[symbol]
        warning = (
            "Conflicto de firmas. Comprueba el contrato"
            if lang == "es"
            else "Conflicting signatures. Check the contract"
        )
        return f"{warning}: {contract}"
    en, es, evidence = _NOTES[symbol]
    return "\n".join((es if lang == "es" else en, evidence))


def _card(
    root: Traversable,
    symbol: str,
    lang: str,
) -> str:
    """
    Render a single public identity with its full declarations and evidence.

    Parameters
    ----------
    root : ``Traversable``
        Package root.
    symbol : str
        Public identity or unqualified facade lookup.
    lang : str
        Manual language.

    Returns
    -------
    str
        Formatted record or an empty string for an undeclared operation.
    """
    spanish = lang == "es"
    owner, _, member = symbol.rpartition(".")
    if symbol in _DIRECT:
        path, name, component = _DIRECT[symbol]
        module = owner.rpartition(".")[0]
        identity = symbol
    else:
        name = owner.removeprefix(f"{FACADE}.")
        path = exports(root).get(name)
        if not path:
            return ""
        component = _COMPONENTS.get(name, name.lower())
        module = FACADE
        symbol = f"{name}.{member}"
        identity = f"{module}.{symbol}"

    lines, digest, stale = _lookup(root, path, name, member)
    if not lines:
        return ""
    alias = " as Validator" if symbol == _VALIDATOR else ""
    status = "declaración" if spanish else "declaration"
    output = [
        f"{identity} | {status} | v{FORMAT} sha256:{digest[:12]}",
        f"from {module} import {name}{alias}",
    ]
    if stale:
        output.append(
            "Índice obsoleto. Se consultó el código actual."
            if spanish
            else "Stale index. Read the current source instead.",
        )
    for line in lines:
        number, _, signature = line.partition(" ")
        output.append(f"{path}:{number}  {signature}")
    output.append(_guidance(root, symbol, lines, lang))
    output.append(f"{component}/docs/{lang}/README.md")
    return "\n".join(output)


def operation(root: Traversable, term: str, lang: str) -> str:
    """
    Resolve a case-sensitive operation without inferring dynamic members.

    Parameters
    ----------
    root : ``Traversable``
        Package resource from the selected interpreter.
    term : str
        Qualified symbol or short class and member pair.
    lang : str
        Selected language, English or Spanish.

    Returns
    -------
    str
        Exact declarations or explicit guidance when evidence is missing.
    """
    symbols = [_ALIASES.get(term, term)]
    if term == _ROUTING:
        symbols.insert(0, _BOOTSTRAP)
    cards = [_card(root, symbol, lang) for symbol in symbols]
    if result := "\n\n".join(filter(None, cards)):
        return result
    if lang == "es":
        return (
            f"Sin declaración exacta para {term}. Consulta --find, el contrato y "
            "el servicio registrado antes de sugerir una llamada."
        )
    return (
        f"No exact declaration for {term}. Check --find, the contract and "
        "the registered service before suggesting a call."
    )
