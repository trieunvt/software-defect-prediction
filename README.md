# Software Defect Prediction

ModuleScope is a web application for assessing software modules from 21 JM1 metrics. It includes prediction history, user feedback, model explanations and versioned deployment.

## Run locally

Ubuntu or macOS with Python 3.10-3.13:

```bash
./start.sh
```

Open <http://127.0.0.1:8000>. The launcher creates a virtual environment and installs requirements. Initial installation needs internet access. On a new workspace it prompts for administrator credentials. Existing accounts and models are preserved. Stop with Ctrl+C.

For a new demonstration workspace:

```bash
./start.sh --demo
```

| Role | Email | Demo password |
|---|---|---|
| User | user@modulescope.local | ModuleScope-user-2026 |
| Data Scientist | scientist@modulescope.local | ModuleScope-scientist-2026 |
| Admin | admin@modulescope.local | ModuleScope-admin-2026 |

`--demo` creates these accounts only when no accounts exist. Use `./start.sh --help` for Python, port and environment options.

## Docker

First-time setup:

```bash
docker compose build
docker compose run --rm -it web python -m app.manage init
docker compose up -d --wait
```

For an initialized workspace, run `docker compose up -d --wait`. Runtime data and models persist in the Compose volume. See [deployment](docs/deployment.md) for operations and proxy configuration.

## Features

- **User:** enter metrics or import CSV, inspect predictions and metric effects, submit feedback, search personal history.
- **Data Scientist:** monitor performance and input distributions, inspect feature importance, export feedback, validate a candidate, activate it or restore an archived model.
- **Admin:** create and edit accounts, assign roles, lock access and inspect logs.

The application receives measured metrics; it does not extract them from source-code files.

## Train and update a model

```bash
.venv/bin/python -m app.manage train --output models/candidate.pkl
.venv/bin/python -m app.manage train --feedback /path/to/feedbacks.csv --output models/candidate-feedback.pkl
```

The [training notebook](notebooks/jm1_training.ipynb) explains preprocessing, training and holdout evaluation. Install `requirements-notebook.txt` to use Jupyter. Training and serving require scikit-learn 1.7.2.

For the audited Python 3.11 environment and baseline metrics, follow [Reproduce the JM1 results](docs/reproduction.md). It provides a single command that exports the model, metrics, confusion matrix and environment.

The [EDA notebook](notebooks/jm1_eda.ipynb) covers the raw dataset, missing values, duplicates, distributions and correlations. It contains executed outputs. Install `requirements-analysis.txt` and run `scripts/reproduce_eda.py` to export its tables and figures, or `scripts/execute_eda_notebook.py` to execute every cell with a fresh kernel.

On Model, upload a trusted bundle, inspect validation and explicitly activate it. Upload alone preserves the active version. Prediction history keeps its original model versions.

## Demo inputs

The [demo directory](demo-assets/README.md) contains valid/invalid CSV examples and an invalid model fixture. Generate a valid candidate with:

```bash
.venv/bin/python scripts/prepare_demo_assets.py
```

The generated model is kept outside Git. See the [user guide](docs/user-guide.md) for the CSV, explanation, performance and rollback workflows.

## Verification

```bash
.venv/bin/python -m pytest -q
node --check static/app.js
bash -n start.sh
```

API tests use temporary data. To run browser checks, install `requirements-browser.txt` and Chromium, then target a disposable instance initialized with demo accounts:

```bash
.venv/bin/python -m pip install -r requirements-browser.txt
.venv/bin/python -m playwright install chromium
.venv/bin/python scripts/check_review_ui.py --url http://127.0.0.1:8012
```

Browser screenshots go to the system temporary directory unless `--output` is supplied.

## Project structure

| Directory | Contents |
|---|---|
| `app/`, `static/` | Backend and web interface |
| `data/downloads/` | JM1 CSV and source notes |
| `notebooks/` | Training and evaluation workflow |
| `analysis/` | Shared EDA functions and generated results |
| `tests/`, `scripts/` | Automated checks and demo generation |
| `docs/` | Specification, dataset record and operating guides |
| `reports/` | LaTeX source and report images |

Local state uses `data/runtime/` and `models/`; Docker uses its persistent volume. Run one application worker because sessions and file locks are process-local. Use `SDP_RUNTIME_DIR` and `SDP_MODEL_DIR` to isolate separate instances.

## Documentation

- [Specification](docs/project_specs_group8.md)
- [Architecture and requirement coverage](docs/implementation.md)
- [Dataset and evaluation](docs/dataset-training.md)
- [Reproduce training and evaluation](docs/reproduction.md)
- [User guide](docs/user-guide.md)
- [Report build](reports/README.md)
- [Final submission manuals](docs/final-manuals.md)
- [Final verification](docs/final-verification.md)
- [Development workflow](CONTRIBUTING.md)
- [Changelog](CHANGELOG.md)
