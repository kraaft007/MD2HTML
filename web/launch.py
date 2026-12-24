#!/usr/bin/env python3
"""Open each Finder selection in an independent, offline MD2Print window."""
import base64
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

WEBAPP = Path(__file__).resolve().with_name("index.html")
MARKER = '<script type="application/octet-stream" id="md2print-source"></script>'


def launch_file(filepath):
    source = Path(filepath).absolute()
    if source.suffix.lower() not in {'.md', '.txt', '.markdown', '.htm', '.html'}:
        raise ValueError(f"Unsupported file type: {source.name}")
    template = WEBAPP.read_text(encoding="utf-8")
    if template.count(MARKER) != 1:
        raise ValueError("MD2Print needs a matching web/index.html")
    data = dict(filename=source.name, path=str(source), content=source.read_text(encoding="utf-8-sig"))
    # The original may contain script end tags. Never interpolate it as markup.
    payload = base64.b64encode(json.dumps(data).encode("ascii")).decode("ascii")
    page = template.replace(MARKER, MARKER.replace('</script>', payload + '</script>'))
    fd, path = tempfile.mkstemp(suffix=".html", prefix="md2print_")
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        stream.write(page)
    subprocess.run(["/usr/bin/open", path], check=True)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(f"Usage: {sys.argv[0]} <file.md or file.html> [...]")
    failed = False
    for path in sys.argv[1:]:
        try:
            launch_file(path)
        except (OSError, ValueError, subprocess.CalledProcessError) as exc:
            print(f"{path}: {exc}", file=sys.stderr)
            failed = True
    sys.exit(int(failed))
