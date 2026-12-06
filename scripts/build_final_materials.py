"""Build the final report, manuals and reproducible submission materials."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "reports" / "final"


def escape(text):
    replacements = {"\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$",
                    "#": r"\#", "_": r"\_", "{": r"\{", "}": r"\}",
                    "~": r"\textasciitilde{}", "^": r"\textasciicircum{}"}
    return "".join(replacements.get(c, c) for c in str(text))


def integer(value):
    return f"{int(value):,}".replace(",", r"\,")


def decimal(value, digits=2):
    return f"{float(value):.{digits}f}".replace(".", ",")


def percentage(value):
    return decimal(100 * value) + r"\%"


def generate(config, eda, metadata):
    generated = REPORT / "generated"
    generated.mkdir(parents=True, exist_ok=True)
    information = []
    for field, macro, marker in [
        ("drive_url", "DriveDisplay", "LINK_DRIVE"),
        ("youtube_url", "YouTubeDisplay", "LINK_YOUTUBE"),
    ]:
        value = config.get(field, "").strip()
        if value:
            parsed = urlparse(value)
            if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                raise ValueError(f"{field} must be an HTTP(S) URL")
            display = r"\href{" + escape(value) + "}{" + ("Dataset / Code / Manuals" if field == "drive_url" else "Video demo") + "}"
        else:
            display = r"\textcolor{Brand}{\texttt{[" + escape(marker) + "]}}"
        information.append(r"\newcommand{\%s}{%s}" % (macro, display))
    rows = []
    for member in config["members"]:
        rows.extend([
            escape(member["name"]) + " & " + escape(member["student_id"]) + r"\\",
            r"\multicolumn{2}{l}{\small Email: \href{mailto:" + escape(member["email"]) +
            "}{" + escape(member["email"]) + r"}}\\",
            r"\multicolumn{2}{l}{\small Điện thoại / Zalo: " + escape(member["phone"]) + r"}\\[5pt]",
        ])
    information.append(r"\newcommand{\StudentRows}{" + "\n".join(rows) + "}")
    (generated / "information.tex").write_text("\n".join(information) + "\n")

    ev = metadata["evaluation"]
    profile = metadata["dataset"]
    if metadata["dataset"]["sha256"] != eda["dataset_sha256"]:
        raise ValueError("EDA and training must use the same dataset")
    tn, fp, fn, tp = [*ev["confusion_matrix"][0], *ev["confusion_matrix"][1]]
    values = {
        "RawRows": integer(eda["raw_rows"]), "CleanRows": integer(profile["training_pool_rows"]),
        "TrainRows": integer(ev["train_rows"]), "TestRows": integer(ev["test_rows"]),
        "RawClean": integer(eda["raw_classes"]["0"]), "RawDefective": integer(eda["raw_classes"]["1"]),
        "CleanClean": integer(profile["class_distribution"]["clean"]),
        "CleanDefective": integer(profile["class_distribution"]["defective"]),
        "FullDuplicates": integer(eda["full_duplicate_rows"]),
        "FeatureDuplicates": integer(eda["duplicate_feature_vectors"]),
        "ConflictGroups": integer(eda["conflicting_feature_groups"]),
        "CorrelatedPairs": integer(eda["high_correlation_pairs"]),
        "RawDefectFraction": percentage(eda["defect_fraction"]),
        "CleanDefectFraction": percentage(profile["class_distribution"]["defective"] / profile["training_pool_rows"]),
        "Accuracy": percentage(ev["accuracy"]), "Precision": percentage(ev["precision"]),
        "Recall": percentage(ev["recall"]), "FOne": percentage(ev["f1"]),
        "ROCAUC": percentage(ev["roc_auc"]), "AP": percentage(ev["average_precision"]),
        "MajorityAccuracy": percentage(ev["majority_baseline_accuracy"]),
        "HoldoutDefectFraction": percentage((tp + fn) / ev["count"]),
        "TN": integer(tn), "FP": integer(fp), "FN": integer(fn), "TP": integer(tp),
        "DefectSupport": integer(tp + fn),
    }
    medians = []
    for name in ["loc", "v(g)", "n", "v", "l", "e"]:
        entry = eda["class_medians"][name]
        medians.append(r"\Code{" + escape(name) + "} & " +
                       decimal(entry["0"]) + " & " + decimal(entry["1"]) + r"\\")
    values["MedianRows"] = "\n".join(medians)
    stats = {row[""]: row for row in csv.DictReader(
        (ROOT / "analysis/outputs/descriptive_statistics.csv").open())}
    lines = []
    for name in ["loc", "v(g)", "n", "e"]:
        row = stats[name]
        lines.append(r"\Code{" + escape(name) + "} & " +
                     " & ".join(decimal(row[key]) for key in ["mean", "50%", "max", "skew"]) + r"\\")
    values["DescriptiveRows"] = "\n".join(lines)
    (generated / "results.tex").write_text(
        "\n".join(r"\newcommand{\%s}{%s}" % (k, v) for k, v in values.items()) + "\n")
    return generated


def latex(source):
    command = ["latexmk", "-pdf", "-interaction=nonstopmode", "-halt-on-error", source.name]
    result = subprocess.run(command, cwd=source.parent, capture_output=True, text=True, errors="replace")
    (source.parent / (source.stem + "-build.log")).write_text(result.stdout + result.stderr)
    if result.returncode:
        raise RuntimeError(f"LaTeX failed: {source}. See its build log.")


def build(output, config_path):
    for name in ["latexmk", "pandoc"]:
        if shutil.which(name) is None:
            raise RuntimeError(f"Install {name} before building the submission")
    config = json.loads(config_path.read_text())
    eda = json.loads((ROOT / "analysis/outputs/summary.json").read_text())
    metadata = json.loads((ROOT / "notebooks/experiment-results/evaluation.json").read_text())
    generated = generate(config, eda, metadata)
    latex(REPORT / "main.tex")
    output.mkdir(parents=True, exist_ok=True)
    shutil.copy2(REPORT / "main.pdf", output / "Final_Report.pdf")

    manuals = output / "Manuals"
    manuals.mkdir(exist_ok=True)
    content = (ROOT / "docs/final-manuals.md").read_text()
    members = []
    for member in config["members"]:
        members.append(
            "**" + member["name"] + "** - MSSV " + member["student_id"] + ".  \n"
            "Email: <" + member["email"] + ">  \n"
            "Điện thoại / Zalo: " + member["phone"] + ".")
    content = content.replace("{{MEMBERS}}", "\n\n".join(members))
    for field, marker, label in [
        ("drive_url", "{{DRIVE_LINK}}", "Dataset / Code / Manuals"),
        ("youtube_url", "{{YOUTUBE_LINK}}", "Video demo"),
    ]:
        value = config.get(field, "").strip()
        content = content.replace(marker, f"[{label}]({value})" if value else
                                  ("[LINK_DRIVE]" if field == "drive_url" else "[LINK_YOUTUBE]"))
    content = content.replace("{{DATASET_SHA256}}", eda["dataset_sha256"])
    content = content.replace("{{CODE_REF}}", config["code_ref"])
    manual_md = manuals / "manuals.md"
    manual_md.write_text(content)
    body = generated / "manual-body.tex"
    subprocess.run(["pandoc", "--from=markdown", "--to=latex", "--no-highlight",
                    "--shift-heading-level-by=-1", "-o", str(body)],
                   input=content.split("\n", 1)[1], text=True, check=True)
    manual_tex = r"""\documentclass[11pt,a4paper]{article}
\usepackage[T5]{fontenc}
\usepackage[utf8]{inputenc}
\usepackage[vietnamese]{babel}
\usepackage[a4paper,margin=2.3cm,headheight=15pt]{geometry}
\usepackage{amsmath,graphicx,array,tabularx,longtable,booktabs,calc,xcolor,fancyvrb,fancyhdr}
\usepackage[unicode]{hyperref}
\definecolor{Brand}{HTML}{255776}
\hypersetup{colorlinks=true,urlcolor=Brand,linkcolor=Brand,pdftitle={Manuals tái lập ModuleScope},pdfauthor={Nguyen Tran Phuoc; Nguyen Vo Thai Trieu}}
\providecommand{\tightlist}{\setlength{\itemsep}{0pt}\setlength{\parskip}{0pt}}
\providecommand{\passthrough}[1]{#1}
\RecustomVerbatimEnvironment{verbatim}{Verbatim}{fontsize=\footnotesize}
\setlength{\parindent}{0pt}
\setlength{\parskip}{.35em}
\setcounter{secnumdepth}{0}
\pagestyle{fancy}
\fancyhf{}\fancyhead[L]{ModuleScope}\fancyhead[R]{Manuals tái lập}\fancyfoot[C]{\thepage}
\begin{document}
\begin{center}{\LARGE\bfseries Manuals tái lập kết quả}\\[6pt]Tháng 12 năm 2026\end{center}
\input{manual-body.tex}
\end{document}
"""
    (generated / "manual.tex").write_text(manual_tex)
    latex(generated / "manual.tex")
    shutil.copy2(generated / "manual.pdf", manuals / "manuals.pdf")

    dataset = output / "Dataset"
    dataset.mkdir(exist_ok=True)
    for name in ["jm1.csv", "about JM1 Dataset.txt"]:
        shutil.copy2(ROOT / "data/downloads" / name, dataset / name)
    sums = []
    for path in sorted(dataset.iterdir()):
        if path.name == "SHA256SUMS" or not path.is_file():
            continue
        sums.append(hashlib.sha256(path.read_bytes()).hexdigest() + "  " + path.name)
    (dataset / "SHA256SUMS").write_text("\n".join(sums) + "\n")
    for dirname, source, names in [
        ("Results", ROOT / "notebooks/experiment-results",
         ["evaluation.json", "confusion_matrix.csv", "environment.json"]),
        ("EDA", ROOT / "analysis/outputs",
         ["summary.json", "descriptive_statistics.csv", "statistics_by_class.csv",
          "spearman_correlations.csv", "high_correlation_pairs.csv", "missing_values.csv", "environment.json"]),
    ]:
        target = output / dirname
        target.mkdir(exist_ok=True)
        for name in names:
            shutil.copy2(source / name, target / name)
    shutil.copytree(ROOT / "analysis/outputs/figures", output / "EDA/figures", dirs_exist_ok=True)
    models = output / "Models"
    models.mkdir(exist_ok=True)
    shutil.copy2(ROOT / "notebooks/experiment-results/jm1-candidate.pkl", models / "baseline.pkl")
    code = output / "Code"
    code.mkdir(exist_ok=True)
    (code / "README.md").write_text(
        "# Code archive\n\nCreate the ZIP from the release tag using the command in Manuals/manuals.md. "
        "The source archive should contain a software-defect-prediction/ directory. "
        "Do not zip the raw working directory: it also contains local accounts, models, videos and archives.\n")
    (output / "README.md").write_text(
        "# Bộ nộp cuối ModuleScope\n\n"
        "- Final_Report.pdf: báo cáo đầy đủ kèm EDA.\n"
        "- Dataset/: CSV gốc, ghi chú và checksum.\n"
        "- Code/: đặt ZIP source từ tag " + config["code_ref"] + " vào đây.\n"
        "- Manuals/: PDF và Markdown hướng dẫn tái lập.\n"
        "- EDA/: bảng số liệu và hình đã tái tạo.\n"
        "- Results/: metrics, confusion matrix và môi trường thực nghiệm.\n"
        "- Models/baseline.pkl: model baseline đã train, dùng với scikit-learn 1.7.2.\n\n"
        "Hai link nằm trong reports/final/submission-config.json của source repo. "
        "Điền drive_url và youtube_url rồi chạy lại scripts/build_final_materials.py. "
        "Thông tin thành viên đã được điền; điện thoại và Zalo dùng cùng số đã cung cấp.\n")
    audit_dir = output / "Audits"
    audit_dir.mkdir(exist_ok=True)
    shutil.copy2(ROOT / "docs/final-verification.md", audit_dir / "README.md")
    files = {}
    for path in output.rglob("*"):
        if path.is_file() and path.name != "checksums.json" and "Audits" not in path.parts:
            files[str(path.relative_to(output))] = {
                "bytes": path.stat().st_size, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
    (output / "checksums.json").write_text(json.dumps(files, indent=2, ensure_ascii=False) + "\n")
    print("Built:", output / "Final_Report.pdf", "and", manuals / "manuals.pdf")
    print("Packaged dataset, EDA, baseline results and model. Code ZIP is supplied by the user.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT.parent / "final-project-submission")
    parser.add_argument("--config", type=Path, default=REPORT / "submission-config.json")
    args = parser.parse_args()
    build(args.output.resolve(), args.config.resolve())
