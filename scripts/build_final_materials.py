"""Build only the final report and reproduction manual."""
import argparse
import csv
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
    for member, suffix in zip(config["members"], ["One", "Two"]):
        information.append(r"\newcommand{\CoverEmail" + suffix + "}{" + escape(member["email"]) + "}")
        information.append(r"\newcommand{\CoverZalo" + suffix + "}{" + escape(member["zalo"]) + "}")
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
    values["FullStatsRows"] = "\n".join(
        r"\Code{" + escape(name) + "} & " +
        integer(float(row["count"])) + " & " +
        " & ".join(decimal(row[key]) for key in ["mean", "50%", "std", "max", "skew"]) + r"\\"
        for name, row in stats.items())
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

    manuals = output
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
    manual_md = manuals / "Reproduction_Manual.md"
    manual_md.write_text(content)
    body = generated / "manual-body.tex"
    subprocess.run(["pandoc", "--from=markdown", "--to=latex", "--no-highlight",
                    "--shift-heading-level-by=-1", "-o", str(body)],
                   input=content.split("\n", 1)[1], text=True, check=True)
    body.write_text(body.read_text().replace(r"\section{11. Xử lý lỗi thường gặp}",
                                             r"\clearpage\section{11. Xử lý lỗi thường gặp}"))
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
\setcounter{tocdepth}{2}
\pagestyle{fancy}
\fancyhf{}\fancyhead[L]{ModuleScope}\fancyhead[R]{Manuals tái lập}\fancyfoot[C]{\thepage}
\begin{document}
\begin{titlepage}
\centering
\vspace*{3cm}
{\Large ModuleScope\par}
\vspace{1.2cm}
{\Huge\bfseries Hướng dẫn tái lập\par}
\vspace{.6cm}
{\large Dữ liệu, mô hình, giao diện và báo cáo\par}
\vspace{1.3cm}
\begin{minipage}{.78\linewidth}
Tài liệu đi kèm báo cáo tổng kết dự án Software Defect Prediction.
Các lệnh và kết quả mong đợi được trình bày theo thứ tự thực hiện.
Dùng môi trường demo riêng khi cần chụp giao diện hoặc kiểm tra model.
\end{minipage}
\vfill
Tháng 12 năm 2026
\end{titlepage}
\tableofcontents\clearpage
\input{manual-body.tex}
\end{document}
"""
    (generated / "manual.tex").write_text(manual_tex)
    latex(generated / "manual.tex")
    shutil.copy2(generated / "manual.pdf", manuals / "Reproduction_Manual.pdf")

    print("Built:", output / "Final_Report.pdf", "and", manuals / "Reproduction_Manual.pdf")
    print("Only report and manual files were written; submission materials are prepared separately.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT.parent / "final-project-submission")
    parser.add_argument("--config", type=Path, default=REPORT / "submission-config.json")
    args = parser.parse_args()
    build(args.output.resolve(), args.config.resolve())
