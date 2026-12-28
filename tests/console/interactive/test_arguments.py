# ruff: noqa: PT009, PT027
# Use the assertions supplied by Orionis TestCase.
"""
Check the Reactor editor independently of the terminal and command handlers.

Cover quoting, option aliases, sensitive input and manual fallback.
"""

import argparse
import shlex
from unittest.mock import Mock
from orionis.console.interactive.arguments import build_form, preview, split_line
from orionis.test import TestCase


class TestReactorArguments(TestCase):
    """
    Exercise literal line editing, command forms and display-only previews.

    Compare emitted tokens with the arguments accepted by the command parser.
    """

    def testLiteralInput(self) -> None:
        """
        Preserve paths, empty arguments, quoted segments and shell punctuation.

        Returns
        -------
        None
            Check the argument vector without invoking any external commands.
        """
        line = (
            r""""C:\Mi proyecto\tests" '\\host\mi recurso' '' "" --title="café azul" """
            r""""He said \"hi\"" $HOME *.py | > $(date) #comment"""
        )
        self.assertEqual(
            split_line(line),
            [
                r"C:\Mi proyecto\tests",
                r"\\host\mi recurso",
                "",
                "",
                "--title=café azul",
                'He said "hi"',
                "$HOME",
                "*.py",
                "|",
                ">",
                "$(date)",
                "#comment",
            ],
        )
        self.assertEqual(split_line(" \t "), [])
        self.assertEqual(
            split_line(r'"C:\My folder\" "D:\other folder"'),
            ["C:\\My folder\\", r"D:\other folder"],
        )
        for unfinished in ("name 'unfinished", '--title="abc'):
            with self.subTest(line=unfinished), self.assertRaises(ValueError):
                split_line(unfinished)

    def testRoundTrip(self) -> None:
        """
        Reconstruct arguments from the editable rendering of arbitrary tokens.

        Returns
        -------
        None
            Compare quoted fragments and raw entries before and after edits.
        """
        values = ["", " ", "'", '"', "it's fine", "back\\", r"\\shared\file", "☀️"]
        self.assertEqual(split_line(shlex.join(values)), values)
        self.assertEqual(
            split_line(preview("demo", values)),
            ["orionis", "demo", *values],
        )
        self.assertEqual(build_form(None, []).fields, [])
        form = build_form(None, values)
        self.assertEqual(form.fields[0].kind, "raw")
        self.assertEqual(form.tokens(), values)
        form.fields[0].value = '"D:\\New Folder\\files" --item="a b"'
        self.assertEqual(form.tokens(), [r"D:\New Folder\files", "--item=a b"])

    def testControllerArguments(self) -> None:
        """
        Edit required names and optional indicators without injecting defaults.

        Returns
        -------
        None
            Confirm both store actions represent the presence of the option.
        """
        parser = argparse.ArgumentParser()
        parser.add_argument("name", help="Controller name")
        parser.add_argument("--api", action="store_true")
        parser.add_argument("--invoke", action="store_false")
        form = build_form(parser, ["--api"])
        name, api, invoke = form.fields
        self.assertEqual(name.label, "name")
        self.assertEqual(name.help, "Controller name")
        self.assertTrue(name.required)
        self.assertIn("name", form.validate() or "")
        self.assertEqual((api.kind, api.value, invoke.value), ("flag", "1", ""))
        name.value = "Order Details"
        self.assertIsNone(form.validate())
        self.assertEqual(form.tokens(), ["Order Details", "--api"])
        api.value, invoke.value = "", "1"
        self.assertEqual(form.tokens(), ["Order Details", "--invoke"])
        self.assertFalse(parser.parse_args(form.tokens()).invoke)
        self.assertEqual(build_form(parser, []).tokens(), [])

    def testChoiceAliases(self) -> None:
        """
        Keep aliases, choices and omissions independent of parser defaults.

        Returns
        -------
        None
            Compare the untouched token sequence and the edited selection.
        """
        parser = argparse.ArgumentParser()
        parser.add_argument(
            "-c",
            "--case",
            choices=["upper", "lower", "title"],
            default="title",
        )
        form = build_form(parser, ["-c", "lower"])
        (choice,) = form.fields
        self.assertEqual(choice.kind, "choice")
        self.assertEqual(choice.label, "--case")
        self.assertEqual(choice.choices, ("upper", "lower", "title"))
        self.assertEqual(choice.value, "lower")
        self.assertEqual(form.tokens(), ["-c", "lower"])
        choice.value = "missing"
        self.assertIn("--case", form.validate() or "")
        choice.value = ""
        self.assertIsNone(form.validate())
        self.assertEqual(form.tokens(), [])
        self.assertEqual(parser.parse_args(form.tokens()).case, "title")

    def testValueBoundaries(self) -> None:
        """
        Keep leading dashes and spaces attached to their intended argument.

        Returns
        -------
        None
            Verify the real parser receives the values entered in the editor.
        """
        parser = argparse.ArgumentParser()
        parser.add_argument("path", nargs="?")
        parser.add_argument("--description", required=True)
        form = build_form(parser, [])
        path, description = form.fields
        self.assertFalse(path.required)
        self.assertTrue(description.required)
        self.assertIn("--description", form.validate() or "")
        path.value = "--not-an-option"
        description.value = "-two words"
        args = parser.parse_args(form.tokens())
        self.assertEqual(args.path, path.value)
        self.assertEqual(args.description, description.value)
        self.assertIsNone(form.validate())

    def testMultipleValues(self) -> None:
        """
        Validate positional lists, fixed counts and choices without conversion.

        Returns
        -------
        None
            Retain each group of quoted values and flag incomplete pairs.
        """
        parser = argparse.ArgumentParser()
        parser.add_argument("names", nargs="+")
        parser.add_argument("--pair", nargs=2, choices=("a", "b"))
        form = build_form(parser, [])
        names, pair = form.fields
        self.assertTrue(names.required)
        self.assertIn("names", form.validate() or "")
        names.value = '"Jane Doe" "María"'
        pair.value = "a"
        self.assertIn("--pair", form.validate() or "")
        pair.value = "a z"
        self.assertIn("--pair", form.validate() or "")
        pair.value = "a b"
        self.assertIsNone(form.validate())
        expected = ["Jane Doe", "María", "--pair", "a", "b"]
        self.assertEqual(form.tokens(), expected)
        self.assertEqual(build_form(parser, expected).tokens(), expected)
        parser = argparse.ArgumentParser()
        parser.add_argument("options", nargs="*")
        self.assertIsNone(build_form(parser, []).validate())
        self.assertEqual(build_form(parser, ["one", "two"]).fields[0].value, "one two")

    def testRawFallback(self) -> None:
        """
        Avoid collapsing repeated options, subcommands or explicit empties.

        Returns
        -------
        None
            Verify manual input remains editable when no safe form is available.
        """
        parser = argparse.ArgumentParser()
        parser.add_argument("--tag")
        for tokens in (["--tag", ""], ["--tag", "a", "--tag", "b"], ["--unknown"]):
            with self.subTest(tokens=tokens):
                form = build_form(parser, tokens)
                self.assertEqual(form.fields[0].kind, "raw")
                self.assertEqual(form.tokens(), tokens)
        parser.add_argument("-v", action="count")
        self.assertEqual(build_form(parser, ["-vv"]).fields[0].kind, "raw")
        parser = argparse.ArgumentParser()
        parser.add_subparsers().add_parser("show")
        form = build_form(parser, ["show"])
        self.assertEqual(form.fields[0].kind, "raw")
        form.fields[0].value = "'unfinished"
        self.assertIn("quote", form.validate() or "")
        self.assertNotIn("unfinished", form.preview("demo"))

    def testNoCommandCode(self) -> None:
        """
        Leave conversion and execution to the authoritative command parser.

        Returns
        -------
        None
            Ensure metadata inspection and validation never call the converter.
        """
        convert = Mock(side_effect=AssertionError)
        parser = argparse.ArgumentParser()
        parser.add_argument("--item", type=convert, default="unparsed")
        form = build_form(parser, ["--item=value"])
        self.assertIsNone(form.validate())
        self.assertEqual(form.tokens(), ["--item=value"])
        self.assertEqual(form.preview("app:read"), "orionis app:read --item=value")
        convert.assert_not_called()

    def testAmbiguousShapes(self) -> None:
        """
        Fall back to a literal line for layouts that could change meaning.

        Returns
        -------
        None
            Check actions with shared state, explicit empties and lazy choices.
        """
        parser = argparse.ArgumentParser()
        parser.add_argument("--on", dest="enabled", action="store_true")
        parser.add_argument("--off", dest="enabled", action="store_false")
        self.assertEqual(build_form(parser, ["--off"]).fields[1].value, "1")
        tokens = ["--off", "--on"]
        form = build_form(parser, tokens)
        self.assertEqual(form.fields[0].kind, "raw")
        self.assertEqual(form.tokens(), tokens)
        for choices in (["", "some"], range(1_000_000), ["a\x1b[0m"]):
            with self.subTest(choices=choices):
                parser = argparse.ArgumentParser()
                parser.add_argument("--item", choices=choices)
                self.assertEqual(build_form(parser, []).fields[0].kind, "raw")
        parser = argparse.ArgumentParser()
        parser.add_argument("first", nargs="?")
        parser.add_argument("second", nargs="?")
        self.assertEqual(build_form(parser, []).fields[0].kind, "raw")

    def testManualSecrets(self) -> None:
        """
        Hide sensitive subcommands and values added through the raw editor.

        Returns
        -------
        None
            Confirm that protection follows edits while preserving the tokens.
        """
        parser = argparse.ArgumentParser()
        parser.add_subparsers().add_parser("push").add_argument("secret")
        form = build_form(parser, ["push", "confidential"])
        self.assertIn("push", form.fields[0].help)
        self.assertTrue(form.fields[0].sensitive)
        self.assertNotIn("confidential", form.preview("job"))
        form = build_form(None, ["--normal"])
        self.assertFalse(form.fields[0].sensitive)
        form.fields[0].value = "--api-key confidential"
        self.assertTrue(form.fields[0].sensitive)
        self.assertNotIn("confidential", form.preview("job"))
        self.assertEqual(form.tokens(), ["--api-key", "confidential"])
        location = "https://user:confidential@example.invalid"
        self.assertNotIn("confidential", preview("job", [location]))

    def testConfidentialFields(self) -> None:
        """
        Keep confidential defaults, arguments and control bytes out of previews.

        Returns
        -------
        None
            Verify masking does not modify command data.
        """
        parser = argparse.ArgumentParser()
        parser.add_argument("secret", help="Value\n\x1b[31m")
        parser.add_argument("-p", "--password", default="private-default")
        parser.add_argument("--label")
        tokens = ["private-first", "-p", "private-second", "--label", "shown"]
        form = build_form(parser, tokens)
        self.assertTrue(form.fields[0].sensitive)
        self.assertTrue(form.fields[1].sensitive)
        self.assertNotIn("\x1b", form.fields[0].help)
        self.assertNotIn("private", repr(form))
        display = form.preview("job")
        self.assertNotIn("private", display)
        self.assertIn("shown", display)
        self.assertEqual(form.tokens(), tokens)
        display = preview("run\x1b", ["--token", "abc", "--api-key=def", "end\r\n"])
        for hidden in ("abc", "def", "\x1b", "\r", "\n"):
            with self.subTest(hidden=hidden):
                self.assertNotIn(hidden, display)
