#!/bin/bash
# Stage on the destination volume and preserve the old bundle for rollback.
set -eu
source_app="$1"
target="$2"
test "$(basename "$target")" = MD2Print.app
test -x "$source_app/Contents/MacOS/MD2Print"
stage="$(mktemp -d "$(dirname "$target")/.md2print.XXXXXX")"
ditto "$source_app" "$stage/MD2Print.app"
codesign --verify "$stage/MD2Print.app"
if [ -e "$target" ]; then
    backup="$(mktemp -d "$HOME/Library/Application Support/MD2Print-backup.XXXXXX")"
    ditto -ck --keepParent "$target" "$backup/MD2Print.zip"
    echo "Previous app saved at $backup/MD2Print.zip"
    mv "$target" "$stage/previous"
fi
if ! mv "$stage/MD2Print.app" "$target"; then
    if [ -d "$stage/previous" ]; then mv "$stage/previous" "$target"; fi
    exit 1
fi
rm -rf "$stage"
touch "$target"
