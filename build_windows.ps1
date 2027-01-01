$ErrorActionPreference = "Stop"

if (-not (Get-Command py -ErrorAction SilentlyContinue)) {
    throw "Python launcher (py.exe) is required. Install Python 3.10+ first."
}

py -3 -c "import tkinter, sqlite3"
if ($LASTEXITCODE -ne 0) {
    throw "Python must include Tkinter and SQLite support."
}

py -3 -m venv .venv
& .\.venv\Scripts\python.exe -m pip install --upgrade pip pyinstaller
if ($LASTEXITCODE -ne 0) { throw "Could not install build dependencies." }
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw "Could not install AI integration dependencies." }

& .\.venv\Scripts\python.exe -m unittest discover -s tests -v
if ($LASTEXITCODE -ne 0) { throw "Tests failed; refusing to package." }

& .\.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean --onefile --windowed --icon assets\icon.ico --add-data "assets;assets" --collect-all keyring --name TandaoFileIntelligence tandao_file_agent.py
if ($LASTEXITCODE -ne 0) { throw "PyInstaller build failed." }

Write-Host "Build complete: dist\TandaoFileIntelligence.exe"
