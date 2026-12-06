"""JM1 training outside the web workflow, and validated in-memory model replacement."""
from __future__ import annotations

import copy
import hashlib
import io
import json
import math
import os
import pickle
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import sklearn
from sklearn.ensemble import RandomForestClassifier
from sklearn.exceptions import InconsistentVersionWarning
from sklearn.metrics import (accuracy_score, average_precision_score, confusion_matrix,
                             f1_score, precision_score, recall_score, roc_auc_score)
from sklearn.model_selection import train_test_split

from . import storage as db
from .features import DATASET_COLUMNS, FEATURES, FEATURE_KEYS

DATASET = db.ROOT / "data" / "downloads" / "jm1.csv"
MODELS = Path(os.environ.get("SDP_MODEL_DIR", db.ROOT / "models"))
ACTIVE = MODELS / "active.pkl"
_active = None
FORMAT = "jm1-modulescope-v2"


def load_dataset():
    if not DATASET.exists():
        raise FileNotFoundError(f"Expected extracted JM1 data at {DATASET}")
    raw = pd.read_csv(DATASET)
    if list(raw.columns) != DATASET_COLUMNS + ["defects"]:
        raise ValueError("Dataset columns do not match the JM1 schema.")
    frame = raw.copy()
    frame[DATASET_COLUMNS] = frame[DATASET_COLUMNS].apply(pd.to_numeric, errors="coerce")
    frame["defects"] = frame["defects"].astype(str).str.lower().map({"true": 1, "false": 0})
    frame = frame.replace([np.inf, -np.inf], np.nan).dropna()
    frame = frame[(frame[DATASET_COLUMNS] >= 0).all(axis=1)]
    valid_count = len(frame)
    # Identical feature vectors must never appear on both sides of evaluation.
    conflicts = frame.groupby(DATASET_COLUMNS, dropna=False)["defects"].transform("nunique") > 1
    conflicting_rows = int(conflicts.sum())
    frame = frame.loc[~conflicts].drop_duplicates(subset=DATASET_COLUMNS).copy()
    frame["defects"] = frame["defects"].astype(int)
    profile = {
        "name": "JM1", "path": "data/downloads/jm1.csv",
        "sha256": hashlib.sha256(DATASET.read_bytes()).hexdigest(),
        "raw_rows": len(raw), "valid_rows": valid_count,
        "invalid_rows": len(raw) - valid_count, "conflicting_rows": conflicting_rows,
        "duplicate_rows_removed": valid_count - conflicting_rows - len(frame),
        "training_pool_rows": len(frame), "feature_count": 21,
        "raw_class_distribution": {str(k).lower(): int(v) for k, v in raw["defects"].value_counts().items()},
        "class_distribution": {"clean": int((frame.defects == 0).sum()), "defective": int((frame.defects == 1).sum())},
    }
    return frame.reset_index(drop=True), profile


def metric_report(actual, predicted, probabilities):
    report = {
        "accuracy": float(accuracy_score(actual, predicted)),
        "precision": float(precision_score(actual, predicted, zero_division=0)),
        "recall": float(recall_score(actual, predicted, zero_division=0)),
        "f1": float(f1_score(actual, predicted, zero_division=0)),
        "confusion_matrix": confusion_matrix(actual, predicted, labels=[0, 1]).tolist(),
        "count": int(len(actual)),
    }
    both = len(set(actual)) == 2
    report["roc_auc"] = float(roc_auc_score(actual, probabilities)) if both else None
    report["average_precision"] = float(average_precision_score(actual, probabilities)) if both else None
    return report


def train_bundle(feedback_path=None, trees=220, seed=261):
    frame, profile = load_dataset()
    feedback_rows = 0
    if feedback_path:
        feedback = pd.read_csv(feedback_path)
        if not set(DATASET_COLUMNS + ["actual_defects"]).issubset(feedback.columns):
            raise ValueError("Feedback CSV must include JM1 columns and actual_defects.")
        feedback = feedback.dropna(subset=DATASET_COLUMNS + ["actual_defects"]).copy()
        feedback[DATASET_COLUMNS] = feedback[DATASET_COLUMNS].apply(pd.to_numeric, errors="raise")
        feedback["defects"] = feedback["actual_defects"].astype(str).str.lower().map(
            {"true": 1, "false": 0, "1": 1, "0": 0, "1.0": 1, "0.0": 0})
        if feedback["defects"].isna().any() or not np.isfinite(feedback[DATASET_COLUMNS]).all().all():
            raise ValueError("Feedback contains invalid targets or non-finite metrics.")
        if (feedback[DATASET_COLUMNS] < 0).any().any():
            raise ValueError("Feedback metrics cannot be negative.")
        feedback_rows = len(feedback)
        # Latest observed feedback takes precedence for repeated inputs.
        frame = pd.concat([frame, feedback[DATASET_COLUMNS + ["defects"]]], ignore_index=True)
        frame = frame.drop_duplicates(subset=DATASET_COLUMNS, keep="last")
    x = frame[DATASET_COLUMNS].to_numpy(dtype=float)
    y = frame["defects"].to_numpy(dtype=int)
    train_x, test_x, train_y, test_y = train_test_split(x, y, test_size=.2, stratify=y, random_state=seed)
    model = RandomForestClassifier(n_estimators=trees, max_depth=18, min_samples_leaf=2,
                                   class_weight="balanced_subsample", random_state=seed, n_jobs=1)
    model.fit(train_x, train_y)
    probability = model.predict_proba(test_x)[:, 1]
    evaluation = metric_report(test_y, (probability >= .5).astype(int), probability)
    evaluation.update({"protocol": "Stratified 80/20 holdout after removing duplicate feature vectors",
                       "train_rows": len(train_y), "test_rows": len(test_y),
                       "majority_baseline_accuracy": float(max(np.bincount(test_y)) / len(test_y)),
                       "seed": seed, "feedback_rows": feedback_rows})
    schema = copy.deepcopy(FEATURES)
    for feature, column in zip(schema, DATASET_COLUMNS):
        feature.update(default=float(frame[column].median()), observed_min=float(frame[column].min()),
                       observed_max=float(frame[column].max()))
    metadata = {"name": "JM1 Random Forest", "algorithm": "Random Forest", "trained_at": db.now(),
                "source": "JM1 · data/downloads/jm1.csv", "dataset": profile,
                "evaluation": evaluation, "sklearn_version": sklearn.__version__}
    from .insights import make_reference
    return {"format": FORMAT, "features": FEATURE_KEYS, "model": model,
            "schema": schema, "metadata": metadata, "threshold": .5,
            "reference": make_reference(train_x, "Recorded training inputs for this model")}


class ModelReader(pickle.Unpickler):
    """Constrain pickle globals to supported estimator/numpy data types."""
    ALLOWED = {
        ("sklearn.ensemble._forest", "RandomForestClassifier"),
        ("sklearn.ensemble._forest", "ExtraTreesClassifier"),
        ("sklearn.tree._classes", "DecisionTreeClassifier"),
        ("sklearn.tree._classes", "ExtraTreeClassifier"),
        ("sklearn.tree._tree", "Tree"),
        ("sklearn.linear_model._logistic", "LogisticRegression"),
        ("sklearn.svm._classes", "SVC"),
        ("sklearn.pipeline", "Pipeline"),
        ("sklearn.preprocessing._data", "StandardScaler"),
        ("sklearn.impute._base", "SimpleImputer"),
        ("numpy", "ndarray"), ("numpy", "dtype"), ("numpy", "float64"),
        ("numpy.core.multiarray", "_reconstruct"), ("numpy._core.multiarray", "_reconstruct"),
        ("numpy.core.multiarray", "scalar"), ("numpy._core.multiarray", "scalar"),
        ("numpy.core.numeric", "_frombuffer"), ("numpy._core.numeric", "_frombuffer"),
        ("builtins", "set"), ("builtins", "slice"),
    }

    def find_class(self, module, name):
        if (module, name) not in self.ALLOWED:
            raise ValueError(f"Unsupported model object: {module}.{name}")
        return super().find_class(module, name)


def read_bundle(content):
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", InconsistentVersionWarning)
            bundle = ModelReader(io.BytesIO(content)).load()
        if not isinstance(bundle, dict) or bundle.get("features") != FEATURE_KEYS:
            raise ValueError("Upload a model bundle with the 21 JM1 features in the documented order.")
        if not isinstance(bundle.get("metadata"), dict):
            raise ValueError("Model bundle requires metadata.")
        model = bundle["model"]
        if getattr(model, "n_features_in_", None) != len(FEATURE_KEYS):
            raise ValueError("Model must accept exactly 21 numeric JM1 features.")
        if list(getattr(model, "classes_", [])) != [0, 1]:
            raise ValueError("Model classes must be [0, 1], where 1 means defective.")
        threshold = float(bundle.get("threshold", .5))
        if not 0 < threshold < 1:
            raise ValueError("Decision threshold must be between 0 and 1.")
        metadata = json.loads(json.dumps(bundle["metadata"], allow_nan=False))
        evaluation = metadata.get("evaluation")
        if evaluation is not None:
            if not isinstance(evaluation, dict):
                raise ValueError("Evaluation metadata must be an object.")
            for key in ("accuracy", "precision", "recall", "f1", "roc_auc", "average_precision"):
                value = evaluation.get(key)
                if value is not None and (
                    isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value <= 1
                ):
                    raise ValueError(f"Invalid evaluation metric: {key}.")
            if "protocol" in evaluation and not isinstance(evaluation["protocol"], str):
                raise ValueError("Evaluation protocol must be text.")
        sample = np.array([[f["default"] for f in FEATURES]], dtype=float)
        probabilities = model.predict_proba(sample)
        if probabilities.shape != (1, 2) or not np.isfinite(probabilities).all():
            raise ValueError("Model must provide finite binary probabilities.")
        if (probabilities < 0).any() or (probabilities > 1).any() or not np.allclose(probabilities.sum(axis=1), 1):
            raise ValueError("Model returned invalid probabilities.")
        # Use a server-owned schema and dataset profile, never uploaded HTML/content.
        clean = dict(bundle)
        clean["threshold"] = threshold
        clean["metadata"] = metadata
        clean["schema"] = copy.deepcopy(FEATURES)
        clean["format"] = FORMAT
        return clean
    except Exception as exc:
        raise ValueError(f"Model validation failed: {exc}") from exc


def activate(content, filename, actor=None):
    candidate = read_bundle(content)
    digest = hashlib.sha256(content).hexdigest()
    return install(candidate, digest[:12], filename, actor)


def install(candidate, version, filename, actor=None):
    global _active
    with db.LOCK:
        previous = get_active() if ACTIVE.exists() else None
        if previous:
            backup = MODELS / "archive" / f"{previous['version']}.pkl"
            if not backup.exists():
                db.atomic_bytes(backup, ACTIVE.read_bytes())
        candidate["version"] = version
        candidate["activated_at"] = db.now()
        candidate["filename"] = Path(filename).name
        # Persist the validated bundle and activation record as one atomic artifact.
        db.atomic_bytes(ACTIVE, pickle.dumps(candidate, protocol=4))
        _active = candidate
        db.audit("model", "Model activated", actor, version=candidate["version"], filename=candidate["filename"])
    return info(candidate)


def bundle_for_version(version):
    if get_active()["version"] == version:
        return get_active()
    import re
    if not re.fullmatch(r"[0-9a-f]{12}", version):
        raise ValueError("Invalid model version.")
    path = MODELS / "archive" / f"{version}.pkl"
    if not path.exists():
        raise ValueError("The model for this historical prediction is unavailable.")
    result = read_bundle(path.read_bytes())
    result["version"] = version
    return result


def get_active():
    global _active
    with db.LOCK:
        if _active is None:
            if not ACTIVE.exists():
                raise RuntimeError("No active model. Run python -m app.manage train.")
            _active = read_bundle(ACTIVE.read_bytes())
            # Trusted activation fields survive restart.
            _active.setdefault("version", hashlib.sha256(ACTIVE.read_bytes()).hexdigest()[:12])
        return _active


def info(bundle=None):
    bundle = bundle or get_active()
    metadata = bundle["metadata"]
    return {"version": bundle["version"], "name": str(metadata.get("name", "JM1 classifier")),
            "algorithm": type(bundle["model"]).__name__, "feature_count": 21,
            "source": str(metadata.get("source", "Uploaded artifact")),
            "trained_at": metadata.get("trained_at"), "activated_at": bundle.get("activated_at"),
            "filename": bundle.get("filename"), "evaluation": metadata.get("evaluation"),
            "evaluation_source": "Training artifact; supplied by the model author",
            "sklearn_version": sklearn.__version__}


def validate_metrics(metrics):
    if set(metrics) != set(FEATURE_KEYS):
        raise ValueError("Provide exactly all 21 JM1 metrics.")
    values = [float(metrics[key]) for key in FEATURE_KEYS]
    if any(not math.isfinite(v) or v < 0 or v > 1e12 for v in values):
        raise ValueError("Metrics must be finite, non-negative numbers below 1e12.")
    return np.asarray([values], dtype=float)
