#!/bin/bash
set -euo pipefail

cd "$(dirname "$0")"

MACOS_ARCH="${1:?Pass x86_64 or arm64}"
case "$MACOS_ARCH" in
  x86_64|arm64) ;;
  *) echo "Unsupported macOS architecture: $MACOS_ARCH" >&2; exit 2 ;;
esac

export MACOSX_DEPLOYMENT_TARGET=11.0

python3 -c "import tkinter, sqlite3"
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip pyinstaller
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python tandao_file_agent.py --smoke-test

mkdir -p build/TandaoFileIntelligence.iconset dist
iconset="build/TandaoFileIntelligence.iconset"
sips -z 16 16 assets/icon.png --out "$iconset/icon_16x16.png" >/dev/null
sips -z 32 32 assets/icon.png --out "$iconset/icon_16x16@2x.png" >/dev/null
sips -z 32 32 assets/icon.png --out "$iconset/icon_32x32.png" >/dev/null
sips -z 64 64 assets/icon.png --out "$iconset/icon_32x32@2x.png" >/dev/null
sips -z 128 128 assets/icon.png --out "$iconset/icon_128x128.png" >/dev/null
sips -z 256 256 assets/icon.png --out "$iconset/icon_128x128@2x.png" >/dev/null
sips -z 256 256 assets/icon.png --out "$iconset/icon_256x256.png" >/dev/null
sips -z 512 512 assets/icon.png --out "$iconset/icon_256x256@2x.png" >/dev/null
sips -z 512 512 assets/icon.png --out "$iconset/icon_512x512.png" >/dev/null
sips -z 1024 1024 assets/icon.png --out "$iconset/icon_512x512@2x.png" >/dev/null
iconutil -c icns "$iconset" -o build/TandaoFileIntelligence.icns

.venv/bin/python -m PyInstaller \
  --noconfirm --clean --onedir --windowed \
  --name "Tandao File Intelligence" \
  --icon build/TandaoFileIntelligence.icns \
  --osx-bundle-identifier com.tandao.fileintelligence \
  --target-architecture "$MACOS_ARCH" \
  --collect-all keyring \
  --add-data "assets:assets" \
  tandao_file_agent.py

app="dist/Tandao File Intelligence.app"
if [ ! -d "$app" ]; then
  echo "PyInstaller did not create $app" >&2
  exit 1
fi
"$app/Contents/MacOS/Tandao File Intelligence" --smoke-test

dmg_root="$(mktemp -d)"
cp -R "$app" "$dmg_root/"
ln -s /Applications "$dmg_root/Applications"
hdiutil create \
  -volname "Tandao File Intelligence" \
  -srcfolder "$dmg_root" \
  -ov -format UDZO \
  "dist/TandaoFileIntelligence-macOS-$MACOS_ARCH.dmg"

echo "DMG complete: dist/TandaoFileIntelligence-macOS-$MACOS_ARCH.dmg"
