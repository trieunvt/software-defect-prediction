"""Staged uploads, explicit promotion and version restoration."""
import hashlib
import json
import os
from pathlib import Path
import pickle
import re
import signal
import subprocess
import sys
import tempfile
import uuid

from . import ml, storage as db


def registry_path():
    return ml.MODELS / "registry.json"


def entries():
    path = registry_path()
    return json.loads(path.read_text()) if path.exists() else []


def save(values):
    db.atomic_bytes(registry_path(), json.dumps(values, allow_nan=False).encode())


def validate_file(path, canonical):
    environment = {key: value for key, value in os.environ.items()
                   if key in {"PATH", "SYSTEMROOT", "TMPDIR", "SDP_MODEL_BATCH_MS"}}
    environment.update(PYTHONPATH=str(db.ROOT), OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")
    with tempfile.TemporaryDirectory(prefix="modulescope-validator-") as working:
        process = subprocess.Popen([sys.executable, "-m", "app.model_worker", str(path), str(canonical)],
                                   cwd=working, env=environment, stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, start_new_session=True)
        try:
            output, errors = process.communicate(timeout=40)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.communicate()
            raise ValueError("Model validation exceeded the 40 second deadline.")
    try:
        report = json.loads(output)
    except (ValueError, UnicodeDecodeError):
        raise ValueError("Validation process failed or exceeded its resource limits.")
    if process.returncode or not report.get("passed"):
        raise ValueError(report.get("error", "Model validation failed."))
    if not canonical.is_file() or canonical.stat().st_size > 50 * 1024**2:
        raise ValueError("Validated artifact is missing or exceeds 50 MB.")
    return report


def stage(content, filename, actor):
    ident = uuid.uuid4().hex
    folder = ml.MODELS / "candidates"
    folder.mkdir(parents=True, exist_ok=True)
    canonical = folder / f"{ident}.pkl"
    record = {"id": ident, "filename": Path(filename).name[:160], "created_at": db.now(),
              "actor": actor["email"], "status": "validating", "original_sha256": hashlib.sha256(content).hexdigest()}
    with db.LOCK:
        values = entries()
        if sum(r["status"] in {"validated", "validating"} for r in values) >= 20:
            raise ValueError("There are 20 pending models. Activate or discard a candidate before uploading another.")
        values.append(record)
        save(values)
    try:
        with tempfile.TemporaryDirectory(prefix="modulescope-upload-") as temporary:
            path = Path(temporary) / "upload.pkl"
            path.write_bytes(content)
            report = validate_file(path, canonical)
        digest = hashlib.sha256(canonical.read_bytes()).hexdigest()
        record.update(status="validated", validation=report, sha256=digest, version=digest[:12])
    except Exception as exc:
        canonical.unlink(missing_ok=True)
        record.update(status="rejected", reason=str(exc)[:600])
    with db.LOCK:
        values = entries()
        values = [record if r["id"] == ident else r for r in values]
        save(values)
        db.audit("model", "Candidate " + record["status"], actor, candidate_id=ident)
    if record["status"] == "rejected":
        raise ValueError(record["reason"])
    return record


def activate(ident, expected_version, actor):
    with db.LOCK:
        if ml.info()["version"] != expected_version:
            raise ValueError("The active version changed. Refresh the model page before activating.")
        values = entries()
        record = next((r for r in values if r["id"] == ident), None)
        if not record or record["status"] != "validated":
            raise ValueError("Select a validated candidate that has not been activated or discarded.")
        content = (ml.MODELS / "candidates" / f"{record['id']}.pkl").read_bytes()
        if hashlib.sha256(content).hexdigest() != record["sha256"]:
            raise ValueError("The validated artifact changed. Upload and validate it again.")
        result = ml.activate(content, record["filename"], actor)
        record.update(status="activated", activated_at=db.now())
        save(values)
        return result


def discard(ident, actor):
    with db.LOCK:
        values = entries()
        record = next((r for r in values if r["id"] == ident), None)
        if not record or record["status"] != "validated":
            raise ValueError("Only a pending validated model can be discarded.")
        (ml.MODELS / "candidates" / f"{ident}.pkl").unlink(missing_ok=True)
        record["status"] = "discarded"
        save(values)
        db.audit("model", "Candidate discarded", actor, candidate_id=ident)


def versions():
    active = ml.info()
    archived = [{"version": path.stem, "bytes": path.stat().st_size}
                for path in sorted((ml.MODELS / "archive").glob("*.pkl"))
                if re.fullmatch(r"[0-9a-f]{12}", path.stem) and path.stem != active["version"]]
    return {"active": active, "archives": archived, "candidates": list(reversed(entries()[-30:]))}


def recover_interrupted():
    with db.LOCK:
        values = entries()
        changed = False
        for record in values:
            if record["status"] == "validating":
                record.update(status="rejected", reason="Validation was interrupted by a server restart. Upload the artifact again.")
                (ml.MODELS / "candidates" / f"{record['id']}.pkl").unlink(missing_ok=True)
                changed = True
        if changed:
            save(values)


def rollback(version, expected_version, actor):
    if not re.fullmatch(r"[0-9a-f]{12}", version):
        raise ValueError("Invalid archived version.")
    path = ml.MODELS / "archive" / f"{version}.pkl"
    if not path.is_file():
        raise ValueError("Archived model not found.")
    with tempfile.TemporaryDirectory(prefix="modulescope-rollback-") as temporary:
        canonical = Path(temporary) / "validated.pkl"
        validate_file(path, canonical)
        bundle = ml.read_bundle(canonical.read_bytes())
    with db.LOCK:
        if ml.info()["version"] != expected_version:
            raise ValueError("The active version changed. Refresh before rolling back.")
        result = ml.install(bundle, version, f"restored-{version}.pkl", actor)
        db.audit("model", "Model rolled back", actor, previous_version=expected_version, version=version)
        return result
