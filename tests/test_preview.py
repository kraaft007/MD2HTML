"""Run explicitly on macOS with a desktop session, Swift and Poppler."""
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(sys.platform == 'darwin' and os.environ.get('MD2PRINT_GUI_TEST'),
                     'run make test-preview on a Mac')
class NativePreview(unittest.TestCase):
    def test_visible_pdf(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder)
            binary = output / 'PreviewTest'
            subprocess.run(['swiftc', '-D', 'PREVIEW_TEST', *sorted((ROOT / 'mac').glob('*.swift')),
                            ROOT / 'tests/PreviewTest.swift', '-o', binary], check=True)
            rows = [f'ROW-{n:03}' for n in range(180)]
            table = '<table>' + ''.join(f'<tr><td>{row}</td></tr>' for row in rows) + '</table>'
            source = output / 'Printer #1.html'
            nodes = ''.join(
                f'<g class="node" transform="translate(0 {i*105})">'
                f'<rect width="130" height="75" fill="white" stroke="teal"/>'
                f'<text x="10" y="45">Stage-{i}</text></g>' for i in range(7))
            chart = ('<figure class="diagram"><svg id="stages" class="flowchart" width="130" '
                     'viewBox="0 0 130 720">' + nodes + '</svg></figure><p class="legend">Stage key</p>')
            counts = """<table><thead><tr><th>Category</th><th>Items</th><th>Shown at least once</th>
                <th>Opened in work</th><th>Never shown or opened</th></tr></thead>
                <tbody><tr><td>Reference documents</td><td>2,196</td><td>70%</td><td>14%</td><td>16%</td></tr>
                <tr><td>All</td><td><strong>9,895</strong></td><td>38%</td><td>4%</td><td>46%</td></tr></tbody></table>"""
            content = (ROOT / 'tests/diagram.html').read_text().replace('</main>', chart + table + counts + '</main>')
            source.write_text(content)
            subprocess.run([binary, source, output], cwd=ROOT, timeout=45, check=True)
            self.assertEqual(source.read_text(), content)

            def pages(n):
                pdf = output / f'preview-{n}.pdf'
                text = subprocess.check_output(['pdftotext', '-layout', pdf, '-'], text=True)
                return [p.strip() for p in text.split('\f') if p.strip()]

            original, split, larger, note = (pages(i) for i in range(4))
            for doc in (original, split):
                self.assertEqual(re.findall(r'Stage-\d', ' '.join(doc)), [f'Stage-{i}' for i in range(7)])
                self.assertTrue(any('Stage-6' in page and 'Stage key' in page for page in doc))
            self.assertEqual(sum('Stage-' in page for page in original), 1)
            self.assertEqual(sum('Stage-' in page for page in split), 2)
            self.assertGreater(len(original), 1)
            self.assertGreater(len(larger), len(original))
            source_line = 'Source: ' + str(source).replace(str(Path.home()) + '/', '~/', 1)
            for doc in (original, split, larger):
                self.assertIn(source_line, doc[0])
                self.assertLess(doc[0].index(source_line), doc[0].index('Printed article'))
                self.assertEqual(sum(page.count('Source:') for page in doc), 1)
                text = ' '.join(doc)
                for value in ('Items', '2,196', '9,895', '70%', '46%'):
                    self.assertEqual(text.count(value), 1, value)
                self.assertEqual(re.findall(r'ROW-\d+', text), rows)
                for label in ('Process', 'Keep caption', 'Keep example', 'Step key'):
                    self.assertIn(label, text)
                for unwanted in ('Sidebar link', 'Duplicate', 'Diagram source', 'Print Preview'):
                    self.assertNotIn(unwanted, text)
            for i, page in enumerate(larger, 1):
                self.assertIn(f'Page {i} of {len(larger)}', page)
                self.assertIn(source.name, page)
                self.assertIn('Date:', page)
            self.assertEqual(len(note), 1)
            self.assertNotIn('Source:', note[0])
            self.assertIn('Good morning.', note[0])
            self.assertNotIn('ROW-', note[0])
            print('Verified page order, 180 rows, live settings, labels and Markdown switch.')


if __name__ == '__main__':
    unittest.main()
