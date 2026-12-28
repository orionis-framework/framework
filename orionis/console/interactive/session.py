"""
Open the interactive command explorer inside the running CLI application.

Use the same catalog for the full-screen view and the text prompt.
"""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
from time import perf_counter
from typing import TYPE_CHECKING

from orionis.console.interactive import launcher
from orionis.console.interactive.catalog import load_catalog
from orionis.console.interactive.policy import needs_reload
from orionis.console.interactive.runner import run_command
from orionis.console.interactive.state import SCOPES, Explorer, Record
from orionis.console.startup import stop_startup_feedback

if TYPE_CHECKING:
    from orionis.console.core.contracts.reactor import IReactor
    from orionis.foundation.contracts.application import IApplication


def _parser() -> argparse.ArgumentParser:
    """
    Define only session options, leaving command arguments to their parsers.

    Returns
    -------
    argparse.ArgumentParser
        Argument parser reserved for the explorer entry point.
    """
    parser = argparse.ArgumentParser(
        prog="orionis reactor",
        allow_abbrev=False,
        description="Browse and run commands from this project in one CLI session.",
        epilog="Enter prepares. F1 shows help. F5 reloads. Esc returns or exits.",
    )
    parser.add_argument("--compact", action="store_true", help="Use a single panel.")
    parser.add_argument(
        "--plain",
        action="store_true",
        help="Use numbered text prompts.",
    )
    parser.add_argument(
        "--lang",
        choices=("en", "es"),
        default="en",
        help="Set the interface language (default: English).",
    )
    return parser


def _public(value: object) -> str:
    """
    Normalize labels from project configuration before terminal output.

    Parameters
    ----------
    value : object
        Metadata or configuration value to display.

    Returns
    -------
    str
        Label with terminal controls removed.
    """
    text = str(getattr(value, "value", value) or "")
    return "".join(c if c.isprintable() else " " for c in text)


def _write(message: str) -> None:
    """
    Write plain text on legacy streams without interpreting escape sequences.

    Parameters
    ----------
    message : str
        Line to show outside the full-screen application.

    Returns
    -------
    None
        Write and flush one sanitized line.
    """
    encoding = sys.stdout.encoding or "utf-8"
    sys.stdout.write(
        _public(message).encode(encoding, "replace").decode(encoding) + "\n",
    )
    sys.stdout.flush()


def _listing(state: Explorer) -> None:
    """
    Print all visible commands once when input is unavailable.

    Parameters
    ----------
    state : Explorer
        Active command catalog and editor state.

    Returns
    -------
    None
        Display the public signatures and descriptions in order.
    """
    width = max((len(entry.signature) for entry in state.rows), default=0)
    for i, row in enumerate(state.rows, 1):
        _write(f" {i:>3}  {row.signature:<{width}}  {row.description}")


def _approve(state: Explorer) -> bool:
    """
    Require an explicit response before a reviewed command is dispatched.

    Parameters
    ----------
    state : Explorer
        Active command catalog and editor state.

    Returns
    -------
    bool
        Whether the user deliberately approved this command.
    """
    t = state.text
    if state.modal == "protocol":
        _write(
            t("Use a dedicated MCP client with", "Usa un cliente MCP dedicado con")
            + " uv run "
            + state.form.preview(state.signature),
        )
        return False
    if state.modal == "danger":
        _write(
            t(
                "Check the target before changing data or services.",
                "Revisa el destino antes de modificar datos o servicios.",
            ),
        )
    else:
        _write(
            t(
                "Project command with undeclared effects.",
                "Comando del proyecto con efectos no declarados.",
            ),
        )
    _write(state.project + " / " + state.environment)
    if state.signature == "db:wipe":
        group = next(
            (
                ("[hidden]" if f.sensitive else f.value)
                for f in state.form.fields
                if "--database" in f.options
            ),
            "",
        )
        _write(
            t(
                "Drop all tables, views and types in ",
                "Eliminar todas las tablas, vistas y tipos de ",
            )
            + (group or state.connection),
        )
    return input(t("Continue? [y/N] ", "¿Continuar? [s/N] ")).strip().lower() == t(
        "y",
        "s",
    )


async def _plain_select(state: Explorer, line: str) -> bool:
    """
    Select only a number or exact signature, never a partial search.

    Parameters
    ----------
    state : Explorer
        Active command catalog and editor state.
    line : str
        Text entered at the numbered prompt.

    Returns
    -------
    bool
        Whether input selected one unambiguous command.
    """
    if line.isdecimal():
        count = len(state.rows)
        number = int(line) if len(line) <= len(str(count)) else 0
        if not 1 <= number <= count:
            _write(state.text("Choose a listed number.", "Elige un número visible."))
            return False
        line = state.rows[number - 1].signature
    state.query = line
    await state.reset()
    name, _ = state.command()
    if line and name in state.catalog.entries:
        await state.refresh(name)
        return state.signature == name
    _listing(state)
    if not state.rows:
        _write(state.text("No matching commands.", "Sin resultados."))
    return False


async def _plain_confirm(state: Explorer) -> bool:
    """
    Review the selected command before returning control to the dispatcher.

    Parameters
    ----------
    state : Explorer
        Selected signature and arguments from the text prompt.

    Returns
    -------
    bool
        Whether the command is valid and any required review was accepted.
    """
    await state.press("enter")
    if not state.edit:
        _write(state.message or state.catalog.entries[state.signature].description)
        for item in state.form.fields:
            _write(f"{item.label}  {item.help}")
        return False
    _write(state.form.preview(state.signature))
    if await state.press("enter") == "run":
        return True
    if state.modal:
        return await asyncio.to_thread(_approve, state)
    if state.message:
        _write(state.message)
        _write(
            state.text(
                "Enter the complete command with arguments.",
                "Escribe la firma y sus argumentos.",
            ),
        )
    return False


async def _plain(state: Explorer) -> str:
    """
    Offer a numbered catalog and direct input in a basic terminal.

    Parameters
    ----------
    state : Explorer
        Active command catalog and editor state.

    Returns
    -------
    str
        Action requested from the numbered prompt.
    """
    t = state.text
    _write(f"Orionis Reactor  /  {state.project}  /  {state.environment}")
    _listing(state)
    while True:
        label = t("Number, command or :exit > ", "Número, comando o :exit > ")
        line = (await asyncio.to_thread(input, label)).strip()
        if line in {":exit", ":reload"}:
            return line[1:]
        if line == ":history":
            for item in state.history:
                _write(f"[{item.code}] {item.signature}  {item.milliseconds:.1f} ms")
            continue
        previous = state.query
        if not await _plain_select(state, line):
            continue
        if await _plain_confirm(state):
            return "run"
        # Help and cancellation leave the last numbered list on screen.
        state.query = previous
        await state.reset()


async def _execute(state: Explorer, reactor: IReactor) -> None:
    """
    Return the real exit code and elapsed time to the catalog.

    Parameters
    ----------
    state : Explorer
        Active command catalog and editor state.
    reactor : IReactor
        Dispatcher for the current application.

    Returns
    -------
    None
        Add one status record and release all entered arguments.
    """
    signature = state.signature
    native = bool(state.entry and state.entry.origin == "core")
    _write(f"> {signature}")
    start = perf_counter()
    code = await run_command(
        reactor,
        signature,
        state.form.tokens(),
        isolated=state.isolated,
        native=native,
    )
    duration = (perf_counter() - start) * 1000
    state.history.appendleft(Record(signature, code, duration))
    state.stale |= not code and native and needs_reload(signature)
    await state.reset()
    _write(f"[{code}]  {signature}  {duration:.1f} ms")
    if state.stale:
        _write(
            state.text(
                "Project changed. Use :reload.",
                "El proyecto cambió. Usa :reload.",
            ),
        )


async def _session(state: Explorer, reactor: IReactor, *, plain: bool) -> None:
    """
    Serialize commands and close the full-screen editor before dispatch.

    Parameters
    ----------
    state : Explorer
        Active command catalog and editor state.
    reactor : IReactor
        Dispatcher for the current application.
    plain : bool
        Use text prompts instead of the full-screen terminal.

    Returns
    -------
    None
        Store reload preferences only when the user requests a restart.
    """
    terminal = None
    if not plain:
        from orionis.console.interactive.terminal import Terminal  # noqa: PLC0415

        try:
            terminal = Terminal(state)
        except OSError, RuntimeError:
            _write(state.text("Using text prompts.", "Usando el modo de texto."))
    while True:
        try:
            action = await terminal.interact() if terminal else await _plain(state)
        except KeyboardInterrupt, EOFError:
            return
        if action == "exit":
            return
        if action == "reload":
            launcher.pending.update(
                scope=state.scope,
                favorites=state.favorites,
                signature=state.signature,
                compact=state.compact,
                plain=plain,
                spanish=state.spanish,
            )
            return
        await _execute(state, reactor)
        if terminal and not await terminal.wait():
            return


async def explore(app: IApplication, reactor: IReactor, args: list[str]) -> int:
    """
    Start the explorer or print a noninteractive listing.

    Parameters
    ----------
    app : IApplication
        Active CLI application supplying the project and environment.
    reactor : IReactor
        Shared dispatcher resolved by the kernel.
    args : list[str]
        Session options without the launcher and command name.

    Returns
    -------
    int
        Zero on clean exit, or the session argument parser's exit status.
    """
    stop_startup_feedback()
    try:
        options = _parser().parse_args(args)
    # argparse exits on help and invalid input. Return its code to the CLI kernel.
    except SystemExit as exit_request:  # NOSONAR(S5754)
        return int(exit_request.code or 0)

    saved = launcher.resume
    catalog = await load_catalog(reactor)
    state = Explorer(
        catalog,
        app.basePath.name,
        _public(app.config("app.env")),
        _public(app.config("database.default")) or "?",
        spanish=bool(saved.get("spanish", options.lang == "es")),
        compact=bool(saved.get("compact", options.compact)),
    )
    scope = saved.get("scope")
    if scope in SCOPES:
        state.scope = str(scope)
    favorites = saved.get("favorites")
    if isinstance(favorites, list):
        state.favorites = [name for name in favorites if name in catalog.entries]
    if not all(stream and stream.isatty() for stream in (sys.stdin, sys.stdout)):
        state.rows = catalog.search("")
        _listing(state)
        return 0
    await state.refresh(str(saved.get("signature", "")))
    if "reactor" in catalog.entries:
        state.message = state.text(
            "Project also defines reactor. Use :run reactor to select it.",
            "El proyecto también define reactor. Selecciónalo con :run reactor.",
        )
    plain = options.plain or os.environ.get("TERM", "").lower() == "dumb"
    await _session(state, reactor, plain=plain)
    return 0
