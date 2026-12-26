#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../.."
dmg="output/mac/Kewat-AI-Video-Analyzer-Pro-1.0-arm64.dmg"
mkdir -p .run/macos
if [[ ! -s .run/controlled.mp4 ]]; then
  .venv/bin/python tests/fixture.py .run/controlled.mp4
fi
shasum -a 256 -c "$dmg.sha256"
mount=$(mktemp -d "$PWD/.run/macos/disk.XXXXXX")
hdiutil attach "$dmg" -readonly -nobrowse -mountpoint "$mount" >/dev/null
trap 'hdiutil detach "$mount" && { [[ ! -d "$mount" ]] || rmdir "$mount"; }' EXIT
app="$mount/Kewat AI Video Analyzer Pro.app"
[[ "$(readlink "$mount/Applications")" == "/Applications" ]]
[[ -s "$mount/Read Me.txt" && -s "$mount/User Guide.pdf" ]]
[[ ! -e "$app/Contents/Resources/web/data" ]]
codesign --verify --strict --deep --verbose=1 "$app"
plutil -lint "$app/Contents/Info.plist"
.venv/bin/python -u packaging/macos/smoke.py "$app"
