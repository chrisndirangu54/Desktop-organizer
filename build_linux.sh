#!/bin/bash
set -euo pipefail

cd "$(dirname "$0")"

python3 -c "import tkinter, sqlite3"
python3 -m venv --system-site-packages .venv
.venv/bin/python -m pip install --upgrade pip pyinstaller
.venv/bin/python -m pip install -r requirements.txt
xvfb-run -a .venv/bin/python -m unittest discover -s tests -v
xvfb-run -a .venv/bin/python tandao_file_agent.py --smoke-test

.venv/bin/python -m PyInstaller \
  --noconfirm --clean --onefile \
  --name TandaoFileIntelligence \
  --collect-all keyring \
  --add-data "assets:assets" \
  tandao_file_agent.py

package_name="TandaoFileIntelligence-linux-x86_64"
package_dir="dist/$package_name"
mkdir -p "$package_dir"
cp dist/TandaoFileIntelligence "$package_dir/"
cp INSTALL-LINUX.txt "$package_dir/README.txt"
tar -czf "dist/$package_name.tar.gz" -C dist "$package_name"

echo "Archive complete: dist/$package_name.tar.gz"
