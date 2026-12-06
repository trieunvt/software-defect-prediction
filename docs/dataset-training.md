# JM1 dataset and evaluation record

Input: `data/downloads/jm1.csv`, with `about JM1 Dataset.txt` source notes.

## Data quality

| Stage | Rows |
|---|---:|
| CSV input | 10,885 |
| Non-numeric/missing rows excluded | 5 |
| Numeric valid rows | 10,880 |
| Rows belonging to conflicting-label feature groups excluded | 889 |
| Additional duplicate feature vectors removed | 1,260 |
| Distinct, consistent training pool | 8,731 |
| Clean modules in pool | 6,815 |
| Defective modules in pool | 1,916 |
| Train partition (80%) | 6,984 |
| Test partition (20%) | 1,747 |

The raw CSV contains **8,779 false (clean)** and **2,106 true (defective)** targets. The trailing class distribution in the accompanying text file reverses those counts; the CSV labels determine training targets. A module is a function/method-sized unit in the original dataset notes.

Conflicting groups have identical 21-feature inputs but both target labels. Removing those groups and deduplicating before the split avoids repeat-vector leakage. The metrics below describe this cleaned evaluation population.

## Baseline experiment

RandomForestClassifier: 220 trees, maximum depth 18, minimum leaf size 2, balanced_subsample class weighting, seed 261, stratified 80/20 split. Training/serving use scikit-learn 1.7.2.

| Metric | Holdout value |
|---|---:|
| Accuracy | 77.90% |
| Precision (defective class) | 49.34% |
| Recall (defective class) | 29.24% |
| F1 | 36.72% |
| ROC-AUC | 71.54% |
| Average precision | 42.46% |
| Majority-class accuracy baseline | 78.08% |

Confusion matrix, rows actual [clean, defective], columns predicted [clean, defective]:

| | Predicted clean | Predicted defective |
|---|---:|---:|
| Actual clean | 1,249 | 115 |
| Actual defective | 271 | 112 |

Accuracy is slightly below an always-clean baseline, while the model identifies 112 defective modules. The low recall matters when prioritizing tests. The holdout results should be considered alongside the class distribution and majority-class baseline.

The offline notebook writes a reproducible evaluation record with actual dataset hash, cleaning counts and model settings. Uploads may use different experiments; their version-specific metadata supersedes these initial baseline numbers.

## Feature order and mapping

The model accepts 21 values in CSV order. The API renames only the keys containing parentheses for convenient form IDs:

| API key | Dataset column |
|---|---|
| loc | loc |
| v_g | v(g) |
| ev_g | ev(g) |
| iv_g | iv(g) |
| n, v, l, d, i, e, b, t | Same names; Halstead measures |
| lOCode, lOComment, lOBlank, locCodeAndComment | Same names |
| uniq_Op, uniq_Opnd, total_Op, total_Opnd, branchCount | Same names |

CSV exports use the original dataset column names. `predicted_defects` and `actual_defects` are binary; `correct` records the user's Correct/Incorrect judgment. Unreviewed rows appear only in history.csv and have empty actual labels.
