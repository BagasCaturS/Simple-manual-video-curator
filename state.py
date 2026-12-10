import json
import os
from pathlib import Path, PurePosixPath

SIDECAR = ".vidcurator.json"
NOTE_SUFFIX = ".vidcurator-note.json"
DEFAULT_BUCKETS = [
    {"id": "accepted", "label": "Accepted", "folder": "accepted"},
    {"id": "declined", "label": "Declined", "folder": "declined"},
]


def _valid_bucket(b):
    return (
        isinstance(b, dict)
        and all(isinstance(b.get(k), str) and b[k] for k in ("id", "label", "folder"))
        and b["folder"] not in (".", "..")
        and not any(c in b["folder"] for c in "/\\")
    )


def _valid_rel_path(value):
    if not isinstance(value, str) or not value or "\\" in value or ":" in value:
        return False
    path = PurePosixPath(value)
    return bool(path.parts) and not path.is_absolute() and ".." not in path.parts


def load(folder):
    data = {
        "buckets": [dict(b) for b in DEFAULT_BUCKETS],
        "marks": {},
        "ignored": [],
        "recursive": False,
        "mode": None,
    }
    try:
        raw = json.loads((Path(folder) / SIDECAR).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return data
    if not isinstance(raw, dict) or raw.get("version") != 1:
        return data
    raw_buckets = raw.get("buckets")
    buckets = (
        [b for b in raw_buckets if _valid_bucket(b)]
        if isinstance(raw_buckets, list)
        else []
    )
    if buckets:
        data["buckets"] = [
            {"id": b["id"], "label": b["label"], "folder": b["folder"]} for b in buckets
        ]
    ids = {b["id"] for b in data["buckets"]}
    raw_marks = raw.get("marks")
    data["marks"] = (
        {
            k: v
            for k, v in raw_marks.items()
            if _valid_rel_path(k) and isinstance(v, str) and v in ids
        }
        if isinstance(raw_marks, dict)
        else {}
    )
    raw_ignored = raw.get("ignored")
    data["ignored"] = (
        [
            x
            for x in raw_ignored
            if isinstance(x, str) and x and not any(c in x for c in "/\\")
        ]
        if isinstance(raw_ignored, list)
        else []
    )
    data["recursive"] = bool(raw.get("recursive"))
    mode = raw.get("mode")
    data["mode"] = mode if mode in ("videos", "photos", "both") else None
    return data


def save(folder, data):
    path = Path(folder) / SIDECAR
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps({"version": 1, **data}, indent=1, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


def note_path(path):
    return Path(str(path) + NOTE_SUFFIX)


def load_note(path):
    try:
        raw = json.loads(note_path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ""
    if not isinstance(raw, dict) or raw.get("version") != 1:
        return ""
    note = raw.get("note")
    return note if isinstance(note, str) else ""


def save_note(path, text):
    target = note_path(path)
    if not text.strip():
        target.unlink(missing_ok=True)
        return
    tmp = target.with_name(target.name + ".tmp")
    tmp.write_text(
        json.dumps({"version": 1, "note": text}, ensure_ascii=False), encoding="utf-8"
    )
    os.replace(tmp, target)


def move_note(src, dst):
    source = note_path(src)
    if source.exists():
        os.replace(source, note_path(dst))
