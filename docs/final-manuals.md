# Manuals tái lập kết quả ModuleScope

**Tài liệu và mã nguồn:** {{DRIVE_LINK}}  
**Video demo:** {{YOUTUBE_LINK}}

{{MEMBERS}}

## 1. Bộ tài liệu và điều kiện chạy

Bản code dùng cho bộ nộp: **{{CODE_REF}}**. Dataset đầu vào là `data/downloads/jm1.csv`. SHA-256:

```
{{DATASET_SHA256}}
```

Dùng Python 3.11 để tái lập môi trường đã cố định. Ubuntu cần Python/venv; macOS có thể dùng Python 3.11 từ Homebrew hoặc python.org. Cần internet cho lần cài dependency đầu tiên. Docker là lựa chọn thay thế cho phần phân tích và huấn luyện.

Để tạo PDF, máy cần Pandoc và TeX Live/MacTeX với pdfLaTeX, latexmk, VnTeX, TikZ và các gói bảng/ảnh thông dụng. Các lệnh dưới đây chạy từ thư mục gốc code.

Node.js chỉ cần cho lệnh kiểm tra cú pháp JavaScript; ứng dụng không dùng Node để phục vụ web.

## 2. Tạo môi trường phân tích

```bash
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements-analysis.txt
```

File này dùng constraints của `requirements-reproduction.txt` và các package phân tích đã chỉ định. Nếu muốn JupyterLab:

```bash
.venv/bin/python -m pip install -r requirements-notebook.txt
```

Kiểm tra scikit-learn là **1.7.2**. Không dùng model pickle được train từ phiên bản khác để thay cho baseline.

## 3. Tái lập EDA

```bash
.venv/bin/python scripts/reproduce_eda.py
.venv/bin/python scripts/execute_eda_notebook.py
```

Lệnh đầu xuất CSV, JSON và hình vào `analysis/outputs/`. Lệnh sau restart kernel, chạy notebook `notebooks/jm1_eda.ipynb` từ cell đầu và lưu đủ outputs.

Các kết quả cần đối chiếu:

| Đại lượng | Kết quả |
|---|---:|
| Dòng/cột gốc | 10.885 / 22 |
| Metrics / target | 21 / 1 |
| Dòng có giá trị thiếu | 5 |
| Dòng lặp cả nhãn | 1.973 |
| Dòng lặp theo 21 metrics | 2.061 |
| Nhóm vector có cả hai nhãn | 88 |
| Cặp metrics có trị tuyệt đối Spearman trên 0,9 | 53 |
| Clean / Defective trước làm sạch | 8.779 / 2.106 |

Mỗi cột trong năm cột chứa `?` có 5 giá trị thiếu, nhưng chỉ có 5 dòng bị ảnh hưởng. Số nhóm mâu thuẫn khác số dòng trong nhóm. Log1p chỉ phục vụ hình EDA; model nhận dữ liệu gốc.

## 4. Tái lập huấn luyện và metrics

```bash
.venv/bin/python scripts/reproduce_results.py
```

Lệnh dùng Random Forest 220 cây, depth 18, leaf tối thiểu 2, balanced_subsample, seed 261, threshold 0,5. Không tự kích hoạt model.

Kết quả tại `notebooks/experiment-results/`:

| File | Nội dung |
|---|---|
| `evaluation.json` | Dataset hash, số dòng làm sạch, split, seed và metrics |
| `confusion_matrix.csv` | Ma trận nhầm lẫn |
| `environment.json` | Python, package versions và tham số |
| `jm1-candidate.pkl` | Bundle để upload qua UI |

Đối chiếu tập đã làm sạch 8.731 dòng, train 6.984 và holdout 1.747. Kết quả kỳ vọng:

| Metric | Giá trị |
|---|---:|
| Accuracy | 77,90% |
| Precision | 49,34% |
| Recall | 29,24% |
| F1 | 36,72% |
| ROC-AUC | 71,54% |
| Average Precision | 42,46% |

Confusion matrix theo thứ tự Clean/Defective là `[[1249,115],[271,112]]`. Baseline luôn đoán Clean có accuracy 78,08%; không dùng accuracy đơn lẻ để kết luận chất lượng.

Có thể mở `notebooks/jm1_training.ipynb` để xem cùng quy trình có giải thích. Protocol của model triển khai là **80/20, seed 261**. Phần thí nghiệm 70/15/15 trong notebook cung cấp ban đầu không được dùng làm kết quả của model này.

## 5. Phương án Docker cho phân tích

```bash
docker build -f Dockerfile.analysis \
  -t modulescope-analysis:local .
docker run --rm --user "$(id -u):$(id -g)" \
  -v "$PWD:/workspace" -w /workspace \
  -e MPLCONFIGDIR=/tmp/modulescope-matplotlib \
  -e IPYTHONDIR=/tmp/modulescope-ipython \
  -e JUPYTER_RUNTIME_DIR=/tmp/modulescope-jupyter \
  modulescope-analysis:local sh -c \
  'python scripts/reproduce_eda.py &&
   python scripts/execute_eda_notebook.py &&
   python scripts/reproduce_results.py'
```

Thư mục source được mount để nhận outputs và notebook đã chạy. Không có dữ liệu runtime hoặc model đang hoạt động nào bị thay bởi ba lệnh trên.

## 6. Khởi động ứng dụng

Native, trên workspace mới:

```bash
./start.sh --demo
```

Mở `http://127.0.0.1:8000`. Nếu cổng đang được dùng, chọn `./start.sh --demo --port 8001`. Dừng bằng Ctrl+C. `--demo` chỉ tạo tài khoản khi workspace chưa có tài khoản.

| Vai trò | Email | Password demo |
|---|---|---|
| User | user@modulescope.local | ModuleScope-user-2026 |
| Data Scientist | scientist@modulescope.local | ModuleScope-scientist-2026 |
| Admin | admin@modulescope.local | ModuleScope-admin-2026 |

Docker, trên workspace mới:

```bash
docker compose build
docker compose run --rm -T web python -m app.manage init --demo
docker compose up -d --wait
docker compose ps
```

Readiness trả 503 trước setup và 200 sau khi có account/model. Chạy một worker. Docker lưu state trong named volume; không xóa volume nếu muốn giữ dữ liệu. Với workspace đã có, bỏ qua lệnh init. Khi chuyển folder, giữ tên Compose project qua cấu hình local `COMPOSE_PROJECT_NAME` để tiếp tục dùng đúng volume.

## 7. Chuẩn bị và demo bốn luồng chính

Tạo các file upload:

```bash
.venv/bin/python scripts/prepare_demo_assets.py
```

Trong `demo-assets/` có CSV đúng, CSV thiếu `loc` dòng 3, `candidate.pkl` hợp lệ và `invalid.pkl` cố ý lỗi.

### User: CSV, giải thích và feedback

1. Mở New prediction, chọn Assess multiple modules from CSV.
2. Upload `modules-invalid.csv`, Preview CSV; kiểm tra dòng 3 báo lỗi và Run bị chặn.
3. Upload `modules-valid.csv`, Preview; kiểm tra 32 valid, 0 invalid.
4. Xác nhận và Run 32 predictions; tải kết quả, mở My history.
5. Chọn Open, xem Which metrics changed this estimate? và version của bản ghi.
6. Với ví dụ JM1, đối chiếu nhãn observed trong tên: khớp dự đoán thì Correct, khác thì Incorrect; Save feedback.
7. Lưu ít nhất 5 feedback cùng version và cùng kỳ trước bước Performance.

### Data Scientist: monitoring và model

1. Mở Performance, chọn đúng version của batch, để trống From/To ở lần đầu.
2. Chọn Week hoặc Month, Refresh report; xem reviewed count, coverage và F1. Biểu đồ F1 cần ít nhất 5 review trong kỳ; bảng vẫn hiện chỉ số của kỳ ít mẫu kèm nhãn Small sample.
3. Input distribution changes cần ít nhất 30 đầu vào; đổi metric để xem hai phân bố và PSI.
4. Mở Model, xem Feature importance rồi ghi active version A.
5. Upload `invalid.pkl`; kiểm tra rejected và A không đổi.
6. Upload `candidate.pkl`; kiểm tra validated nhưng active vẫn là A.
7. Activate candidate, xác nhận để chuyển sang B.
8. Trong Archived versions, Restore A, xác nhận active trở về A.
9. Dataset & feedback cho phép xuất feedbacks.csv và history.csv.

Chỉ dùng pickle từ nguồn tin cậy. Kiểm định thành công chưa chứng minh model mới tốt hơn. Một kỳ dữ liệu tạo một điểm timeline; không tạo lịch sử giả để có nhiều điểm.

### Admin

Mở Accounts để tạo tài khoản, sửa vai trò, Lock/Unlock. Mở System log để kiểm tra các sự kiện. My account có đổi mật khẩu cho cả ba vai trò.

## 8. Kiểm thử tự động

```bash
.venv/bin/python -m pytest -q
node --check static/app.js
bash -n start.sh
```

Suite hiện có 70 trường hợp. Test dùng thư mục tạm. Muốn chạy trên Docker với bản source sạch:

```bash
docker build -t modulescope:local .
docker run --rm --network none \
  -v "$PWD:/workspace:ro" -w /workspace \
  -e SDP_RUNTIME_DIR=/tmp/test/runtime \
  -e SDP_MODEL_DIR=/tmp/test/models \
  modulescope:local python -B -m pytest -q -p no:cacheprovider
```

Browser checks cần một instance demo riêng vì có ghi dự đoán, feedback, account và model:

```bash
.venv/bin/python -m pip install -r requirements-browser.txt
.venv/bin/python -m playwright install chromium
.venv/bin/python scripts/check_review_ui.py \
  --url http://127.0.0.1:8012
```

Khởi tạo instance ở cổng 8012 bằng hai thư mục riêng, rồi giữ terminal chạy server trong lúc mở terminal khác để chạy browser checks:

```bash
SDP_RUNTIME_DIR="$PWD/analysis/outputs/ui-runtime" \
SDP_MODEL_DIR="$PWD/analysis/outputs/ui-models" \
  .venv/bin/python -m app.manage init --demo
SDP_RUNTIME_DIR="$PWD/analysis/outputs/ui-runtime" \
SDP_MODEL_DIR="$PWD/analysis/outputs/ui-models" \
  .venv/bin/python -m uvicorn app.main:app \
  --host 127.0.0.1 --port 8012 --workers 1
```

Không chỉ đổi port mà dùng chung dữ liệu với server đang chạy.

## 9. Tạo lại báo cáo và manuals

Sau khi có outputs EDA và baseline:

```bash
python3 scripts/build_final_materials.py \
  --output ../final-project-submission
```

Lệnh cần Pandoc và latexmk. Báo cáo PDF được đặt ở thư mục gốc bộ nộp.
Thư mục Manuals chứa PDF và Markdown hướng dẫn. Dataset có checksum; EDA có các bảng và hình.
Nguồn LaTeX nằm trong `reports/final/`.

Để thêm hai liên kết sau khi quay/upload, sửa đúng hai trường `drive_url` và `youtube_url` trong `reports/final/submission-config.json`, rồi chạy lại lệnh build. Hai tài liệu PDF và manuals Markdown được cập nhật cùng một cấu hình. Không cần train lại nếu dữ liệu và outputs không đổi.

## 10. Nén code và hoàn tất nộp

Tạo code zip từ tag đã chốt để loại file private, runtime, môi trường Python, archive local và video:

```bash
git archive --format=zip \
  --prefix=software-defect-prediction/ \
  --output=../final-project-submission/Code/software-defect-prediction.zip \
  {{CODE_REF}}
```

Đưa Dataset, Code và Manuals lên Drive và kiểm tra quyền tải bằng cửa sổ riêng tư. Upload video lên YouTube, điền hai URL rồi build lại tài liệu. Thay manuals trên Drive bằng bản vừa build. Trước khi nộp, mở hai link từ PDF cuối để kiểm tra quyền truy cập và thông tin liên hệ.

Các lỗi thường gặp: sai cwd làm mất đường dẫn dataset; chưa cài Python 3.11/venv; mở CSV thiếu header; chọn sai model version; thiếu 5 review hoặc 30 đầu vào; thiếu VnTeX khi build PDF. Đối chiếu thông báo gần thao tác và các file JSON/CSV đã xuất trước khi thay đổi tham số.
