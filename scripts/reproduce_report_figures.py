"""Create publication figures from JM1 and the recorded baseline holdout."""
import hashlib
import json
from pathlib import Path
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter
import numpy as np
import pandas as pd
from sklearn.metrics import (ConfusionMatrixDisplay, average_precision_score,
                             precision_recall_curve, roc_auc_score, roc_curve)
from sklearn.model_selection import train_test_split

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from analysis import eda
from app import ml
from app.features import DATASET_COLUMNS

OUTPUT = ROOT / "analysis/outputs/report"
BLUE, ORANGE, GREEN = "#315D7B", "#B56543", "#46745E"


def save(fig, name):
    fig.savefig(OUTPUT / (name + ".pdf"), bbox_inches="tight", facecolor="white")
    fig.savefig(OUTPUT / (name + ".png"), dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def reproduce():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                         "axes.spines.top": False, "axes.spines.right": False,
                         "axes.titleweight": "bold", "grid.alpha": .25,
                         "pdf.fonttype": 42, "savefig.pad_inches": .12})
    raw, frame = eda.load_raw()
    clean, profile = ml.load_dataset()
    model_path = ROOT / "notebooks/experiment-results/jm1-candidate.pkl"
    bundle = ml.read_bundle(model_path.read_bytes())
    metadata = bundle["metadata"]
    evaluation = metadata["evaluation"]
    assert metadata["dataset"]["sha256"] == profile["sha256"]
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

    fig, ax = plt.subplots(figsize=(8, 3.6))
    stages = ["Raw", "Valid numeric", "Consistent labels", "Distinct vectors", "Train", "Holdout"]
    values = [len(raw), profile["valid_rows"], profile["valid_rows"]-profile["conflicting_rows"],
              len(clean), len(train), len(test)]
    ax.barh(stages[::-1], values[::-1], color=[GREEN, BLUE, BLUE, BLUE, BLUE, "#7B8D98"])
    for i,v in enumerate(values[::-1]): ax.text(v+90, i, f"{v:,}", va="center")
    ax.set_xlim(0, 12000); ax.set_xlabel("Number of modules"); ax.grid(axis="x")
    save(fig, "cleaning_and_split")

    fig, ax = plt.subplots(figsize=(7.8, 3.4))
    counts = [[int((frame.defects==0).sum()),int((frame.defects==1).sum())],
              [int((clean.defects==0).sum()),int((clean.defects==1).sum())],
              [int((train.defects==0).sum()),int((train.defects==1).sum())],
              [int((test.defects==0).sum()),int((test.defects==1).sum())]]
    for i,(negative,positive) in enumerate(counts):
        fraction=positive/(negative+positive)
        ax.barh(i,1-fraction,color=BLUE); ax.barh(i,fraction,left=1-fraction,color=ORANGE)
        ax.text((1-fraction)/2,i,f"Clean {negative:,}",ha="center",va="center",color="white")
        ax.text(1-fraction/2,i,f"{positive:,}\n{fraction:.2%}",ha="center",va="center",color="white",fontsize=8)
    ax.set_yticks(range(4),["Raw","Cleaned","Train","Holdout"]); ax.invert_yaxis()
    ax.set_xlim(0,1); ax.xaxis.set_major_formatter(PercentFormatter(1)); ax.set_xlabel("Class composition")
    save(fig, "class_composition")

    fig, ax = plt.subplots(figsize=(7.8, 3.2))
    missing=frame[DATASET_COLUMNS].isna().sum().loc[lambda v:v>0]
    ax.barh(missing.index,missing,color=ORANGE)
    ax.set_xticks(range(0,7)); ax.set_xlim(0,6); ax.set_xlabel("Missing values after numeric conversion")
    for i,v in enumerate(missing): ax.text(v+.1,i,str(v),va="center")
    ax.grid(axis="x"); save(fig,"missing_values")

    for i,columns in enumerate([DATASET_COLUMNS[:7],DATASET_COLUMNS[7:14],DATASET_COLUMNS[14:]]):
        fig, axes=plt.subplots(2,4,figsize=(10,5.4))
        for ax,column in zip(axes.flat,columns):
            ax.hist(np.log1p(frame[column].dropna()),bins=35,color=BLUE,alpha=.9)
            ax.set_title(column); ax.set_xlabel("log1p(value)"); ax.set_ylabel("Modules"); ax.grid(axis="y")
        for ax in list(axes.flat)[len(columns):]: ax.set_visible(False)
        fig.tight_layout(); save(fig,f"distributions_{i+1}")

    corr=frame[DATASET_COLUMNS+["defects"]].corr(method="spearman")
    fig=eda.correlation_plot(corr,ROOT/"analysis/outputs",selected=False)
    fig.set_size_inches(10, 9)
    fig.axes[0].tick_params(labelsize=12)
    fig.tight_layout()
    save(fig,"spearman_full")
    fig=eda.target_correlation(corr,ROOT/"analysis/outputs")
    save(fig,"target_correlations")
    fig=eda.boxplots(frame,ROOT/"analysis/outputs",selected=True)
    save(fig,"class_boxplots")

    fig, axes = plt.subplots(1,2,figsize=(10,4.2))
    fpr,tpr,_=roc_curve(actual,score)
    axes[0].plot(fpr,tpr,color=BLUE,lw=2,label=f"Random Forest (AUC={roc_auc_score(actual,score):.4f})")
    axes[0].plot([0,1],[0,1],ls="--",color="#89939B",label="Constant score (AUC=0.5)")
    axes[0].set(xlabel="False positive rate",ylabel="True positive rate",xlim=(0,1),ylim=(0,1.02),title="ROC")
    precision,recall,_=precision_recall_curve(actual,score)
    axes[1].step(recall,precision,where="post",color=ORANGE,lw=2,label=f"Random Forest (AP={average_precision_score(actual,score):.4f})")
    axes[1].axhline(actual.mean(),ls="--",color="#89939B",label=f"Prevalence={actual.mean():.4f}")
    axes[1].set(xlabel="Recall",ylabel="Precision",xlim=(0,1),ylim=(0,1.02),title="Precision-recall")
    for ax in axes: ax.legend(loc="lower left",fontsize=8); ax.grid()
    fig.tight_layout(); save(fig,"roc_precision_recall")

    fig, axes = plt.subplots(1,2,figsize=(9,3.8))
    for ax,norm,title in zip(axes,[None,"true"],["Counts","Normalized within actual class"]):
        ConfusionMatrixDisplay.from_predictions(actual,predicted,display_labels=["Clean","Defective"],
            normalize=norm,cmap="Blues",colorbar=False,ax=ax,values_format="d" if norm is None else ".1%")
        ax.set_title(title)
    fig.tight_layout(); save(fig,"confusion_matrix")

    fig,ax=plt.subplots(figsize=(8.5,3.7))
    metrics=["accuracy","precision","recall","f1","roc_auc","average_precision"]
    rf=[measured[m] for m in metrics]; dummy=[float((actual==0).mean()),0,0,0,.5,float(actual.mean())]
    x=np.arange(len(metrics)); width=.36
    ax.bar(x-width/2,rf,width,color=BLUE,label="Random Forest")
    ax.bar(x+width/2,dummy,width,color="#A3ADB4",label="Always Clean / constant score")
    for positions,values in [(x-width/2,rf),(x+width/2,dummy)]:
        for pos,value in zip(positions,values): ax.text(pos,value+.02,f"{100*value:.1f}",ha="center",fontsize=8)
    ax.set_xticks(x,["Accuracy","Precision","Recall","F1","ROC-AUC","AP"])
    ax.yaxis.set_major_formatter(PercentFormatter(1)); ax.set_ylim(0,1); ax.legend(fontsize=8); ax.grid(axis="y")
    fig.tight_layout(); save(fig,"metric_comparison")

    fig,ax=plt.subplots(figsize=(8,3.6))
    for label,color,name in [(0,BLUE,"Observed Clean"),(1,ORANGE,"Observed Defective")]:
        ax.hist(score[actual==label],bins=np.linspace(0,1,26),density=True,
                histtype="step",lw=2,color=color,label=name)
    ax.axvline(.5,color="#34434C",ls="--",label="Deployed threshold 0.5")
    ax.set(xlabel="Model score for Defective",ylabel="Density within observed class",xlim=(0,1))
    ax.legend(fontsize=8); ax.grid(axis="y"); save(fig,"score_distributions")
    (OUTPUT/"provenance.json").write_text(json.dumps({
        "dataset_sha256":profile["sha256"],"baseline_sha256":hashlib.sha256(model_path.read_bytes()).hexdigest(),
        "protocol":evaluation["protocol"],"seed":261,"holdout_rows":len(test),
        "metrics":measured,"figures":sorted(p.stem for p in OUTPUT.glob("*.pdf"))},indent=2)+"\n")
    print("Saved",len(list(OUTPUT.glob('*.pdf'))),"vector figures and holdout evidence to",OUTPUT)


if __name__ == "__main__":
    reproduce()
