"""Local, single-process persistence. All read/modify/write operations share LOCK."""
from __future__ import annotations

import csv
import io
import json
import os
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUNTIME = Path(os.environ.get("SDP_RUNTIME_DIR", ROOT / "data" / "runtime"))
LOCK = threading.RLock()


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def atomic_bytes(path: Path, value: bytes):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    try:
        with temporary.open("wb") as handle:
            handle.write(value)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def read_json(name, default=None):
    path = RUNTIME / name
    return json.loads(path.read_text()) if path.exists() else default


def save_json(name, value):
    atomic_bytes(RUNTIME / name, json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False).encode())


def rows(name):
    path = RUNTIME / name
    if not path.exists():
        return []
    # A truncated last line after a hard shutdown must not hide the remaining log.
    result = []
    for line in path.read_text().splitlines():
        try:
            result.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return result


def append(name, value):
    with LOCK:
        RUNTIME.mkdir(parents=True, exist_ok=True)
        with (RUNTIME / name).open("a") as handle:
            handle.write(json.dumps(value, ensure_ascii=False, allow_nan=False) + "\n")
            handle.flush()


def audit(kind, message, user=None, **details):
    append("events.jsonl", {
        "timestamp": now(), "kind": kind, "message": message,
        "user_id": user.get("id") if user else None,
        "actor": user.get("email", "anonymous") if user else "anonymous", **details,
    })


def csv_bytes(records, fields):
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()
    for record in records:
        safe = {}
        for key, value in record.items():
            # Spreadsheet formula injection is irrelevant to numeric metrics.
            if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
                value = "'" + value
            safe[key] = value
        writer.writerow(safe)
    return ("\ufeff" + buffer.getvalue()).encode("utf-8")
