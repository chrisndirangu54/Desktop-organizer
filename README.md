# Tandao File Intelligence

A local-first Windows desktop organiser that scans a folder, proposes category-based moves, and waits for explicit approval before changing files.

## v0.1 scope

- Windows 10/11 desktop interface using Python and Tkinter.
- Scans loose files in the chosen folder; including subfolders is opt-in. Directory symlinks are never followed.
- Deterministic file classification by extension: documents, spreadsheets, presentations, images, 3D models, video, audio, archives and code.
- SHA-256 exact-duplicate detection. Duplicates are labelled and organized like any other file; none are deleted.
- Preview list before any file operation.
- One **Organize** button that moves selected files, one category, or every listed file after confirmation.
- Background file-move and undo workers with per-file progress.
- Background metadata indexing and filename/path search with extension and inclusive minimum/maximum size filters (MiB).
- Inspectable relationship groups with member-file metadata and evidence explanations.
- Read-only relationship hints and evidence-based folder suggestions.
- Cooperative cancellation between files; each individual file operation completes atomically.
- SQLite operation journal with a **History** tab that lists every organize and can undo any of them.
- No file deletion, cloud inference, or automatic startup. Optional AI uses a local Ollama service on loopback only.

## Requirements

- Python 3.10 or newer.
- Tkinter (included with standard Windows Python installations).

There are no third-party runtime dependencies.

## Run from source

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
py tandao_file_agent.py
```

Select **Choose folder** and pick a subfolder. The app scans it straight away and shows where each file would go; scanning never moves anything. Select **Organize** to move every listed file, click a category folder to organize only that category, or select individual rows first. The button always states how many files it will move, and asks for confirmation. Exact duplicates are labelled in the list and move with everything else; the app never deletes a copy. Files whose name is already used in the destination never move. Files inside subfolders are left alone unless you turn on **Also move files out of subfolders** under **Options**; leave it off for folders that contain projects or apps. The **History** tab lists every organize with its date, folder and files; select one and choose **Undo this organize** to put back just those files, even if you have organized again since. **Undo last organize** restores the most recent recorded batch if the original paths are available.

## Optional local semantic classification

The **Sort text files by content with local AI** control, under **Options**, is off by default. To enable it:

1. Install [Ollama](https://ollama.com/) on the same Windows computer.
2. In a terminal, download a local model, for example: `ollama pull qwen2.5:3b`.
3. Keep Ollama running, enable the local-AI checkbox, and enter the installed model tag.
4. Scan and inspect the proposed destinations and confidence labels before approving any move.

When enabled, only eligible UTF-8 text files up to 48 KiB are considered, with a maximum of 25 model requests per scan and an 8-second request timeout, and up to 25 eligible text files per scan are sent to the local model. Requests are hard-coded to `127.0.0.1:11434`; the application offers no remote-host setting. Model output must be valid JSON, name an existing category, and report confidence of at least 0.75. Otherwise the deterministic extension-based classification is retained. Binary documents, PDFs, images, and files above the size limit are not sent to the model. The feature is optional and can be disabled at any time.

Local model inference is not a security boundary: file content is treated as untrusted prompt data, and model classifications can be wrong. Review every proposed destination. The application does not upload file contents to a cloud service.

## Run tests

```powershell
py -3 -m unittest discover -s tests -v
```

## Download and run on Windows

Use GitHub's **Code → Download ZIP** for the `main` branch, or download the branch source archive directly:

[Download Tandao File Intelligence source ZIP](https://github.com/chrisndirangu54/Desktop-organizer/archive/refs/heads/main.zip)

This is GitHub's repository source archive, not a GitHub Actions artifact and not a bundled executable. Extract the ZIP, open the extracted project folder in PowerShell, then run:

```powershell
py -3 tandao_file_agent.py
```

Python 3.10 or newer with Tkinter is required. The app has no third-party runtime dependencies. If the `py` launcher is unavailable, install Python from [python.org](https://www.python.org/downloads/windows/) with Tcl/Tk support. Do not bypass a browser or antivirus warning; report the exact detection name for investigation.

## Optional local executable build

For developer testing only, install PyInstaller and build locally:

```powershell
py -m pip install pyinstaller
py -m PyInstaller --noconfirm --clean --onedir --windowed --icon assets\icon.ico --add-data "assets;assets" --name TandaoFileIntelligence tandao_file_agent.py
```

The application bundle is written to `dist/TandaoFileIntelligence/`. Unsigned third-party executables may receive antivirus or SmartScreen warnings. Do not disable security controls to bypass a detection. The project does not distribute a compiled executable.
 
## Safety model and limitations

- Select a specific working folder; filesystem roots, the profile root, and well-known Windows system directory names are rejected.
- Files and destinations are checked to remain inside the selected folder.
- Symlinks are skipped; the scanner does not follow directory symlinks.
- The preview records file size, modification time and inode; eligible files up to 128 MiB also receive a SHA-256 content fingerprint that is rechecked before movement, detecting same-size edits even when timestamps are restored.
- Destination creation uses an atomic no-replace hard-link operation followed by source unlink; collisions cannot silently overwrite an existing file. Immediately before unlinking, the destination and source are checked against the device/inode captured during preview, rejecting path swaps detected during the move. Filesystems that do not support same-volume hard links fail closed.
- Moves require same-volume hard-link support. A successful operation is recorded in a local SQLite journal; journal failures trigger a best-effort rollback.
- Undo refuses to overwrite an occupied original path.
- Move and undo batches run in background workers with per-file progress. Cancellation is observed between files; move-time hashing also checks cancellation between chunks. The current atomic move or restore is allowed to finish before cancellation takes effect. The interface blocks conflicting scans and operations while a batch is running, and refreshes the preview afterward.
- Exact duplicates are labelled and moved under their own names. They are never merged or deleted.
- Unknown extensions are left untouched.
- Hashing is currently limited to files no larger than 128 MiB to bound scan cost. SHA-256 is computed in 1 MiB chunks, with cancellation checks between chunks.
- Recursive scanning runs on a background worker, reports live file-count progress, and supports cooperative cancellation between files and between SHA-256 chunks. A cancelled scan discards its partial results. An in-flight local Ollama request remains bounded by its 8-second timeout and is not forcibly interrupted; cancellation is observed when that request returns.
- Classification defaults to deterministic extension-based rules, with optional confidence-gated semantic classification through local Ollama for eligible text files. The metadata-intelligence module powers the **Find files** tab. Build or refresh an index for the selected root, search filenames and paths with an optional extension filter, inspect shared-name and near-time relationship hints, and review folder suggestions. Indexing reads filesystem metadata only and never opens file contents. Results are held in memory for the current app session; no content index is created. Relationship and folder suggestions are advisory and never trigger file operations. The UI caps rendered search results at 500 rows while retaining the full match count. System-tray operation, background watching, and administrator policy management are not yet included.

## Local data

The operation journal is stored at:

`%LOCALAPPDATA%\TandaoFileIntelligence\history.sqlite3`

File contents are not uploaded to a cloud service. The app has no remote inference endpoint; when optional Ollama classification is enabled, eligible file text is sent only to the loopback Ollama service on this computer.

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
- Website laptop: based on [EnergyOS notebook](https://sketchfab.com/3d-models/energyos-notebook-a5483e74a73143cdb3a453ebd167ce06) by cheb_max, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The logo was removed and the screen replaced.
- Website photos, cropped and colour adjusted: [loose drawers](https://commons.wikimedia.org/wiki/File:2007_2099394562_card_catalog.jpg) by Justin Henry and [card catalogue](https://commons.wikimedia.org/wiki/File:2009_3962573662_card_catalog.jpg) by Stuart Caie, both [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/).
- Website typeface: Barlow, SIL Open Font License.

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

The **Find files** tab exposes these capabilities after you choose a working folder. Select **Build index**, then search by filename or path; results filter as you type or change the extension and optional minimum/maximum size bounds in MiB, with work kept off the UI thread. The **Related files** tab distinguishes shared-name hints from low-confidence time clusters. Select a relationship and choose **Show related files** (or double-click the row) to review its member files, indexed sizes, timestamps, and containing folders. Time-cluster explanations describe adjacent modification gaps rather than implying that the entire sequence fits inside one window. **Folder suggestions** explains the evidence behind each grouping recommendation. Select a result and use **Open containing folder** (or double-click a row) to open the folder in Windows Explorer; the application does not execute the selected file. Indexing and search run in background workers. Metadata is retained in memory for the current session only. Changing the selected root or completing any move/undo attempt invalidates the previous index, which must be rebuilt before searching again. No recommendation changes the filesystem.
