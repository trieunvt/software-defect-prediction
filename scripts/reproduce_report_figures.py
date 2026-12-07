"""Draw color report figures from JM1 and the recorded holdout."""
import hashlib
import json
from pathlib import Path
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator, PercentFormatter
import numpy as np
import pandas as pd
import seaborn as sns
from sklearn.metrics import (ConfusionMatrixDisplay, precision_recall_curve, roc_curve)
from sklearn.model_selection import train_test_split

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from analysis import eda
from app import ml
from app.features import DATASET_COLUMNS

OUTPUT = ROOT / "analysis/outputs/report"
LAYOUT = []
BLUE = "#315D7B"
ORANGE = "#B56543"
GREEN = "#46745E"


def save(fig, name):
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    for ax in fig.axes:
        legend = ax.get_legend()
        if legend is not None:
            assert not legend.get_window_extent(renderer).overlaps(ax.get_window_extent(renderer)), name
    LAYOUT.append({"figure": name, "legends_outside_axes": True})
    fig.savefig(OUTPUT / (name + ".pdf"), bbox_inches="tight", facecolor="white")
    fig.savefig(OUTPUT / (name + ".png"), dpi=220, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def histogram_grid(frame, columns, name, raw_values=False):
    rows, cols = (2, 4)
    fig, axes = plt.subplots(rows, cols, figsize=(9, 5.4), layout="constrained")
    series = [(c, False) for c in columns]
    if raw_values:
        series += [(c, True) for c in columns]
    else:
        series = [(c, True) for c in columns]
    for ax, (column, log) in zip(axes.flat, series):
        values = frame[column].dropna()
        ax.hist(np.log1p(values) if log else values, bins=32,
                color=GREEN if log else BLUE, edgecolor="black", linewidth=.35)
        ax.set_title(column if not log else "log1p(" + column + ")", fontsize=10)
        ax.set_ylabel("Modules", fontsize=9)
        ax.yaxis.set_major_locator(MaxNLocator(4, integer=True))
        ax.xaxis.set_major_locator(MaxNLocator(4))
        ax.ticklabel_format(axis="y", style="plain", useOffset=False)
        ax.tick_params(labelsize=8.5)
        ax.grid(axis="y")
    for ax in list(axes.flat)[len(series):]:
        ax.set_visible(False)
    save(fig, name)


def heatmap(corr, name, selected=False):
    if selected:
        columns = ["loc", "v(g)", "n", "v", "e", "t", "l", "defects"]
        corr = corr.loc[columns, columns]
    fig, ax = plt.subplots(figsize=(6.4, 5.4) if selected else (10, 9),
                           layout="constrained")
    sns.heatmap(corr, mask=np.triu(np.ones_like(corr, dtype=bool), 1),
                vmin=-1, vmax=1, cmap="RdBu_r", center=0, annot=selected, fmt=".2f",
                linewidths=.3, linecolor="white", square=True, ax=ax,
                annot_kws={"size": 10}, cbar_kws={"shrink": .8, "label": "Spearman rho"})
    ax.tick_params(labelsize=11 if selected else 10)
    ax.set_xticklabels(ax.get_xticklabels(), rotation=90 if not selected else 45, ha="right")
    ax.set_yticklabels(ax.get_yticklabels(), rotation=0)
    save(fig, name)


def reproduce():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 11, "text.color": "black",
        "axes.labelcolor": "black", "xtick.color": "black", "ytick.color": "black",
        "axes.edgecolor": "black", "axes.spines.top": False, "axes.spines.right": False,
        "axes.titleweight": "bold", "axes.axisbelow": True, "grid.color": "0.85",
        "grid.linewidth": .5, "pdf.fonttype": 42, "savefig.pad_inches": .12,
        "figure.constrained_layout.h_pad": .12, "figure.constrained_layout.w_pad": .12,
    })
    raw, frame = eda.load_raw()
    clean, profile = ml.load_dataset()
    path = ROOT / "notebooks/experiment-results/jm1-candidate.pkl"
    bundle = ml.read_bundle(path.read_bytes())
    evaluation = bundle["metadata"]["evaluation"]
    assert bundle["metadata"]["dataset"]["sha256"] == profile["sha256"]
    assert evaluation["seed"] == 261 and evaluation["feedback_rows"] == 0
    train, test = train_test_split(clean, test_size=.2, stratify=clean.defects, random_state=261)
    actual = test.defects.to_numpy(dtype=int)
    score = bundle["model"].predict_proba(test[DATASET_COLUMNS].to_numpy(dtype=float))[:, 1]
    predicted = (score >= bundle["threshold"]).astype(int)
    measured = ml.metric_report(actual, predicted, score)
    for metric in ["accuracy", "precision", "recall", "f1", "roc_auc", "average_precision"]:
        assert np.isclose(measured[metric], evaluation[metric], atol=1e-12, rtol=0), metric
    pd.DataFrame({"dataset_row": test.index, "actual": actual, "probability": score,
                  "predicted_at_0_5": predicted}).to_csv(OUTPUT / "holdout_predictions.csv", index=False)

    fig, ax = plt.subplots(figsize=(8, 3.7), layout="constrained")
    stages = ["Raw", "Valid numeric", "Consistent labels", "Distinct vectors", "Train", "Holdout"]
    values = [len(raw), profile["valid_rows"], profile["valid_rows"]-profile["conflicting_rows"],
              len(clean), len(train), len(test)]
    bars = ax.barh(stages[::-1], values[::-1], color=[GREEN, BLUE, BLUE, BLUE, BLUE, BLUE], edgecolor="black", linewidth=.6)
    for rect, v in zip(bars, values[::-1]):
        ax.text(v+100, rect.get_y()+rect.get_height()/2, f"{v:,}", va="center")
    ax.set_xlim(0, 12300); ax.set_xlabel("Number of modules"); ax.grid(axis="x")
    save(fig, "cleaning_and_split")

    fig, ax = plt.subplots(figsize=(7.5, 3.7), layout="constrained")
    counts = [int((frame.defects==k).sum()) for k in [0, 1]]
    bars = ax.bar(["Clean", "Defective"], counts, color=[BLUE, ORANGE], edgecolor="black")
    bars[1].set_hatch("///")
    for rect, n in zip(bars, counts):
        ax.text(rect.get_x()+rect.get_width()/2, n+180,
                f"{n:,}\n{n/len(frame):.2%}", ha="center", va="bottom")
    ax.set_ylim(0, max(counts)*1.22); ax.set_ylabel("Modules"); ax.grid(axis="y")
    save(fig, "target_distribution")

    fig, ax = plt.subplots(figsize=(7.8, 3.5), layout="constrained")
    for i, part in enumerate([frame, clean, train, test]):
        neg, pos = [int((part.defects==k).sum()) for k in [0, 1]]
        fraction = pos/(neg+pos)
        ax.barh(i, 1-fraction, color=BLUE, edgecolor="black")
        ax.barh(i, fraction, left=1-fraction, color=ORANGE, edgecolor="black", hatch="///")
        ax.text((1-fraction)/2, i, f"Clean {neg:,}", ha="center", va="center", color="white")
        ax.text(1-fraction/2, i, f"{pos:,}\n{fraction:.2%}", ha="center", va="center", fontsize=8, color="white")
    ax.set_yticks(range(4), ["Raw", "Cleaned", "Train", "Holdout"]); ax.invert_yaxis()
    ax.xaxis.set_major_formatter(PercentFormatter(1)); ax.set_xlim(0, 1)
    ax.set_xlabel("Class composition"); save(fig, "class_composition")

    fig, ax = plt.subplots(figsize=(8, 3.2), layout="constrained")
    missing = frame[DATASET_COLUMNS].isna().sum().loc[lambda s: s>0]
    bars = ax.barh(missing.index, missing, color=ORANGE, edgecolor="black")
    ax.bar_label(bars, padding=4); ax.set_xlim(0, 6.2); ax.set_xticks(range(7))
    ax.set_xlabel("Missing values after numeric conversion"); ax.grid(axis="x")
    save(fig, "missing_values")

    for i, cols in enumerate([DATASET_COLUMNS[:7], DATASET_COLUMNS[7:14], DATASET_COLUMNS[14:]]):
        histogram_grid(frame, cols, f"distributions_{i+1}")
    histogram_grid(frame, ["loc", "v(g)", "n", "e"], "representative_distributions", raw_values=True)

    corr = frame[DATASET_COLUMNS+["defects"]].corr(method="spearman")
    heatmap(corr, "spearman_full")
    heatmap(corr, "spearman_selected", selected=True)
    values = corr.defects.drop("defects").sort_values()
    fig, ax = plt.subplots(figsize=(7, 6), layout="constrained")
    bars = ax.barh(values.index, values, color=[BLUE if v < 0 else ORANGE for v in values], edgecolor="black", linewidth=.5)
    for rect, v in zip(bars, values):
        if v<0: rect.set_hatch("///")
    ax.axvline(0, color="black", linewidth=.8)
    ax.set_xlabel("Spearman rho with defects"); ax.grid(axis="x")
    save(fig, "target_correlations")

    fig, axes = plt.subplots(1, 4, figsize=(9, 3.5), layout="constrained")
    for ax, col in zip(axes, ["loc", "v(g)", "n", "l"]):
        sns.boxplot(x=frame.defects, y=np.log1p(frame[col]), hue=frame.defects,
                    palette=[BLUE, ORANGE], legend=False, showfliers=False, ax=ax)
        ax.set_title(col); ax.set_xlabel("Observed label"); ax.set_ylabel("log1p(value)")
    save(fig, "class_boxplots")

    fig, axes = plt.subplots(1, 2, figsize=(10, 5.2), layout="constrained")
    fpr, tpr, _ = roc_curve(actual, score)
    axes[0].plot(fpr, tpr, color=BLUE, lw=1.8, label=f"Random Forest: AUC {measured['roc_auc']:.4f}")
    axes[0].plot([0,1], [0,1], color="0.5", ls="--", label="Constant score: AUC 0.5")
    axes[0].set(xlabel="False positive rate", ylabel="True positive rate", title="ROC")
    precision, recall, _ = precision_recall_curve(actual, score)
    axes[1].step(recall, precision, where="post", color=ORANGE, lw=1.8,
                 label=f"Random Forest: AP {measured['average_precision']:.4f}")
    axes[1].axhline(actual.mean(), color="0.5", ls="--", label=f"Prevalence {actual.mean():.4f}")
    axes[1].set(xlabel="Recall", ylabel="Precision", title="Precision-recall")
    for ax in axes:
        ax.set_xlim(-.015, 1.015); ax.set_ylim(-.015, 1.025)
        ax.legend(loc="upper center", bbox_to_anchor=(.5, -.22), fontsize=9, frameon=False)
        ax.grid()
    save(fig, "roc_precision_recall")

    fig, axes = plt.subplots(1, 2, figsize=(9, 4.3), layout="constrained")
    for ax, norm, title in zip(axes, [None, "true"], ["Counts", "Fraction within actual class"]):
        ConfusionMatrixDisplay.from_predictions(actual, predicted, display_labels=["Clean","Defective"],
            normalize=norm, cmap="Blues", colorbar=False, ax=ax, values_format="d" if norm is None else ".1%")
        ax.grid(False)
        for value in ax.texts:
            value.set_fontsize(12)
        ax.set_title(title, pad=14)
    save(fig, "confusion_matrix")

    fig, ax = plt.subplots(figsize=(9, 4.7), layout="constrained")
    metrics = ["accuracy","precision","recall","f1","roc_auc","average_precision"]
    rf = [measured[k] for k in metrics]
    dummy = [float((actual==0).mean()),0,0,0,.5,float(actual.mean())]
    x = np.arange(6); width=.36
    first = ax.bar(x-width/2, rf, width, color=BLUE, edgecolor="black", label="Random Forest")
    second = ax.bar(x+width/2, dummy, width, color="0.85", edgecolor="black", hatch="///",
                    label="Always Clean / constant score")
    for bars in [first, second]:
        ax.bar_label(bars, labels=[f"{100*b.get_height():.1f}" for b in bars], padding=4, fontsize=8.5)
    ax.set_xticks(x, ["Accuracy","Precision","Recall","F1","ROC-AUC","AP"])
    ax.yaxis.set_major_formatter(PercentFormatter(1)); ax.set_ylim(0, 1)
    ax.legend(loc="upper center", bbox_to_anchor=(.5, -.18), ncol=2, frameon=False, fontsize=9)
    ax.grid(axis="y"); save(fig, "metric_comparison")

    fig, ax = plt.subplots(figsize=(8, 4.5), layout="constrained")
    for label, style, name in [(0, "-", "Observed Clean"), (1, "--", "Observed Defective")]:
        ax.hist(score[actual==label], bins=np.linspace(0,1,26), density=True, histtype="step",
                lw=1.7, color=BLUE if label == 0 else ORANGE, linestyle=style, label=name)
    ax.axvline(.5, color="0.45", linestyle=":", lw=1.8, label="Threshold 0.5")
    ax.set(xlabel="Model score for Defective", ylabel="Density within observed class", xlim=(-.01,1.01))
    ax.legend(loc="upper center", bbox_to_anchor=(.5,-.20), ncol=3, fontsize=8.5, frameon=False)
    ax.grid(axis="y"); save(fig, "score_distributions")

    (OUTPUT/"provenance.json").write_text(json.dumps({
        "dataset_sha256":profile["sha256"], "baseline_sha256":hashlib.sha256(path.read_bytes()).hexdigest(),
        "protocol":evaluation["protocol"], "seed":261, "holdout_rows":len(test),
        "metrics":measured, "palette":"blue-orange-green", "layout_checks":LAYOUT,
        "figures":sorted(p.stem for p in OUTPUT.glob("*.pdf"))}, indent=2)+"\n")
    print("Saved", len(LAYOUT), "color vector figures; every legend is outside the data axes.")


if __name__ == "__main__":
    reproduce()
