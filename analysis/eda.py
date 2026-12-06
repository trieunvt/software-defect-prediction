"""EDA of the raw JM1 dataset, with deterministic tables and report figures."""
import hashlib
import importlib.metadata
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

from app import ml
from app.features import DATASET_COLUMNS

ROOT = Path(__file__).resolve().parents[1]
COLORS = ["#315d7b", "#b56b49"]
sns.set_theme(style="whitegrid", font_scale=0.9)


def load_raw():
    raw = pd.read_csv(ml.DATASET)
    frame = raw.copy()
    for column in DATASET_COLUMNS:
        frame[column] = pd.to_numeric(frame[column], errors="coerce")
    frame["defects"] = frame["defects"].astype(str).str.lower().map({"false": 0, "true": 1})
    assert frame["defects"].notna().all()
    return raw, frame


def tables(raw, frame):
    missing = frame[DATASET_COLUMNS].isna().sum()
    conflicts = frame.groupby(DATASET_COLUMNS, dropna=False).defects.nunique()
    corr = frame[DATASET_COLUMNS + ["defects"]].corr(method="spearman")
    upper = corr.loc[DATASET_COLUMNS, DATASET_COLUMNS].where(
        np.triu(np.ones((21, 21), dtype=bool), 1))
    pairs = upper.stack().rename("rho").reset_index()
    pairs.columns = ["feature_a", "feature_b", "rho"]
    pairs = pairs.loc[pairs.rho.abs() > .9].sort_values("rho", ascending=False)
    descriptive = frame[DATASET_COLUMNS].describe().T
    descriptive["skew"] = frame[DATASET_COLUMNS].skew()
    by_class = frame.groupby("defects")[DATASET_COLUMNS].agg(["mean", "median"])
    cleaned, profile = ml.load_dataset()
    class_counts = frame.defects.value_counts().sort_index()
    summary = {
        "dataset_sha256": hashlib.sha256(ml.DATASET.read_bytes()).hexdigest(),
        "raw_rows": len(raw), "features": 21,
        "raw_classes": {str(int(k)): int(v) for k, v in class_counts.items()},
        "defect_fraction": float(class_counts[1] / len(raw)),
        "invalid_rows": int(frame[DATASET_COLUMNS].isna().any(axis=1).sum()),
        "missing_by_column": {k: int(v) for k, v in missing.items() if v},
        "object_columns": raw.select_dtypes("object").columns.tolist(),
        "full_duplicate_rows": int(frame.duplicated().sum()),
        "duplicate_feature_vectors": int(frame.duplicated(DATASET_COLUMNS).sum()),
        "conflicting_feature_groups": int((conflicts > 1).sum()),
        "high_correlation_pairs": len(pairs),
        "training_profile": profile,
        "class_medians": {
            column: {str(int(label)): float(value) for label, value in
                     frame.groupby("defects")[column].median().items()}
            for column in DATASET_COLUMNS},
        "target_correlations": {k: float(v) for k, v in corr.defects.drop("defects").items()},
    }
    return summary, descriptive, by_class, corr, pairs


def save(fig, output, name):
    output = Path(output) / "figures"
    output.mkdir(parents=True, exist_ok=True)
    fig.savefig(output / name, dpi=160, bbox_inches="tight", facecolor="white")
    return fig


def target_plot(frame, output):
    counts = frame.defects.value_counts().sort_index()
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.4))
    axes[0].bar(["Clean", "Defective"], counts, color=COLORS)
    for i, value in enumerate(counts):
        axes[0].text(i, value + 100, str(value), ha="center")
    axes[0].set_ylim(0, 10000); axes[0].set_ylabel("Modules")
    axes[1].pie(counts, labels=["Clean", "Defective"], autopct="%1.2f%%",
                colors=COLORS, startangle=90)
    fig.tight_layout()
    return save(fig, output, "eda_target_distribution.png")


def distributions(frame, output, selected=False):
    columns = ["loc", "v(g)", "n", "e"] if selected else DATASET_COLUMNS
    ncols = 4 if selected else 7
    nrows = 2 if selected else 6
    fig, axes = plt.subplots(nrows, ncols, figsize=(10, 5) if selected else (21, 16))
    for i, column in enumerate(columns):
        axes.flat[i].hist(frame[column].dropna(), bins=40, color=COLORS[0])
        axes.flat[i].set_title(column)
        axes.flat[i + len(columns)].hist(np.log1p(frame[column].dropna()), bins=40, color="#4c7a64")
        axes.flat[i + len(columns)].set_title("log1p(" + column + ")")
    for ax in axes.flat: ax.set_ylabel("Count", fontsize=7)
    fig.tight_layout()
    return save(fig, output, "report_distributions.png" if selected else "eda_histograms.png")


def boxplots(frame, output, selected=False):
    columns = ["loc", "v(g)", "n", "l"] if selected else DATASET_COLUMNS
    fig, axes = plt.subplots(1, 4, figsize=(10, 3.3)) if selected else plt.subplots(3, 7, figsize=(21, 10))
    for ax, column in zip(axes.flat, columns):
        sns.boxplot(x=frame.defects, y=np.log1p(frame[column]), hue=frame.defects,
                    palette=COLORS, legend=False, showfliers=False, ax=ax)
        ax.set_title(column); ax.set_xlabel("Observed label"); ax.set_ylabel("log1p(value)")
    fig.tight_layout()
    return save(fig, output, "report_boxplots.png" if selected else "eda_boxplots_by_class.png")


def correlation_plot(corr, output, selected=False):
    if selected:
        columns = ["loc", "v(g)", "n", "v", "e", "t", "l", "defects"]
        corr = corr.loc[columns, columns]
    fig, ax = plt.subplots(figsize=(8, 6) if selected else (14, 11))
    mask = np.triu(np.ones_like(corr, dtype=bool), 1)
    sns.heatmap(corr, mask=mask, vmin=-1, vmax=1, center=0, cmap="RdBu_r",
                annot=selected, fmt=".2f", square=True, ax=ax,
                annot_kws={"fontsize": 9}, cbar_kws={"shrink": .8})
    fig.tight_layout()
    return save(fig, output, "report_correlation.png" if selected else "eda_correlation_heatmap.png")


def target_correlation(corr, output):
    values = corr.defects.drop("defects").sort_values()
    fig, ax = plt.subplots(figsize=(7, 6))
    values.plot.barh(ax=ax, color=[COLORS[1] if x > 0 else COLORS[0] for x in values])
    ax.set_xlabel("Spearman rho with defects"); ax.axvline(0, color="#666666", linewidth=.7)
    fig.tight_layout()
    return save(fig, output, "eda_target_correlation.png")


def export_tables(raw, frame, output):
    output = Path(output); output.mkdir(parents=True, exist_ok=True)
    summary, stats, by_class, corr, pairs = tables(raw, frame)
    (output / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
    stats.to_csv(output / "descriptive_statistics.csv")
    by_class.to_csv(output / "statistics_by_class.csv")
    corr.to_csv(output / "spearman_correlations.csv")
    pairs.to_csv(output / "high_correlation_pairs.csv", index=False)
    frame.isna().sum().to_csv(output / "missing_values.csv", header=["missing"])
    environment = {name: importlib.metadata.version(name)
                   for name in ["numpy", "pandas", "matplotlib", "seaborn", "scikit-learn"]}
    (output / "environment.json").write_text(json.dumps(environment, indent=2) + "\n")
    return summary
