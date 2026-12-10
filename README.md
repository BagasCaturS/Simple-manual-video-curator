# VidCurator

A local desktop app for quickly reviewing a folder of videos and photos and sorting
them into `accepted/` and `declined/`. Nothing is moved until you press **Finish**.

![VidCurator UI](docs/screenshot.png)

## Features

- Open or drop a folder; scans videos and photos, optionally including subfolders.
- Mixed folders prompt for **Videos**, **Photos**, or **Both**, and remember the choice.
  A **Review** selector switches modes without reopening the folder.
- **Edit** switches to a vertical workspace: the preview starts at the left quarter
  and can be resized by dragging the divider; controls take the remaining space.
  This is layout-only; it does not modify files.
- Plays videos inline with seek, volume, and play/pause controls.
- Shows photos fit-to-window with EXIF orientation applied; videos and photos share
  the same buckets, undo, resume, finish, and export flow.
- Views camera RAW files using their embedded preview, with a half-size demosaic
  fallback for files that lack a usable preview.
- Add a persistent note to any video or photo; notes are saved beside the file and move with it on **Finish**.
- Keyboard-first workflow: mark a clip into a bucket, then jump straight to the next.
- Decisions are saved to `.vidcurator.json` in the reviewed folder, so a restart loses nothing.
- **Ctrl+Z** undoes any number of marks made since the last Finish.
- Buckets are configurable (label + folder); defaults are `accepted/` and `declined/`.
- Decisions are applied only on **Finish**, after a preview of every source and target path.
- Files keep their subfolder (`sub/clip.mp4` → `accepted/sub/clip.mp4`); name collisions are renamed automatically (`clip (1).mp4`).
- Shows size, modified date, duration, and resolution while reviewing.
- Reopening a folder resumes at the first unmarked item in the current view.
- Exports the current decisions and notes as CSV.
- Fully local: no uploads, accounts, or network calls.
- Dark, keyboard-friendly interface built with PySide6.

## Requirements

- Python 3.10+
- Windows, macOS, or Linux with Qt Multimedia support
- On Windows, PySide6 ships the required multimedia backend.
- Camera RAW decoding uses `rawpy` (installed with `requirements.txt`). Windows and
  Apple Silicon macOS wheels bundle LibRaw; on Linux, install the system LibRaw package
  first. Other platforms may need to build `rawpy` from source.

## Install

```powershell
git clone https://github.com/BagasCaturS/Simple-manual-video-curator.git
cd Simple-manual-video-curator
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

If PowerShell blocks activation, call the venv interpreter directly:

```powershell
.\.venv\Scripts\python.exe main.py
```

On macOS/Linux, activate the environment with `source .venv/bin/activate`.

## Build a Windows executable

```powershell
pip install pyinstaller
pyinstaller VidCurator.spec
```

The one-file executable is written to `dist/VidCurator.exe`. It bundles Qt,
the multimedia plugins, and rawpy, so it can be copied to another Windows PC
without installing Python.

## Run

```powershell
python main.py
```

## How to use

1. Click **Open Folder** or drop a folder onto the window. Tick **Subfolders** to
   include nested folders. If the folder has both videos and photos, choose
   **Videos**, **Photos**, or **Both**; the choice is remembered.
2. Review each item. Press **W** / **S** for the first two buckets (default: accept /
   decline), or **1**–**9** for any bucket. The app advances automatically.
   Press **N** or click the note box to add a note for the current item.
3. Press **Ctrl+Z** to undo marks, most recent first.
4. Use **A** / **D** to go back or forward. For videos, **Q** / **E** skip 5 seconds,
   **Space** plays or pauses, and **Ctrl+Up** / **Ctrl+Down** change volume.
5. Press **F** (or **Finish**) when done. The dialog lists every move; confirm to apply.
6. Marked files move into their bucket folder (`accepted/`, `declined/`, or your own).
   Unmarked files stay in place.

**Buckets** opens a small editor for the bucket labels and folder names. Each reviewed
folder keeps its own buckets, marks, subfolder setting, and review mode in
`.vidcurator.json`. **Export** writes a CSV of the current view, including notes.

Notes are stored beside their media file as `<filename>.vidcurator-note.json`, so they
move with the file on **Finish** and are shown again if the bucket folder is reopened.
Clearing a note deletes its sidecar.

Marks, **Finish**, and **Export** only cover the current mode. Marks made for the other
type stay saved; switch the **Review** selector to see and process them.

**Edit** maximizes the window and gives the preview the left quarter of the current
window, with notes and controls on the right. Drag the divider to make the preview
larger or smaller; the controls resize to use the remaining width. Toggle Edit off to
restore the previous window size. It works for both videos and photos and does not
trim, crop, rotate, or export media.

Moved files disappear from the queue on the next scan. With **Subfolders** on, bucket
folders and previously used bucket folders are skipped, so sorted files are not listed
again.

## Keyboard shortcuts

| Key | Action |
| --- | --- |
| `W` / `S` | Mark into bucket 1 / 2 and play next |
| `1`–`9` | Mark into that bucket and play next |
| `N` | Focus the note box |
| `Ctrl+Z` | Undo the last mark |
| `A` | Previous item |
| `D` | Next item |
| `Q` | Back 5 seconds (video) |
| `E` | Forward 5 seconds (video) |
| `Space` | Play / pause (video) |
| `Ctrl+Up` / `Ctrl+Down` | Volume up / down (video) |
| `F` | Finish and move marked files |
| `?` | Show shortcuts |

## Supported formats

Videos: `.mp4`, `.mkv`, `.mov`, `.avi`, `.webm`, `.m4v`, `.wmv`, `.flv`

Photos: `.jpg`, `.jpeg`, `.jfif`, `.png`, `.gif`, `.bmp`, `.webp`, `.tif`, `.tiff`

RAW photos: `.3fr`, `.arw`, `.cr2`, `.cr3`, `.crw`, `.dcr`, `.dng`, `.erf`, `.fff`,
`.gpr`, `.iiq`, `.k25`, `.kdc`, `.mef`, `.mos`, `.mrw`, `.nef`, `.nrw`, `.orf`, `.pef`,
`.ptx`, `.raf`, `.raw`, `.rw2`, `.rwl`, `.sr2`, `.srf`, `.srw`, `.x3f`

Actual playback and image decoding depend on the codecs available through Qt on your
system. RAW support depends on the LibRaw version and camera model. Animated images show
their first frame. HEIC, AVIF, and RAW video are not included.

## Project structure

```
main.py           UI, playback/photo viewing, shortcuts, review and finish flow
photos.py         photo and RAW loading (embedded previews, demosaic fallback)
curator.py        media scanning, move planning, and collision-safe moves
state.py          per-folder decisions and per-file note sidecars
test_ui.py        UI, modes, undo, resume, and finish-flow tests
test_photos.py    image/RAW loading tests
test_curator.py   media scanning and move-planning tests
test_state.py     sidecar load/save tests
requirements.txt  pinned PySide6 and rawpy packages
```

## Tests

```powershell
python -m unittest -v
```

The UI tests use Qt's offscreen platform, so they do not open a window.

## Notes

- Files are not moved until you confirm **Finish**.
- Marks are saved as you go, so switching folders or closing the app does not lose them.
  A read-only folder still works for the session, with one warning.
- Dropping a folder replaces the current one; the previous folder's marks and notes are already saved.
- Edit mode restores the window geometry from before it was enabled. The preview starts
  at about a quarter of the window width and can be resized from there.
- Notes are plain text. Each noted file gets one small `.vidcurator-note.json` sidecar;
  moving files outside the app does not move their note sidecars.
- Notes save shortly after typing and when you leave the note box. Press **Esc** to
  leave it and resume keyboard review.
- Very large photos are decoded at full size and may take a moment to appear; they are
  scaled to fit the window and re-scaled when the window resizes.
- RAW files normally load from their embedded preview. If a preview is missing or
  smaller than 1024px, the app demosaics at half resolution, which can take a moment.
  RAW previews are capped at 4096px for display; the details row shows sensor dimensions.
- If a file is still locked by the player, the app waits briefly and retries once.
  Any remaining failures are reported, and their marks are kept so you can press
  **F** again.
- Renaming a bucket's folder only changes future moves; files already moved stay where
  they are. Previously used bucket folders are excluded from subfolder scans.

## License

No license file is included. Contact the repository owner before reusing the code.
