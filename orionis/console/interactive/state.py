"""
Keep one Explorer session independent of the terminal implementation.

Translate keyboard events into edits, selections and execution requests.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from orionis.console.interactive.arguments import Form, build_form, split_line
from orionis.console.interactive.policy import is_destructive, is_protocol

if TYPE_CHECKING:
    from orionis.console.interactive.arguments import Field
    from orionis.console.interactive.catalog import Catalog, Entry

SCOPES = ("all", "core", "project", "favorites")
"""
Order the catalog filters used by keyboard navigation.
"""
_INPUT_LIMIT = 4096
"""
Bound the length of a search or manually edited field.
"""
_ISOLATED = ":isolated "
"""
Request a foreground process for a single invocation.
"""
_DIRECT = (":run ", _ISOLATED, "uv run orionis ", "orionis ")
"""
Recognize input prefixes that require an exact command signature.
"""
_ACTIONS = {
    ":exit": "exit",
    ":reload": "reload",
    ":history": "history",
    ":view": "compact",
    ":help": "help",
    ":favorites": "favorites",
}
"""
Map typed session actions to their keyboard equivalents.
"""


@dataclass(frozen=True, slots=True)
class Record:
    """
    Keep only a public command identifier, status, and duration.

    Exclude argument values and output from the session history.
    """

    signature: str
    """
    Identify the completed command without storing its arguments.
    """
    code: int
    """
    Record the exit status reported by the dispatcher.
    """
    milliseconds: float
    """
    Measure elapsed time from dispatch to completion.
    """


@dataclass(slots=True)
class Explorer:
    """
    Share selection, editing and confirmation state between terminal views.

    Keep the active form separate from the history of completed commands.
    """

    catalog: Catalog
    """
    Resolve visible commands and their argument definitions.
    """
    project: str
    """
    Display the name of the active project directory.
    """
    environment: str
    """
    Identify the target environment during command review.
    """
    connection: str
    """
    Show the default database connection during destructive operations.
    """
    spanish: bool = False
    """
    Select Spanish labels only when explicitly requested.
    """
    compact: bool = False
    """
    Prefer a single panel even on wide terminals.
    """
    favorites: list[str] = field(default_factory=list)
    """
    Keep pinned signatures in the user's preferred order.
    """
    history: deque[Record] = field(default_factory=lambda: deque(maxlen=100))
    """
    Keep the latest 100 results without arguments or command output.
    """
    scope: str = "all"
    """
    Select the active origin or favorites filter.
    """
    query: str = field(default="", repr=False)
    """
    Hold the current search text outside diagnostic representations.
    """
    rows: list[Entry] = field(default_factory=list)
    """
    Store the ordered results of the current search.
    """
    index: int = 0
    """
    Select a row within the filtered catalog.
    """
    edit: bool = False
    """
    Route input to the form while a command is being prepared.
    """
    form: Form = field(default_factory=lambda: build_form(None, []))
    """
    Hold the selected command's editable arguments.
    """
    focus: int = 0
    """
    Select a field or the run button at the end of the form.
    """
    cursor: int = 0
    """
    Track the insertion point in the active input.
    """
    isolated: bool = False
    """
    Request a new process for the prepared command.
    """
    modal: str = ""
    """
    Identify the dialog that currently owns keyboard input.
    """
    offset: int = 0
    """
    Track the selected history entry, confirmation or help position.
    """
    message: str = ""
    """
    Display the latest validation error or session notice.
    """
    stale: bool = False
    """
    Suggest a reload after a command changes project definitions.
    """
    unavailable: bool = False
    """
    Prevent execution when the selected parser cannot be loaded.
    """
    _loaded: str = ""
    """
    Avoid resolving the same argument definitions on every keystroke.
    """

    def text(self, english: str, spanish: str) -> str:
        """
        Select a label in the current session's interface language.

        Parameters
        ----------
        english, spanish : str
            Translations of a console label.

        Returns
        -------
        str
            Localized interface text.
        """
        return spanish if self.spanish else english

    @property
    def entry(self) -> Entry | None:
        """
        Return the selected catalog item, if any.

        Returns
        -------
        Entry or None
            Command selected in the filtered catalog, when available.
        """
        return self.rows[self.index] if self.rows else None

    @property
    def signature(self) -> str:
        """
        Return the canonical signature of the selected row.

        Returns
        -------
        str
            Command name or an empty string for an empty selection.
        """
        return self.entry.signature if self.entry else ""

    @property
    def current(self) -> Field | None:
        """
        Return the focused input, or None for the run button.

        Returns
        -------
        Field or None
            Editable field at the cursor, if present.
        """
        if self.edit and self.focus < len(self.form.fields):
            return self.form.fields[self.focus]
        return None

    def command(self) -> tuple[str, str]:
        """
        Separate a full invocation from a free-text catalog query.

        Returns
        -------
        tuple[str, str]
            Resolved signature and unparsed argument text.
        """
        line = self.query.strip()
        for prefix in _DIRECT:
            if line.startswith(prefix):
                line = line[len(prefix) :].lstrip()
                break
        name, _, rest = line.partition(" ")
        return self.catalog.resolve(name), rest.strip()

    @property
    def searchText(self) -> str:
        """
        Hide arguments while a command line is being entered.

        Returns
        -------
        str
            Search text with any argument tail hidden.
        """
        name, rest = self.command()
        if rest and name in self.catalog.entries:
            return name + " …"
        return self.query

    async def refresh(self, keep: str = "") -> None:
        """
        Update the filtered list and describe only the selected signature.

        Parameters
        ----------
        keep : str
            Signature to keep selected after filtering the catalog.

        Returns
        -------
        None
            Keep the preferred signature when it still matches.
        """
        name, rest = self.command()
        needle = self.query.strip()
        if name in self.catalog.entries and (rest or name != needle):
            needle = name
        if needle.startswith(":") and name not in self.catalog.entries:
            needle = ""
        self.rows = self.catalog.search(needle, self.scope, self.favorites)
        self.index = next(
            (i for i, row in enumerate(self.rows) if row.signature == keep),
            0,
        )
        await self._describe()

    async def _describe(self, tokens: list[str] | None = None) -> None:
        """
        Build a form for the current signature without invoking its handler.

        Parameters
        ----------
        tokens : list[str] or None
            Literal command-line values to edit, if supplied.

        Returns
        -------
        None
            Replace the form without caching private input.
        """
        signature = self.signature
        if self._loaded == signature and tokens is None:
            return
        self._loaded = signature
        self.unavailable = False
        try:
            parser = await self.catalog.parser(signature) if signature else None
            self.form = build_form(parser, tokens or [])
        except Exception:  # noqa: BLE001 - a broken plug-in must not disable browsing.
            self.form = build_form(None, [])
            self.unavailable = True
            self.message = self.text(
                "Cannot read this command's options.",
                "No se pudieron leer las opciones.",
            )

    async def _prepare(self) -> None:
        """
        Convert an exact invocation or the selected row into editable fields.

        Returns
        -------
        None
            Focus the first field, or report a parsing error.
        """
        if not self.entry or self.unavailable:
            return
        name, args = self.command()
        query = self.query.lstrip()
        exact = query.startswith(_DIRECT) or (args and name in self.catalog.entries)
        if exact and name != self.signature:
            self.message = self.text(
                "Use an exact command name.",
                "Escribe la firma exacta.",
            )
            return
        try:
            tokens = split_line(args) if name == self.signature else []
        except ValueError:
            self.message = self.text("Check quoted arguments.", "Revisa las comillas.")
            return
        options = tokens[: tokens.index("--")] if "--" in tokens else tokens
        if "-h" in options or "--help" in options:
            self.modal = "help"
            self.offset = 0
            return
        if tokens:
            await self._describe(tokens)
        if self.unavailable:
            return
        self.isolated = query.startswith(_ISOLATED)
        if exact:
            # Never retain arguments when the form is discarded.
            self.query = name
        self.edit = True
        self.focus = 0
        self.cursor = len(self.current.value) if self.current else 0

    async def reset(self) -> None:
        """
        Discard the editor and its values while retaining the selected row.

        Returns
        -------
        None
            Restore an empty form and return to the search prompt.
        """
        self.edit = self.isolated = False
        self.focus = self.offset = 0
        self.modal = self.message = ""
        self.cursor = len(self.query)
        self._loaded = ""
        await self.refresh(self.signature)

    def _request(self) -> str | None:
        """
        Validate form fields and require explicit review when applicable.

        Returns
        -------
        str or None
            Request dispatch only when no pending action needs review.
        """
        item = self.entry
        if item is None or self.unavailable:
            return None
        for index, item_field in enumerate(self.form.fields):
            if error := item_field.validate():
                self.focus = index
                self.cursor = len(item_field.value)
                self.message = self.text(error, f"Revisa el campo {item_field.label}.")
                return None
        if item.origin == "core" and is_protocol(item.signature):
            self.modal = "protocol"
        elif self.isolated and item.signature == "reactor":
            self.message = self.text(
                "Cannot nest Reactor.",
                "No se puede anidar Reactor.",
            )
        elif is_destructive(item.signature):
            self.modal = "danger"
        elif item.origin != "core" and not any(
            r.signature == item.signature for r in self.history
        ):
            self.modal = "review"
        else:
            return "run"
        self.offset = 0
        return None

    async def _recall(self, key: str, step: int) -> None:
        """
        Navigate command names without replaying their arguments.

        Parameters
        ----------
        key : str
            Logical key or named session action.
        step : int
            Signed number of rows or choices to move.

        Returns
        -------
        None
            Focus an earlier command with an empty argument list.
        """
        if step:
            self.offset = max(0, min(len(self.history) - 1, self.offset + step))
        elif key == "enter" and self.history:
            name = self.history[self.offset].signature
            self.modal = self.query = ""
            self.scope = "all"
            await self.reset()
            await self.refresh(name)
            if self.signature == name:
                await self._prepare()

    async def _dialog(self, key: str, step: int) -> str | None:
        """
        Handle modal selection without leaking keystrokes to the search box.

        Parameters
        ----------
        key : str
            Logical key or named session action.
        step : int
            Signed number of rows or choices to move.

        Returns
        -------
        str or None
            Request dispatch on confirmation or continue browsing.
        """
        if key in {"esc", "cancel", "help"}:
            self.modal = ""
        elif self.modal == "history":
            await self._recall(key, step)
        elif self.modal in {"danger", "review"}:
            if key in {"tab", "backtab", "left", "right"}:
                self.offset = 1 - self.offset
            elif key in {"enter", "accept"}:
                self.modal = ""
                if key == "accept" or self.offset:
                    return "run"
        elif key == "enter":
            self.modal = ""
        elif step:
            self.offset = max(0, self.offset + step)
        return None

    async def _back(self, key: str) -> str | None:
        """
        Return one level or clear the input on interrupt.

        Parameters
        ----------
        key : str
            Logical key or named session action.

        Returns
        -------
        str or None
            Request exit only at the top level of the explorer.
        """
        if self.edit:
            await self.reset()
        elif self.query or self.scope != "all":
            self.query = ""
            self.scope = "all"
            self.cursor = 0
            await self.refresh()
        elif key == "esc":
            return "exit"
        return None

    async def _select(self, key: str, step: int) -> None:
        """
        Move through the catalog, filters, or editable form.

        Parameters
        ----------
        key : str
            Logical key or named session action.
        step : int
            Signed number of rows or choices to move.

        Returns
        -------
        None
            Move focus or change the selected value.
        """
        if self.edit:
            self._selectField(key, step)
        elif step and self.rows:
            self.index = (self.index + step) % len(self.rows)
            await self._describe()
        elif key in {"tab", "backtab"}:
            self.scope = SCOPES[
                (SCOPES.index(self.scope) + (1 if key == "tab" else -1)) % len(SCOPES)
            ]
            await self.refresh()

    def _selectField(self, key: str, step: int) -> None:
        """
        Change a form choice or move focus between fields and the run button.

        Parameters
        ----------
        key : str
            Navigation key received by the form.
        step : int
            Signed distance requested by an arrow or page key.

        Returns
        -------
        None
            Keep the cursor at the end of the newly focused input.
        """
        target = self.current
        if (
            target
            and target.kind in {"flag", "choice"}
            and key in {"left", "right", "space"}
        ):
            self._toggle(target, -1 if key == "left" else 1)
        elif step or key in {"tab", "backtab"}:
            delta = step or (-1 if key == "backtab" else 1)
            self.focus = (self.focus + delta) % (len(self.form.fields) + 1)
            self.cursor = len(self.current.value) if self.current else 0

    @staticmethod
    def _toggle(item: Field, step: int) -> None:
        """
        Cycle an option and keep omitted values distinct from defaults.

        Parameters
        ----------
        item : Field
            Current checkbox or list of choices.
        step : int
            Signed number of rows or choices to move.

        Returns
        -------
        None
            Update the boolean flag or selected choice.
        """
        options = ("", "1") if item.kind == "flag" else ("", *item.choices)
        pos = options.index(item.value) if item.value in options else 0
        item.value = options[(pos + step) % len(options)]

    async def _type(self, key: str, data: str) -> None:
        """
        Edit text at the current caret without evaluating pasted lines.

        Parameters
        ----------
        key : str
            Logical key or named session action.
        data : str
            Printable text or a bracketed paste.

        Returns
        -------
        None
            Update the caret, text and matching commands.
        """
        target = self.current
        if self.edit and (target is None or target.kind not in {"text", "raw"}):
            return
        value = target.value if target else self.query
        pos = min(self.cursor, len(value))
        if key in {"left", "right", "home", "end"}:
            self.cursor = max(
                0,
                min(
                    len(value),
                    {"home": 0, "end": len(value), "left": pos - 1, "right": pos + 1}[
                        key
                    ],
                ),
            )
            return
        if key == "delete":
            value = value[:pos] + value[pos + 1 :]
        elif key == "backspace":
            value = value[: max(0, pos - 1)] + value[pos:]
            pos = max(0, pos - 1)
        elif key == "clear":
            value, pos = "", 0
        elif key in {"text", "space"}:
            if data == "/" and not self.edit and not value:
                return
            clean = "".join(c for c in data if c.isprintable())[
                : _INPUT_LIMIT - len(value)
            ]
            value = value[:pos] + clean + value[pos:]
            pos += len(clean)
        self.cursor = pos
        if target:
            target.value = value
        else:
            self.query = value
            await self.refresh()

    async def _shortcut(self, key: str) -> str | None:
        """
        Apply a session action with no command dispatch.

        Parameters
        ----------
        key : str
            Logical key or named session action.

        Returns
        -------
        str or None
            Return the lifecycle action or update the active view.
        """
        if key in {"exit", "reload"}:
            return key
        if key in {"help", "history"}:
            self.modal, self.offset = key, 0
        elif key == "fav" and self.entry:
            name = self.signature
            if name in self.favorites:
                self.favorites.remove(name)
            else:
                self.favorites.insert(0, name)
            if not self.edit:
                await self.refresh(name)
        elif key == "favorites":
            self.scope = "favorites"
            await self.refresh()
        elif key == "compact":
            self.compact = not self.compact
        elif key == "isolate" and self.edit:
            self.isolated = not self.isolated
        return None

    async def press(self, key: str, data: str = "") -> str | None:
        """
        Handle a terminal event and return any requested external action.

        Parameters
        ----------
        key : str
            Logical key or session action.
        data : str, optional
            Printable text from a key or bracketed paste.

        Returns
        -------
        str or None
            Request to run, reload, or exit, otherwise keep editing.
        """
        self.message = ""
        step = {"up": -1, "down": 1, "pageup": -8, "pagedown": 8}.get(key, 0)
        if self.modal and key != "exit":
            return await self._dialog(key, step)
        if key in {"esc", "cancel"}:
            return await self._back(key)
        query = self.query.strip()
        if (
            key == "enter"
            and not self.edit
            and query.startswith(":")
            and not query.startswith(_DIRECT)
        ):
            key = _ACTIONS.get(query, "")
            if not key:
                self.message = self.text(
                    "Unknown action. Try :help.",
                    "Acción desconocida. Usa :help.",
                )
                return None
            self.query = ""
            self.cursor = 0
            await self.refresh()
        if key == "enter":
            if self.edit:
                return self._request()
            await self._prepare()
        elif (
            step
            or key in {"tab", "backtab"}
            or (
                self.current
                and self.current.kind in {"choice", "flag"}
                and key in {"left", "right", "space"}
            )
        ):
            await self._select(key, step)
        elif key in {
            "text",
            "space",
            "left",
            "right",
            "delete",
            "home",
            "end",
            "backspace",
            "clear",
        }:
            await self._type(key, data)
        else:
            return await self._shortcut(key)
        return None
