"""Review requirements: actual worker validation, provenance and atomic user workflows."""
import csv
from datetime import date
import io
import json
import pickle
from pathlib import Path

import numpy as np
import pytest

from test_api import candidate, client, signin, prediction
from app import ml, insights, model_registry, batches, storage as db
from app.features import DATASET_COLUMNS, FEATURE_KEYS, default_metrics


def csv_content(rows=2, change=None):
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=["source_file", *DATASET_COLUMNS])
    writer.writeheader()
    for i in range(rows):
        row = {"source_file": f"module-{i}.c", **dict(zip(DATASET_COLUMNS, default_metrics().values()))}
        if change:
            change(row, i)
        writer.writerow(row)
    return output.getvalue().encode()


def preview(client, content=None):
    response = client.post("/api/batch/preview", files={"file": ("modules.csv", content or csv_content())})
    assert response.status_code == 200, response.text
    return response.json()


def promote(client, candidate):
    before = ml.info()["version"]
    response = client.post("/api/model/upload", files={"file": ("candidate.pkl", pickle.dumps(candidate, protocol=4))})
    assert response.status_code == 200, response.text
    staged = response.json()
    assert ml.info()["version"] == before
    response = client.post(f"/api/model/candidates/{staged['id']}/activate",
                           json={"expected_version": before, "confirmed": True})
    assert response.status_code == 200, response.text
    return before, response.json()


def test_local_explanation_matches_model_and_survives_version_change(client, candidate):
    signin(client)
    result = prediction(client)
    explanation = result["explanation"]
    assert explanation["version"] == result["model_version"]
    assert {r["key"] for r in explanation["items"]} == set(FEATURE_KEYS)
    item = explanation["items"][0]
    metrics = dict(result["metrics"], **{item["key"]: item["reference"]})
    model = ml.get_active()["model"]
    expected = result["defect_probability"] - model.predict_proba(ml.validate_metrics(metrics))[0, 1]
    assert item["delta"] == pytest.approx(expected)
    signin(client, "ds@test.local")
    promote(client, dict(candidate, threshold=.9))
    signin(client)
    old = client.get("/api/history/" + result["prediction_id"]).json()
    assert old["explanation"] == explanation


@pytest.mark.parametrize("kind", ["logistic", "pipeline", "svc"])
def test_validation_and_explanations_support_other_documented_estimators(client, candidate, kind):
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    from sklearn.svm import SVC
    rng = np.random.default_rng(261)
    x = rng.normal(size=(40, 21))
    y = (x[:, 0] > 0).astype(int)
    if kind == "logistic":
        model = LogisticRegression().fit(x, y)
    elif kind == "pipeline":
        model = make_pipeline(StandardScaler(), LogisticRegression()).fit(x, y)
    else:
        model = SVC(probability=True, random_state=261).fit(x, y)
    signin(client, "ds@test.local")
    promote(client, dict(candidate, model=model))
    assert client.get("/api/model/importance").status_code == 200
    signin(client)
    result = prediction(client)
    assert len(result["explanation"]["items"]) == 21
    assert all(np.isfinite(item["delta"]) for item in result["explanation"]["items"])


def test_global_importance_is_separate_from_local_explanation(client):
    signin(client, "ds@test.local")
    result = client.get("/api/model/importance")
    assert result.status_code == 200, result.text
    report = result.json()
    assert report["version"] == ml.info()["version"]
    assert report["samples"] == 128 and len(report["items"]) == 21
    assert all(np.isfinite(row["importance"]) for row in report["items"])
    assert client.get("/api/model/importance").json() == report


def test_explicit_rollback_restores_original_predictions_and_restart(client, candidate):
    signin(client)
    original_prediction = prediction(client)
    original_version = ml.info()["version"]
    signin(client, "ds@test.local")
    _, changed = promote(client, dict(candidate, threshold=.00001))
    response = client.post(f"/api/model/versions/{original_version}/rollback",
                           json={"expected_version": changed["version"], "confirmed": True})
    assert response.status_code == 200, response.text
    assert response.json()["version"] == original_version
    ml._active = None
    assert ml.info()["version"] == original_version
    signin(client)
    current = prediction(client)
    assert current["defect_probability"] == original_prediction["defect_probability"]
    assert current["threshold"] == original_prediction["threshold"]
    assert client.get("/api/history/" + original_prediction["prediction_id"]).json()["model_version"] == original_version


def test_candidate_requires_confirmation_hash_and_fresh_active_version(client, candidate):
    signin(client, "ds@test.local")
    before = ml.info()["version"]
    staged = client.post("/api/model/upload", files={"file": ("model.pkl", pickle.dumps(candidate))}).json()
    path = f"/api/model/candidates/{staged['id']}/activate"
    assert client.post(path, json={"expected_version": before, "confirmed": False}).status_code == 422
    assert client.post(path, json={"expected_version": "0" * 12, "confirmed": True}).status_code == 409
    (ml.MODELS / "candidates" / f"{staged['id']}.pkl").write_bytes(b"tampered")
    assert client.post(path, json={"expected_version": before, "confirmed": True}).status_code == 409
    assert ml.info()["version"] == before


def test_discard_candidate_and_rejected_audit(client, candidate):
    signin(client, "ds@test.local")
    staged = client.post("/api/model/upload", files={"file": ("model.pkl", pickle.dumps(candidate))}).json()
    assert client.delete(f"/api/model/candidates/{staged['id']}").status_code == 200
    assert not (ml.MODELS / "candidates" / f"{staged['id']}.pkl").exists()
    assert client.post("/api/model/upload", files={"file": ("bad.pkl", b"bad")}).status_code == 422
    statuses = {r["status"] for r in client.get("/api/model/versions").json()["candidates"]}
    assert {"discarded", "rejected"}.issubset(statuses)


def test_worker_time_budget_rejection_preserves_active(client, candidate, monkeypatch):
    signin(client, "ds@test.local")
    snapshot = ml.ACTIVE.read_bytes()
    monkeypatch.setenv("SDP_MODEL_BATCH_MS", "0")
    response = client.post("/api/model/upload", files={"file": ("too-slow.pkl", pickle.dumps(candidate))})
    assert response.status_code == 422 and "budget" in response.text
    assert ml.ACTIVE.read_bytes() == snapshot


def test_csv_preview_confirm_owner_idempotency_and_results(client):
    signin(client)
    batch = preview(client)
    assert client.get("/api/history").json()["total"] == 0
    path = f"/api/batch/{batch['id']}/run"
    assert client.post(path, json={"expected_version": batch["version"], "confirmed": False}).status_code == 422
    response = client.post(path, json={"expected_version": batch["version"], "confirmed": True})
    assert response.status_code == 200, response.text
    assert len(response.json()["results"]) == 2
    # Simulate a restart between committing predictions and updating import metadata.
    pending = batches.load(batch['id'], {"id": response.json()["results"][0]["user_id"]})
    pending["status"] = "preview"
    db.atomic_bytes(batches.path_for(batch['id']), json.dumps(pending).encode())
    recovered = client.post(path, json={"expected_version": batch["version"], "confirmed": True})
    assert recovered.json()["status"] == "completed"
    assert client.post(path, json={"expected_version": batch["version"], "confirmed": True}).json()["results"] == response.json()["results"]
    assert client.get("/api/history").json()["total"] == 2
    assert all(r["input_source"] == "csv" and r["model_version"] == batch["version"] for r in response.json()["results"])
    csv_result = client.get(f"/api/batch/{batch['id']}/results.csv")
    assert csv_result.status_code == 200
    assert len(list(csv.DictReader(io.StringIO(csv_result.content.decode('utf-8-sig'))))) == 2
    record_id = response.json()["results"][0]["prediction_id"]
    assert client.get("/api/history/" + record_id).json()["explanation"]["version"] == batch["version"]
    signin(client, "other@test.local")
    assert client.get(f"/api/batch/{batch['id']}").status_code == 404
    assert client.post(path, json={"expected_version": batch["version"], "confirmed": True}).status_code == 404


@pytest.mark.parametrize("bad", ["", "NaN", "inf", "-1", "1e100", "not-a-number"])
def test_csv_errors_are_previewed_and_never_partially_committed(client, bad):
    signin(client)
    batch = preview(client, csv_content(change=lambda row, i: row.update(loc=bad) if i == 1 else None))
    assert batch["valid_rows"] == 1 and batch["invalid_rows"] == 1
    assert batch["items"][1]["row"] == 3 and batch["items"][1]["errors"]
    response = client.post(f"/api/batch/{batch['id']}/run", json={"expected_version": batch["version"], "confirmed": True})
    assert response.status_code == 422
    assert client.get("/api/history").json()["total"] == 0


def test_csv_schema_row_limit_size_and_model_changes(client, candidate):
    signin(client)
    for content in [b'loc,loc\n1,2\n', csv_content(rows=201), b'x' * (2 * 1024**2 + 1)]:
        assert client.post("/api/batch/preview", files={"file": ("bad.csv", content)}).status_code == 422
    batch = preview(client)
    ml.activate(pickle.dumps(dict(candidate, threshold=.7)), "replacement.pkl")
    assert client.post(f"/api/batch/{batch['id']}/run", json={"expected_version": batch["version"], "confirmed": True}).status_code == 409
    assert client.get("/api/history").json()["total"] == 0


def test_batch_template_and_feedback_labels_remain_unconfirmed(client):
    signin(client)
    template = client.get("/api/batch/template.csv")
    batch = preview(client, template.content)
    assert batch["valid_rows"] == 32 and batch["invalid_rows"] == 0
    response = client.post(f"/api/batch/{batch['id']}/run", json={"expected_version": batch["version"], "confirmed": True})
    assert response.status_code == 200
    signin(client, "ds@test.local")
    assert client.get("/api/performance").json()["reviewed"] == 0
    assert len(client.get("/api/export/feedbacks.csv").content.decode('utf-8-sig').splitlines()) == 1


def test_performance_time_filters_version_groups_and_review_sample(client):
    signin(client)
    first = prediction(client)
    records = db.rows("predictions.jsonl")
    records[0]["timestamp"] = "2026-10-05T10:00:00+00:00"
    second = dict(records[0], prediction_id="P-another", timestamp="2026-11-02T10:00:00+00:00", model_version="b" * 12)
    db.atomic_bytes(db.RUNTIME / "predictions.jsonl", '\n'.join(json.dumps(r) for r in records + [second]).encode())
    client.post("/api/feedback", json={"prediction_id": first["prediction_id"], "correct": True})
    queue = client.get("/api/review-queue").json()
    assert queue["requested"] == sum(insights.selected_for_review(r) for r in records + [second])
    signin(client, "ds@test.local")
    report = client.get("/api/performance?period=month").json()
    assert {r["period"] for r in report["trend"]["points"]} == {"2026-10-01", "2026-11-01"}
    assert all(r["small_sample"] for r in report["trend"]["points"])
    assert client.get("/api/performance?start=2026-11-01").json()["total_predictions"] == 1
    assert client.get("/api/performance?start=2026-11-03&end=2026-11-01").status_code == 422
    assert client.get("/api/performance?period=day").status_code == 422


def test_drift_uses_unreviewed_inputs_and_withholds_small_sample(client):
    signin(client)
    prediction(client)
    signin(client, "ds@test.local")
    report = client.get("/api/drift").json()
    assert report["count"] == 1 and not report["sufficient_data"]
    assert all(r["psi"] is None for r in report["items"])
    assert len(report["items"]) == 21
    bundle = ml.get_active()
    metrics = {key: 1e10 for key in FEATURE_KEYS}
    records = [{"metrics": metrics} for _ in range(40)]
    shifted = insights.drift(bundle, records)
    assert shifted["sufficient_data"]
    assert all(r["outside_rate"] == 1 for r in shifted["items"])
    assert any(r["psi"] >= .2 for r in shifted["items"])


def test_constant_reference_can_detect_new_values():
    reference = insights.make_reference(np.zeros((40, 21)), "Constant test inputs")
    bundle = {"version": "a" * 12, "reference": reference}
    changed = insights.drift(bundle, [{"metrics": {key: 1e5 for key in FEATURE_KEYS}} for _ in range(40)])
    assert all(item["psi"] > .2 for item in changed["items"])
    assert all(sum(item["reference"]) == pytest.approx(1) for item in changed["items"])


def test_interrupted_candidate_is_rejected_on_restart(client):
    model_registry.save([{"id": "a" * 32, "status": "validating"}])
    path = ml.MODELS / "candidates" / ("a" * 32 + ".pkl")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"partial")
    model_registry.recover_interrupted()
    assert model_registry.entries()[0]["status"] == "rejected"
    assert not path.exists()


@pytest.mark.parametrize("email", ["user@test.local", "admin@test.local"])
def test_new_ds_routes_keep_role_boundaries(client, email):
    signin(client, email)
    for path in ["/api/model/versions", "/api/model/importance", "/api/drift"]:
        assert client.get(path).status_code == 403
    assert client.post("/api/model/versions/" + "a" * 12 + "/rollback", json={"expected_version": "b" * 12, "confirmed": True}).status_code == 403
