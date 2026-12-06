"""HTTP contract and role-boundary tests. Every test writes only under tmp_path."""
import csv
import io
import pickle

import numpy as np
import pytest
from fastapi.testclient import TestClient
from sklearn.ensemble import RandomForestClassifier

from app import auth, ml, storage as db
from app.features import FEATURE_KEYS, default_metrics
from app.main import app, LOGIN_ATTEMPTS


@pytest.fixture(scope="session")
def candidate():
    # Exercise a real sklearn artifact without repeating the full JM1 training.
    x = np.array([[f + i for f in range(21)] for i in range(20)], dtype=float)
    model = RandomForestClassifier(n_estimators=5, random_state=261).fit(x, [i % 2 for i in range(20)])
    return {"format": ml.FORMAT, "features": FEATURE_KEYS, "model": model, "threshold": .5,
            "metadata": {"name": "Test RF", "source": "test fixture", "trained_at": db.now()}}


@pytest.fixture
def client(tmp_path, monkeypatch, candidate):
    monkeypatch.setattr(db, "RUNTIME", tmp_path / "runtime")
    monkeypatch.setattr(ml, "MODELS", tmp_path / "models")
    monkeypatch.setattr(ml, "ACTIVE", tmp_path / "models" / "active.pkl")
    monkeypatch.setattr(ml, "_active", None)
    auth.SESSIONS.clear()
    LOGIN_ATTEMPTS.clear()
    ml.activate(pickle.dumps(candidate, protocol=4), "test.pkl")
    for role, email in [("Admin", "admin@test.local"), ("Data Scientist", "ds@test.local"),
                        ("User", "user@test.local"), ("User", "other@test.local")]:
        auth.create_account(role, email, "Testing-password-261", role)
    with TestClient(app) as client:
        yield client
    auth.SESSIONS.clear()


def signin(client, email="user@test.local"):
    response = client.post("/api/auth/login", json={"email": email, "password": "Testing-password-261"})
    assert response.status_code == 200, response.text
    return response.json()


def prediction(client, name="module.c"):
    response = client.post("/api/predict", json={"metrics": default_metrics(), "source_file": name})
    assert response.status_code == 200, response.text
    return response.json()


def test_login_logout_and_hashing(client):
    assert client.get("/api/auth/me").status_code == 401
    assert client.post("/api/auth/login", json={"email": "user@test.local", "password": "wrong"}).status_code == 401
    user = signin(client)
    assert "password_hash" not in user
    assert client.get("/api/auth/me").json()["id"] == user["id"]
    assert "HttpOnly" in client.post("/api/auth/login", json={"email": "user@test.local", "password": "Testing-password-261"}).headers["set-cookie"]
    assert auth.accounts()[0]["password_hash"] != "Testing-password-261"
    assert client.post("/api/auth/logout").status_code == 200
    assert client.get("/api/auth/me").status_code == 401


@pytest.mark.parametrize("email,path,method", [
    ("user@test.local", "/api/users", "get"),
    ("user@test.local", "/api/logs", "get"),
    ("user@test.local", "/api/performance", "get"),
    ("user@test.local", "/api/export/feedbacks.csv", "get"),
    ("admin@test.local", "/api/history", "get"),
    ("admin@test.local", "/api/performance", "get"),
    ("admin@test.local", "/api/model", "get"),
    ("ds@test.local", "/api/users", "get"),
    ("ds@test.local", "/api/history", "get"),
])
def test_role_boundaries(client, email, path, method):
    signin(client, email)
    assert getattr(client, method)(path).status_code == 403


@pytest.mark.parametrize("email", ["admin@test.local", "ds@test.local"])
def test_staff_cannot_predict_or_submit_feedback(client, email):
    signin(client, email)
    assert client.post("/api/predict", json={"metrics": default_metrics()}).status_code == 403
    assert client.post("/api/feedback", json={"prediction_id": "x", "correct": True}).status_code == 403


def test_owner_history_and_review_access(client):
    signin(client)
    record = prediction(client)
    signin(client, "other@test.local")
    assert client.get("/api/history").json()["total"] == 0
    assert client.get("/api/history/" + record["prediction_id"]).status_code == 404
    assert client.post("/api/feedback", json={"prediction_id": record["prediction_id"], "correct": True}).status_code == 404


def test_feedback_update_csv_and_observed_performance(client):
    signin(client)
    record = prediction(client, "=test.c")
    for correct in (True, False):
        response = client.post("/api/feedback", json={"prediction_id": record["prediction_id"], "correct": correct, "note": "=1+1"})
        assert response.status_code == 200
        assert response.json()["actual_defects"] == (record["predicted_defects"] if correct else not record["predicted_defects"])
    signin(client, "ds@test.local")
    report = client.get("/api/performance").json()
    assert report["reviewed"] == 1
    assert report["accuracy"] == 0
    assert sum(map(sum, report["confusion_matrix"])) == 1
    exported = client.get("/api/export/feedbacks.csv")
    rows = list(csv.DictReader(io.StringIO(exported.content.decode("utf-8-sig"))))
    assert len(rows) == 1
    assert rows[0]["correct"] == "0"
    assert rows[0]["model_version"] == record["model_version"]
    assert rows[0]["note"] == "'=1+1"
    assert rows[0]["loc"] == str(record["metrics"]["loc"])
    assert (db.RUNTIME / "feedbacks.csv").exists()
    assert client.get("/api/performance?version=missing").json()["accuracy"] is None


def test_history_export_preserves_unreviewed_and_model_versions(client):
    signin(client)
    prediction(client)
    signin(client, "ds@test.local")
    data = client.get("/api/export/history.csv").content.decode("utf-8-sig")
    rows = list(csv.DictReader(io.StringIO(data)))
    assert len(rows) == 1
    assert rows[0]["correct"] == ""
    assert client.get("/api/feedback").json()["total"] == 0


def test_admin_account_creation_lock_role_and_session_revocation(client):
    signin(client, "admin@test.local")
    body = {"name": "New reviewer", "email": "new@test.local", "password": "Testing-password-261", "role": "User"}
    response = client.post("/api/users", json=body)
    assert response.status_code == 201
    account = response.json()
    assert "password_hash" not in account
    assert client.post("/api/users", json=body).status_code == 409
    signin(client, body["email"])
    cookies = dict(client.cookies)
    signin(client, "admin@test.local")
    assert client.patch("/api/users/" + account["id"], json={"active": False}).status_code == 200
    admin_cookies = dict(client.cookies)
    client.cookies.clear(); client.cookies.update(cookies)
    assert client.get("/api/auth/me").status_code == 401
    client.cookies.clear(); client.cookies.update(admin_cookies)
    assert client.patch("/api/users/" + account["id"], json={"active": True, "role": "Data Scientist"}).status_code == 200
    signin(client, body["email"])
    assert client.get("/api/auth/me").json()["role"] == "Data Scientist"
    assert client.get("/api/performance").status_code == 200


@pytest.mark.parametrize("kind", ["missing", "extra", "negative", "large", "spoofed"])
def test_prediction_validation(client, kind):
    signin(client)
    metrics = default_metrics()
    body = {"metrics": metrics}
    if kind == "missing": metrics.pop("loc")
    if kind == "extra": metrics["injected"] = 2
    if kind == "negative": metrics["loc"] = -1
    if kind == "large": metrics["loc"] = 1e100
    if kind == "spoofed": body["actor"] = "other@test.local"
    assert client.post("/api/predict", json=body).status_code == 422


def test_upload_staging_explicit_activation_restart_and_rejection(client, candidate):
    signin(client, "ds@test.local")
    previous = ml.info()["version"]
    updated = dict(candidate, threshold=.00001)
    upload = client.post("/api/model/upload", files={"file": ("updated.pkl", pickle.dumps(updated, protocol=4))})
    assert upload.status_code == 200, upload.text
    version = upload.json()["version"]
    assert upload.json()["status"] == "validated"
    assert ml.info()["version"] == previous
    promoted = client.post("/api/model/candidates/" + upload.json()["id"] + "/activate",
                           json={"expected_version": previous, "confirmed": True})
    assert promoted.status_code == 200, promoted.text
    assert version != previous
    assert list((ml.MODELS / "archive").glob("*.pkl"))
    # Restart reloads the same active version and model parameters.
    ml._active = None
    assert ml.info()["version"] == version
    snapshot = ml.ACTIVE.read_bytes()
    bad = client.post("/api/model/upload", files={"file": ("broken.pkl", b"not a pickle")})
    assert bad.status_code == 422
    assert ml.ACTIVE.read_bytes() == snapshot
    assert ml.info()["version"] == version
    signin(client)
    result = prediction(client)
    assert result["model_version"] == version
    assert result["threshold"] == .00001
    assert result["predicted_defects"]


def test_upload_rejects_malicious_pickle_wrong_schema_and_wrong_role(client, candidate, tmp_path):
    import os
    sentinel = tmp_path / "unexpected"
    class Untrusted:
        def __reduce__(self):
            return os.system, (f"touch {sentinel}",)
    signin(client, "ds@test.local")
    assert client.post("/api/model/upload", files={"file": ("unsafe.pkl", pickle.dumps(Untrusted()))}).status_code == 422
    assert not sentinel.exists()
    invalid = dict(candidate, features=FEATURE_KEYS[::-1])
    assert client.post("/api/model/upload", files={"file": ("wrong.pkl", pickle.dumps(invalid))}).status_code == 422
    signin(client, "admin@test.local")
    assert client.post("/api/model/upload", files={"file": ("valid.pkl", pickle.dumps(candidate))}).status_code == 403


def test_audit_trail_and_same_origin(client):
    signin(client, "admin@test.local")
    assert client.get("/api/predict").status_code in (403, 405)
    assert client.post("/api/auth/logout", headers={"Origin": "https://unrelated.invalid"}).status_code == 403
    logs = client.get("/api/logs").json()
    assert any(r["kind"] == "authentication" for r in logs["items"])
    assert any(r["kind"] == "access" and r["status"] == 403 for r in logs["items"])


def test_real_dataset_and_no_duplicate_train_inputs():
    frame, profile = ml.load_dataset()
    assert profile["raw_rows"] == 10885
    assert profile["invalid_rows"] == 5
    assert profile["raw_class_distribution"] == {"false": 8779, "true": 2106}
    assert profile["conflicting_rows"] > 0
    assert not frame.duplicated(subset=ml.DATASET_COLUMNS).any()
    assert frame.shape[1] == 22


@pytest.mark.parametrize("email", ["user@test.local", "admin@test.local", "ds@test.local"])
def test_self_password_change_and_session_revocation(client, email):
    signin(client, email)
    assert client.post("/api/auth/password", json={
        "current_password": "incorrect", "new_password": "New-password-261"
    }).status_code == 400
    assert client.get("/api/auth/me").status_code == 200
    old_cookie = dict(client.cookies)
    # Leading/trailing password spaces are significant and must survive validation.
    password = "  New-password-261  "
    assert client.post("/api/auth/password", json={
        "current_password": "Testing-password-261", "new_password": password
    }).status_code == 200
    client.cookies.clear(); client.cookies.update(old_cookie)
    assert client.get("/api/auth/me").status_code == 401
    assert client.post("/api/auth/login", json={"email": email, "password": "Testing-password-261"}).status_code == 401
    assert client.post("/api/auth/login", json={"email": email, "password": password}).status_code == 200


def test_readiness_requires_accounts_and_model(client, monkeypatch, tmp_path):
    assert client.get("/api/ready").status_code == 200
    monkeypatch.setattr(ml, "ACTIVE", tmp_path / "missing.pkl")
    monkeypatch.setattr(ml, "_active", None)
    response = client.get("/api/ready")
    assert response.status_code == 503
    assert response.json()["model_ready"] is False
    assert client.get("/api/health").status_code == 200


def test_uploaded_threshold_is_normalized(client, candidate):
    signin(client, "ds@test.local")
    content = pickle.dumps(dict(candidate, threshold="0.2"), protocol=4)
    previous = ml.info()["version"]
    upload = client.post("/api/model/upload", files={"file": ("numeric-string.pkl", content)})
    assert upload.status_code == 200, upload.text
    assert client.post("/api/model/candidates/" + upload.json()["id"] + "/activate",
                       json={"expected_version": previous, "confirmed": True}).status_code == 200
    assert ml.get_active()["threshold"] == .2
    signin(client)
    assert prediction(client)["threshold"] == .2


@pytest.mark.parametrize("evaluation", [
    {"accuracy": float("nan")}, {"precision": 2}, {"recall": "0.8"},
    {"f1": True}, {"protocol": ["invalid"]}, ["invalid"],
])
def test_invalid_model_metadata_preserves_active_artifact(client, candidate, evaluation):
    signin(client, "ds@test.local")
    snapshot = ml.ACTIVE.read_bytes()
    metadata = dict(candidate["metadata"], evaluation=evaluation)
    invalid = dict(candidate, metadata=metadata)
    response = client.post("/api/model/upload", files={"file": ("invalid.pkl", pickle.dumps(invalid))})
    assert response.status_code == 422
    assert ml.ACTIVE.read_bytes() == snapshot


def test_pagination_filters_and_feedback_coverage(client):
    signin(client)
    first = prediction(client, "alpha.c")
    prediction(client, "beta.c")
    page = client.get("/api/history?limit=1&offset=1").json()
    assert page["total"] == 2
    assert len(page["items"]) == 1
    assert client.get("/api/history?q=alpha").json()["items"][0]["source_file"] == "alpha.c"
    assert client.get("/api/history?limit=0").status_code == 422
    client.post("/api/feedback", json={"prediction_id": first["prediction_id"], "correct": True})
    signin(client, "ds@test.local")
    report = client.get("/api/performance?version=" + first["model_version"]).json()
    assert report["total_predictions"] == 2
    assert report["reviewed"] == 1 and report["unreviewed"] == 1
    assert report["accuracy"] == 1


def test_account_privilege_and_secret_boundaries(client):
    user = signin(client)
    assert client.patch("/api/users/" + user["id"], json={"role": "Data Scientist"}).status_code == 403
    admin = signin(client, "admin@test.local")
    assert client.patch("/api/users/" + admin["id"], json={"active": False}).status_code == 403
    response = client.get("/api/users")
    assert "password_hash" not in response.text
    logs = client.get("/api/logs").text
    assert "Testing-password-261" not in logs and "sdp_session" not in logs
