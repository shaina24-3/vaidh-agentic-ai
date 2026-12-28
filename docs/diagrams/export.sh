#!/bin/sh
# SVG -> PNG with headless Edge or Chrome. Run from Git Bash: sh docs/diagrams/export.sh
cd "$(dirname "$0")"; W=$(pwd -W); E="/c/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"; [ -f "$E" ] || E="/c/Program Files/Google/Chrome/Application/chrome.exe"; T=$(mktemp -d)
for x in D1-implemented-system:1220 D2-alternative-design:760 D3-memory-lifecycle:960; do n=${x%%:*}; timeout 40 "$E" --headless --disable-gpu --user-data-dir="$(cygpath -m "$T")/$n" --hide-scrollbars --window-size=1500,${x##*:} --screenshot="$W/$n.png" "file:///$W/$n.svg" >/dev/null 2>&1 & done; wait; ls -la *.png
