"""Bounded validation process. Only the restricted reader handles uploaded pickle."""
import json
import os
from pathlib import Path
import sys
import time


def main():
    import resource
    resource.setrlimit(resource.RLIMIT_CPU, (20, 20))
    memory_limit = 2048
    try:
        resource.setrlimit(resource.RLIMIT_AS, (2 * 1024**3, 2 * 1024**3))
    except (ValueError, OSError):
        # Some native macOS versions do not enforce an address-space limit.
        memory_limit = None
    resource.setrlimit(resource.RLIMIT_FSIZE, (128 * 1024**2, 128 * 1024**2))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    import pickle
    import numpy as np
    from . import ml, insights
    from .features import DATASET_COLUMNS, FEATURES
    candidate = ml.read_bundle(Path(sys.argv[1]).read_bytes())
    # Recreate reference information from server data rather than trusting uploaded arrays.
    candidate.pop("reference", None)
    frame, _ = insights.cohort()
    sample = frame.sample(n=min(128, len(frame)), random_state=261)
    values = sample[DATASET_COLUMNS].to_numpy(dtype=float)
    probes = np.vstack([values, np.zeros((1, 21)),
                        np.array([[f["default"] for f in FEATURES]]), np.full((1, 21), 1e12)])
    started = time.perf_counter()
    probabilities = candidate["model"].predict_proba(probes)
    elapsed = (time.perf_counter() - started) * 1000
    if probabilities.shape != (len(probes), 2) or not np.isfinite(probabilities).all():
        raise ValueError("Model failed the batch or boundary probability checks.")
    if (probabilities < 0).any() or (probabilities > 1).any() or not np.allclose(probabilities.sum(axis=1), 1):
        raise ValueError("Model returned invalid probabilities for validation probes.")
    budget = float(os.environ.get("SDP_MODEL_BATCH_MS", "2000"))
    if elapsed > budget:
        raise ValueError(f"Batch inference took {elapsed:.0f} ms; configured budget is {budget:.0f} ms.")
    score = ml.metric_report(sample.defects.to_numpy(),
                             (probabilities[:len(sample), 1] >= candidate["threshold"]).astype(int),
                             probabilities[:len(sample), 1])
    reference = insights.reference(candidate)
    clean = {key: candidate[key] for key in ["format", "features", "model", "schema", "metadata", "threshold"]}
    clean["reference"] = reference
    Path(sys.argv[2]).write_bytes(pickle.dumps(clean, protocol=4))
    print(json.dumps({"passed": True, "probes": len(probes), "batch_ms": round(elapsed, 2),
                      "batch_budget_ms": budget, "evaluation": score,
                      "evaluation_basis": "Server JM1 reference sample, may overlap training data; quality must be reviewed before activation",
                      "checks": ["Restricted object types", "Ordered 21-feature schema", "Binary classes and threshold",
                                 "Finite probabilities and row sums", "Batch and boundary inputs", "Inference time budget"],
                      "limits": {"wall_seconds": 40, "cpu_seconds": 20, "memory_mb": memory_limit}}))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(json.dumps({"passed": False, "error": str(exc)[:600]}))
        sys.exit(1)
