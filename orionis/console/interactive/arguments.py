# ruff: noqa: SLF001
# argparse exposes no public iterator over the actions registered on a parser.
"""
Prepare command arguments without invoking command code or a shell.

Keep quoting, validation and preview masking separate from execution.
"""

from __future__ import annotations

import argparse
import re
import shlex
from dataclasses import dataclass, field

_MASK = "***"
"""
Replace sensitive values in command previews.
"""
_CHOICE_LIMIT = 256
"""
Limit the number of values rendered by a choice editor.
"""
_PRIVATE = re.compile(
    r"(?:password|passwd|passphrase|secret|token|apikey|accesskey|privatekey|"
    r"credential|authorization|cookie|bearer|(?:^|[-_])(?:pass|pwd|key|auth)(?:$|[\s=]))",
    re.IGNORECASE,
)
"""
Match common secret names in argument destinations and aliases.
"""


def _plain(text: str) -> str:
    """
    Replace terminal controls with spaces in displayed text.

    Parameters
    ----------
    text : str
        Text to display.

    Returns
    -------
    str
        Single-line text suitable for the terminal.
    """
    return "".join(char if char.isprintable() else " " for char in text)


def _private(name: str) -> bool:
    """
    Identify sensitive fields by their destination or option names.

    Parameters
    ----------
    name : str
        Argument name or option alias.

    Returns
    -------
    bool
        Whether the name suggests a confidential value.
    """
    return bool(_PRIVATE.search(name) or _PRIVATE.search(re.sub("[-_]", "", name)))


def _credentials(value: str) -> bool:
    """
    Recognize URI user information without parsing arbitrary addresses.

    Parameters
    ----------
    value : str
        Argument value or manually entered line.

    Returns
    -------
    bool
        Whether the text may contain URI credentials.
    """
    return "://" in value and "@" in value.partition("://")[2]


def _quoted(text: str, start: int, quote: str) -> tuple[str, int]:
    """
    Read one quoted fragment while keeping Windows path separators.

    Parameters
    ----------
    text : str
        Editable line containing the quoted fragment.
    start : int
        Offset immediately after the opening quote.
    quote : str
        Opening quote character.

    Returns
    -------
    tuple[str, int]
        Literal fragment and position after its closing quote.

    Raises
    ------
    ValueError
        If the fragment has no closing quote.
    """
    end = text.find(quote, start)
    while end > start and quote == '"' and text[end - 1] == "\\":
        if (end + 1 == len(text) or text[end + 1].isspace()) and re.match(
            r"(?:[A-Za-z]:\\|\\\\)",
            text[start:end],
        ):
            break
        end = text.find(quote, end + 1)
    if end < 0:
        message = "Close the open quote."
        raise ValueError(message)
    value = text[start:end]
    if quote == '"':
        value = value.replace('\\"', '"')
    return value, end + 1


def split_line(text: str) -> list[str]:
    """
    Split a Reactor line into literal command arguments.

    Parameters
    ----------
    text : str
        Line with optional single or double quotes. Backslashes in paths
        remain literal and shell expressions are never expanded.

    Returns
    -------
    list[str]
        Tokens including explicitly quoted empty strings.

    Raises
    ------
    ValueError
        If a quoted fragment is incomplete.
    """
    words = []
    parts = []
    cursor = 0
    while cursor < len(text):
        char = text[cursor]
        cursor += 1
        if char.isspace():
            if parts:
                words.append("".join(parts))
                parts.clear()
        elif char in {"'", '"'}:
            value, cursor = _quoted(text, cursor, char)
            parts.append(value)
        elif char == "\\" and text[cursor : cursor + 1] in {"'", '"'}:
            parts.append(text[cursor])
            cursor += 1
        else:
            parts.append(char)
    if parts:
        words.append("".join(parts))
    return words


def preview(signature: str, tokens: list[str]) -> str:
    """
    Render a single-line preview with sensitive option values hidden.

    Parameters
    ----------
    signature : str
        Selected command name.
    tokens : list[str]
        Literal arguments supplied by the user.

    Returns
    -------
    str
        Display-only invocation. Use the form preview when metadata exists.
    """
    visible = ["orionis", _plain(signature)]
    hide_next = False
    for token in tokens:
        name, separator, _ = token.partition("=")
        option = name.startswith("-") and _private(name)
        if hide_next or _credentials(token):
            visible.append(_MASK)
            hide_next = option and not separator
        elif option or (separator and _private(name)):
            visible.append(_plain(name) + (f"={_MASK}" if separator else ""))
            hide_next = not separator
        else:
            visible.append(_plain(token))
    return shlex.join(visible)


@dataclass(slots=True)
class Field:
    """
    Describe one editable action, leaving parser defaults implicit.

    Preserve the original option names when emitting command tokens.
    """

    label: str
    """
    Identify the field by its longest option or positional name.
    """
    help: str = ""
    """
    Show the command author's help text beside the input.
    """
    required: bool = False
    """
    Require a value before the form can be submitted.
    """
    choices: tuple[str, ...] = ()
    """
    List displayable choices without invoking the parser's converters.
    """
    kind: str = "text"
    """
    Select the text, flag, choice or raw argument editor.
    """
    value: str = field(default="", repr=False)
    """
    Keep the current input out of the field representation.
    """
    _hidden: bool = False
    """
    Mask values for confidential arguments and their aliases.
    """
    options: tuple[str, ...] = ()
    """
    Preserve the declared option spellings in their original order.
    """
    nargs: int | str | None = None
    """
    Retain the parser's argument count for validation.
    """

    @property
    def sensitive(self) -> bool:
        """
        Mask confidential fields and newly entered secrets in manual editors.

        Returns
        -------
        bool
            Whether the entered value needs masking.
        """
        return (
            self._hidden
            or _credentials(self.value)
            or (self.kind == "raw" and _private(self.value))
        )

    @property
    def multiple(self) -> bool:
        """
        Identify fields whose input represents a list of tokens.

        Returns
        -------
        bool
            Whether the editor accepts separately quoted values.
        """
        return self.kind == "raw" or self.nargs not in (None, "?", 1, 0)

    def values(self) -> list[str]:
        """
        Read the current value without applying an argument converter.

        Returns
        -------
        list[str]
            Scalar value or individual tokens in a multiple-value editor.
        """
        if not self.value:
            return []
        return split_line(self.value) if self.multiple else [self.value]

    def validate(self) -> str | None:
        """
        Report the first missing or invalid value without exposing it.

        Returns
        -------
        str or None
            Field-specific error or None if the input is well-formed.
        """
        try:
            values = self.values()
        except ValueError as error:
            return f"{self.label}: {error}"
        if not values:
            return f"{self.label} is required." if self.required else None
        if self.choices and any(value not in self.choices for value in values):
            return f"Choose a listed value for {self.label}."
        if self.multiple and isinstance(self.nargs, int) and len(values) != self.nargs:
            return f"{self.label} expects {self.nargs} values."
        return None

    def arguments(self, *, masked: bool) -> list[str]:
        """
        Emit one argument group, protecting option-like scalar values.

        Parameters
        ----------
        masked : bool
            Hide sensitive values for a preview.

        Returns
        -------
        list[str]
            Tokens for this action, empty when omitted.
        """
        values = self.values()
        if not values:
            return []
        if masked and self.sensitive:
            values = [_MASK]
        if not self.options:
            return values
        if self.kind == "flag":
            return [self.label]
        if len(values) == 1 and values[0].startswith("-"):
            return [f"{self.label}={values[0]}"]
        return [self.label, *values]


@dataclass(slots=True)
class Form:
    """
    Keep editable values separate from the command parser and its defaults.

    Reuse the original tokens until the user edits a field.
    """

    fields: list[Field]
    """
    Keep the editable arguments in declaration order.
    """
    _source: tuple[str, ...] = field(default=(), repr=False)
    """
    Retain original tokens while the form remains unchanged.
    """
    _initial: tuple[str, ...] = field(default=(), repr=False)
    """
    Detect edits by comparing values with their initial state.
    """

    def _arguments(self, *, masked: bool) -> list[str]:
        """
        Collect positionals, adding an option terminator when necessary.

        Parameters
        ----------
        masked : bool
            Replace confidential values with display placeholders.

        Returns
        -------
        list[str]
            Arguments collected from the current form values.
        """
        positionals = []
        switches = []
        for item in self.fields:
            group = item.arguments(masked=masked)
            if item.kind == "raw":
                return group
            if item.options:
                switches.extend(group)
            else:
                positionals.extend(group)
        if any(value.startswith("-") for value in positionals):
            return [*switches, "--", *positionals]
        return positionals + switches

    def tokens(self) -> list[str]:
        """
        Return fresh arguments, preserving unchanged input spelling and order.

        Returns
        -------
        list[str]
            Arguments ready to pass directly to the existing command parser.
        """
        if self._source and tuple(item.value for item in self.fields) == self._initial:
            return list(self._source)
        return self._arguments(masked=False)

    def validate(self) -> str | None:
        """
        Check form structure without running the selected command.

        Returns
        -------
        str or None
            First field error, or None when ready for parser validation.
        """
        for item in self.fields:
            if error := item.validate():
                return error
        return None

    def preview(self, signature: str) -> str:
        """
        Mask sensitive positionals and aliases before rendering a preview.

        Parameters
        ----------
        signature : str
            Selected command name.

        Returns
        -------
        str
            A display-only invocation, even during an incomplete edit.
        """
        try:
            if any(item.sensitive for item in self.fields):
                return preview(signature, self._arguments(masked=True))
            return preview(signature, self.tokens())
        except ValueError:
            return preview(signature, ["..."])


def _sensitive(action: argparse.Action) -> bool:
    """
    Check both the parser destination and all registered aliases.

    Parameters
    ----------
    action : argparse.Action
        Declaration from the selected parser.

    Returns
    -------
    bool
        Whether the action or a nested parser may carry secrets.
    """
    if isinstance(action, argparse._SubParsersAction):
        return any(
            _sensitive(child)
            for parser in action.choices.values()
            for child in parser._actions
        )
    return any(_private(name) for name in (action.dest, *action.option_strings))


def _raw(actions: list[argparse.Action], tokens: list[str]) -> Form:
    """
    Keep ambiguous argument lists in a lossless manual editor.

    Parameters
    ----------
    actions : list[argparse.Action]
        Argument declarations used to describe the manual editor.
    tokens : list[str]
        Original arguments without the command name.

    Returns
    -------
    Form
        A single editable field containing the quoted tokens.
    """
    descriptions = []
    for action in actions:
        if action.help == argparse.SUPPRESS:
            continue
        if isinstance(action, argparse._SubParsersAction):
            label = " | ".join(action.choices)
        else:
            label = ", ".join(action.option_strings) or action.dest
        descriptions.append(f"{label} {action.help or ''}".strip())
    return Form(
        [
            Field(
                label="Arguments",
                kind="raw",
                help=_plain(" · ".join(descriptions))
                or "Quote values containing spaces.",
                value=shlex.join(tokens),
                _hidden=any(_sensitive(action) for action in actions),
            ),
        ],
    )


def _safe_choices(action: argparse.Action) -> bool:
    """
    Keep large, private, lazy or ambiguous selections out of the chooser.

    Parameters
    ----------
    action : argparse.Action
        Declaration from the selected parser.

    Returns
    -------
    bool
        Whether choices can be displayed and selected safely.
    """
    choices = action.choices
    if choices is None:
        return True
    if not isinstance(choices, (list, tuple, dict, set, frozenset, range)):
        return False
    if isinstance(choices, range):
        choices = choices[: _CHOICE_LIMIT + 1]
    return (
        0 < len(choices) <= _CHOICE_LIMIT
        and not _sensitive(action)
        and all(
            type(value) in {str, int, bool, float}
            and value != ""
            and str(value).isprintable()
            for value in choices
        )
    )


def _supported(action: argparse.Action) -> bool:
    """
    Restrict structured editing to reversible argparse actions.

    Parameters
    ----------
    action : argparse.Action
        Declaration from the selected parser.

    Returns
    -------
    bool
        Whether the field can preserve the action semantics.
    """
    if action.help == argparse.SUPPRESS or not all(
        name.isprintable() for name in action.option_strings
    ):
        return False
    if type(action) in {argparse._StoreTrueAction, argparse._StoreFalseAction}:
        return True
    if type(action) is not argparse._StoreAction:
        return False
    if action.nargs == "?" and action.option_strings:
        return False
    if action.nargs not in (None, "?", "+", "*") and not isinstance(action.nargs, int):
        return False
    return _safe_choices(action)


def _field(action: argparse.Action) -> Field:
    """
    Convert action metadata into a field without evaluating its default.

    Parameters
    ----------
    action : argparse.Action
        Declaration from the selected parser.

    Returns
    -------
    Field
        An empty editable field reflecting the declaration.
    """
    options = tuple(action.option_strings)
    label = max(options, key=len) if options else action.dest
    choices = tuple(map(str, action.choices or ()))
    item = Field(
        label=_plain(label),
        help=_plain(action.help or ""),
        required=action.required if options else action.nargs not in ("?", "*"),
        choices=choices,
        _hidden=_sensitive(action),
        options=options,
        nargs=action.nargs,
    )
    if action.nargs == 0:
        item.kind = "flag"
    elif choices and not item.multiple:
        item.kind = "choice"
    return item


def _load(item: Field, values: list[str] | str) -> bool:
    """
    Populate one field unless explicit empties would become omissions.

    Parameters
    ----------
    item : Field
        Target editor for the parsed argument.
    values : list[str] or str
        Literal values collected by the detached parser.

    Returns
    -------
    bool
        Whether the field can represent the supplied values.
    """
    if isinstance(values, str):
        item.value = values
    elif item.multiple:
        item.value = shlex.join(values)
    elif values:
        item.value = values[0]
    return bool(item.value) or (not item.options and not values and item.multiple)


def _populate(fields: list[Field], tokens: list[str]) -> bool:
    """
    Match tokens with a detached parser that only collects strings.

    Parameters
    ----------
    fields : list[Field]
        Editable fields to populate.
    tokens : list[str]
        Original arguments without the command name.

    Returns
    -------
    bool
        Whether the complete invocation fits the form.
    """
    reader = argparse.ArgumentParser(
        add_help=False,
        allow_abbrev=False,
        exit_on_error=False,
        argument_default=argparse.SUPPRESS,
    )
    for index, item in enumerate(fields):
        name = str(index)
        if not item.options:
            reader.add_argument(name, nargs=item.nargs or "?")
        elif item.kind == "flag":
            reader.add_argument(
                *item.options,
                dest=name,
                action="append_const",
                const="1",
            )
        else:
            reader.add_argument(
                *item.options,
                dest=name,
                action="append",
                nargs=item.nargs,
            )
    try:
        parsed = vars(reader.parse_args(tokens))
    except argparse.ArgumentError:
        return False
    for name, group in parsed.items():
        item = fields[int(name)]
        if item.options and len(group) != 1:
            return False
        if not _load(item, group[0] if item.options else group):
            return False
    return True


def build_form(parser: argparse.ArgumentParser | None, tokens: list[str]) -> Form:
    """
    Build a form for a command or retain a manually editable argument line.

    Parameters
    ----------
    parser : argparse.ArgumentParser or None
        Metadata of the selected command, if available.
    tokens : list[str]
        Initial arguments without the command signature.

    Returns
    -------
    Form
        A new form independent of other invocations and the parser's defaults.
    """
    if parser is None:
        return _raw([], tokens) if tokens else Form([])
    actions = [
        action
        for action in parser._actions
        if not isinstance(action, argparse._HelpAction)
    ]
    positionals = [action for action in actions if not action.option_strings]
    if (
        parser.prefix_chars != "-"
        or parser.fromfile_prefix_chars
        or parser._mutually_exclusive_groups
        or any(isinstance(item.nargs, str) for item in positionals[:-1])
        or not all(map(_supported, actions))
    ):
        return _raw(actions, tokens)
    fields = [_field(action) for action in actions]
    if not tokens:
        return Form(fields)
    if not _populate(fields, tokens):
        return _raw(actions, tokens)
    destinations = [
        action.dest for action, item in zip(actions, fields, strict=True) if item.value
    ]
    if len(set(destinations)) != len(destinations):
        return _raw(actions, tokens)
    return Form(fields, tuple(tokens), tuple(item.value for item in fields))
