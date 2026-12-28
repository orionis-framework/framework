"""
Render the Reactor explorer in terminal cells, independent of the event loop.

Measure labels in screen columns so wide characters fit within each panel.
"""

from __future__ import annotations

from typing import TYPE_CHECKING
from prompt_toolkit.utils import get_cwidth
from orionis.console.interactive.policy import needs_process
from orionis.console.interactive.state import SCOPES
from orionis.metadata import framework

if TYPE_CHECKING:
    from orionis.console.interactive.arguments import Field
    from orionis.console.interactive.state import Explorer

type Line = list[tuple[str, str]]
"""
Represent a terminal row as ordered style and text fragments.
"""
INK = "#dceafb"
"""
Style ordinary labels and input values.
"""
MUTED = "#97aec9"
"""
Soften secondary descriptions and keyboard hints.
"""
EDGE = "#476886"
"""
Draw borders and separators between panels.
"""
GOLD = "bold #ffce64"
"""
Emphasize favorites, requirements and environment labels.
"""
CYAN = "bold #60e1ff"
"""
Highlight headings, shortcuts and active controls.
"""
GREEN = "#62e4b5"
"""
Mark successful results and application registrations.
"""
BLUE = "#78aaff"
"""
Identify built-in commands and the lower title row.
"""
LILAC = "#c6abff"
"""
Distinguish optional arguments from required fields.
"""
RED = "bold #ff867c"
"""
Highlight errors and production targets.
"""
SELECT = "bg:#123854"
"""
Shade the focused item in a list or form.
"""
PRIMARY = "bold bg:#60e1ff #081523"
"""
Highlight the selected confirmation action.
"""
_MIN_DUAL = 120
"""
Require enough columns to show the catalog and details together.
"""
_TALL = 30
"""
Reserve enough rows for the expanded header and both panels.
"""
_WIDE = 54
"""
Switch to full labels when sufficient columns are available.
"""
_MIN_WIDTH = 36
"""
Reserve space for essential controls and the terminal margin.
"""
_MIN_ROWS = 12
"""
Require enough rows for the review prompt and its actions.
"""
_MIN_FIELD_ROWS = 3
"""
Keep editable controls visible in short detail panels.
"""
_MARKER = "\u276f"
"""
Identify the selected item without relying on color.
"""
_CHECK = "\u00d7"
"""
Indicate an enabled checkbox using a single terminal cell.
"""
_TITLE = (
    "█▀▀█  █▀▀▀  ▄▀▀▄  █▀▀▀  ▀█▀  █▀▀█  █▀▀█",
    "█▄▄▀  █▀▀   █▄▄█  █      █   █  █  █▄▄▀",
    "█  █  █▄▄▄  █  █  █▄▄▄   █   █▄▄█  █  █",
)
"""
Draw the three rows of the expanded Reactor title.
"""
_ASCII = str.maketrans(
    {
        "╭": "+",
        "╮": "+",
        "╰": "+",
        "╯": "+",
        "─": "-",
        "│": "|",
        "▏": "|",
        "◆": "*",
        "●": "*",
        _MARKER: ">",
        "↵": "<",
        "★": "*",
        "☆": "+",
        "↑": "^",
        "↓": "v",
        "←": "<",
        "→": ">",
        "·": ".",
        "…": "~",
        "▌": "|",
        "✔": "+",
        "▶": ">",
        _CHECK: "x",
        "•": "*",
        "⚠": "!",
    },
)
"""
Replace decorative characters on terminals with limited encodings.
"""


def clean(value: str) -> str:
    """
    Replace terminal control characters in application-supplied labels.

    Parameters
    ----------
    value : str
        Text supplied by the application.

    Returns
    -------
    str
        Display text with nonprintable characters replaced by spaces.
    """
    return (
        value
        if value.isprintable()
        else "".join(c if c.isprintable() else " " for c in value)
    )


def _clip(value: str, width: int) -> str:
    """
    Truncate a label without splitting a wide terminal character.

    Parameters
    ----------
    value : str
        Text supplied by the application.
    width : int
        Available width in terminal cells.

    Returns
    -------
    str
        Original text or a shortened label ending in an ellipsis.
    """
    if get_cwidth(value) <= width:
        return value
    if width < 1:
        return ""
    if value.isascii():
        return value[: width - 1] + "…"
    end = 0
    used = 1
    for char in value:
        used += get_cwidth(char)
        if used > width:
            break
        end += 1
    return value[:end] + "…"


def _pad(line: Line, width: int, base: str = "") -> Line:
    """
    Bound a styled line to an exact number of columns.

    Parameters
    ----------
    line : Line
        Styled text fragments.
    width : int
        Available width in terminal cells.
    base : str, optional
        Background style for every cell in the row.

    Returns
    -------
    Line
        Styled row clipped or padded to the requested width.
    """
    result = []
    left = width
    for style, text in line:
        if left <= 0:
            break
        value = _clip(clean(text), left)
        result.append((f"{base} {style}".strip(), value))
        left -= get_cwidth(value)
    if left > 0:
        result.append((base, " " * left))
    return result


def _wrap(text: str, width: int, style: str = MUTED) -> list[Line]:
    """
    Wrap help and preview text at word boundaries.

    Parameters
    ----------
    text : str
        Text to display.
    width : int
        Available width in terminal cells.
    style : str, optional
        Style of the wrapped text.

    Returns
    -------
    list[Line]
        Styled rows fitting the available width.
    """
    lines = []
    row = ""
    for token in clean(text).split():
        word = token
        if row and get_cwidth(row + " " + word) > width:
            lines.append([(style, row)])
            row = ""
        while get_cwidth(word) > width:
            chunk = _clip(word, width).removesuffix("…")
            lines.append([(style, chunk)])
            word = word[len(chunk) :]
        row = f"{row} {word}".strip()
    if row:
        lines.append([(style, row)])
    return lines


def _header(state: Explorer, width: int, *, large: bool) -> list[Line]:
    """
    Show project identity and keep the environment visible without color.

    Parameters
    ----------
    state : Explorer
        Session state and localized interface labels.
    width : int
        Available width in terminal cells.
    large : bool
        Include the multi-line title and session status.

    Returns
    -------
    list[Line]
        Compact or expanded project header.
    """
    production = state.environment.lower() in {"production", "prod"}
    env = state.environment.upper() if production else state.environment
    version = f"v{framework.VERSION}"
    detail = f"O R I O N I S   {version}" if width >= _WIDE else version
    # Bound the project before fitting the header so production stays visible.
    reserved = get_cwidth(_TITLE[0] if large else "REACTOR " + detail) + 2
    space = width - reserved - 4
    env = _clip(clean(env), space)
    project = _clip(clean(state.project), space - get_cwidth(env))
    tag = [(INK, project), (EDGE, " / "), (RED if production else GOLD, env)]
    tag_start = width - sum(get_cwidth(s) for _, s in tag) - 1
    if not large:
        left = [(CYAN, " REACTOR "), (MUTED, detail)]
        return [_pad(left, tag_start) + tag]
    status = "● " + state.text("Session active", "Sesión activa")
    status_start = width - get_cwidth(status) - 1
    return [
        [(CYAN, " " + _TITLE[0])],
        _pad([(CYAN, " " + _TITLE[1])], tag_start) + tag,
        [*_pad([(BLUE, " " + _TITLE[2])], status_start), (GREEN, status)],
        [(MUTED, " " + detail)],
    ]


def _origin(state: Explorer, origin: str) -> tuple[str, str]:
    """
    Label the effective registration without inferring it from the name.

    Parameters
    ----------
    state : Explorer
        Session state and localized interface labels.
    origin : str
        Origin recorded for the effective command.

    Returns
    -------
    tuple[str, str]
        Style and localized origin label.
    """
    if origin == "core":
        return BLUE, state.text("Native", "Nativo")
    if origin == "unknown":
        return MUTED, state.text("Unknown", "Otro")
    return GREEN, state.text("Project", "Proyecto")


def _frame(title: str, body: list[Line], width: int, height: int) -> list[Line]:
    """
    Enclose a scrollable region without a trailing blank line.

    Parameters
    ----------
    title : str
        Panel heading.
    body : list[Line]
        Rows to enclose in the panel.
    width : int
        Available width in terminal cells.
    height : int
        Available height in rows.

    Returns
    -------
    list[Line]
        Bordered rows containing the visible portion of the panel.
    """
    inner = width - 4
    heading = _clip(title, width - 7)
    lines = [
        [
            (EDGE, "╭─ "),
            (CYAN, heading),
            (EDGE, " " + "─" * (width - get_cwidth(heading) - 5) + "╮"),
        ],
    ]
    for idx in range(height - 2):
        row = body[idx] if idx < len(body) else []
        lines.append([(EDGE, "│ "), *_pad(row, inner), (EDGE, " │")])
    lines.append([(EDGE, "╰" + "─" * (width - 2) + "╯")])
    return lines


def _tabs(state: Explorer, width: int) -> Line:
    """
    Render filter counts from the active catalog.

    Parameters
    ----------
    state : Explorer
        Session state and localized interface labels.
    width : int
        Available width in terminal cells.

    Returns
    -------
    Line
        Scope labels and counts with the current filter highlighted.
    """
    t = state.text
    labels = [
        t("All", "Todos"),
        t("Native", "Nativos"),
        t("Project", "Proyecto"),
        t("Favorites", "Favoritos"),
    ]
    counts = [
        len(state.catalog.entries),
        len(state.catalog.search("", "core")),
        len(state.catalog.search("", "project")),
        len(state.favorites),
    ]
    result = []
    for scope, label, total in zip(SCOPES, labels, counts, strict=True):
        name = label if width >= _WIDE else label[:3]
        if scope == state.scope:
            result.append((PRIMARY, f"[{name} {total}]"))
        else:
            result.append((MUTED, f" {name} {total} "))
    return result


def _matched(text: str, query: str, style: str) -> Line:
    """
    Highlight literal search hits inside a public command label.

    Parameters
    ----------
    text : str
        Signature or description provided by the catalog.
    query : str
        Search text or a complete invocation.
    style : str
        Text style before and after the match.

    Returns
    -------
    Line
        Label with the matched substring in the accent color.
    """
    needle = query.strip()
    pos = text.lower().find(needle.lower()) if needle else -1
    if pos < 0:
        return [(style, text)]
    end = pos + len(needle)
    return [(style, text[:pos]), (GOLD, text[pos:end]), (style, text[end:])]


def _row(state: Explorer, index: int, width: int) -> Line:
    """
    Draw a signature, a short description and the effective origin.

    Parameters
    ----------
    state : Explorer
        Session state and localized interface labels.
    index : int
        Position in the filtered catalog.
    width : int
        Available width in terminal cells.

    Returns
    -------
    Line
        Command row with selection and favorite indicators.
    """
    item = state.rows[index]
    selected = index == state.index
    origin, label = _origin(state, item.origin)
    sig_width = min(25, width - 16)
    line = [
        (CYAN, _MARKER + " " if selected else "  "),
        (GOLD, "★ " if item.signature in state.favorites else "  "),
    ]
    line += _pad(
        _matched(item.signature, state.query, CYAN if selected else INK),
        sig_width,
    )
    if width > _WIDE:
        line += _matched(
            " " + item.description,
            state.query,
            INK if selected else MUTED,
        )
    return _pad(
        [*_pad(line, width - 10), (origin, label.rjust(10))],
        width,
        SELECT if selected else "",
    )


def _catalog(state: Explorer, width: int, height: int) -> list[Line]:
    """
    Keep the selected row inside the viewport when the terminal resizes.

    Parameters
    ----------
    state : Explorer
        Session state and localized interface labels.
    width : int
        Available width in terminal cells.
    height : int
        Available height in rows.

    Returns
    -------
    list[Line]
        Framed command list centered on the current selection.
    """
    t = state.text
    inner = width - 4
    body = [_tabs(state, inner), [(EDGE, "─" * inner)]]
    total = len(state.rows)
    size = max(1, height - 5)
    first = min(max(0, total - size), max(0, state.index - size // 2))
    body.extend(_row(state, i, inner) for i in range(first, min(first + size, total)))
    if not total:
        body.append(
            [
                (
                    MUTED,
                    t(
                        "No matches. Esc clears the filter.",
                        "Sin resultados. Esc limpia el filtro.",
                    ),
                ),
            ],
        )
    body.extend([] for _ in range(height - 3 - len(body)))
    body.append(
        [
            (MUTED, f"{state.index + 1 if total else 0} / {total}"),
            (EDGE, "   ·   "),
            (MUTED, t("Tab  Filter", "Tab  Filtro")),
        ],
    )
    return _frame(t("COMMANDS", "COMANDOS"), body, width, height)


def _caret(text: str, pos: int, width: int) -> str:
    """
    Scroll the active editor horizontally to keep the caret visible.

    Parameters
    ----------
    text : str
        Text to display.
    pos : int
        Insertion index in the field value.
    width : int
        Available width in terminal cells.

    Returns
    -------
    str
        Visible input with a marker at the insertion point.
    """
    start = pos
    remaining = width - 1
    while start > 0:
        remaining -= get_cwidth(text[start - 1])
        if remaining < 0:
            break
        start -= 1
    return text[start:pos] + "▌" + text[pos:]


def _choices(state: Explorer, item: Field, room: int) -> Line:
    """
    Show short lists of allowed values and compact long selectors.

    Parameters
    ----------
    state : Explorer
        Current interface locale.
    item : Field
        Selected argument declaration.
    room : int
        Available cell count after the field label.

    Returns
    -------
    Line
        Choice labels with the active value marked in text and color.
    """
    default = state.text("default", "original")
    if item.sensitive:
        return [(MUTED, "[hidden]" if item.value else default)]
    result = [
        (
            CYAN if value == item.value else MUTED,
            "[" + (value or default) + "] "
            if value == item.value
            else (value or default) + " ",
        )
        for value in ("", *item.choices)
    ]
    if sum(get_cwidth(text) for _, text in result) <= room:
        return result
    return [(CYAN, "← " + (item.value or default) + " →")]


def _field(state: Explorer, item: Field, width: int) -> Line:
    """
    Render one option without disclosing sensitive input.

    Parameters
    ----------
    state : Explorer
        Session state and localized interface labels.
    item : Field
        Argument field to display.
    width : int
        Available width in terminal cells.

    Returns
    -------
    Line
        Styled field with its public label and masked input if needed.
    """
    on = state.current is item
    marker = _MARKER + " " if on else "  "
    label = item.label + (" *" if item.required else "")
    row = [(CYAN, marker), (GOLD if item.required else LILAC, label + " ")]
    room = max(4, width - get_cwidth(label) - 3)
    if item.kind == "flag":
        check = (GREEN, f"[{_CHECK}] ") if item.value else (MUTED, "[ ] ")
        row.extend([check, (MUTED, item.help)])
    elif item.kind == "choice":
        row.extend(_choices(state, item, room))
    else:
        value = "•" * len(item.value) if item.sensitive else item.value
        row.append(
            (INK, _caret(value, state.cursor, room) if on else value or item.help),
        )
    return _pad(row, width, SELECT if on else "")


def _detail(state: Explorer, width: int, height: int) -> list[Line]:
    """
    Lay out argument fields and reserve room for the command preview.

    Parameters
    ----------
    state : Explorer
        Session state and localized interface labels.
    width : int
        Available width in terminal cells.
    height : int
        Available height in rows.

    Returns
    -------
    list[Line]
        Selected command, visible arguments and execution preview.
    """
    t = state.text
    entry = state.entry
    if entry is None:
        return _frame(t("DETAIL", "DETALLE"), [], width, height)
    inner = width - 4
    mode = state.isolated or (entry.origin == "core" and needs_process(entry.signature))
    tag = t("Process", "Proceso") if mode else t("Session", "Sesión")
    origin, source = _origin(state, entry.origin)
    title = [(origin, "◆ " + source), (EDGE, "  /  "), (MUTED, tag)]
    if entry.signature in state.favorites:
        title.append((GOLD, "  ★"))
    top = [title, [(CYAN, entry.signature)]]
    top.extend(_wrap(entry.description, inner)[:2])
    if entry.source and entry.origin != "core":
        top.append([(GREEN, entry.source)])
    top.append([(EDGE, "─" * inner)])
    preview = state.form.preview(entry.signature).removeprefix("orionis ")
    tail = [[(EDGE, "─" * inner)], [(MUTED, t("PREVIEW", "VISTA PREVIA"))]]
    tail.extend(_wrap(_MARKER + " " + preview, inner, CYAN)[:2])
    tail.append(
        [
            (
                PRIMARY,
                " ↵  "
                + (t("Run", "Ejecutar") if state.edit else t("Prepare", "Preparar"))
                + " ",
            ),
            (MUTED, t("   F1 Help", "   F1 Ayuda")),
        ],
    )
    fields = state.form.fields
    if len(top) + len(tail) + 2 > height - 2:
        top = top[:2]
        tail = tail[-2:]
    room = max(1, height - 2 - len(top) - len(tail))
    active = state.current
    help_lines = (
        _wrap(active.help, inner)[:2] if active and room > _MIN_FIELD_ROWS else []
    )
    room -= len(help_lines)
    first = max(0, min(len(fields) - room, state.focus - room // 2))
    group = [_field(state, f, inner) for f in fields[first : first + room]]
    if not fields:
        group.append([(MUTED, t("No options required", "Sin opciones obligatorias"))])
    group.extend([] for _ in range(room - len(group)))
    title = t("PREPARE", "PREPARAR") if state.edit else t("DETAIL", "DETALLE")
    return _frame(title, top + group + help_lines + tail, width, height)


def _help(state: Explorer, width: int) -> list[Line]:
    """
    Describe the command and session controls without running --help.

    Parameters
    ----------
    state : Explorer
        Session state and localized interface labels.
    width : int
        Available width in terminal cells.

    Returns
    -------
    list[Line]
        Command metadata and keyboard shortcuts.
    """
    t = state.text
    lines = [[(CYAN, state.signature)]]
    if state.entry:
        lines.extend(_wrap(state.entry.description, width))
    for item in state.form.fields:
        labels = ", ".join(item.options) or item.label
        lines.extend(_wrap(labels + (" *" if item.required else ""), width, GOLD))
        lines.extend(_wrap(item.help, width))
        if item.choices and not item.sensitive:
            lines.extend(_wrap(" | ".join(item.choices), width, GREEN))
    lines.extend(
        [
            [(EDGE, "─" * width)],
            [(CYAN, "↑ ↓   Tab / Shift+Tab   ← →   Space")],
            [
                (
                    MUTED,
                    t(
                        "Move, change fields and toggle options.",
                        "Recorre campos y alterna opciones.",
                    ),
                ),
            ],
            [
                (
                    INK,
                    t(
                        "F2  Compact view    F4  Favorite    F6  History",
                        "F2  Compacta    F4  Favorito    F6  Historial",
                    ),
                ),
            ],
            [
                (
                    INK,
                    t(
                        "F7  Isolate command    F5  Reload    Esc  Back",
                        "F7  Aislar comando    F5  Recargar    Esc  Volver",
                    ),
                ),
            ],
            [(CYAN, ":run <command>   :isolated <command>")],
            [(CYAN, ":help   :view   :favorites   :history   :reload   :exit")],
        ],
    )
    return lines


def _warning(state: Explorer, width: int) -> list[Line]:
    """
    Explain the impact and focus cancellation by default.

    Parameters
    ----------
    state : Explorer
        Session state and localized interface labels.
    width : int
        Available width in terminal cells.

    Returns
    -------
    list[Line]
        Review message, operation context and confirmation controls.
    """
    t = state.text
    msg = t(
        "Project command. Review its effects before running it.",
        "Comando del proyecto. Revisa sus efectos antes de ejecutarlo.",
    )
    if state.signature == "db:wipe":
        msg = t(
            "All tables, views and types will be removed.",
            "Se eliminarán todas las tablas, vistas y tipos.",
        )
    elif state.modal == "danger":
        msg = t(
            "This action can change data or service availability.",
            "Esta acción puede modificar datos o la disponibilidad.",
        )
    lines = _wrap(msg, width, RED)
    if state.signature == "db:wipe":
        connection = (
            next(
                (
                    "[hidden]" if item.sensitive else item.value
                    for item in state.form.fields
                    if "--database" in item.options
                ),
                "",
            )
            or state.connection
        )
        lines.append([(GOLD, t("Connection: ", "Conexión: ") + connection)])
    lines.extend(_wrap(state.form.preview(state.signature), width, CYAN))
    lines.extend(_wrap(state.environment + " / " + state.project, width, GOLD))
    cancel, proceed = t("Cancel", "Cancelar"), t("Continue", "Continuar")
    lines.extend(
        [
            [],
            [
                (
                    PRIMARY if not state.offset else MUTED,
                    f"[{cancel}]" if not state.offset else f" {cancel} ",
                ),
                (INK, "   "),
                (
                    PRIMARY if state.offset else RED,
                    f"[{proceed}]" if state.offset else f" {proceed} ",
                ),
            ],
            [
                (
                    MUTED,
                    t(
                        "Tab  Select   Enter  Confirm   Esc  Back",
                        "Tab  Elegir   Enter  Confirmar   Esc  Volver",
                    ),
                ),
            ],
        ],
    )
    return lines


def _history(state: Explorer, width: int, size: int) -> list[Line]:
    """
    Render the visible history without including command arguments.

    Parameters
    ----------
    state : Explorer
        Session records and selected index.
    width, size : int
        Available columns and rows in the dialog.

    Returns
    -------
    list[Line]
        Recent command signatures and their execution results.
    """
    if not state.history:
        message = state.text(
            "No recent commands.",
            "Todavía no hay comandos recientes.",
        )
        return [[(MUTED, message)]]
    first = max(0, state.offset - size + 1)
    result = []
    for index in range(first, min(len(state.history), first + size)):
        row = state.history[index]
        selected = index == state.offset
        marker = _MARKER + " " if selected else "  "
        result.append(
            _pad(
                [
                    (CYAN if selected else INK, marker + row.signature),
                    (
                        RED if row.code else GREEN,
                        f"   [{row.code}]  {row.milliseconds:.1f} ms",
                    ),
                ],
                width,
                SELECT if selected else "",
            ),
        )
    return result


def _dialog(state: Explorer, width: int, height: int) -> list[Line]:
    """
    Show history, contextual help or a confirmation in the same screen.

    Parameters
    ----------
    state : Explorer
        Session state and localized interface labels.
    width : int
        Available width in terminal cells.
    height : int
        Available height in rows.

    Returns
    -------
    list[Line]
        Framed content of the active modal dialog.
    """
    t = state.text
    size = height - 2
    inner = width - 4
    title = t("REVIEW", "REVISAR")
    if state.modal == "history":
        title = t("HISTORY", "HISTORIAL")
        body = _history(state, inner, size)
    elif state.modal == "help":
        title = t("HELP", "AYUDA")
        rows = _help(state, inner)
        state.offset = min(state.offset, max(0, len(rows) - size))
        body = rows[state.offset : state.offset + size]
    elif state.modal == "protocol":
        title = "MCP / STDIO"
        body = _wrap(
            t(
                "Use a dedicated MCP client. STDIO cannot be shared "
                "with the interactive terminal.",
                "Usa un cliente MCP dedicado. STDIO no se puede compartir "
                "con la terminal interactiva.",
            ),
            inner,
        )
        body += _wrap("uv run " + state.form.preview(state.signature), inner, CYAN)
    else:
        body = _warning(state, inner)
        if len(body) > size:
            body = body[: size - 2] + body[-2:]
    return _frame(title, body, width, height)


def _keys(state: Explorer) -> Line:
    """
    Show the most useful actions for the current keyboard focus.

    Parameters
    ----------
    state : Explorer
        Session state and localized interface labels.

    Returns
    -------
    Line
        Localized shortcut hints for the active view.
    """
    t = state.text
    hints = [
        ("↑↓", t("Move", "Mover")),
        ("↵", t("Prepare", "Preparar")),
        ("Tab", t("Filter", "Filtro")),
        ("Esc", t("Back", "Volver")),
    ]
    if state.edit:
        hints = [
            ("↵", t("Run", "Ejecutar")),
            ("Tab", t("Fields", "Campos")),
            ("←→", t("Change", "Cambiar")),
            ("Esc", t("Back", "Volver")),
            ("F7", t("Isolate", "Aislar")),
        ]
    hints.extend(
        [
            ("F1", t("Help", "Ayuda")),
            ("F2", t("Compact", "Compacta")),
            ("F4", t("Star", "Fijar")),
            ("F5", t("Reload", "Recargar")),
            ("F6", t("History", "Historial")),
        ],
    )
    if state.modal:
        hints = [
            ("Esc", t("Back", "Volver")),
            ("↑↓", t("Move", "Mover")),
            ("Tab", t("Select", "Elegir")),
            ("↵", t("Confirm", "Confirmar")),
        ]
    return [
        (style, value)
        for key, title in hints
        for style, value in ((CYAN, key), (INK, " " + title + "  "))
    ]


def _status(state: Explorer) -> Line:
    """
    Summarize the previous result without retaining command output.

    Parameters
    ----------
    state : Explorer
        Session state and localized interface labels.

    Returns
    -------
    Line
        Error, reload notice or latest command result.
    """
    if state.message:
        return [(RED, state.message)]
    if state.stale:
        return [
            (
                GOLD,
                state.text(
                    "Project changed. F5 to reload.",
                    "El proyecto cambió. F5 para recargar.",
                ),
            ),
        ]
    if state.history:
        last = state.history[0]
        return [
            (
                GREEN if last.code == 0 else RED,
                f"[{last.code}]  {last.signature}   {last.milliseconds:.1f} ms",
            ),
        ]
    return []


def _panels(state: Explorer, width: int, height: int, *, dual: bool) -> list[Line]:
    """
    Select a compact or two-column layout without losing focus.

    Parameters
    ----------
    state : Explorer
        Session state and localized interface labels.
    width : int
        Available width in terminal cells.
    height : int
        Available height in rows.
    dual : bool
        Display the catalog and detail panels side by side.

    Returns
    -------
    list[Line]
        Visible panels or the active modal dialog.
    """
    if state.modal:
        return _dialog(state, width, height)
    if not dual:
        return (_detail if state.edit else _catalog)(state, width, height)
    left = int(width * 0.56)
    catalog = _catalog(state, left, height)
    detail = _detail(state, width - left - 1, height)
    return [[*a, (INK, " "), *b] for a, b in zip(catalog, detail, strict=True)]


def fits_screen(columns: int, rows: int) -> bool:
    """
    Check whether the terminal can display the command and action controls.

    Parameters
    ----------
    columns, rows : int
        Current terminal dimensions.

    Returns
    -------
    bool
        Whether the interactive view fits after reserving the last column.
    """
    return columns > _MIN_WIDTH and rows >= _MIN_ROWS


def _search(state: Explorer, width: int) -> Line:
    """
    Show the current search without revealing command arguments.

    Parameters
    ----------
    state : Explorer
        Active search, input focus and cursor.
    width : int
        Available terminal columns.

    Returns
    -------
    Line
        Search bar with the caret or an input hint.
    """
    visible = state.searchText
    if not state.edit and not state.modal:
        visible = _caret(visible, min(len(visible), state.cursor), width - 6)
    search = [(CYAN, f" {_MARKER} "), (INK, visible)]
    if not state.query:
        hint = state.text(
            " Search by command, alias or description…",
            " Buscar por comando, alias o descripción…",
        )
        search.append((MUTED, hint))
    return _pad(search, width, "bg:#10243b")


def _ascii_text(fragment: str) -> str:
    """
    Preserve the measured column width on ASCII terminals.

    Parameters
    ----------
    fragment : str
        Printable text already fitted to its row.

    Returns
    -------
    str
        Portable symbols with one placeholder per unsupported display cell.
    """
    if fragment.isascii():
        return fragment
    return "".join(
        char if char.isascii() else "?" * get_cwidth(char)
        for char in fragment.translate(_ASCII)
    )


def render(
    state: Explorer,
    columns: int,
    rows: int,
    *,
    ascii_only: bool = False,
) -> Line:
    """
    Produce bounded prompt-toolkit fragments for the current terminal size.

    Parameters
    ----------
    state : Explorer
        Session selection and form values.
    columns, rows : int
        Current console dimensions.
    ascii_only : bool, optional
        Substitute portable symbols and remove unsupported characters.

    Returns
    -------
    list of tuple
        Literal text fragments with no terminal escape sequences.
    """
    t = state.text
    width = max(1, columns - 1)
    dual = columns >= _MIN_DUAL and rows >= _TALL and not state.compact
    if not fits_screen(columns, rows):
        lines = [
            [(CYAN, "REACTOR")],
            [
                (
                    MUTED,
                    t(
                        "Enlarge terminal or use --plain",
                        "Amplía la terminal o usa --plain",
                    ),
                ),
            ],
            [(INK, "Esc")],
        ]
    else:
        lines = _header(state, width, large=dual and not ascii_only)
        lines.append(_search(state, width))
        lines.extend(_panels(state, width, rows - len(lines) - 2, dual=dual))
        lines.extend([_status(state) or [(EDGE, "─" * width)], _keys(state)])
    result = []
    for i, line in enumerate(lines[:rows]):
        if i:
            result.append(("", "\n"))
        for style, fragment in _pad(line, width):
            text = fragment
            if ascii_only:
                text = _ascii_text(fragment)
            result.append((style, text))
    return result
