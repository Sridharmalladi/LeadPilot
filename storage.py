"""Atomic local JSON files. No credentials or network access belong here."""
import json
import os
from pathlib import Path
import tempfile
from datetime import datetime, timezone


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def application_dir():
    return Path.home() / "Library" / "Application Support" / "LeadPilot"


def write_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            json.dump(data, stream, ensure_ascii=False, indent=2, allow_nan=False)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def read_json(path):
    path = Path(path)
    if path.stat().st_size > 5_000_000:
        raise ValueError("This file exceeds the 5 MB report limit.")
    return json.loads(path.read_text(encoding="utf-8"))
