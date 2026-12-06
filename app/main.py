"""Role-separated software defect assessment service."""
from __future__ import annotations

import hashlib
import secrets
import time
import uuid
import json
from datetime import date, datetime, timezone
from contextlib import asynccontextmanager
from typing import Literal
from urllib.parse import urlsplit

import numpy as np
from fastapi import Depends, FastAPI, File, HTTPException, Query, Request, Response, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, field_validator
from starlette.concurrency import run_in_threadpool

from . import auth, ml, storage as db, insights, model_registry, batches
from .features import DATASET_COLUMNS, FEATURES, FEATURE_KEYS

STATIC = db.ROOT / "static"
LOGIN_ATTEMPTS = {}
EXPORT_FIELDS = ["prediction_id", "user_id", "source_file", "timestamp", "model_version",
                 *DATASET_COLUMNS, "predicted_defects", "defect_probability",
                 "correct", "actual_defects", "feedback_at", "note"]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")

    @field_validator("name", "email", "source_file", "note", mode="before", check_fields=False)
    @classmethod
    def strip_text(cls, value):
        return value.strip() if isinstance(value, str) else value


class Login(Input):
    email: str = Field(min_length=5, max_length=160)
    password: str = Field(min_length=1, max_length=256)


class Prediction(Input):
    metrics: dict[str, float]
    source_file: str = Field(default="Untitled module", min_length=1, max_length=160)


class ModelAction(Input):
    expected_version: str = Field(pattern=r"^[0-9a-f]{12}$")
    confirmed: bool = Field(strict=True)


class PasswordChange(Input):
    current_password: str = Field(min_length=1, max_length=256)
    new_password: str = Field(min_length=10, max_length=128)


class Feedback(Input):
    prediction_id: str
    correct: bool = Field(strict=True)
    note: str = Field(default="", max_length=500)


class Account(Input):
    name: str = Field(min_length=2, max_length=80)
    email: str = Field(min_length=5, max_length=160)
    password: str = Field(min_length=10, max_length=128)
    role: Literal["User", "Data Scientist"] = "User"


class AccountPatch(Input):
    name: str | None = Field(default=None, min_length=2, max_length=80)
    role: Literal["User", "Data Scientist"] | None = None
    active: bool | None = Field(default=None, strict=True)
    password: str | None = Field(default=None, min_length=10, max_length=128)


def export_records(reviewed_only=False):
    reviews = db.read_json("reviews.json", {})
    result = []
    for prediction in db.rows("predictions.jsonl"):
        # Legacy records are deliberately excluded from authenticated workflows.
        if not prediction.get("user_id") or set(prediction.get("metrics", {})) != set(FEATURE_KEYS):
            continue
        review = reviews.get(prediction["prediction_id"])
        if reviewed_only and not review:
            continue
        row = {k: prediction[k] for k in ("prediction_id", "user_id", "source_file", "timestamp", "model_version")}
        row.update({column: prediction["metrics"][key] for key, column in zip(FEATURE_KEYS, DATASET_COLUMNS)})
        row.update(predicted_defects=int(prediction["predicted_defects"]),
                   defect_probability=prediction["defect_probability"],
                   correct=int(review["correct"]) if review else "",
                   actual_defects=int(review["actual_defects"]) if review else "",
                   feedback_at=review["timestamp"] if review else "", note=review["note"] if review else "")
        result.append(row)
    return result


def sync_feedback_csv():
    db.atomic_bytes(db.RUNTIME / "feedbacks.csv", db.csv_bytes(export_records(True), EXPORT_FIELDS))


@asynccontextmanager
async def lifespan(app):
    db.RUNTIME.mkdir(parents=True, exist_ok=True)
    if ml.ACTIVE.exists():
        ml.get_active()
    model_registry.recover_interrupted()
    with db.LOCK:
        sync_feedback_csv()
    yield


app = FastAPI(title="ModuleScope · Software Defect Assessment", version="2.0", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.middleware("http")
async def access_log(request: Request, call_next):
    start = time.perf_counter()
    origin = request.headers.get("origin")
    if request.method not in {"GET", "HEAD", "OPTIONS"} and origin and (
        urlsplit(origin).netloc != request.url.netloc or urlsplit(origin).scheme != request.url.scheme
    ):
        response = Response("Cross-origin writes are not allowed.", status_code=403)
    else:
        response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "same-origin"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; style-src 'self'; script-src 'self'; "
        "img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
    )
    if request.url.path.startswith("/api"):
        response.headers["Cache-Control"] = "no-store"
    db.audit("access", f"{request.method} {request.url.path}", getattr(request.state, "user", None),
             status=response.status_code, duration_ms=round((time.perf_counter() - start) * 1000, 2),
             ip=request.client.host if request.client else None)
    return response


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/health")
def health():
    return {"status": "ok", "setup_required": not bool(auth.accounts()), "model_ready": ml.ACTIVE.exists()}


@app.post("/api/auth/login")
def login(body: Login, request: Request, response: Response):
    key = (request.client.host if request.client else "local")
    with db.LOCK:
        attempts = [t for t in LOGIN_ATTEMPTS.get(key, []) if t > time.time() - 300]
        if len(attempts) >= 15:
            raise HTTPException(429, "Too many failed sign-ins. Try again in five minutes.")
        user = next((u for u in auth.accounts() if u["email"] == body.email.lower()), None)
        # Spend equal hashing work when the email is unknown.
        valid = auth.verify_password(body.password, user["password_hash"]) if user else (
            auth.verify_password(body.password, auth.hash_password(secrets.token_hex(16))))
        if not valid or not user or not user["active"]:
            LOGIN_ATTEMPTS[key] = attempts + [time.time()]
            db.audit("authentication", "Sign-in rejected")
            raise HTTPException(401, "Email or password is incorrect, or the account is locked.")
        LOGIN_ATTEMPTS.pop(key, None)
        previous = request.cookies.get(auth.COOKIE)
        if previous:
            auth.SESSIONS.pop(hashlib.sha256(previous.encode()).hexdigest(), None)
        token = secrets.token_urlsafe(32)
        auth.SESSIONS[hashlib.sha256(token.encode()).hexdigest()] = {
            "user_id": user["id"], "expires": time.time() + auth.SESSION_TTL}
    response.set_cookie(auth.COOKIE, token, httponly=True, samesite="strict",
                        secure=request.url.scheme == "https", max_age=auth.SESSION_TTL)
    request.state.user = auth.public(user)
    db.audit("authentication", "Signed in", user)
    return auth.public(user)


@app.get("/api/auth/me")
def me(user=Depends(auth.current_user)):
    return user


@app.post("/api/auth/logout")
def logout(request: Request, response: Response, user=Depends(auth.current_user)):
    token = request.cookies.get(auth.COOKIE, "")
    with db.LOCK:
        auth.SESSIONS.pop(hashlib.sha256(token.encode()).hexdigest(), None)
    response.delete_cookie(auth.COOKIE)
    db.audit("authentication", "Signed out", user)
    return {"ok": True}


@app.post("/api/auth/password")
def change_password(body: PasswordChange, response: Response, user=Depends(auth.current_user)):
    with db.LOCK:
        accounts = auth.accounts()
        target = next(u for u in accounts if u["id"] == user["id"])
        if not auth.verify_password(body.current_password, target["password_hash"]):
            raise HTTPException(400, "Current password is incorrect.")
        if body.current_password == body.new_password:
            raise HTTPException(422, "Choose a password different from your current password.")
        target["password_hash"] = auth.hash_password(body.new_password)
        db.save_json("users.json", accounts)
        auth.invalidate(user["id"])
    response.delete_cookie(auth.COOKIE)
    db.audit("account", "Password changed; existing sessions revoked", user)
    return {"ok": True}


@app.get("/api/ready")
def ready(response: Response):
    configured = bool(auth.accounts())
    try:
        ml.get_active()
        model_ready = True
    except (RuntimeError, ValueError):
        model_ready = False
    response.status_code = 200 if configured and model_ready else 503
    return {"ready": configured and model_ready, "accounts_configured": configured, "model_ready": model_ready}


@app.get("/api/schema")
def schema(user=Depends(auth.require("User", "Data Scientist"))):
    return {"features": FEATURES, "defaults": {f["key"]: f["default"] for f in FEATURES}}


@app.get("/api/examples")
def examples(user=Depends(auth.require("User"))):
    frame, _ = ml.load_dataset()
    result = []
    for label in (0, 1):
        row = frame[frame.defects == label].iloc[0]
        result.append({"label": "Defective" if label else "Clean",
                       "source": "JM1 dataset example; label describes the dataset, not a guaranteed prediction",
                       "metrics": {key: float(row[column]) for key, column in zip(FEATURE_KEYS, DATASET_COLUMNS)}})
    return {"items": result}


@app.get("/api/model")
def model_info(user=Depends(auth.require("User", "Data Scientist"))):
    try:
        return ml.info()
    except RuntimeError as exc:
        raise HTTPException(503, str(exc)) from exc


@app.post("/api/predict")
def predict(body: Prediction, user=Depends(auth.require("User"))):
    return assess(body.metrics, body.source_file, user)


def assess(metrics, source_file, user, bundle=None, batch_id=None, explain=True):
    try:
        vector = ml.validate_metrics(metrics)
        bundle = bundle or ml.get_active()
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(503, str(exc)) from exc
    try:
        probability = float(bundle["model"].predict_proba(vector)[0, 1])
        if not np.isfinite(probability) or not 0 <= probability <= 1:
            raise ValueError("Invalid probability")
    except Exception as exc:
        db.audit("model", "Inference failed", user, model_version=bundle["version"])
        raise HTTPException(503, "The active model could not assess these metrics.") from exc
    predicted = probability >= bundle.get("threshold", .5)
    warnings = [f"{f['column']} is outside the observed JM1 range."
                for f in FEATURES if not f["observed_min"] <= metrics[f["key"]] <= f["observed_max"]]
    warnings.extend(batches.quality_warnings(metrics))
    result = {"prediction_id": "P-" + uuid.uuid4().hex[:12], "timestamp": db.now(),
              "user_id": user["id"], "source_file": source_file,
              "model_version": bundle["version"], "predicted_defects": predicted,
              "label": "Defective" if predicted else "Clean",
              "defect_probability": probability, "threshold": bundle.get("threshold", .5),
              "metrics": metrics, "warnings": warnings, "input_source": "csv" if batch_id else "manual",
              "batch_id": batch_id}
    result["review_requested"] = insights.selected_for_review(result)
    if explain:
        result["explanation"] = insights.explain(bundle, metrics)
    if not batch_id:
        db.append("predictions.jsonl", result)
        db.audit("prediction", "Module assessed", user, prediction_id=result["prediction_id"], model_version=bundle["version"])
    return {**result, "feedback": None}


@app.get("/api/history")
def history(limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0),
            q: str = Query("", max_length=160), label: Literal["all", "Clean", "Defective"] = "all",
            user=Depends(auth.require("User"))):
    reviews = db.read_json("reviews.json", {})
    items = [r for r in reversed(db.rows("predictions.jsonl")) if r.get("user_id") == user["id"]]
    items = [r for r in items if (label == "all" or r["label"] == label)
             and q.lower() in (r["source_file"] + r["prediction_id"]).lower()]
    return {"total": len(items), "items": [{**p, "feedback": reviews.get(p["prediction_id"])}
                                         for p in items[offset:offset + limit]]}


@app.get("/api/history/{prediction_id}")
def prediction_detail(prediction_id: str, user=Depends(auth.require("User"))):
    record = next((r for r in db.rows("predictions.jsonl")
                   if r["prediction_id"] == prediction_id and r.get("user_id") == user["id"]), None)
    if not record:
        raise HTTPException(404, "Prediction not found.")
    if not record.get("explanation"):
        try:
            record["explanation"] = insights.explain(ml.bundle_for_version(record["model_version"]), record["metrics"])
        except ValueError as exc:
            record["explanation"] = {"available": False, "note": str(exc)}
    return {**record, "feedback": db.read_json("reviews.json", {}).get(prediction_id)}


@app.get("/api/review-queue")
def review_queue(user=Depends(auth.require("User"))):
    reviews = db.read_json("reviews.json", {})
    requested = [p for p in db.rows("predictions.jsonl")
                 if p.get("user_id") == user["id"] and insights.selected_for_review(p)]
    pending = [p for p in reversed(requested) if p["prediction_id"] not in reviews]
    return {"requested": len(requested), "reviewed": len(requested) - len(pending),
            "items": pending[:20], "policy": "20% selected by a fixed hash of the random record ID, independent of its result"}


@app.post("/api/feedback")
def feedback(body: Feedback, user=Depends(auth.require("User"))):
    with db.LOCK:
        record = next((p for p in db.rows("predictions.jsonl")
                       if p["prediction_id"] == body.prediction_id and p.get("user_id") == user["id"]), None)
        if not record:
            raise HTTPException(404, "Prediction not found.")
        review = {"prediction_id": body.prediction_id, "correct": body.correct,
                  "actual_defects": record["predicted_defects"] if body.correct else not record["predicted_defects"],
                  "timestamp": db.now(), "note": body.note, "user_id": user["id"]}
        reviews = db.read_json("reviews.json", {})
        reviews[body.prediction_id] = review
        db.save_json("reviews.json", reviews)
        sync_feedback_csv()
    db.audit("feedback", "Prediction feedback saved", user, prediction_id=body.prediction_id)
    return review


@app.get("/api/stats")
def stats(user=Depends(auth.require("User"))):
    records = [p for p in db.rows("predictions.jsonl") if p.get("user_id") == user["id"]]
    reviews = db.read_json("reviews.json", {})
    reviewed = sum(p["prediction_id"] in reviews for p in records)
    return {"predictions": len(records), "defective": sum(p["predicted_defects"] for p in records),
            "clean": sum(not p["predicted_defects"] for p in records),
            "reviewed": reviewed, "unreviewed": len(records) - reviewed}


@app.get("/api/users")
def users(user=Depends(auth.require("Admin"))):
    return {"items": [auth.public(u) for u in auth.accounts()]}


@app.post("/api/users", status_code=201)
def create_user(body: Account, user=Depends(auth.require("Admin"))):
    try:
        account = auth.create_account(body.name, body.email, body.password, body.role)
    except ValueError as exc:
        raise HTTPException(409 if "already exists" in str(exc) else 422, str(exc)) from exc
    db.audit("account", "Account created", user, target=account["id"], assigned_role=account["role"])
    return account


@app.patch("/api/users/{user_id}")
def update_user(user_id: str, body: AccountPatch, user=Depends(auth.require("Admin"))):
    with db.LOCK:
        accounts = auth.accounts()
        target = next((u for u in accounts if u["id"] == user_id), None)
        if not target:
            raise HTTPException(404, "Account not found.")
        if target["role"] == "Admin":
            raise HTTPException(403, "This page manages User and Data Scientist accounts only.")
        changes = body.model_dump(exclude_none=True)
        if not changes:
            raise HTTPException(422, "No changes supplied.")
        if "password" in changes:
            target["password_hash"] = auth.hash_password(changes.pop("password"))
        target.update(changes)
        db.save_json("users.json", accounts)
        auth.invalidate(user_id)
    db.audit("account", "Account updated; existing sessions revoked", user, target=user_id)
    return auth.public(target)


@app.get("/api/logs")
def logs(limit: int = Query(30, ge=1, le=200), offset: int = Query(0, ge=0),
         kind: str = Query("", max_length=40), user=Depends(auth.require("Admin"))):
    entries = list(reversed(db.rows("events.jsonl")))
    if kind:
        entries = [e for e in entries if e["kind"] == kind]
    return {"total": len(entries), "items": entries[offset:offset + limit]}


@app.get("/api/monitoring")
def monitoring(user=Depends(auth.require("Admin"))):
    events = db.rows("events.jsonl")
    accesses = [e for e in events if e["kind"] == "access"]
    users = auth.accounts()
    return {"requests": len(accesses), "errors": sum(e["status"] >= 400 for e in accesses),
            "mean_response_ms": round(sum(e["duration_ms"] for e in accesses) / len(accesses), 2) if accesses else 0,
            "active_accounts": sum(u["active"] for u in users), "locked_accounts": sum(not u["active"] for u in users),
            "storage": "Local files", "started": True}


@app.get("/api/dataset")
def dataset_info(user=Depends(auth.require("Data Scientist"))):
    _, profile = ml.load_dataset()
    return profile


@app.get("/api/performance")
def performance(version: str = Query("", max_length=64), start: date | None = None, end: date | None = None,
                period: Literal["week", "month"] = "week", user=Depends(auth.require("Data Scientist"))):
    records = db.rows("predictions.jsonl")
    reviews = db.read_json("reviews.json", {})
    versions = sorted({p["model_version"] for p in records if "model_version" in p})
    try:
        records = insights.select_records(records, version, start, end)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    reviewed = [p for p in records if p["prediction_id"] in reviews]
    result = {"total_predictions": len(records), "reviewed": len(reviewed),
              "unreviewed": len(records) - len(reviewed), "versions": versions, "version": version,
              "accuracy": None, "precision": None, "recall": None, "f1": None,
              "roc_auc": None, "average_precision": None, "confusion_matrix": [[0, 0], [0, 0]],
              "basis": "Latest user-confirmed Correct / Incorrect feedback; self-selected observations",
              "review_sample_requested": sum(insights.selected_for_review(p) for p in records),
              "review_sample_reviewed": sum(insights.selected_for_review(p) and p["prediction_id"] in reviews for p in records),
              "trend": insights.trend(records, reviews, period)}
    if reviewed:
        actual = [int(reviews[p["prediction_id"]]["actual_defects"]) for p in reviewed]
        predicted = [int(p["predicted_defects"]) for p in reviewed]
        probabilities = [p["defect_probability"] for p in reviewed]
        result.update(ml.metric_report(actual, predicted, probabilities))
    return result


@app.get("/api/feedback")
def feedback_history(limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0),
                     user=Depends(auth.require("Data Scientist"))):
    records = list(reversed(export_records(True)))
    return {"items": records[offset:offset + limit], "total": len(records)}


@app.get("/api/export/feedbacks.csv")
def export_feedback(user=Depends(auth.require("Data Scientist"))):
    with db.LOCK:
        data = db.csv_bytes(export_records(True), EXPORT_FIELDS)
    db.audit("export", "Feedback CSV exported", user)
    return Response(data, media_type="text/csv", headers={"Content-Disposition": 'attachment; filename="feedbacks.csv"'})


@app.get("/api/export/history.csv")
def export_history(user=Depends(auth.require("Data Scientist"))):
    with db.LOCK:
        data = db.csv_bytes(export_records(), EXPORT_FIELDS)
    db.audit("export", "Prediction history with feedback exported", user)
    return Response(data, media_type="text/csv", headers={"Content-Disposition": 'attachment; filename="history.csv"'})


@app.post("/api/model/upload")
async def upload_model(request: Request, file: UploadFile = File(...), user=Depends(auth.require("Data Scientist"))):
    if not file.filename or not file.filename.lower().endswith(".pkl"):
        raise HTTPException(422, "Select a .pkl model bundle.")
    content = await file.read(50 * 1024 * 1024 + 1)
    await file.close()
    if len(content) > 50 * 1024 * 1024:
        raise HTTPException(413, "The model exceeds the 50 MB file limit.")
    try:
        return await run_in_threadpool(model_registry.stage, content, file.filename, user)
    except ValueError as exc:
        db.audit("model", "Model upload rejected", user)
        raise HTTPException(422, str(exc)) from exc


@app.get("/api/model/versions")
def model_versions(user=Depends(auth.require("Data Scientist"))):
    return model_registry.versions()


@app.post("/api/model/candidates/{ident}/activate")
def activate_candidate(ident: str, body: ModelAction, user=Depends(auth.require("Data Scientist"))):
    if not body.confirmed:
        raise HTTPException(422, "Confirm that you reviewed the validation results.")
    try:
        return model_registry.activate(ident, body.expected_version, user)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc


@app.delete("/api/model/candidates/{ident}")
def discard_candidate(ident: str, user=Depends(auth.require("Data Scientist"))):
    try:
        model_registry.discard(ident, user)
        return {"ok": True}
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.post("/api/model/versions/{version}/rollback")
def rollback_model(version: str, body: ModelAction, user=Depends(auth.require("Data Scientist"))):
    if not body.confirmed:
        raise HTTPException(422, "Confirm the archived version before restoring it.")
    try:
        return model_registry.rollback(version, body.expected_version, user)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc


@app.get("/api/model/importance")
def model_importance(version: str = Query("", max_length=64), user=Depends(auth.require("Data Scientist"))):
    try:
        bundle = ml.bundle_for_version(version) if version else ml.get_active()
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    path = ml.MODELS / "insights" / f"{bundle['version']}.json"
    if path.exists():
        return json.loads(path.read_text())
    result = insights.global_importance(bundle)
    db.atomic_bytes(path, json.dumps(result, allow_nan=False).encode())
    return result


@app.get("/api/drift")
def data_drift(version: str = Query("", max_length=64), start: date | None = None, end: date | None = None,
               user=Depends(auth.require("Data Scientist"))):
    try:
        bundle = ml.bundle_for_version(version) if version else ml.get_active()
        records = insights.select_records(db.rows("predictions.jsonl"), bundle["version"], start, end)
        return insights.drift(bundle, records)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.get("/api/batch/template.csv")
def batch_template(user=Depends(auth.require("User"))):
    frame, _ = insights.cohort()
    examples = frame.groupby("defects", group_keys=False).head(16)
    records = [{"source_file": f"JM1 reference row {index} (observed {'defective' if row.defects else 'clean'})",
                **{c: float(row[c]) for c in DATASET_COLUMNS}}
               for index, row in examples.iterrows()]
    return Response(db.csv_bytes(records, ["source_file", *DATASET_COLUMNS]), media_type="text/csv",
                    headers={"Content-Disposition": 'attachment; filename="jm1-metrics-template.csv"'})


@app.post("/api/batch/preview")
async def preview_batch(file: UploadFile = File(...), user=Depends(auth.require("User"))):
    content = await file.read(batches.MAX_BYTES + 1)
    await file.close()
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(422, "Select a .csv file.")
    try:
        return batches.public(await run_in_threadpool(batches.preview, content, file.filename, user))
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


def owned_batch(ident, user):
    try:
        return batches.load(ident, user)
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from exc


@app.get("/api/batch/{ident}")
def batch_results(ident: str, user=Depends(auth.require("User"))):
    batch = owned_batch(ident, user)
    records = [p for p in db.rows("predictions.jsonl") if p.get("batch_id") == ident and p["user_id"] == user["id"]]
    return {**batches.public(batch), "results": records}


@app.post("/api/batch/{ident}/run")
def run_batch(ident: str, body: ModelAction, user=Depends(auth.require("User"))):
    with db.LOCK:
        batch = owned_batch(ident, user)
        existing = batch_results(ident, user)
        if existing["results"]:
            if batch["status"] != "completed":
                batch.update(status="completed", completed_at=db.now())
                db.atomic_bytes(batches.path_for(ident), json.dumps(batch, allow_nan=False).encode())
                existing.update(status="completed", completed_at=batch["completed_at"])
            return existing
        if not body.confirmed or batch["invalid_rows"]:
            raise HTTPException(422, "Fix all invalid rows and confirm the preview before running.")
        age = datetime.now(timezone.utc) - datetime.fromisoformat(batch["created_at"])
        if age.total_seconds() > 3600:
            raise HTTPException(409, "This preview expired. Upload the CSV again.")
        bundle = ml.get_active()
        if body.expected_version != batch["version"] or bundle["version"] != batch["version"]:
            raise HTTPException(409, "The active model changed. Preview the CSV again before running.")
        records = [assess(row["metrics"], row["source_file"], user, bundle=bundle, batch_id=ident, explain=False)
                   for row in batch["items"]]
        # One atomic replacement; retries recover committed rows by batch ID after a crash.
        previous = db.rows("predictions.jsonl")
        db.atomic_bytes(db.RUNTIME / "predictions.jsonl", b"".join(
            (json.dumps(row, allow_nan=False) + "\n").encode() for row in previous + records))
        batch.update(status="completed", completed_at=db.now())
        db.atomic_bytes(batches.path_for(ident), json.dumps(batch, allow_nan=False).encode())
        db.audit("prediction", "CSV batch assessed", user, batch_id=ident, count=len(records), model_version=bundle["version"])
        return {**batches.public(batch), "results": records}


@app.get("/api/batch/{ident}/results.csv")
def download_batch(ident: str, user=Depends(auth.require("User"))):
    result = batch_results(ident, user)
    if not result["results"]:
        raise HTTPException(409, "Run the preview before downloading results.")
    fields = ["source_file", "prediction_id", "label", "defect_probability", "threshold", "model_version", "input_source"]
    return Response(db.csv_bytes(result["results"], fields), media_type="text/csv",
                    headers={"Content-Disposition": 'attachment; filename="batch-results.csv"'})
