"""CSV preview and idempotent commits scoped to the authenticated owner."""
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import uuid
import math
from datetime import datetime, timezone

from . import ml, storage as db
from .features import DATASET_COLUMNS, FEATURE_KEYS

MAX_ROWS = 200
MAX_BYTES = 2 * 1024**2


def path_for(ident):
    if not re.fullmatch(r"[0-9a-f]{32}", ident):
        raise ValueError("Invalid import ID.")
    return db.RUNTIME / "batches" / f"{ident}.json"


def load(ident, user):
    path = path_for(ident)
    result = json.loads(path.read_text()) if path.exists() else None
    if not result or result["user_id"] != user["id"]:
        raise ValueError("Import not found.")
    return result


def quality_warnings(metrics):
    result = []
    for unique, total in [("uniq_Op", "total_Op"), ("uniq_Opnd", "total_Opnd")]:
        if metrics[unique] > metrics[total]:
            result.append(f"{unique} is greater than {total}; check the measurements.")
    return result


def preview(content, filename, user):
    if len(content) > MAX_BYTES:
        raise ValueError("CSV files must be at most 2 MB.")
    try:
        reader = csv.DictReader(io.StringIO(content.decode("utf-8-sig"), newline=""), strict=True)
        headers = reader.fieldnames or []
        if len(headers) != len(set(headers)) or not set(DATASET_COLUMNS).issubset(headers):
            raise ValueError("Use the template: all 21 JM1 column names are required without duplicate headers.")
        if set(headers) - set(DATASET_COLUMNS) - {"source_file"}:
            raise ValueError("Only the 21 JM1 columns and optional source_file are accepted.")
        items = []
        for index, row in enumerate(reader, 2):
            if len(items) >= MAX_ROWS:
                raise ValueError("A CSV import can contain at most 200 modules.")
            item = {"row": index, "source_file": (row.get("source_file") or f"Module {index - 1}").strip(),
                    "errors": [], "warnings": []}
            metrics = {}
            if None in row:
                item["errors"].append("Unexpected extra fields in this row.")
            if not 1 <= len(item["source_file"]) <= 160:
                item["errors"].append("Module name must contain 1 to 160 characters.")
            for key, column in zip(FEATURE_KEYS, DATASET_COLUMNS):
                try:
                    value = row.get(column)
                    if value is None or not value.strip():
                        raise ValueError()
                    metrics[key] = float(value)
                    if not math.isfinite(metrics[key]) or not 0 <= metrics[key] <= 1e12:
                        item["errors"].append(f"{column}: use a finite number between 0 and 1e12.")
                except (ValueError, TypeError):
                    item["errors"].append(f"{column}: a numeric value is required.")
            if not item["errors"]:
                try:
                    ml.validate_metrics(metrics)
                    item["warnings"] = quality_warnings(metrics)
                except ValueError as exc:
                    item["errors"].append(str(exc))
            item["metrics"] = metrics if not item["errors"] else None
            items.append(item)
    except (UnicodeDecodeError, csv.Error) as exc:
        raise ValueError("Use a valid UTF-8 CSV file with the template headers.") from exc
    if not items:
        raise ValueError("CSV has no data rows.")
    result = {"id": uuid.uuid4().hex, "user_id": user["id"], "created_at": db.now(), "status": "preview",
              "filename": Path(filename).name[:160], "sha256": hashlib.sha256(content).hexdigest(),
              "version": ml.info()["version"], "items": items,
              "valid_rows": sum(not r["errors"] for r in items), "invalid_rows": sum(bool(r["errors"]) for r in items)}
    with db.LOCK:
        folder = db.RUNTIME / "batches"
        folder.mkdir(parents=True, exist_ok=True)
        existing = sorted(folder.glob("*.json"), key=lambda p: p.stat().st_mtime)
        # Keep completed results; expire only old uncommitted previews for this user.
        for path in existing:
            old = json.loads(path.read_text())
            age = datetime.now(timezone.utc) - datetime.fromisoformat(old["created_at"])
            if old["user_id"] == user["id"] and old["status"] == "preview" and age.total_seconds() > 3600:
                path.unlink()
        if sum(json.loads(p.read_text())["user_id"] == user["id"] and json.loads(p.read_text())["status"] == "preview"
               for p in folder.glob("*.json")) >= 20:
            raise ValueError("You have 20 pending previews. Run an import or wait for old previews to expire.")
        db.atomic_bytes(path_for(result["id"]), json.dumps(result, allow_nan=False).encode())
    db.audit("prediction", "CSV previewed", user, batch_id=result["id"], rows=len(items))
    return result


def public(result):
    return {key: value for key, value in result.items() if key != "user_id"}
