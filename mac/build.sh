#!/bin/bash
# Build an offline Mac app in a fresh destination. Leave any installed copy
# intact until compilation and signing have succeeded.
set -eu
cd "$(dirname "$0")/.."
app="${1:-$PWD/outputs/MD2Print.app}"
if [ -e "$app" ]; then
    echo "Choose a new build destination. $app already exists." >&2
    exit 1
fi
mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources"
cp mac/Info.plist "$app/Contents/"
cp web/index.html "$app/Contents/Resources/"
icon=/Applications/MD2Print.app/Contents/Resources/applet.icns
if [ -f "$icon" ]; then cp "$icon" "$app/Contents/Resources/"; fi
export MACOSX_DEPLOYMENT_TARGET=13.0
xcrun swiftc mac/*.swift -o "$app/Contents/MacOS/MD2Print"
codesign --force --sign - "$app"
codesign --verify "$app"
