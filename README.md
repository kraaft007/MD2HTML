# MD2Print

Format Markdown, text and static HTML for printing or saving as PDF.

Open **web/index.html** directly or launch **MD2Print**. Choose **Open Markdown or HTML** or drop a file on the preview. The browser app works offline. The command-line converter uses the Python standard library.

## Printing an HTML file

- **Apply Theme** starts with print-friendly text. Pick a preset or adjust fonts, spacing and colours. For HTML, changing themes keeps your margins and page labels.
- **Keep Original** uses the file’s embedded styles. Switch back at any time. Changing a text control also returns to Apply Theme.
- **Print / Save as PDF** opens the print dialog. Use Letter paper. Chrome supports the custom page labels. In Safari enable the browser’s own headers and footers for page numbers. The on-screen lines are estimates.

MD2Print skips scripts in imported files and blocks external loads. The original file stays intact. Embed images and export Mermaid diagrams as inline SVG before importing. Diagrams that need JavaScript to draw them may be absent.

For documents with a sidebar, MD2Print omits navigation marked as a table of contents (`.toc`). When a figure provides both light and dark diagram variants, it prints the light version once and leaves out the diagram source listing.

## Quick Start

```bash
git clone https://github.com/kraaft007/MD2HTML.git
cd MD2HTML
chmod +x install.sh
./install.sh
```

The installer sets up everything on your Mac in one step:

| What gets installed | Where |
|---|---|
| **MD2Print.app** | `/Applications/` — double-click or drag to Dock |
| **CLI tool** | `~/Documents/MD2Print/md2print.py` |
| **Web app** | `~/Documents/MD2Print/web/index.html` |
| **Quick Action** | `~/Library/Services/` — right-click in Finder |

## Four Ways to Use It

### 1. App Icon

Double-click **MD2Print** in `/Applications` to launch the web app. Drag it to your Dock for one-click access.

### 2. Quick Action (Finder)

Select one or more Markdown, text, `.html` or `.htm` files in Finder, right-click, and choose **Quick Actions > Convert to Print HTML**. Each file opens in an independent formatter window.

### 3. Command Line

```bash
python3 md2print.py report.html --theme forest       # Restyle as report.print.html
python3 md2print.py report.htm --keep-original --margin 0.75
python3 md2print.py notes.md                          # Default theme, opens browser
python3 md2print.py notes.md --theme ocean             # Ocean Blue theme
python3 md2print.py notes.md -o report.html            # Save to specific file
python3 md2print.py notes.md --no-open                 # Convert without opening
python3 md2print.py --list-themes                      # Show all themes
```

### 4. Web App (Drag & Drop)

Open `web/index.html` in any browser. Drag in Markdown, text or HTML files or paste markdown text. Customize fonts, colors, margins, and headers/footers in real time. Print with Cmd+P.

## Built-in Themes

| Theme | Body Font | Heading Colors | Character |
|---|---|---|---|
| **default** | System sans-serif | Dark neutral | Clean, modern |
| **ocean** | Georgia (serif) | Blue hierarchy | Professional, calm |
| **forest** | Charter (serif) | Green hierarchy | Earthy, natural |
| **amber** | Palatino (serif) | Warm amber | Classic, warm |
| **slate** | Helvetica | Cool gray | Minimal, corporate |

## Requirements

- **macOS** with Python 3.6+ for the installer and CLI
- No `pip install`, no virtual environments, no node modules
- Quick Action and App require macOS; CLI and web app work on any OS

## Tests

Run `make test` to check the converter CLI. The suite uses temporary files and Python's standard library. For optional browser checks, run `node tests/browser.cjs` with Playwright (Chromium and WebKit) and Poppler’s `pdftotext` installed. The test writes sample PDFs under `outputs/browser/`.

## Project Structure

```
MD2HTML/
├── md2print.py        CLI converter (pure Python, zero dependencies)
├── web/
│   └── index.html     Standalone browser GUI
├── install.sh         macOS one-step installer
└── examples/
    ├── Guide-Lessons1.md
    └── Notion-Guide-Lessons1.pdf
```

## Documentation

See [Operators Manual](Operators-Manual.md) for the full reference: all CLI flags, theme customization, web app features, header/footer configuration, and troubleshooting.

## License

MIT. The standalone app embeds Marked 12.0.1 and DOMPurify 3.5.2. See [third-party licences](web/vendor/).
