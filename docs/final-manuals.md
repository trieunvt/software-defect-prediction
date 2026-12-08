# Hướng dẫn tái lập ModuleScope

Phiên bản: **{{CODE_REF}}**

{{MEMBERS}}

Drive: {{DRIVE_LINK}} | YouTube: {{YOUTUBE_LINK}}

## 1. Source, dataset và environment

Giải nén Code, mở terminal tại root repo, nơi có start.sh và app/. Native dùng Python **3.11** trên Ubuntu/macOS; cần Internet khi cài dependencies.

```bash
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements-analysis.txt
```

Dataset đã có tại `data/downloads/jm1.csv`. Giữ nguyên CSV và kiểm tra SHA-256:

```text
{{DATASET_SHA256}}
```

```bash
sha256sum data/downloads/jm1.csv       # Ubuntu
shasum -a 256 data/downloads/jm1.csv   # macOS
```

Các phiên bản được pin trong requirements; scikit-learn là **1.7.2**.

## 2. Reproduce EDA và baseline

Chạy theo đúng thứ tự:

```bash
.venv/bin/python scripts/reproduce_eda.py
.venv/bin/python scripts/execute_eda_notebook.py
.venv/bin/python scripts/reproduce_results.py
.venv/bin/python scripts/reproduce_report_figures.py
```

Outputs cần kiểm tra:

- **EDA:** analysis/outputs/ có summary.json, CSV và hình; notebooks/jm1_eda.ipynb có outputs, counts 1-9 từ kernel mới.
- **Baseline:** notebooks/experiment-results/ có jm1-candidate.pkl, evaluation.json, confusion_matrix.csv và environment.json.
- **Figures:** 16 hình PDF/PNG ở analysis/outputs/report/.
- **Holdout scores:** holdout_predictions.csv trong cùng folder.

Preprocessing loại 5 dòng invalid, 889 dòng thuộc nhóm conflicting labels và 1.260 duplicates còn lại. Không impute, scale hoặc dùng log1p khi training; log1p chỉ để vẽ. Random Forest dùng 220 trees, max_depth=18, min_samples_leaf=2, class_weight=balanced_subsample và threshold=0,5. Các script không thay active model.

| Giá trị đối chiếu                        |         Kết quả |
| ---------------------------------------- | --------------: |
| Raw / cleaned rows                       |  10.885 / 8.731 |
| Raw duplicates: cả nhãn / chỉ 21 metrics |   1.973 / 2.061 |
| Stratified train / holdout, seed 261     |   6.984 / 1.747 |
| Accuracy / Precision                     | 77,90% / 49,34% |
| Recall / F1                              | 29,24% / 36,72% |
| ROC-AUC / Average Precision              | 71,54% / 42,46% |

Confusion matrix có rows là actual, columns là predicted, theo thứ tự Clean/Defective: `[[1249,115],[271,112]]`. Timestamp và artifact hash có thể đổi giữa các lần train; đối chiếu dataset hash, parameters, split và metrics.

**Docker thay cho native analysis.** Cần Docker Engine/Desktop đang chạy. Chạy từ root repo; giữ cùng terminal để dùng lại hàm `analysis`:

```bash
mkdir -p ../submission
docker build -f Dockerfile.analysis -t modulescope-analysis:local .
analysis() {
  docker run --rm --user "$(id -u):$(id -g)" \
    -v "$PWD:/workspace" \
    -v "$PWD/../submission:/submission" -w /workspace \
    -e IPYTHONDIR=/tmp/report-ipython \
    -e JUPYTER_RUNTIME_DIR=/tmp/report-jupyter \
    modulescope-analysis:local "$@"
}
analysis python scripts/reproduce_eda.py
analysis python scripts/execute_eda_notebook.py
analysis python scripts/reproduce_results.py
analysis python scripts/reproduce_report_figures.py
```

## 3. Build report/manual và audit

Bước này chạy trên host. Cài **Pandoc** và **TeX Live/MacTeX** có pdfLaTeX, latexmk, VnTeX, TikZ, pdfpages. Native dùng .venv ở mục 1:

```bash
.venv/bin/python scripts/build_final_materials.py \
  --output ../submission
.venv/bin/python scripts/audit_final_materials.py \
  --submission ../submission \
  --output reports/final/generated/audit.json
```

Nếu chọn Docker analysis, tạo environment tài liệu trên host bằng Python 3.10 trở lên:

```bash
python3 -m venv .venv-docs
.venv-docs/bin/python -m pip install PyMuPDF==1.28.2
.venv-docs/bin/python scripts/build_final_materials.py \
  --output ../submission
analysis python scripts/audit_final_materials.py \
  --submission /submission --output reports/final/generated/audit.json
```

Output gồm `final_project_report.pdf`, `final_project_reproduction_manual.pdf`, `final_project_reproduction_manual.md` và `final_project_demo_outline.md`. Ảnh UI đã có trong source. Audit phải exit 0; JSON ghi từng check và các việc còn chờ xác minh bên ngoài.

Hai URL đã có trong `reports/final/submission-config.json`. Nếu cần đổi, cập nhật rồi build lại; thêm `--require-links` vào lệnh audit để kiểm tra. Hai link nằm ở header sau bìa. Drive phải có **Dataset, Code, Manuals**; cập nhật manual mới nhất, mở thử các file và video bằng cửa sổ riêng tư. Audit local không xác nhận được quyền Drive hoặc nội dung YouTube.

## 4. Chạy web và kiểm tra các chức năng

Native launcher hỗ trợ Python 3.10-3.13; ưu tiên cùng .venv Python 3.11 ở mục 1. Giữ terminal đã làm mục 1-3 làm terminal B, bao gồm hàm analysis nếu dùng Docker. Mở terminal A mới tại root repo để chạy workspace demo riêng:

```bash
DEMO_WORKSPACE="$(mktemp -d)"
SDP_RUNTIME_DIR="$DEMO_WORKSPACE/runtime" \
SDP_MODEL_DIR="$DEMO_WORKSPACE/models" ./start.sh --demo
```

Mở <http://127.0.0.1:8000>, dừng bằng Ctrl+C. Nếu cổng bận, thêm `--port 8001`. Chạy lại cùng workspace giữ accounts và dữ liệu; workspace mới có credentials sau:

| Role           | Email                       | Password                   |
| -------------- | --------------------------- | -------------------------- |
| User           | user@modulescope.local      | ModuleScope-user-2026      |
| Data Scientist | scientist@modulescope.local | ModuleScope-scientist-2026 |
| Admin          | admin@modulescope.local     | ModuleScope-admin-2026     |

Ở terminal B đã dùng mục 1-3, từ root repo:

```bash
.venv/bin/python scripts/prepare_demo_assets.py
```

Với Docker, thay .venv/bin/python bằng analysis python cho bước tạo assets. Bốn file trong **demo-assets/** gồm modules-valid.csv, modules-invalid.csv, candidate.pkl và invalid.pkl. Candidate có 180 trees, chỉ để demo model lifecycle; baseline báo cáo có 220 trees.

| Role / bước                             | Kết quả cần thấy                                                                                                                           |
| --------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------ |
| User: chọn ví dụ JM1, chạy prediction   | Nhãn, score, threshold, version và local explanation                                                                                       |
| User: preview invalid CSV rồi valid CSV | Thiếu loc ở row 3 chặn Run; file đúng có 32 valid, 0 invalid. Xác nhận Run, download CSV và mở My history                                  |
| User: review 5 records cùng kỳ/version  | Correct nếu prediction khớp observed label trong tên ví dụ JM1; Incorrect nếu khác. Save feedback; nhãn demo không phải evaluation độc lập |
| Data Scientist: Performance             | Chọn đúng version/ngày UTC, đổi Week/Month. F1 chart cần 5 reviews/kỳ; PSI cần 30 inputs. Một kỳ chỉ có một điểm                           |
| Data Scientist: Model                   | Ghi A. invalid.pkl bị rejected, A giữ nguyên. candidate.pkl validated vẫn giữ A; Activate chuyển B; Restore đưa về A                       |
| Data Scientist / Admin                  | Export feedback/full history; tạo tài khoản phụ, Edit role, Lock/Unlock và xem System log                                                  |

**Retraining từ feedback.** Data Scientist tải `feedbacks.csv` tại Dataset & feedback, lưu thành `notebooks/experiment-results/feedbacks.csv`, rồi chạy:

```bash
.venv/bin/python -m app.manage train \
  --feedback notebooks/experiment-results/feedbacks.csv \
  --output notebooks/experiment-results/retrained.pkl
```

Hoặc dùng `analysis python -m app.manage train` với cùng arguments. CLI in evaluation mới, xuất bundle và không activate. Upload `retrained.pkl`, kiểm tra validation rồi Activate trên web. Metrics của lần retrain không dùng thay bảng baseline ở mục 2.

## 5. Kiểm tra thêm và xử lý lỗi

```bash
.venv/bin/python -m pytest -q
node --check static/app.js
bash -n start.sh
```

Docker có thể chạy tests bằng `analysis python -m pytest -q`. Suite hiện có 70 tests và dùng dữ liệu tạm.

Chụp UI là bước tùy chọn. Dùng assets và URL của server demo ở mục 4; ví dụ port 8000:

```bash
.venv/bin/python -m pip install -r requirements-browser.txt
.venv/bin/python -m playwright install chromium
.venv/bin/python scripts/capture_final_report.py --url http://127.0.0.1:8000
```

Script tạo records/feedback, đổi model và lưu ảnh vào `reports/final/assets/ui`. Build lại PDF nếu dùng ảnh mới. Dàn ý quay video nằm ở `final_project_demo_outline.md`.

Nếu hash/metrics khác hoặc không load model, kiểm tra CSV, seed, environment.json và scikit-learn 1.7.2. Login sai: dùng workspace demo mới. F1/PSI trống: kiểm tra version, ngày UTC và đủ 5 reviews/30 inputs. PDF thiếu hình/font: chạy đủ mục 2, kiểm tra Pandoc, latexmk, VnTeX và TikZ.
