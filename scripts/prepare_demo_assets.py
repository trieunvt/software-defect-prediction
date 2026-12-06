"""Create upload files for the UI demo without changing accounts or active models."""
import argparse
import csv
import io
from pathlib import Path
import pickle
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app import ml, storage
from app.features import DATASET_COLUMNS


def prepare(output):
    output.mkdir(parents=True, exist_ok=True)
    frame, _ = ml.load_dataset()
    examples = frame.groupby("defects", group_keys=False).head(16)
    fields = ["source_file", *DATASET_COLUMNS]
    records = [
        {
            "source_file": f"JM1 reference row {index} (observed {'defective' if row.defects else 'clean'})",
            **{column: float(row[column]) for column in DATASET_COLUMNS},
        }
        for index, row in examples.iterrows()
    ]
    if len(records) != 32:
        raise ValueError("Expected 16 clean and 16 defective JM1 examples.")
    storage.atomic_bytes(output / "modules-valid.csv", storage.csv_bytes(records, fields))
    invalid_records = [dict(row) for row in records]
    invalid_records[1]["loc"] = ""
    storage.atomic_bytes(output / "modules-invalid.csv", storage.csv_bytes(invalid_records, fields))

    print("Training the upload candidate (180 trees)...", flush=True)
    bundle = ml.train_bundle(trees=180)
    content = pickle.dumps(bundle, protocol=4)
    ml.read_bundle(content)
    if len(content) > 50 * 1024**2:
        raise ValueError("The candidate exceeds the UI upload limit.")
    storage.atomic_bytes(output / "candidate.pkl", content)
    storage.atomic_bytes(output / "invalid.pkl", b"not a model\n")

    # Confirm the files have real CSV line breaks, the exact schema and one intended error.
    valid = list(csv.DictReader(io.StringIO((output / "modules-valid.csv").read_text(encoding="utf-8-sig"))))
    invalid = list(csv.DictReader(io.StringIO((output / "modules-invalid.csv").read_text(encoding="utf-8-sig"))))
    assert len(valid) == len(invalid) == 32
    assert list(valid[0]) == fields
    assert all(row["loc"] for row in valid)
    assert not invalid[1]["loc"]
    assert sum(not row["loc"] for row in invalid) == 1
    print("Ready:", output.resolve())
    print("modules-valid.csv: 32 rows; modules-invalid.csv: loc missing at CSV row 3.")
    print("candidate.pkl: fitted JM1 bundle; invalid.pkl: intentionally invalid.")
    print("No active model, account, prediction or feedback was changed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "demo-assets")
    args = parser.parse_args()
    prepare(args.output.resolve())

