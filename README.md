# Tandao File Intelligence

A local-first Windows desktop organiser that scans a folder, proposes category-based moves, and waits for explicit approval before changing files.

## v0.1 scope

- Windows 10/11 desktop interface using Python and Tkinter.
- Recursive scan that does not follow directory symlinks.
- Deterministic file classification by extension.
- SHA-256 exact-duplicate detection (advisory only).
- Preview list before any file operation.
- Explicit approval for selected or all non-duplicate moves.
- SQLite operation journal and undo of the most recent batch.
- No file deletion, network access, cloud inference, or automatic startup.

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

Choose a subfolder to organise. The scanner only creates a proposed plan. Review it and select **Approve selected** or **Approve all safe moves** to execute. Duplicate candidates are excluded from bulk approval. **Undo last batch** restores the most recent recorded batch if the original paths are available.

## Run tests

```powershell
py -3 -m unittest discover -s tests -v
```

## Build a Windows executable

Install PyInstaller in the active environment, then run:

```powershell
py -m pip install pyinstaller
py -m PyInstaller --noconfirm --clean --onefile --windowed --name TandaoFileIntelligence tandao_file_agent.py
```

The executable is written to `dist/TandaoFileIntelligence.exe`. GitHub Actions also builds a Windows x64 executable after tests pass and uploads it as the `TandaoFileIntelligence-windows-x64` workflow artifact (14-day retention); open the successful workflow run and download its Artifacts section.

## Safety model and limitations

- Select a specific working folder; filesystem roots, the profile root, and well-known Windows system directory names are rejected.
- Files and destinations are checked to remain inside the selected folder.
- Symlinks are skipped; the scanner does not follow directory symlinks.
- The preview records file size, modification time and inode; eligible files up to 128 MiB also receive a SHA-256 content fingerprint that is rechecked before movement, detecting same-size edits even when timestamps are restored.
- Destination creation uses an atomic no-replace hard-link operation followed by source unlink; collisions cannot silently overwrite an existing file. Immediately before unlinking, the destination and source are checked against the device/inode captured during preview, rejecting path swaps detected during the move. Filesystems that do not support same-volume hard links fail closed.
- Moves require same-volume hard-link support. A successful operation is recorded in a local SQLite journal; journal failures trigger a best-effort rollback.
- Undo refuses to overwrite an occupied original path.
- Exact duplicate candidates are flagged and never included in bulk approval.
- Unknown extensions are left untouched.
- Hashing is currently limited to files no larger than 128 MiB to bound scan cost.
- Recursive scanning runs on a background worker so the Tkinter interface remains responsive while a folder is indexed. Progress is currently reported at scan completion rather than as a per-file progress stream; very large scans can still be I/O intensive.
- Classification is currently deterministic and extension-based. Optional local-LLM classification (for example through a user-installed local inference server), semantic content indexing, system-tray operation, background watching, and administrator policy management are not yet included.

## Local data

The operation journal is stored at:

`%LOCALAPPDATA%\TandaoFileIntelligence\history.sqlite3`

File contents are not uploaded or transmitted. The app does not make network requests.

## Project status

This is an initial implementation intended for review and testing. Run the test suite and validate on representative copies of your own folders before organising important data. Keep an independent backup.
