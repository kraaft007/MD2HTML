"""Public CLI behavior using only the Python standard library."""
from html.parser import HTMLParser
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


CLI = Path(__file__).resolve().parents[1] / "md2print.py"


class DocumentText(HTMLParser):
    """Read the visible text of headings, table cells and code examples."""

    def __init__(self, path):
        super().__init__()
        self.elements = []
        self.active = None
        self.parts = []
        self.feed(path.read_text(encoding="utf-8"))
        self.close()

    def handle_starttag(self, tag, attrs):
        if tag in {"h1", "th", "td", "code"}:
            self.active = tag
            self.parts = []

    def handle_data(self, data):
        if self.active:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if tag == self.active:
            self.elements.append((tag, "".join(self.parts)))
            self.active = None


class ConverterCLI(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.source = self.folder / "note.md"
        self.default_output = self.folder / "note.print.html"

    def convert(self, *options):
        return subprocess.run(
            [sys.executable, "-B", str(CLI), str(self.source), "--no-open", *options],
            cwd=str(self.folder), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            universal_newlines=True, timeout=15,
        )

    def test_heading_and_table_in_default_output(self):
        self.source.write_text("# Parts\n\n| Item | Qty |\n| --- | --- |\n| Bolt | 3 |\n", encoding="utf-8")
        result = self.convert()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertRegex(self.default_output.read_text(), r"\bh1\s*\{[^}]*\bcolor: #4a6cf7;")
        elements = DocumentText(self.default_output).elements
        self.assertIn(("h1", "Parts"), elements)
        self.assertEqual([text for tag, text in elements if tag == "th"], ["Item", "Qty"])
        self.assertEqual([text for tag, text in elements if tag == "td"], ["Bolt", "3"])

    def test_code_is_literal_text_in_the_requested_output(self):
        self.source.write_text("```text\nSee <part> & spacer\n```\n", encoding="utf-8")
        result = self.convert("-o", "manual.html")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(("code", "See <part> & spacer"), DocumentText(self.folder / "manual.html").elements)
        self.assertFalse(self.default_output.exists())

    def test_missing_input_creates_no_output(self):
        result = self.convert()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("file not found", (result.stdout + result.stderr).lower())
        self.assertFalse(self.default_output.exists())

    def test_unknown_theme_creates_no_output(self):
        self.source.write_text("Sample\n", encoding="utf-8")
        result = self.convert("--theme", "nonexistent")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("unknown theme", (result.stdout + result.stderr).lower())
        self.assertFalse(self.default_output.exists())
