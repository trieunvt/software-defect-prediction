"""Explanations, reference distributions and observations over time."""
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from functools import lru_cache
import hashlib

import numpy as np
from sklearn.inspection import permutation_importance
from sklearn.model_selection import train_test_split

from .features import FEATURES, FEATURE_KEYS, DATASET_COLUMNS


@lru_cache(maxsize=2)
def _dataset(path, modified):
    from . import ml
    return ml.load_dataset()


def cohort():
    from . import ml
    return _dataset(str(ml.DATASET), ml.DATASET.stat().st_mtime_ns)


def make_reference(values, source):
    values = np.asarray(values, dtype=float)
    items = []
    for i, feature in enumerate(FEATURES):
        column = values[:, i]
        edges = np.unique(np.quantile(column, np.linspace(0, 1, 11)))
        if len(edges) == 1:
            edges = np.array([edges[0] - .5, edges[0] + .5])
        counts, _ = np.histogram(column, bins=np.r_[-np.inf, edges, np.inf])
        items.append({"key": feature["key"], "median": float(np.median(column)),
                      "min": float(column.min()), "max": float(column.max()),
                      "edges": edges.tolist(), "proportions": (counts / counts.sum()).tolist()})
    return {"source": source, "count": len(values), "features": items}


def reference(bundle):
    saved = bundle.get("reference")
    if isinstance(saved, dict) and [f.get("key") for f in saved.get("features", [])] == FEATURE_KEYS:
        return saved
    frame, profile = cohort()
    evaluation = bundle["metadata"].get("evaluation") or {}
    if (bundle["metadata"].get("dataset", {}).get("sha256") == profile["sha256"]
            and evaluation.get("feedback_rows") == 0 and isinstance(evaluation.get("seed"), int)):
        train, _ = train_test_split(frame, test_size=.2, stratify=frame.defects, random_state=evaluation["seed"])
        return make_reference(train[DATASET_COLUMNS], "JM1 training split reconstructed from the recorded recipe")
    return make_reference(frame[DATASET_COLUMNS], "JM1 reference cohort; original training inputs unavailable")


def explain(bundle, metrics):
    refs = reference(bundle)
    row = np.array([metrics[k] for k in FEATURE_KEYS], dtype=float)
    variants = np.tile(row, (22, 1))
    for i, item in enumerate(refs["features"]):
        variants[i + 1, i] = item["median"]
    probability = bundle["model"].predict_proba(variants)[:, 1]
    if not np.isfinite(probability).all():
        raise ValueError("Explanation produced invalid probabilities.")
    items = [{"key": f["key"], "label": f["label"], "column": f["column"],
              "value": float(row[i]), "reference": refs["features"][i]["median"],
              "delta": float(probability[0] - probability[i + 1])} for i, f in enumerate(FEATURES)]
    return {"available": True, "version": bundle["version"], "method": "One metric replaced at a time",
            "reference_source": refs["source"],
            "note": "Change in probability when one value is replaced by its reference median. Effects do not add up; correlated metrics can make this hypothetical change unrealistic. These are not causes of a code defect.",
            "items": sorted(items, key=lambda item: abs(item["delta"]), reverse=True)}


def global_importance(bundle):
    frame, _ = cohort()
    # A fixed stratified reference sample, not a claimed unseen test of uploaded models.
    _, sample = train_test_split(frame, test_size=128, stratify=frame.defects, random_state=261)
    measured = permutation_importance(bundle["model"], sample[DATASET_COLUMNS].to_numpy(),
                                      sample.defects.to_numpy(), scoring="roc_auc",
                                      n_repeats=2, random_state=261, n_jobs=1)
    items = [{"key": f["key"], "label": f["label"], "column": f["column"],
              "importance": float(measured.importances_mean[i]), "std": float(measured.importances_std[i])}
             for i, f in enumerate(FEATURES)]
    return {"version": bundle["version"], "method": "Permutation importance: decrease in ROC-AUC",
            "samples": len(sample), "repeats": 2,
            "note": "Measured on a fixed JM1 reference sample, which may overlap uploaded training data. Correlated metrics can mask each other's importance. This is not a per-module explanation or independent quality estimate.",
            "items": sorted(items, key=lambda item: item["importance"], reverse=True)}


def selected_for_review(record):
    return int(hashlib.sha256(record["prediction_id"].encode()).hexdigest()[:8], 16) % 5 == 0


def select_records(records, version="", start=None, end=None):
    if start and end and start > end:
        raise ValueError("Start date must not be after end date.")
    result = []
    for record in records:
        try:
            day = datetime.fromisoformat(record["timestamp"].replace("Z", "+00:00")).date()
        except (KeyError, ValueError):
            continue
        if (not version or record.get("model_version") == version) and (not start or day >= start) and (not end or day <= end):
            result.append(record)
    return result


def trend(records, reviews, period):
    from . import ml
    groups = defaultdict(list)
    for record in records:
        day = datetime.fromisoformat(record["timestamp"].replace("Z", "+00:00")).date()
        day = day.replace(day=1) if period == "month" else day - timedelta(days=day.weekday())
        groups[(day.isoformat(), record["model_version"])].append(record)
    points = []
    for (day, version), group in sorted(groups.items()):
        reviewed = [r for r in group if r["prediction_id"] in reviews]
        sampled = [r for r in group if selected_for_review(r)]
        item = {"period": day, "version": version, "total": len(group), "reviewed": len(reviewed),
                "coverage": len(reviewed) / len(group), "sample_requested": len(sampled),
                "sample_reviewed": sum(r["prediction_id"] in reviews for r in sampled),
                "small_sample": len(reviewed) < 5, "accuracy": None, "precision": None, "recall": None, "f1": None,
                "latest_feedback_at": max((reviews[r["prediction_id"]]["timestamp"] for r in reviewed), default=None)}
        if reviewed:
            item.update(ml.metric_report([int(reviews[r["prediction_id"]]["actual_defects"]) for r in reviewed],
                                        [int(r["predicted_defects"]) for r in reviewed],
                                        [r["defect_probability"] for r in reviewed]))
        points.append(item)
    return {"period": period, "time_basis": "UTC prediction date; latest feedback available now, not historical snapshots",
            "minimum_reviewed_for_plot": 5, "points": points}


def drift(bundle, records):
    refs = reference(bundle)
    valid = [r for r in records if set(r.get("metrics", {})) == set(FEATURE_KEYS)]
    count = len(valid)
    items = []
    for f, ref in zip(FEATURES, refs["features"]):
        values = np.array([r["metrics"][f["key"]] for r in valid], dtype=float)
        edges = np.array(ref["edges"])
        observed = np.histogram(values, bins=np.r_[-np.inf, edges, np.inf])[0]
        current = observed / count if count else np.zeros(len(edges) + 1)
        baseline = np.array(ref["proportions"])
        a, b = np.maximum(baseline, 1e-6), np.maximum(current, 1e-6)
        psi = float(np.sum((b - a) * np.log(b / a))) if count >= 30 else None
        items.append({"key": f["key"], "label": f["label"], "column": f["column"],
                      "psi": psi, "reference_median": ref["median"],
                      "current_median": float(np.median(values)) if count else None,
                      "outside_rate": float(np.mean((values < ref["min"]) | (values > ref["max"]))) if count else None,
                      "edges": ref["edges"], "reference": baseline.tolist(), "current": current.tolist()})
    return {"version": bundle["version"], "count": count, "reference_count": refs["count"],
            "reference_source": refs["source"], "minimum_samples": 30, "sufficient_data": count >= 30,
            "psi_attention_threshold": .2,
            "note": "All predictions are included, even without feedback. PSI 0.2 is a screening heuristic, not a calibrated alarm or proof of poorer predictions.",
            "items": items}
