"""HTML input is a document, never Markdown, and must not overwrite the source."""
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from web import launch

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = """<!doctype html><html><head><title>Old</title>
<style>
#content { color: purple }
</style></head><body><h1 style="color:red">Café</h1>
<p>**literal**</p><script>window.bad=1</script><img src="x" onerror="bad()">
<table><tr><td>42</td></tr></table><svg viewBox="0 0 12 12"><circle r="5"/></svg></body></html>"""


class HtmlInput(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.file = Path(tmp.name) / 'Guide #1.HTML'
        self.file.write_text(SAMPLE, encoding='utf-8')

    def run_cli(self, *flags):
        return subprocess.run([sys.executable, str(ROOT/'md2print.py'), str(self.file),
                               '--no-open', *flags], capture_output=True, text=True, timeout=3)

    def test_html_theme(self):
        result = self.run_cli('--theme', 'forest', '--margin', '0.75')
        self.assertEqual(result.returncode, 0, result.stderr)
        page = self.file.with_suffix('.print.html').read_text()
        self.assertEqual(page.lower().count('<body'), 1)
        for token in ('Café', '**literal**', '<td data-md2print-number>42</td>', '<circle', '#1b4332', '0.75in', 'counter(pages)'):
            self.assertIn(token, page)
        for token in ('purple', 'color:red', '<script', 'onerror=', 'src="x"'):
            self.assertNotIn(token, page)
        self.assertEqual(self.file.read_text(), SAMPLE)

    def test_table_number_detection(self):
        self.file.write_text(
            '<table><tr><td>Items<td><strong>2,196</strong><td>−2.75 %<td>1&#8239;234,56'
            '<td>($8,900.00)<td>93% agreement<td>12<br>34<td>Part 34</tr></table>')
        for flags in [(), ('--keep-original',)]:
            result = self.run_cli(*flags)
            self.assertEqual(result.returncode, 0, result.stderr)
            page = self.file.with_suffix('.print.html').read_text()
            self.assertEqual(page.count('<td data-md2print-number>'), 4)
            for text in ('Items', '93% agreement', '12<br>34', 'Part 34'):
                self.assertIn('<td>' + text, page)

    def test_original_fragment(self):
        self.file = self.file.with_suffix('.htm')
        self.file.write_text('<style>p{color:purple}</style><p style="font-size:20px">**Hi**</p>')
        result = self.run_cli('--keep-original')
        self.assertEqual(result.returncode, 0, result.stderr)
        page = self.file.with_suffix('.print.html').read_text()
        for token in ('color:purple', 'font-size:20px', '**Hi**'):
            self.assertIn(token, page)

    def test_print_diagram(self):
        self.file.write_bytes((ROOT/'tests/diagram.html').read_bytes())
        for flags in [(), ('--keep-original',)]:
            result = self.run_cli(*flags)
            self.assertEqual(result.returncode, 0, result.stderr)
            page = self.file.with_suffix('.print.html').read_text()
            self.assertNotIn('Sidebar link', page)
            for token in ('#flow-light .node rect', 'class="node"', 'Keep this note',
                          'Keep these details', 'Keep caption', 'Only drawing'):
                self.assertIn(token, page)

    def test_no_overwrite(self):
        self.file.write_text('<p>Original</p>')
        result = self.run_cli('-o', str(self.file))
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.file.read_text(), '<p>Original</p>')

    def test_finder_native(self):
        app = Path(self.file.parent) / 'MD2Print.app'
        executable = app / 'Contents/MacOS/MD2Print'
        executable.parent.mkdir(parents=True)
        executable.touch()
        with patch.object(launch, 'APP', app), patch.object(launch.subprocess, 'run') as run:
            launch.launch_selection(self.file)
            run.assert_called_once_with(['/usr/bin/open', '-a', str(app), str(self.file)], check=True)

    def test_finder(self):
        with patch.object(launch.subprocess, 'run') as run:
            launch.launch_file(str(self.file))
        generated = Path(run.call_args[0][0][-1])
        self.addCleanup(generated.unlink)
        page = generated.read_text()
        self.assertIn('md2print-source', page)
        self.assertNotIn('window.bad=1', page)
        self.assertNotIn('md2print_preload', page)
