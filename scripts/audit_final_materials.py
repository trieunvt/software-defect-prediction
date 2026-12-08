"""Audit the report/manual against teacher requirements and reproducible repo results."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import pickle
import re
import sys
import unicodedata

import numpy as np
import pandas as pd
import pymupdf
from pypdf import PdfReader
from sklearn.metrics import (accuracy_score, average_precision_score, confusion_matrix,
                             f1_score, precision_score, recall_score, roc_auc_score)
from sklearn.model_selection import train_test_split

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def normalized(text):
    return " ".join(unicodedata.normalize("NFC", text).split())


def audit(submission, output, round_name, source_notebook=None, config_path=None, require_links=False):
    checks = []

    def check(name, condition, details=None):
        checks.append({"check": name, "passed": bool(condition), "details": details})

    config = json.loads((config_path or ROOT / "reports/final/submission-config.json").read_text())
    requirements = submission / "final_project_requirements.txt"
    reference = ROOT / "docs/project-final-requirements.txt"
    if requirements.exists():
        check("Teacher requirements match the versioned reference", sha(requirements) == sha(reference))
    notebook = json.loads((ROOT / "notebooks/jm1_eda.ipynb").read_text())
    eda = json.loads((ROOT / "analysis/outputs/summary.json").read_text())
    metadata = json.loads((ROOT / "notebooks/experiment-results/evaluation.json").read_text())
    report = PdfReader(submission / "final_project_report.pdf")
    manuals = PdfReader(submission / "final_project_reproduction_manual.pdf")
    report_text = normalized(" ".join(p.extract_text() for p in report.pages))
    manuals_text = normalized(" ".join(p.extract_text() for p in manuals.pages))
    cover = normalized(report.pages[0].extract_text())
    check("Report is readable and manual is concise", len(report.pages) >= 25 and 2 <= len(manuals.pages) <= 4,
          {"report_pages": len(report.pages), "manuals_pages": len(manuals.pages)})
    for title in ["Phạm vi", "Cơ sở thuật toán", "Thiết kế hệ thống", "Dữ liệu và EDA",
                  "Training và deployment", "Kết quả đánh giá", "Giới hạn"]:
        check("Report includes " + title, normalized(title) in report_text)
    body_pages = [normalized(p.extract_text()) for p in report.pages[1:]]
    for key, marker in [("drive_url", "LINK_DRIVE"), ("youtube_url", "LINK_YOUTUBE")]:
        check(marker + " absent from cover", marker not in cover)
        if not config[key]:
            check(marker + " retained in the manual", marker in manuals_text)
            check(marker + " appears in every non-cover header", all(marker in t for t in body_pages))
            positions = []
            for page in report.pages[1:]:
                found = []
                def visitor(text, cm, tm, font, size):
                    if marker in text:
                        found.append(tm[5] + cm[5])
                page.extract_text(visitor_text=visitor)
                positions.append(bool(found) and all(y > float(page.mediabox.height)-100 for y in found))
            check(marker + " is physically in the header", all(positions))
        else:
            check(key + " linked on every non-cover page", all(
                config[key] in [str(a.get_object().get("/A", {}).get("/URI", ""))
                                for a in p.get("/Annots", [])] for p in report.pages[1:]))
            with pymupdf.open(submission / "final_project_report.pdf") as document:
                check(key + " is absent from cover links", not any(
                    link.get("uri") == config[key] for link in document[0].get_links()))
                check(key + " clickable in the physical header on every non-cover page", all(
                    any(link.get("uri") == config[key] and link["from"].y1 <= 100
                        for link in page.get_links()) for page in list(document)[1:]))
            with pymupdf.open(submission / "final_project_reproduction_manual.pdf") as manual:
                check(key + " retained as a clickable manual link", any(
                    link.get("uri") == config[key] for page in manual for link in page.get_links()))
            check(key + " retained in manual Markdown", config[key] in
                  (submission / "final_project_reproduction_manual.md").read_text())
    if require_links:
        for key in ["drive_url", "youtube_url"]:
            check(key + " supplied for submission", bool(config[key].strip()))
    approved = normalized(PdfReader(ROOT / "docs/project_specs_group8.pdf").pages[0].extract_text())
    check("Approved cover text retained", all(word in cover for word in approved.split()))
    check("Approved cover month retained", "OCTOBER 2026" in cover)
    for title in ["Thiết kế giao diện", "Nhận xét", "ROC", "precision-recall", "Spearman"]:
        check("Expanded coverage: " + title, title in report_text)
    for member in config["members"]:
        for field in ["name", "student_id", "email", "phone", "zalo"]:
            # TeX kerning can make PDF parsers insert spaces within bold names.
            value = "".join(normalized(member[field]).split())
            check(member["student_id"] + ": " + field,
                  value in "".join(cover.split()) and value in "".join(manuals_text.split()))
    check("Zalo label", "Zalo" in cover and "Zalo" in manuals_text)
    for filename in ["final_project_report.pdf", "final_project_reproduction_manual.pdf"]:
        with pymupdf.open(submission / filename) as document:
            max_chroma = 0
            page_chroma = []
            contacts = []
            image_spaces = []
            document_spans = []
            for page in document:
                pixmap = page.get_pixmap(matrix=pymupdf.Matrix(.4, .4),
                                        colorspace=pymupdf.csRGB, alpha=False)
                pixels = np.frombuffer(pixmap.samples, dtype=np.uint8).reshape(-1, 3).astype(int)
                chroma = int(np.max(pixels.max(axis=1)-pixels.min(axis=1)))
                max_chroma = max(max_chroma, chroma)
                page_chroma.append(chroma)
                for item in page.get_images(full=True):
                    image_spaces.append(pymupdf.Pixmap(document, item[0]).colorspace.n)
                for block in page.get_text("dict")["blocks"]:
                    for line in block.get("lines", []):
                        contacts.extend(line["spans"])
                        document_spans.extend(s for s in line["spans"]
                                              if s["font"].startswith(("VN", "CM", "LM")))
            # Plot annotations may be white against dark cells; report text uses TeX fonts.
            colored_text = [s["text"] for s in document_spans if s["color"] != 0]
            check(filename + ": document text is black", bool(document_spans) and not colored_text,
                  {"text_spans": len(document_spans), "colored_text": colored_text})
            if filename == "final_project_report.pdf":
                check("Cover logo and report illustrations retain color",
                      page_chroma[0] > 20 and sum(c > 20 for c in page_chroma[1:]) >= 15
                      and 3 in image_spaces,
                      {"color_pages": sum(c > 20 for c in page_chroma),
                       "image_color_components": sorted(set(image_spaces))})
            else:
                check("Manual text remains black", max_chroma <= 2)
            for member in config["members"]:
                sizes = [span["size"] for span in contacts if member["email"] in span["text"]]
                check(filename + ": contact font " + member["student_id"],
                      bool(sizes) and all(11.5 <= size <= 12.5 for size in sizes), sizes)
    for term in ["-backed", "-based", "As an AI", "ChatGPT", "TODO", "TBD"]:
        check("No draft wording: " + term, term not in report_text and term not in manuals_text)
    required_content = {
        "Stakeholders and benefits": ["User", "Data Scientist", "Admin", "Lợi ích"],
        "Algorithm theory": ["Gini impurity", "bootstrap", "balanced_subsample", "Permutation importance", "PSI"],
        "System design": ["FastAPI", "Session", "Model registry", "API", "PBKDF2"],
        "Dataset and preprocessing": ["JM1", "NASA/PROMISE", "Preprocessing", "deduplication", "Stratified split"],
        "Training and deployment": ["predict_proba", "model artifact", "model validation", "Activate candidate", "Rollback"],
        "Evaluation": ["Accuracy", "Precision", "Recall", "F1", "ROC-AUC", "Average Precision", "Confusion matrix"],
    }
    for requirement, terms in required_content.items():
        missing = [term for term in terms if normalized(term).casefold() not in report_text.casefold()]
        check("Teacher requirement: " + requirement, not missing, {"missing_terms": missing})
    for term in ["Local explanation", "decision threshold", "probability calibration", "class imbalance"]:
        check("Technical terminology: " + term, term.casefold() in report_text.casefold())

    raw = pd.read_csv(ROOT / "data/downloads/jm1.csv")
    feature_names = list(raw.columns[:-1])
    numeric = raw[feature_names].apply(pd.to_numeric, errors="coerce")
    labels = raw.defects.astype(str).str.lower().map({"false": 0, "true": 1})
    check("JM1 hash agrees with EDA and training", sha(ROOT / "data/downloads/jm1.csv") ==
          eda["dataset_sha256"] == metadata["dataset"]["sha256"])
    check("Original dataset dimensions", raw.shape == (10885, 22))
    check("Missing rows counted independently", int(numeric.isna().any(axis=1).sum()) == eda["invalid_rows"] == 5)
    check("Raw class counts", {str(int(k)): int(v) for k, v in labels.value_counts().items()} == eda["raw_classes"])
    check("Full duplicates", int(raw.duplicated().sum()) == eda["full_duplicate_rows"] == 1973)
    check("Feature duplicates", int(numeric.duplicated().sum()) == eda["duplicate_feature_vectors"] == 2061)
    corr = numeric.corr(method="spearman")
    pairs = int(np.triu(np.abs(corr.to_numpy()) > .9, k=1).sum())
    check("Spearman pairs", pairs == eda["high_correlation_pairs"] == 53)

    # Independently reconstruct preprocessing instead of calling the training loader.
    valid = np.isfinite(numeric).all(axis=1) & (numeric >= 0).all(axis=1) & labels.notna()
    frame = numeric.loc[valid].assign(defects=labels.loc[valid])
    groups = frame.groupby(feature_names, dropna=False).defects.transform("nunique")
    conflicting_rows = int((groups > 1).sum())
    consistent = frame.loc[groups == 1]
    clean = consistent.drop_duplicates(subset=feature_names)
    check("Sequential cleaning counts", [len(frame), conflicting_rows, len(consistent)-len(clean), len(clean)] ==
          [10880, 889, 1260, 8731])
    train, test = train_test_split(clean, test_size=.2, stratify=clean.defects, random_state=261)
    train_vectors = set(map(tuple, train[feature_names].to_numpy()))
    test_vectors = set(map(tuple, test[feature_names].to_numpy()))
    check("Train and holdout vectors disjoint", not (train_vectors & test_vectors))
    check("Split sizes", [len(train), len(test)] == [6984, 1747])
    # This is our locally reproduced model; never load an untrusted pickle here.
    with (ROOT / "notebooks/experiment-results/jm1-candidate.pkl").open("rb") as stream:
        bundle = pickle.load(stream)
    probability = bundle["model"].predict_proba(test[feature_names].to_numpy(dtype=float))[:, 1]
    predicted = (probability >= bundle["threshold"]).astype(int)
    actual = test.defects.to_numpy(dtype=int)
    parameters = bundle["model"].get_params()
    expected_parameters = {"n_estimators": 220, "max_depth": 18, "min_samples_leaf": 2,
                           "class_weight": "balanced_subsample", "random_state": 261, "n_jobs": 1,
                           "criterion": "gini", "max_features": "sqrt", "bootstrap": True}
    check("Recorded Random Forest matches report configuration", all(
        parameters[k] == v for k, v in expected_parameters.items()), expected_parameters)
    check("Baseline protocol and threshold", bundle["threshold"] == .5 and
          metadata["evaluation"]["feedback_rows"] == 0 and metadata["evaluation"]["seed"] == 261)
    independently_scored = {
        "accuracy": accuracy_score(actual, predicted),
        "precision": precision_score(actual, predicted, zero_division=0),
        "recall": recall_score(actual, predicted, zero_division=0),
        "f1": f1_score(actual, predicted, zero_division=0),
        "roc_auc": roc_auc_score(actual, probability),
        "average_precision": average_precision_score(actual, probability),
    }
    for metric, value in independently_scored.items():
        check("Independent scoring: " + metric, abs(value-metadata["evaluation"][metric]) < 1e-12, value)
        formatted = f"{100*value:.2f}".replace(".", ",") + "%"
        check("PDF reports the scored value: " + metric,
              formatted in report_text.replace(" ", "") and formatted in manuals_text.replace(" ", ""),
              formatted)
    check("Independent confusion matrix", confusion_matrix(actual, predicted).tolist() ==
          metadata["evaluation"]["confusion_matrix"] == [[1249, 115], [271, 112]])
    provenance = json.loads((ROOT / "analysis/outputs/report/provenance.json").read_text())
    check("Charts retain the report color palette", provenance.get("palette") == "blue-orange-green")
    check("All 16 chart artifacts exist", len(provenance["figures"]) == 16 and all(
        (ROOT / "analysis/outputs/report" / (name + suffix)).is_file()
        for name in provenance["figures"] for suffix in [".pdf", ".png"]))
    check("Figures use the recorded baseline", provenance["baseline_sha256"] ==
          sha(ROOT / "notebooks/experiment-results/jm1-candidate.pkl"))
    check("Figure metrics match evaluation", all(abs(provenance["metrics"][k]-v)<1e-12
          for k,v in independently_scored.items()))
    check("Chart legends do not cover data", bool(provenance.get("layout_checks")) and
          all(item["legends_outside_axes"] for item in provenance["layout_checks"]))

    code_cells = [cell for cell in notebook["cells"] if cell["cell_type"] == "code"]
    check("Fresh sequential notebook execution", [c["execution_count"] for c in code_cells] ==
          list(range(1, len(code_cells)+1)), {"code_cells": len(code_cells)})
    check("All code cells have outputs", all(c.get("outputs") for c in code_cells))
    check("No notebook errors", all(o["output_type"] != "error" for c in code_cells for o in c["outputs"]))
    if source_notebook:
        check("Original EDA provenance hash", sha(source_notebook) == notebook["metadata"]["source_eda"]["sha256"])
    check("Manual covers reproduction and screenshots", all(term in manuals_text for term in
          ["reproduce_report_figures.py", "capture_final_report.py", "build_final_materials.py"]))
    compact_manual = manuals_text.replace(" ", "")
    for topic, terms in {
        "environment and dataset": ["Python3.11", "requirements-analysis.txt", "SHA-256", eda["dataset_sha256"]],
        "outputs and model compatibility": ["evaluation.json", "environment.json", "jm1-candidate.pkl", "scikit-learn1.7.2"],
        "Docker analysis and audit": ["Dockerfile.analysis", "IPYTHONDIR", "/submission"],
        "isolated web demo": ["SDP_RUNTIME_DIR", "SDP_MODEL_DIR", "prepare_demo_assets.py", "demo-assets/"],
        "feedback retraining": ["app.managetrain", "--feedback", "retrained.pkl"],
        "submission verification": ["--require-links", "Dataset,Code,Manuals"],
    }.items():
        check("Manual covers " + topic, all(term in compact_manual for term in terms), terms)
    rendered_manual = (submission / "final_project_reproduction_manual.md").read_text()
    check("Manual templates resolved", "{{" not in rendered_manual and config["code_ref"] in rendered_manual)
    page_commands = ["".join(page.extract_text().split()) for page in manuals.pages]
    blocks = re.findall(r"```(?:bash|text)?\n(.*?)\n```", rendered_manual, flags=re.S)
    split_blocks = []
    for index, block in enumerate(blocks, 1):
        lines = ["".join(line.split()) for line in block.splitlines() if line.strip()]
        if not any(all(line in page for line in lines) for page in page_commands):
            split_blocks.append(index)
    check("Manual command blocks remain on one page", bool(blocks) and not split_blocks,
          {"blocks": len(blocks), "split_or_missing": split_blocks})
    outline = submission / "final_project_demo_outline.md"
    check("Video outline matches versioned source", outline.is_file() and
          sha(outline) == sha(ROOT / "docs/final-video-outline.md"))
    pending = []
    for key, label in [("drive_url", "Drive"), ("youtube_url", "YouTube")]:
        if not config[key].strip():
            pending.append("Replace the " + label + " header template with the final URL and rebuild.")
    pending.extend([
        "Verify that Drive contains Dataset, Code and Manuals, and all files open without requesting access.",
        "Verify that the YouTube video is accessible and demonstrates the program's key features.",
    ])
    receipt = {"round": round_name, "checked_at": datetime.now(timezone.utc).isoformat(),
               "passed": all(c["passed"] for c in checks), "checks": checks,
               "document_sha256": {name: sha(submission / name) for name in
                                   ["final_project_report.pdf", "final_project_reproduction_manual.pdf", "final_project_demo_outline.md"]
                                   if (submission / name).is_file()},
               "requirements_sha256": sha(requirements if requirements.exists() else reference),
               "submission_readiness": {"status": "pending_external_verification",
                                        "pending": pending}}
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n")
    print(f"{sum(c['passed'] for c in checks)}/{len(checks)} checks passed; receipt: {output}")
    print("Submission access remains unverified: check Drive contents/permissions and the YouTube demonstration separately.")
    if not all(config[key].strip() for key in ["drive_url", "youtube_url"]):
        print("Final header URLs are still missing; template checks do not mean the submission is ready.")
    for item in checks:
        if not item["passed"]:
            print("FAILED:", item["check"], item["details"])
    return receipt["passed"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--submission", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--round", default="materials")
    parser.add_argument("--source-notebook", type=Path)
    parser.add_argument("--config", type=Path)
    parser.add_argument("--require-links", action="store_true",
                        help="Fail when either final header URL is missing; external access still requires verification.")
    args = parser.parse_args()
    sys.exit(0 if audit(args.submission.resolve(), args.output.resolve(), args.round,
                       args.source_notebook, args.config, args.require_links) else 1)
