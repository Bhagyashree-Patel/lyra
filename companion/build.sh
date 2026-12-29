#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
python3 -c 'import AppKit, WebKit'
work="$(mktemp -d)"
pyinstaller --osx-bundle-identifier dev.iamdainwi.lyra --windowed --name 'Lyra Companion' --distpath "$work/dist" --workpath "$work/build" --specpath "$work" companion/lyra.py
ditto -c -k --keepParent "$work/dist/Lyra Companion.app" companion/Lyra-Companion-macOS.zip
