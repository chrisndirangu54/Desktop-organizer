# Tandao File Intelligence

A local-first Windows, macOS, and Linux desktop organiser that scans a folder, proposes category-based moves, and waits for explicit approval before changing files.

## Features

- Windows 10/11, macOS 11 or newer, and Ubuntu 22.04+ (x86_64) desktop interface using Python and Tkinter.
- Scans loose files in the chosen folder; including subfolders is opt-in. Directory symlinks are never followed.
- Deterministic file classification by extension: documents, spreadsheets, presentations, images, 3D models, video, audio, archives and code. Any other type goes to an **Other** folder, and the list is grouped by type.
- SHA-256 exact-duplicate detection, with reversible removal: one copy always stays and the extras move to a **Removed duplicates** folder. Nothing is deleted.
- Preview list before any file operation.
- One **Organize** button that moves selected files, one category, or every listed file after confirmation.
- Background file-move and undo workers with per-file progress.
- Background metadata indexing and filename/path search with extension and inclusive minimum/maximum size filters (MiB).
- Inspectable relationship groups with member-file metadata and evidence explanations.
- Read-only relationship hints and evidence-based folder suggestions.
- Cooperative cancellation between files; each individual file operation completes atomically.
- SQLite operation journal with a **History** tab that lists every organize and duplicate removal and can undo any of them.
- Optional AI classification with local Ollama, OpenAI, Anthropic, Google Gemini, OpenAI-compatible endpoints, or a configured MCP classifier.
- API keys and remote MCP tokens are stored in the operating-system credential manager, not in the settings file.
- No file deletion or automatic startup. AI is off by default, and all AI suggestions remain in the preview until the user confirms file moves.

## Requirements

- Python 3.10 or newer.
- Windows: Tkinter (included with standard Windows Python installations).
- macOS: Python 3.10 or newer with Tkinter.
- Linux: Python 3.10 or newer with Tkinter and a graphical desktop session.

Install the Python dependencies for secure credential storage and MCP support:

```powershell
py -3 -m pip install -r requirements.txt
```

## Run from source

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
py -3 -m pip install -r requirements.txt
py tandao_file_agent.py
```

On macOS, install Python 3.10 or newer with Tkinter, then run:

```sh
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 tandao_file_agent.py
```

Select **Choose folder** and pick a subfolder. The app scans it straight away and shows where each file would go; scanning never moves anything. Select **Organize** to move every listed file, click a category folder to organize only that category, or select individual rows first. The button always states how many files it will move, and asks for confirmation. Exact duplicates are labelled in the list. **Remove duplicates** keeps one copy of each and moves the extras to a **Removed duplicates** folder inside the folder you chose; if you skip it, copies are organized with everything else. Removing duplicates doesn't free disk space until you delete that folder yourself. Files whose name is already used in the destination never move. Files inside subfolders are left alone unless you turn on **Also move files out of subfolders** under **Options**; leave it off for folders that contain projects or apps. The **History** tab lists every organize and every duplicate removal with its date, folder and files; select one and choose **Put files back** to restore just those files, even if you have organized again since. **Undo last** restores the most recent recorded batch if the original paths are available.

## Optional local semantic classification

The **Sort text files by content with AI** control, under **Options**, is off by default. Select a provider and open **AI settings** to configure it:

1. Choose Local Ollama, OpenAI, Anthropic Claude, Google Gemini, an OpenAI-compatible endpoint, or an MCP classifier.
2. Enter API keys and MCP bearer tokens in **AI settings**. Keys are saved in the operating-system credential manager; they are never written to the JSON settings file.
3. Configure model names, a compatible endpoint, or an MCP server. Local MCP servers use a command and JSON argument list; remote MCP servers use Streamable HTTP over HTTPS (HTTP is allowed only for loopback).
4. Enable AI sorting and scan. Review every proposed destination and confidence label before approving any move.

Only eligible UTF-8 text files up to 48 KiB are considered, with at most 25 AI requests per scan. Local Ollama requests go only to `127.0.0.1:11434`. When a cloud provider or remote MCP server is selected, the filename and text of each eligible file are sent to that service; provider usage may incur charges. The feature is opt-in. Binary documents, PDFs, images, and files above the size limit are not sent. Network failures stop the scan and are reported; no files are moved.

An MCP server must expose the configured classifier tool (default `classify_file`) with `file_name`, `content`, and `categories` arguments, and return JSON containing `category` and `confidence`. The application calls only that tool and uses its result only as a classification suggestion. MCP servers cannot organize, move, or delete files; all file operations remain under the app's preview, confirmation, and undo controls. Only run local MCP commands and connect to remote servers you trust.

Model inference is not a security boundary: file content is treated as untrusted prompt data, and AI classifications can be wrong. Review every proposed destination.

For local Ollama, install Ollama, run `ollama pull qwen2.5:3b`, then choose **Local Ollama** and enter that model tag. Local inference needs no provider key.

## Run tests

```powershell
py -3 -m unittest discover -s tests -v
```

## Install on Windows

Download the latest Windows installer from [GitHub Releases](https://github.com/chrisndirangu54/Desktop-organizer/releases/latest):

[Download TandaoFileIntelligence-Setup.exe](https://github.com/chrisndirangu54/Desktop-organizer/releases/latest/download/TandaoFileIntelligence-Setup.exe)

Run the setup file and follow the prompts. It installs for your Windows account, creates a Start menu shortcut, and does not require Python or administrator access. A desktop shortcut is optional.

The installer is not digitally signed. Do not bypass browser, antivirus, or Windows security warnings; report the exact warning and detection name for investigation.

### Run from source instead

You can still use GitHub's **Code → Download ZIP** or [download the `main` branch source archive](https://github.com/chrisndirangu54/Desktop-organizer/archive/refs/heads/main.zip). Extract it, open the extracted project folder in PowerShell, and run `py -3 tandao_file_agent.py`. This requires Python 3.10 or newer with Tkinter.

## Build the Windows installer

Install Python 3.10 or newer and [Inno Setup 6](https://jrsoftware.org/isinfo.php), then run from the repository root:

```powershell
.\build_installer.ps1 -Version 0.1.0
```

The script runs the test suite, creates a bundled executable, and writes `dist\TandaoFileIntelligence-Setup.exe`.

## Install on macOS

Download the DMG for your Mac from [GitHub Releases](https://github.com/chrisndirangu54/Desktop-organizer/releases/latest):

- [Apple silicon (M1 or newer)](https://github.com/chrisndirangu54/Desktop-organizer/releases/latest/download/TandaoFileIntelligence-macOS-arm64.dmg)
- [Intel Mac](https://github.com/chrisndirangu54/Desktop-organizer/releases/latest/download/TandaoFileIntelligence-macOS-x86_64.dmg)

Open the DMG and drag Tandao File Intelligence to Applications. The app supports macOS 11 or newer and does not require Python. The DMGs are not signed or notarized; macOS may show a security warning. Do not disable Gatekeeper. A signed/notarized build requires Apple Developer credentials.

## Build the macOS DMG

On a Mac with Python 3.10 or newer and Tkinter, run the script for the machine's processor architecture:

```sh
bash build_macos.sh arm64   # Apple silicon
bash build_macos.sh x86_64  # Intel
```

The script runs the tests and desktop smoke test, then writes an architecture-specific DMG to `dist/`. A release tag publishes the Windows installer, both macOS DMGs, and the Linux x86_64 archive.

## Install on Linux

Download and extract the [Linux x86_64 portable archive](https://github.com/chrisndirangu54/Desktop-organizer/releases/latest/download/TandaoFileIntelligence-linux-x86_64.tar.gz) from [GitHub Releases](https://github.com/chrisndirangu54/Desktop-organizer/releases/latest), then run `./TandaoFileIntelligence` from the extracted directory. It requires Ubuntu 22.04 or a compatible x86_64 Linux distribution with a graphical desktop. Python is bundled; no system-wide install or administrator access is needed.

## Build the Linux archive

On Ubuntu 22.04 or newer, install `python3-tk`, `python3-venv`, and `xvfb`, then run:

```sh
bash build_linux.sh
```

The script runs the tests and desktop smoke test and creates `dist/TandaoFileIntelligence-linux-x86_64.tar.gz`.
 
## Safety model and limitations

- Select a specific working folder; filesystem roots, the profile root, Windows system locations, and macOS system locations are rejected.
- Files and destinations are checked to remain inside the selected folder.
- Symlinks are skipped; the scanner does not follow directory symlinks.
- The preview records file size, modification time and inode; eligible files up to 128 MiB also receive a SHA-256 content fingerprint that is rechecked before movement, detecting same-size edits even when timestamps are restored.
- Destination creation uses an atomic no-replace hard-link operation followed by source unlink; collisions cannot silently overwrite an existing file. Immediately before unlinking, the destination and source are checked against the device/inode captured during preview, rejecting path swaps detected during the move. Filesystems that do not support same-volume hard links fail closed.
- Moves require same-volume hard-link support. A successful operation is recorded in a local SQLite journal; journal failures trigger a best-effort rollback.
- Undo refuses to overwrite an occupied original path.
- Move and undo batches run in background workers with per-file progress. Cancellation is observed between files; move-time hashing also checks cancellation between chunks. The current atomic move or restore is allowed to finish before cancellation takes effect. The interface blocks conflicting scans and operations while a batch is running, and refreshes the preview afterward.
- Removing duplicates only moves files. Just before each extra copy moves, the kept copy is hashed again; if it has changed or gone, the extra stays where it is. Empty files and files over 128 MiB are never treated as duplicates.
- Some files always stay put: unfinished downloads, hidden, system and dot files, Office lock files, shortcuts, and `.gltf` scenes with their `.bin` data. Unknown types also stay if they sit beside a `.dll` or inside a subfolder, because they probably belong to an app or project.
- Hashing is currently limited to files no larger than 128 MiB to bound scan cost. SHA-256 is computed in 1 MiB chunks, with cancellation checks between chunks.
- Recursive scanning runs on a background worker, reports live file-count progress, and supports cooperative cancellation between files and between SHA-256 chunks. A cancelled scan discards its partial results. An in-flight local Ollama request remains bounded by its 8-second timeout and is not forcibly interrupted; cancellation is observed when that request returns.
- Classification defaults to deterministic extension-based rules, with optional confidence-gated semantic classification through local Ollama for eligible text files. The metadata-intelligence module powers the **Find files** tab. Build or refresh an index for the selected root, search filenames and paths with an optional extension filter, inspect shared-name and near-time relationship hints, and review folder suggestions. Indexing reads filesystem metadata only and never opens file contents. Results are held in memory for the current app session; no content index is created. Relationship and folder suggestions are advisory and never trigger file operations. The UI caps rendered search results at 500 rows while retaining the full match count. System-tray operation, background watching, and administrator policy management are not yet included.

## Local data

The operation journal is stored at:

- Windows: `%LOCALAPPDATA%\TandaoFileIntelligence\history.sqlite3`
- macOS: `~/Library/Application Support/TandaoFileIntelligence/history.sqlite3`
- Linux: `$XDG_DATA_HOME/TandaoFileIntelligence/history.sqlite3`, or `~/.local/share/TandaoFileIntelligence/history.sqlite3` when XDG_DATA_HOME is unset.

Without AI enabled, file contents are not sent to an inference service. When local Ollama is selected, eligible text stays on this computer. When a cloud provider or remote MCP is selected, eligible file text is sent to that configured service for classification. API keys remain in the operating-system credential manager.

## Website

The landing page lives in `site/` (Vite and Three.js, hosted on Firebase Hosting).

```powershell
cd site
npm install
npm run dev      # local preview
npm run build    # production build in site/dist
npm run deploy   # build, then deploy; choose a project first with: firebase use --add
```

Set the public address in `site/.env`; canonical, social and sitemap URLs all come from it.

## Credits

- Icons: [Lucide](https://lucide.dev), ISC License.
- Website laptop, folders and files: original models made in Blender for this project.
- Website desktop pictures: wallpaper from [Rolling Hills](https://commons.wikimedia.org/wiki/File:Rolling_Hills_-_Flickr_-_Jaykhuang.jpg) by Jay Huang, [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/), cropped, with icons added. The small photo thumbnails are CC0 pictures from Wikimedia Commons by Fabrizio Lunardi, Brigitte Tohm, Clem Onojeghuo, Luke Chesser and rawpixel.com.
- Website typefaces: Barlow and Quicksand, SIL Open Font License.

## Project status

This is an initial implementation intended for review and testing. Run the test suite and validate on representative copies of your own folders before organising important data. Keep an independent backup.

### Responsiveness and cancellation

Directory scans run in a background worker, report live file-count progress, and support cancellation. A cancelled scan discards its partial results; it cannot be approved or applied. File moves and undo operations also run in background workers and report per-file progress. Cancellation takes effect between files, or between hash chunks during move-time verification; an active atomic filesystem operation is allowed to finish before stopping.


## Metadata intelligence (library module)

The `metadata_intelligence.py` module provides privacy-preserving building blocks for local filename/path search and advisory organisation insights:

- Collects file name, extension, parent path, byte size, and modification time only; it never opens file contents.
- Searches case-insensitively with optional extension and size filters.
- Detects shared filename stems across different extensions.
- Identifies low-confidence groups of files modified close together in the same folder; timestamps are a weak signal and must not be treated as proof of project membership.
- Recommends category grouping only when a folder contains at least three files in a supported category.
- Skips symlinks and protected directories, and supports cooperative cancellation.

The **Find files** tab exposes these capabilities after you choose a working folder. Select **Build index**, then search by filename or path; results filter as you type or change the extension and optional minimum/maximum size bounds in MiB, with work kept off the UI thread. The **Related files** tab distinguishes shared-name hints from low-confidence time clusters. Select a relationship and choose **Show related files** (or double-click the row) to review its member files, indexed sizes, timestamps, and containing folders. Time-cluster explanations describe adjacent modification gaps rather than implying that the entire sequence fits inside one window. **Folder suggestions** explains the evidence behind each grouping recommendation. Select a result and use **Open containing folder** (or double-click a row) to open its location in the system file manager; the application does not execute the selected file. Indexing and search run in background workers. Metadata is retained in memory for the current session only. Changing the selected root or completing any move/undo attempt invalidates the previous index, which must be rebuilt before searching again. No recommendation changes the filesystem.
