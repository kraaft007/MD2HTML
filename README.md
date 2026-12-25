# MD2Print

Format Markdown, text and static HTML for printing or saving as PDF.

Launch **MD2Print.app** for a live PDF preview on your Mac. Open **web/index.html** for the browser version. Choose **Open Markdown or HTML** or drop a file on the preview. The browser app works offline. The command-line converter uses the Python standard library.

## Printing an HTML file

- **Apply Theme** starts with print-friendly text. Pick a preset or adjust fonts, spacing and colours. For HTML, changing themes keeps your margins and page labels.
- **Keep Original** uses the file’s embedded styles. Switch back at any time. Changing a text control also returns to Apply Theme.
- **Allow page breaks between diagram rows** appears under **HTML style** for Mermaid flowcharts embedded as SVG in diagram figures. Turn it on to let a long chart continue on the next page between rows of boxes. Charts without space for at least two rows on each side stay together. This option starts off for each new file.
- **Simple Brief** callouts marked with `.brief` keep a pale blue box with a rounded teal border and a teal `.callout-title` when you apply a theme.
- **Remember When** notes marked with `.nod` appear as pale blue thought bubbles in the Default theme.
- **Table numbers** stay on one line automatically in the Mac app, browser editor and command-line converter. Even in Keep Original, tables with numeric cells can adjust column widths to fit amounts, thousands separators and percentages. Longer headings can wrap between words.
- **Source path** · The Mac app prints the file path once above the title on page 1. A home directory such as `/Users/alex/` appears as `~/`. Pasted text has no file path.
- **Mac app** · Scroll through the actual US Letter pages, jump with **Previous** and **Next**, or choose **Fit Page** or **Width**. After each edit, wait for the page count to return. **Save PDF** (⌘S) writes the displayed PDF. **Print** (⌘P) sends that same document to the print dialog. Printer scaling and paper settings can affect the physical output.
- **Browser** · The editor is continuous. Click **Print Preview** or press ⌘P for the browser’s paginated view. Use Letter paper. Chrome supports custom page labels. Safari can add its own headers and footers.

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

Double-click **MD2Print** in `/Applications` to open the Mac app. Its presets are stored separately from Safari. Use **Export JSON** and **Import JSON** to transfer custom themes. Drag it to your Dock for one-click access.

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

In the Safari app, **Default** uses RepoDoc’s light palette and 12 pt system text for Markdown and **Apply Theme**. The panel’s dark switch leaves the document light. Print and PDF keep white paper. **Keep Original**, other presets and the command-line defaults are unchanged.

| Theme | Body Font | Heading Colors | Character |
|---|---|---|---|
| **default** | System sans-serif | RepoDoc navy, teal and blue in the browser | Light preview, white paper |
| **ocean** | Georgia (serif) | Blue hierarchy | Professional, calm |
| **forest** | Charter (serif) | Green hierarchy | Earthy, natural |
| **amber** | Palatino (serif) | Warm amber | Classic, warm |
| **slate** | Helvetica | Cool gray | Minimal, corporate |

## Requirements

- **macOS 13 or newer** with Swift 5.7+ (Xcode or Command Line Tools) for building the Mac app. The installer also uses Python 3.
- No `pip install`, no virtual environments, no node modules
- Quick Action and App require macOS; CLI and web app work on any OS

## Tests

Run `make test` to check the converter CLI. On macOS, run `make test-preview` in a desktop session with Swift and Poppler to exercise the actual PDF view, settings and page labels. The suite uses temporary files and Python's standard library. For optional browser checks, run `node tests/browser.cjs` with Playwright (Chromium and WebKit) and Poppler’s `pdftotext` installed. The test writes sample PDFs under `outputs/browser/`.

Run `node tests/repodoc-light.cjs` with Playwright to check the default browser preview and print styles for Markdown and HTML.

## Project Structure

```
MD2HTML/
├── md2print.py        CLI converter (pure Python, zero dependencies)
├── mac/               WebKit and PDFKit desktop app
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
