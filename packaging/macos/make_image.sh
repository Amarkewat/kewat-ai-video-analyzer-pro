#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../.."
name="Kewat AI Video Analyzer Pro"
tmp=".run/macos/Kewat-arm64.dmg"
dest="output/mac/Kewat-AI-Video-Analyzer-Pro-1.0-arm64.dmg"
mkdir -p output/mac
if [[ "${1:-}" != "--image-only" ]]; then
  npm run build
  .venv/bin/python packaging/macos/bundle.py
fi
# All content is a copy. Do not follow the Applications link.
chmod -RP a+rX ".run/macos/image/$name.app"
codesign --verify --deep --strict ".run/macos/image/$name.app"
hdiutil create -ov -fs HFS+ -volname "$name" -srcfolder .run/macos/image -format ULFO "$tmp"
hdiutil verify "$tmp"
mv -f "$tmp" "$dest"
shasum -a 256 "$dest" > "$dest.sha256"
ls -lh "$dest"
