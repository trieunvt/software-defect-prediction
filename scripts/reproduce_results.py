"""Train the JM1 baseline and export its model, metrics and environment."""
import argparse
import csv
import importlib.metadata
import io
import json
from pathlib import Path
import pickle
import platform
import sys

ROOT = Path(__file__).resolve().parents[1]


def reproduce(output):
    sys.path.insert(0, str(ROOT))
    from app import ml, storage

    bundle = ml.train_bundle(trees=220, seed=261)
    content = pickle.dumps(bundle, protocol=4)
    ml.read_bundle(content)
    output.mkdir(parents=True, exist_ok=True)
    storage.atomic_bytes(output / "jm1-candidate.pkl", content)
    storage.atomic_bytes(
        output / "evaluation.json",
        (json.dumps(bundle["metadata"], indent=2, allow_nan=False) + "\n").encode(),
    )
    matrix = io.StringIO(newline="")
    writer = csv.writer(matrix)
    writer.writerow(["", "Predicted clean", "Predicted defective"])
    for name, row in zip(
        ["Actual clean", "Actual defective"],
        bundle["metadata"]["evaluation"]["confusion_matrix"],
    ):
        writer.writerow([name, *row])
    storage.atomic_bytes(output / "confusion_matrix.csv", matrix.getvalue().encode())
    packages = ["numpy", "pandas", "scikit-learn", "scipy", "joblib", "threadpoolctl"]
    environment = {
        "python": platform.python_version(),
        "packages": {name: importlib.metadata.version(name) for name in packages},
        "parameters": bundle["model"].get_params(),
        "threshold": bundle["threshold"],
    }
    storage.atomic_bytes(
        output / "environment.json",
        (json.dumps(environment, indent=2, allow_nan=False) + "\n").encode(),
    )
    print(json.dumps(bundle["metadata"]["evaluation"], indent=2))
    print("Saved model, evaluation, confusion matrix and environment to", output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "notebooks" / "experiment-results")
    args = parser.parse_args()
    reproduce(args.output.resolve())
