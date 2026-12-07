# Reproduce the JM1 results

The baseline uses Random Forest with 220 trees, maximum depth 18, minimum leaf size 2, balanced subsample weights, seed 261 and threshold 0.5. Data cleaning removes invalid rows, conflicting-label vectors and duplicate feature vectors before a stratified 80/20 split.

## Python environment

Use Python 3.11 for the audited dependency versions:

```bash
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt -c requirements-reproduction.txt
.venv/bin/python scripts/reproduce_results.py
```

The command writes these generated files to `notebooks/experiment-results/`:

- `jm1-candidate.pkl`: uploadable baseline bundle.
- `evaluation.json`: dataset hash, cleaning counts, split, seed and metrics.
- `confusion_matrix.csv`: rows are actual classes; columns are predicted classes.
- `environment.json`: Python/package versions and model parameters.

The command does not activate a model or change accounts, predictions or feedback. The [training notebook](../notebooks/jm1_training.ipynb) implements the same baseline and exports the first three files.

## Docker environment

```bash
docker compose build
```

The application image excludes development scripts. To export results from the image with the repository mounted, use:

```bash
mkdir -p notebooks/experiment-results
docker compose run --rm -T --user "$(id -u):$(id -g)" \
  -v "$PWD:/workspace:ro" \
  -v "$PWD/notebooks/experiment-results:/results" \
  -w /workspace \
  web python scripts/reproduce_results.py --output /results
```

The command uses your host UID/GID so the exported files remain writable on Ubuntu and macOS. Docker installs the same constrained dependencies as the Python command above.

## Reference values

| Item | Expected value |
|---|---:|
| Raw rows | 10,885 |
| Cleaned, distinct training pool | 8,731 |
| Train / holdout | 6,984 / 1,747 |
| Accuracy | 77.90% |
| Precision | 49.34% |
| Recall | 29.24% |
| F1 | 36.72% |
| ROC-AUC | 71.54% |
| Average precision | 42.46% |

Confusion matrix: `[[1249, 115], [271, 112]]` for clean/defective class order. See the [dataset record](dataset-training.md) for cleaning details and interpretation.

## Verification record

The expanded report uses fresh Chromium screenshots and vector figures scored from the saved baseline. All 70 automated tests passed. See the [final verification record](final-verification.md) for document coverage and checks.

Verified for release `v1.0.1` in December 2026.

The Python 3.11 constrained image was built from the source repository. All 70 API/launcher tests passed on a clean Git export. A fresh workspace returned readiness 503 before initialization and 200 after training and setup.

Baseline metrics matched the reference values, and demo CSV generation matched the versioned fixtures byte-for-byte. Chromium checks covered prediction, feedback, history, CSV export/import, explanations, monitoring, model activation/rollback, account management and password changes. The report rebuilt with 13 pages, including 10 content pages.

## Demo and verification

Generate model upload inputs without changing the active model:

```bash
.venv/bin/python scripts/prepare_demo_assets.py
.venv/bin/python -m pytest -q
```

Use the [user guide](user-guide.md) for CSV validation, prediction explanations, feedback, performance and activation/rollback. Browser checks require a separate workspace initialized with demo accounts.

## Reports and submission scope

The [final manuals](final-manuals.md) cover EDA, training, Docker, UI demo, verification and the final report build. Install `requirements-analysis.txt`, then run `scripts/reproduce_eda.py` and `scripts/execute_eda_notebook.py` to reproduce the EDA tables, figures and executed notebook.

After baseline reproduction, run `scripts/reproduce_report_figures.py` for vector evaluation figures. The builder writes only the report and reproduction manual; datasets, code archives and videos for submission are prepared separately.

Build the reports using [reports/README.md](../reports/README.md). The final report covers the [final requirements](project-final-requirements.txt), including theory, design, EDA/preprocessing, training/deployment, metrics, links and contacts. The earlier progress report documents the UI.

Local historical reports, review feedback and presentation notes are preserved in `reports/archive/`; local videos remain under `reports/outputs/`. These files are excluded from source exports. The current PDF is versioned at release tags. Generated models and experiment outputs remain outside Git and can be recreated with the commands above.
