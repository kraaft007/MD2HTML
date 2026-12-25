#!/usr/bin/env python3
"""
md2print — Convert Markdown and HTML files to print-optimized HTML.

Usage:
  python3 md2print.py input.md                          # Default theme, opens in browser
  python3 md2print.py input.md --theme ocean            # Ocean Blue theme
  python3 md2print.py input.md --theme forest -o out.html  # Save to file
  python3 md2print.py input.md --h1-color '#1e3a5f'     # Custom H1 color
  python3 md2print.py input.md --list-themes            # Show available themes

Designed to be called from Claude Code or any terminal on macOS.
Output HTML opens in default browser for Cmd+P printing.
"""

import argparse
import base64
import json
from html.parser import HTMLParser
import html
import re
import sys
import unicodedata
import webbrowser
from datetime import datetime
from pathlib import Path

# ============================================================
#  THEMES
# ============================================================
THEMES = {
    "default": {
        "thought_bubble": True,
        "body_font": "'-apple-system', 'Segoe UI', sans-serif",
        "body_size": 11, "body_color": "#222222", "body_line_height": 1.5,
        "h1_font": "'-apple-system', 'Segoe UI', sans-serif",
        "h1_size": 22, "h1_color": "#1a1a2e", "h1_margin": 8,
        "h2_font": "'-apple-system', 'Segoe UI', sans-serif",
        "h2_size": 16, "h2_color": "#2d3748", "h2_margin": 6,
        "h3_font": "'-apple-system', 'Segoe UI', sans-serif",
        "h3_size": 13, "h3_color": "#4a5568", "h3_margin": 4,
        "code_size": 9, "code_bg": "#f6f8fa",
        "margin_top": 0.5, "margin_bottom": 0.5,
        "margin_left": 0.5, "margin_right": 0.5,
    },
    "ocean": {
        "body_font": "'Georgia', serif",
        "body_size": 11, "body_color": "#1a202c", "body_line_height": 1.55,
        "h1_font": "'Helvetica Neue', Helvetica, Arial, sans-serif",
        "h1_size": 24, "h1_color": "#1e3a5f", "h1_margin": 10,
        "h2_font": "'Helvetica Neue', Helvetica, Arial, sans-serif",
        "h2_size": 17, "h2_color": "#2c5282", "h2_margin": 7,
        "h3_font": "'Helvetica Neue', Helvetica, Arial, sans-serif",
        "h3_size": 13, "h3_color": "#3182ce", "h3_margin": 4,
        "code_size": 9, "code_bg": "#edf2f7",
        "margin_top": 0.5, "margin_bottom": 0.5,
        "margin_left": 0.5, "margin_right": 0.5,
    },
    "forest": {
        "body_font": "'Charter', 'Bitstream Charter', serif",
        "body_size": 11, "body_color": "#1a2e1a", "body_line_height": 1.5,
        "h1_font": "'-apple-system', 'Segoe UI', sans-serif",
        "h1_size": 22, "h1_color": "#1b4332", "h1_margin": 8,
        "h2_font": "'-apple-system', 'Segoe UI', sans-serif",
        "h2_size": 16, "h2_color": "#2d6a4f", "h2_margin": 6,
        "h3_font": "'-apple-system', 'Segoe UI', sans-serif",
        "h3_size": 13, "h3_color": "#40916c", "h3_margin": 4,
        "code_size": 9, "code_bg": "#f0faf0",
        "margin_top": 0.5, "margin_bottom": 0.5,
        "margin_left": 0.5, "margin_right": 0.5,
    },
    "amber": {
        "body_font": "'Palatino Linotype', 'Book Antiqua', serif",
        "body_size": 11, "body_color": "#2d2418", "body_line_height": 1.55,
        "h1_font": "'Georgia', serif",
        "h1_size": 23, "h1_color": "#7c4a03", "h1_margin": 9,
        "h2_font": "'Georgia', serif",
        "h2_size": 16, "h2_color": "#b45309", "h2_margin": 6,
        "h3_font": "'Georgia', serif",
        "h3_size": 13, "h3_color": "#d97706", "h3_margin": 4,
        "code_size": 9, "code_bg": "#fef9ee",
        "margin_top": 0.5, "margin_bottom": 0.5,
        "margin_left": 0.5, "margin_right": 0.5,
    },
    "slate": {
        "body_font": "'Helvetica Neue', Helvetica, Arial, sans-serif",
        "body_size": 11, "body_color": "#2d3748", "body_line_height": 1.5,
        "h1_font": "'Helvetica Neue', Helvetica, Arial, sans-serif",
        "h1_size": 22, "h1_color": "#1a202c", "h1_margin": 8,
        "h2_font": "'Helvetica Neue', Helvetica, Arial, sans-serif",
        "h2_size": 16, "h2_color": "#4a5568", "h2_margin": 6,
        "h3_font": "'Helvetica Neue', Helvetica, Arial, sans-serif",
        "h3_size": 13, "h3_color": "#718096", "h3_margin": 4,
        "code_size": 9, "code_bg": "#edf2f7",
        "margin_top": 0.5, "margin_bottom": 0.5,
        "margin_left": 0.5, "margin_right": 0.5,
    },
}


# ============================================================
#  MARKDOWN → HTML CONVERTER (pure Python, no dependencies)
# ============================================================
def number_attribute(markup):
    """Match keepTableNumbersTogether in the editor, including inline formatting."""
    if re.search(r'<(?:br|img|svg|table)\b', markup, re.I):
        return ''
    value = ''.join(html.unescape(re.sub(r'<[^>]*>', '', markup)).split())
    if value.startswith('(') and value.endswith(')'):
        value = value[1:-1]
    # Normalize currency symbols without requiring a third-party regex library.
    value = ''.join('$' if unicodedata.category(c) == 'Sc' else c for c in value)
    if re.fullmatch(r'(?:[+−-]?\$?|\$[+−-])(?:\d+(?:[.,’\x27]\d+)*|[.,]\d+)(?:[eE][+−-]?\d+)?[%‰$]?', value):
        return ' data-md2print-number'
    return ''


class PrintDocument(HTMLParser):
    """Rebuild static document elements. Never emit raw input tags or event handlers."""

    TAGS = set("""a abbr address article aside b bdi bdo blockquote br caption cite code col
        colgroup data dd del details dfn div dl dt em figcaption figure footer h1 h2 h3 h4 h5 h6
        header hgroup hr i img ins kbd li main mark nav ol p pre q rp rt ruby s samp section
        small span strong sub summary sup table tbody td tfoot th thead time tr u ul var wbr
        svg g path circle ellipse line polyline polygon rect text tspan defs symbol use image
        title desc marker pattern lineargradient radialgradient stop clippath mask""".split())
    ATTRS = set("""alt colspan rowspan scope headers start reversed type value datetime title lang dir
        open viewbox preserveaspectratio x y x1 y1 x2 y2 dx dy cx cy r rx ry d points transform
        fill fill-rule fill-opacity stroke stroke-width stroke-linecap stroke-linejoin stroke-dasharray
        stroke-opacity opacity text-anchor dominant-baseline marker-end marker-start markerwidth
        markerheight orient refx refy offset stop-color stop-opacity clip-path mask""".split())

    def __init__(self, original):
        super().__init__()
        self.original = original
        self.skip = []
        self.parts = []
        self.styles = []
        self.warnings = set()
        self.svg = 0
        self.body_attrs = ''
        self.in_style = False
        self.details = []
        self.cell_start = None

    def finish_cell(self):
        if self.cell_start is not None:
            start = self.cell_start
            attribute = number_attribute(''.join(self.parts[start+1:]))
            self.parts[start] = self.parts[start][:-1] + attribute + '>'
            self.cell_start = None

    def handle_starttag(self, tag, attrs):
        if self.skip:
            if tag == self.skip[-1]:
                self.skip.append(tag)
            return
        values = dict(attrs)
        classes = set((values.get('class') or '').split())
        if tag == 'script':
            self.warnings.add('For safety, MD2Print skips scripts in imported HTML. Content drawn by scripts may be missing.')
        if tag == 'link' and 'stylesheet' in (values.get('rel') or ''):
            self.warnings.add('External stylesheets are disabled.')
        if (tag in ('script', 'iframe', 'object', 'template', 'button', 'select', 'textarea')
                or (tag == 'title' and not self.svg)
                or (tag in ('nav', 'aside', 'div') and classes & {'toc', 'toc-resize'})
                or (tag == 'div' and values.get('class') in ('print-header', 'print-footer'))):
            self.skip.append(tag)
            return
        if tag == 'style':
            self.in_style = True
            return
        if tag == 'svg':
            self.svg += 1
        if tag not in self.TAGS and tag != 'body':
            return
        safe = []
        for name, value in attrs:
            value = value or ''
            if name in ('src', 'href', 'xlink:href'):
                if tag in ('img', 'image') and value.lower().startswith('data:image/'):
                    pass
                elif tag in ('a', 'use') and value.startswith('#'):
                    pass
                elif tag == 'a' and re.match(r'https?://', value, re.I):
                    pass
                else:
                    if tag in ('img', 'image', 'use'):
                        self.warnings.add('Only embedded images are available offline.')
                    continue
            elif name in ('class', 'style', 'width', 'height', 'id', 'bgcolor', 'color'):
                if not self.original and not self.svg and tag != 'img' and name != 'id':
                    if name != 'class' or not classes & {'diagram', 'diagram-light', 'diagram-dark', 'legend', 'swatch', 'nod'}:
                        continue
            elif name not in self.ATTRS:
                continue
            safe.append(f' {name}="{html.escape(value, quote=True)}"')
        if tag == 'details':
            self.details.append(len(self.parts))
            if 'open' not in values:
                safe.append(' open')
        if tag == 'body':
            self.body_attrs = ''.join(safe)
            return
        if tag == 'table':
            self.cell_start = None  # A cell containing another table is not a number.
        if tag in ('th', 'td', 'tr'):
            self.finish_cell()  # HTML permits omitted cell end tags.
        if tag in ('th', 'td'):
            self.cell_start = len(self.parts)
        self.parts.append(f"<{tag}{''.join(safe)}>")

    def handle_endtag(self, tag):
        if self.skip:
            if self.skip[-1] == tag:
                self.skip.pop()
            return
        if tag == 'style':
            self.in_style = False
        if tag in ('th', 'td', 'tr', 'table'):
            self.finish_cell()
        if tag == 'svg' and self.svg:
            self.svg -= 1
        if tag == 'summary' and self.details:
            start = self.details[-1]
            label = ''.join(self.parts[start+1:]).strip()
            if re.fullmatch(r'<summary[^>]*>\s*(diagram|mermaid) source\s*', label, re.I):
                self.parts[start] = self.parts[start][:-1] + ' data-diagram-source>'
        if tag == 'details' and self.details:
            self.details.pop()
        if tag in self.TAGS and tag not in ('img', 'col', 'br', 'wbr', 'hr'):
            self.parts.append(f'</{tag}>')

    def handle_data(self, data):
        if self.skip:
            return
        if self.in_style:
            if self.original or self.svg:
                # Never allow a style end tag to be created by serialization.
                self.styles.append(data.replace('<', r'\3c '))
            elif '.swatch' in data:
                # Keep simple swatch rules and root colour tokens local to the key.
                for block in re.findall(r':root\s*\{([^{}]*)\}', data):
                    for key, colour in re.findall(r'(--[\w-]+)\s*:\s*(#[\da-fA-F]+)\b', block):
                        self.styles.append(f'.legend {{{key}:{colour}}}')
                for selector, rule in re.findall(r'((?:\.legend\s+)?\.swatch[\w.-]*)\s*\{([^{}]*)\}', data):
                    self.styles.append(f'.legend {selector.split()[-1]} {{{rule}}}'.replace('<', r'\3c '))
        else:
            self.parts.append(html.escape(data, quote=False))


def md_to_html(md_text: str) -> str:
    """Convert markdown to HTML. Handles headings, code blocks, tables,
    lists, bold, italic, inline code, links, images, blockquotes, and hr."""
    lines = md_text.split('\n')
    out = []
    i = 0
    in_list = None  # 'ul' or 'ol'

    def close_list():
        nonlocal in_list
        if in_list:
            out.append(f'</{in_list}>')
            in_list = None

    def inline(text):
        """Process inline markdown: bold, italic, code, links, images."""
        # Inline code (must be first to avoid processing inside code)
        text = re.sub(r'`([^`]+)`', r'<code>\1</code>', text)
        # Images
        text = re.sub(r'!\[([^\]]*)\]\(([^)]+)\)', r'<img src="\2" alt="\1">', text)
        # Links
        text = re.sub(r'\[([^\]]+)\]\(([^)]+)\)', r'<a href="\2">\1</a>', text)
        # Bold+italic
        text = re.sub(r'\*\*\*(.+?)\*\*\*', r'<strong><em>\1</em></strong>', text)
        # Bold
        text = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', text)
        # Italic
        text = re.sub(r'\*(.+?)\*', r'<em>\1</em>', text)
        return text

    while i < len(lines):
        line = lines[i]

        # Fenced code block
        if line.strip().startswith('```'):
            close_list()
            lang = line.strip()[3:].strip()
            code_lines = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith('```'):
                code_lines.append(lines[i])
                i += 1
            code_text = '\n'.join(code_lines)
            escaped = html.escape(code_text)
            # Detect ASCII art
            is_ascii = bool(re.search(r'[┌┐└┘├┤┬┴│─═║╔╗╚╝╠╣╦╩▲▼◄►←→↑↓]', code_text)) or \
                       (code_text.count('|') > 5 and code_text.count('-') > 10 and code_text.count('\n') > 3)
            cls = 'ascii-art' if is_ascii else (f'language-{lang}' if lang else '')
            out.append(f'<pre class="{cls}"><code>{escaped}</code></pre>')
            i += 1
            continue

        # Horizontal rule
        if re.match(r'^---+\s*$', line) or re.match(r'^\*\*\*+\s*$', line):
            close_list()
            out.append('<hr>')
            i += 1
            continue

        # Headings
        hm = re.match(r'^(#{1,6})\s+(.+)$', line)
        if hm:
            close_list()
            level = len(hm.group(1))
            text = inline(hm.group(2))
            out.append(f'<h{level}>{text}</h{level}>')
            i += 1
            continue

        # Table
        if '|' in line and i + 1 < len(lines) and re.match(r'^[\s|:-]+$', lines[i+1]):
            close_list()
            headers = [c.strip() for c in line.strip().strip('|').split('|')]
            i += 2  # skip separator
            out.append('<table><thead><tr>')
            for h in headers:
                label = inline(h)
                out.append(f'<th{number_attribute(label)}>{label}</th>')
            out.append('</tr></thead><tbody>')
            while i < len(lines) and '|' in lines[i] and lines[i].strip():
                cells = [c.strip() for c in lines[i].strip().strip('|').split('|')]
                out.append('<tr>')
                for c in cells:
                    value = inline(c)
                    out.append(f'<td{number_attribute(value)}>{value}</td>')
                out.append('</tr>')
                i += 1
            out.append('</tbody></table>')
            continue

        # Blockquote
        if line.startswith('>'):
            close_list()
            bq_lines = []
            while i < len(lines) and lines[i].startswith('>'):
                bq_lines.append(lines[i][1:].strip())
                i += 1
            out.append(f'<blockquote><p>{inline(" ".join(bq_lines))}</p></blockquote>')
            continue

        # Unordered list
        um = re.match(r'^(\s*)[-*+]\s+(.+)$', line)
        if um:
            if in_list != 'ul':
                close_list()
                in_list = 'ul'
                out.append('<ul>')
            out.append(f'<li>{inline(um.group(2))}</li>')
            i += 1
            continue

        # Ordered list
        om = re.match(r'^(\s*)\d+\.\s+(.+)$', line)
        if om:
            if in_list != 'ol':
                close_list()
                in_list = 'ol'
                out.append('<ol>')
            out.append(f'<li>{inline(om.group(2))}</li>')
            i += 1
            continue

        # Blank line
        if not line.strip():
            close_list()
            i += 1
            continue

        # Paragraph — collect consecutive non-blank lines
        close_list()
        para_lines = []
        while i < len(lines) and lines[i].strip() and \
              not lines[i].startswith('#') and not lines[i].startswith('```') and \
              not lines[i].startswith('>') and \
              not re.match(r'^---+\s*$', lines[i]) and \
              not re.match(r'^[-*+]\s+', lines[i]) and \
              not re.match(r'^\d+\.\s+', lines[i]) and \
              not ('|' in lines[i] and i + 1 < len(lines) and '---' in lines[i+1]):
            para_lines.append(lines[i])
            i += 1
        if not para_lines:  # A literal leading # is not necessarily a heading.
            para_lines.append(line)
            i += 1
        out.append(f'<p>{inline(" ".join(para_lines))}</p>')

    close_list()
    return '\n'.join(out)


# ============================================================
#  HTML TEMPLATE
# ============================================================
def build_html(body_html: str, theme: dict, filename: str,
               header_left: str = "none", header_right: str = "filename",
               footer_left: str = "date", footer_right: str = "pagenum",
               logo_path: str = None, document=None) -> str:

    t = theme
    original = document is not None and document.original
    body_attrs = document.body_attrs if document else ''
    styles = '\n'.join(document.styles) if document else ''
    policy = """<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; img-src data:; font-src data:; base-uri 'none'; form-action 'none'">""" if document else ''
    now = datetime.now()
    date_str = now.strftime("%m-%d-%Y")

    # Header content
    encoded = None
    if header_left == "logo" and logo_path:
        encoded = base64.b64encode(Path(logo_path).read_bytes()).decode("ascii")

    hr_html = filename if header_right == "filename" else ""
    fl_html = f"Date: {date_str}" if footer_left == "date" else ""
    boxes = []
    if footer_right == "pagenum":
        boxes.append('@bottom-right {content:"Page " counter(page) " of " counter(pages);font:9pt sans-serif}')
    for position, label in (('top-right', hr_html), ('bottom-left', fl_html)):
        if label:
            quoted = json.dumps(label, ensure_ascii=False).replace('<', r'\3c ')
            boxes.append(f'@{position} {{content:{quoted};font:9pt sans-serif}}')
    if encoded:
        boxes.append('@top-left {content:" ";background:url(data:image/png;base64,' + encoded + ') left center / auto 18px no-repeat}')

    thought_bubble = """
.nod {
  position:relative;background:#e9f0f6;border:1.5px solid #4b6075;
  border-radius:22px;padding:12px 18px;font-size:.9em;line-height:1.6;
  margin:44px 0 1.2em;break-inside:avoid;
}
.nod > :last-child {margin-bottom:0}
.nod::before, .nod::after {
  content:"";position:absolute;background:inherit;border:inherit;border-radius:50%;
}
.nod::before {width:16px;height:16px;left:36px;top:-25px}
.nod::after {width:9px;height:9px;left:24px;top:-39px}
""" if t.get('thought_bubble') else ''

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
{policy}
<title>{html.escape(filename)}</title>
<style>
{styles}
</style>
<style>
body {{ overflow-wrap:anywhere }}
table:has([data-md2print-number]) {{table-layout:auto!important}}
th, th * {{overflow-wrap:break-word!important;word-break:normal!important}}
[data-md2print-number], [data-md2print-number] * {{white-space:nowrap!important;word-break:normal!important}}
img,svg {{max-width:100%}}
figure.diagram {{margin:1em 0;padding:0;overflow:visible;break-inside:avoid}}
figure.diagram svg {{display:block;margin:auto;height:auto;max-height:calc({11-t['margin_top']-t['margin_bottom']}in - 4em - 2lh)}}
.diagram-light:has(svg), .diagram-dark:has(svg) {{display:block!important}}
.diagram:has(> .diagram-light svg) > .diagram-dark,
.diagram:has(svg) > details[data-diagram-source] {{display:none!important}}
.diagram + .legend {{display:flex;flex-wrap:wrap;justify-content:center;gap:.5em 1em;break-before:avoid}}
@media print {{
  body {{margin:0!important; padding:0!important}}
  pre {{white-space:pre-wrap!important;overflow-wrap:anywhere}}
  img,svg,pre,tr,li {{break-inside:avoid}}
  * {{print-color-adjust:exact;-webkit-print-color-adjust:exact}}
}}
@page {{
  size: letter;
  margin: {t['margin_top']}in {t['margin_right']}in {t['margin_bottom']}in {t['margin_left']}in;
  {' '.join(boxes)}
}}
</style>
<style media="{'not all' if original else 'all'}">
/* Reset */
*, *::before, *::after {{ box-sizing: border-box; }}
body {{
  margin: 0; padding: 0;
  font-family: {t['body_font']};
  font-size: {t['body_size']}pt;
  color: {t['body_color']};
  line-height: {t['body_line_height']};
}}

/* Content wrapper */
#content {{
  max-width: 100%;
}}

/* Headings — compact spacing */
h1 {{
  font-family: {t['h1_font']};
  font-size: {t['h1_size']}pt;
  color: {t['h1_color']};
  margin: 16px 0 {t['h1_margin']}px 0;
  line-height: 1.2; font-weight: 700;
}}
h1:first-child {{ margin-top: 0; }}
h2 {{
  font-family: {t['h2_font']};
  font-size: {t['h2_size']}pt;
  color: {t['h2_color']};
  margin: 14px 0 {t['h2_margin']}px 0;
  line-height: 1.25; font-weight: 600;
}}
h3 {{
  font-family: {t['h3_font']};
  font-size: {t['h3_size']}pt;
  color: {t['h3_color']};
  margin: 12px 0 {t['h3_margin']}px 0;
  line-height: 1.3; font-weight: 600;
}}

/* Paragraphs */
p {{ margin: 0 0 8px 0; }}

/* Lists */
ul, ol {{ margin: 4px 0 8px 0; padding-left: 24px; }}
li {{ margin-bottom: 3px; }}

/* Code blocks */
pre {{
  background: {t['code_bg']};
  border: 1px solid #e1e4e8;
  border-radius: 4px;
  padding: 10px 12px;
  font-size: {t['code_size']}pt;
  font-family: 'SF Mono', 'Fira Code', 'Cascadia Code', 'JetBrains Mono', 'Menlo', 'Monaco', 'Consolas', monospace;
  line-height: 1.4;
  overflow-x: visible;
  white-space: pre;
  word-wrap: normal;
  page-break-inside: avoid;
}}
pre.ascii-art {{
  font-size: {max(t['code_size'] - 1, 7)}pt;
  line-height: 1.2;
  letter-spacing: 0;
}}
code {{
  font-family: 'SF Mono', 'Fira Code', 'Cascadia Code', 'JetBrains Mono', 'Menlo', 'Monaco', 'Consolas', monospace;
}}
code:not(pre code) {{
  background: #f0f0f0;
  padding: 1px 4px;
  border-radius: 3px;
  font-size: 0.9em;
}}

/* Tables */
table {{
  border-collapse: collapse;
  width: 100%;
  margin: 10px 0;
  font-size: 0.9em;
  page-break-inside: avoid;
}}
th, td {{
  border: 1px solid #d0d7de;
  padding: 5px 8px;
  text-align: left;
}}
th {{ background: #f6f8fa; font-weight: 600; }}
{thought_bubble}

/* Misc */
hr {{ border: none; border-top: 2px solid #ddd; margin: 16px 0; }}
blockquote {{
  border-left: 4px solid #ddd; margin: 10px 0;
  padding: 4px 14px; color: #555;
}}
img {{ max-width: 100%; }}
a {{ color: {t['h2_color']}; }}

/* Break control */
h1, h2, h3 {{ page-break-after: avoid; }}
tr {{ page-break-inside: avoid; }}

@media screen {{
  body {{ padding: 0.5in; max-width: 8.5in; margin: 0 auto; background: #fff; }}

}}
</style>
</head>
<body{body_attrs}>
<div id="content">
{body_html}
</div>
</body>
</html>"""


# ============================================================
#  CLI
# ============================================================
def main():
    parser = argparse.ArgumentParser(
        description="MD2Print — Convert Markdown or HTML to print-optimized HTML",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python3 md2print.py notes.md                    # Default theme, opens browser
  python3 md2print.py notes.md --theme ocean      # Ocean Blue theme
  python3 md2print.py notes.md -o output.html     # Save to file without opening
  python3 md2print.py notes.md --h1-color '#c0392b' --body-size 12
  python3 md2print.py --list-themes               # Show all themes

Themes: default, ocean, forest, amber, slate
        """
    )
    parser.add_argument("input", nargs="?", help="Input Markdown, text or HTML file")
    parser.add_argument("--keep-original", action="store_true", help="Keep embedded HTML styles and apply page settings")
    parser.add_argument("-o", "--output", help="Output .html file (default: <input>.print.html)")
    parser.add_argument("--theme", default="default", help="Theme name (default, ocean, forest, amber, slate)")
    parser.add_argument("--open", action="store_true", default=True, help="Open in browser (default: yes)")
    parser.add_argument("--no-open", action="store_true", help="Don't open in browser")
    parser.add_argument("--list-themes", action="store_true", help="List available themes")

    # Override individual settings
    parser.add_argument("--body-size", type=float, help="Body font size in pt")
    parser.add_argument("--body-color", help="Body text color (hex)")
    parser.add_argument("--h1-color", help="H1 heading color (hex)")
    parser.add_argument("--h2-color", help="H2 heading color (hex)")
    parser.add_argument("--h3-color", help="H3 heading color (hex)")
    parser.add_argument("--h1-size", type=float, help="H1 font size in pt")
    parser.add_argument("--h2-size", type=float, help="H2 font size in pt")
    parser.add_argument("--h3-size", type=float, help="H3 font size in pt")
    parser.add_argument("--code-size", type=float, help="Code font size in pt")
    parser.add_argument("--margin", type=float, help="All margins in inches")
    parser.add_argument("--margin-top", type=float, help="Top margin in inches")
    parser.add_argument("--margin-bottom", type=float, help="Bottom margin in inches")
    parser.add_argument("--margin-left", type=float, help="Left margin in inches")
    parser.add_argument("--margin-right", type=float, help="Right margin in inches")
    parser.add_argument("--header-left", choices=["none", "logo"], default="none")
    parser.add_argument("--header-right", choices=["none", "filename"], default="filename")
    parser.add_argument("--footer-left", choices=["none", "date"], default="date")
    parser.add_argument("--footer-right", choices=["none", "pagenum"], default="pagenum")
    parser.add_argument("--logo", help="Path to logo PNG for header")

    args = parser.parse_args()

    if args.header_left == 'logo' and not args.logo:
        parser.error('--header-left logo requires --logo')
    if args.list_themes:
        print("Available themes:")
        for name, t in THEMES.items():
            print(f"  {name:10s}  H1: {t['h1_color']}  H2: {t['h2_color']}  H3: {t['h3_color']}  Body: {t['body_font'][:20]}")
        sys.exit(0)

    if not args.input:
        parser.error("input file is required (or use --list-themes)")

    # Load theme
    theme_name = args.theme.lower()
    if theme_name not in THEMES:
        print(f"Unknown theme '{args.theme}'. Available: {', '.join(THEMES.keys())}")
        sys.exit(1)
    theme = dict(THEMES[theme_name])

    # Apply overrides
    if args.body_size: theme['body_size'] = args.body_size
    if args.body_color: theme['body_color'] = args.body_color
    if args.h1_color: theme['h1_color'] = args.h1_color
    if args.h2_color: theme['h2_color'] = args.h2_color
    if args.h3_color: theme['h3_color'] = args.h3_color
    if args.h1_size: theme['h1_size'] = args.h1_size
    if args.h2_size: theme['h2_size'] = args.h2_size
    if args.h3_size: theme['h3_size'] = args.h3_size
    if args.code_size: theme['code_size'] = args.code_size
    if args.margin:
        theme['margin_top'] = theme['margin_bottom'] = args.margin
        theme['margin_left'] = theme['margin_right'] = args.margin
    if args.margin_top is not None: theme['margin_top'] = args.margin_top
    if args.margin_bottom is not None: theme['margin_bottom'] = args.margin_bottom
    if args.margin_left is not None: theme['margin_left'] = args.margin_left
    if args.margin_right is not None: theme['margin_right'] = args.margin_right

    # Read input
    input_path = Path(args.input)
    if not input_path.exists():
        print(f"File not found: {args.input}")
        sys.exit(1)

    output_path = Path(args.output) if args.output else input_path.with_suffix('.print.html')
    if output_path.resolve() == input_path.resolve() or (output_path.exists() and output_path.samefile(input_path)):
        parser.error("Output would overwrite the input file")
    md_text = input_path.read_text(encoding='utf-8-sig')
    filename = input_path.name

    # Convert
    if not md_text.strip():
        parser.error("The input file is empty")
    document = None
    if input_path.suffix.lower() in ('.html', '.htm'):
        document = PrintDocument(args.keep_original)
        document.feed(md_text)
        document.close()
        for warning in sorted(document.warnings):
            print(warning, file=sys.stderr)
        body_html = ''.join(document.parts)
        if not body_html.strip():
            parser.error("No static HTML content to print")
    elif args.keep_original:
        parser.error("--keep-original requires an HTML input")
    else:
        body_html = md_to_html(md_text)
    full_html = build_html(
        body_html, theme, filename,
        header_left=args.header_left, header_right=args.header_right,
        footer_left=args.footer_left, footer_right=args.footer_right,
        logo_path=args.logo, document=document
    )

    output_path.write_text(full_html, encoding='utf-8')
    print(f"Generated: {output_path}")

    if not args.no_open:
        if not webbrowser.open(output_path.resolve().as_uri()):
            sys.exit(f"Could not open the browser. Output saved at {output_path}")
        print("Opened in browser. Use Cmd+P to print or save as PDF.")


if __name__ == "__main__":
    main()
