# Hướng dẫn tái lập ModuleScope

Phiên bản: **{{CODE_REF}}**

{{MEMBERS}}

Drive: {{DRIVE_LINK}}

YouTube: {{YOUTUBE_LINK}}

## 1. Chuẩn bị

Chạy các lệnh từ thư mục gốc repo. Dùng Python 3.11 trên Ubuntu hoặc macOS:

```bash
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements-analysis.txt
```

Dataset có sẵn ở `data/downloads/jm1.csv`. SHA-256:

```text
{{DATASET_SHA256}}
```

Kiểm tra bằng `sha256sum` trên Ubuntu hoặc `shasum -a 256` trên macOS. Không sửa file CSV gốc. Môi trường phân tích dùng scikit-learn **1.7.2**; các phiên bản được cố định trong requirements.

Để xuất PDF, cài Pandoc và TeX Live/MacTeX có pdfLaTeX, latexmk, VnTeX, TikZ và pdfpages. PyMuPDF được cài cùng requirements để dàn lại thông tin sinh viên trên trang bìa.

## 2. Chạy EDA, training và vẽ biểu đồ

```bash
.venv/bin/python scripts/reproduce_eda.py
.venv/bin/python scripts/execute_eda_notebook.py
.venv/bin/python scripts/reproduce_results.py
.venv/bin/python scripts/reproduce_report_figures.py
```

| Kết quả | Vị trí |
|---|---|
| Bảng, JSON và hình EDA | analysis/outputs/ |
| Notebook chạy lại từ kernel mới, counts 1-9 | notebooks/jm1_eda.ipynb |
| Model, metrics và môi trường train | notebooks/experiment-results/ |
| Biểu đồ vector và score holdout | analysis/outputs/report/ |

Các lệnh này không thay model đang phục vụ hoặc dữ liệu người dùng. Script vẽ chấm lại model và đối chiếu metrics trước khi xuất hình.

Số liệu cần khớp:

| Đại lượng | Giá trị |
|---|---:|
| Dòng gốc / dòng có missing | 10.885 / 5 |
| Dòng lặp cả nhãn / theo 21 metrics | 1.973 / 2.061 |
| Nhóm nhãn mâu thuẫn / dòng bị loại trong nhóm | 88 / 889 |
| Tập đã làm sạch | 8.731 |
| Train / holdout, seed 261 | 6.984 / 1.747 |
| Accuracy / Precision | 77,90% / 49,34% |
| Recall / F1 | 29,24% / 36,72% |
| ROC-AUC / Average Precision | 71,54% / 42,46% |

Confusion matrix theo thứ tự Clean/Defective là `[[1249,115],[271,112]]`. Random Forest dùng n_estimators=220, max_depth=18, min_samples_leaf=2 và decision threshold 0,5. Log1p chỉ để vẽ. Timestamp train có thể khác giữa hai lần chạy.

Nếu không có Python 3.11, dùng Docker thay cho bốn lệnh trên:

```bash
docker build -f Dockerfile.analysis -t modulescope-analysis:local .
docker run --rm --user "$(id -u):$(id -g)" \
  -v "$PWD:/workspace" -w /workspace \
  -e IPYTHONDIR=/tmp/report-ipython \
  -e JUPYTER_RUNTIME_DIR=/tmp/report-jupyter \
  modulescope-analysis:local sh -ec \
  'python scripts/reproduce_eda.py
   python scripts/execute_eda_notebook.py
   python scripts/reproduce_results.py
   python scripts/reproduce_report_figures.py'
```

Docker ghi outputs vào source đã mount. Bước tạo PDF ở mục 3 vẫn chạy trên host có TeX.

## 3. Xuất báo cáo và điền hai link

Sau khi hoàn thành mục 2:

```bash
.venv/bin/python scripts/build_final_materials.py \
  --output ../final-project-submission
```

Lệnh tạo ba file:

- `Final_Report.pdf`: báo cáo.
- `Reproduction_Manual.pdf`: hướng dẫn dạng PDF.
- `Reproduction_Manual.md`: hướng dẫn dạng Markdown.

Ảnh UI đã có trong source nên không cần chụp lại để build.

Nếu dùng Docker để phân tích và chưa có .venv, tạo môi trường tài liệu bằng Python 3.10 trở lên:

```bash
python3 -m venv .venv-docs
.venv-docs/bin/python -m pip install PyMuPDF==1.28.2
.venv-docs/bin/python scripts/build_final_materials.py \
  --output ../final-project-submission
```

Sửa `drive_url` và `youtube_url` trong `reports/final/submission-config.json` rồi chạy lại lệnh build. Để chuỗi rỗng nếu chưa có URL. Hai link nằm trong header các trang sau bìa; email/Zalo lấy từ cùng file cấu hình. Bố cục bìa gốc được giữ, khối sinh viên được dàn nhiều dòng ở cỡ chữ 12.

Drive phải có Dataset, Code và Manuals. Mở link bằng cửa sổ riêng tư để kiểm tra không bị yêu cầu cấp quyền; xem video YouTube để kiểm tra các chức năng chính. Cập nhật manual trên Drive sau lần build cuối. Chạy lại audit với `--require-links` để phát hiện URL còn thiếu; audit local không xác nhận được quyền truy cập Drive hoặc nội dung video.

## 4. Chạy ứng dụng và kiểm tra trên web

```bash
./start.sh --demo
```

Mở <http://127.0.0.1:8000>. Dừng bằng Ctrl+C.

Nếu cổng bận, thêm `--port 8001`. Dữ liệu và mật khẩu hiện tại được giữ nguyên khi workspace đã có tài khoản.

| Vai trò | Email | Mật khẩu demo |
|---|---|---|
| User | user@modulescope.local | ModuleScope-user-2026 |
| Data Scientist | scientist@modulescope.local | ModuleScope-scientist-2026 |
| Admin | admin@modulescope.local | ModuleScope-admin-2026 |

Tạo các file dùng cho demo:

```bash
.venv/bin/python scripts/prepare_demo_assets.py
```

Kiểm tra theo thứ tự:

1. **User / CSV:** Preview modules-invalid.csv phải báo thiếu loc ở dòng 3 và chặn Run. Preview modules-valid.csv phải có 32 valid, 0 invalid. Xác nhận chạy, tải CSV và mở My history.
2. **User / giải thích:** Open một record; đọc Input, Reference median và Effect. Dựa vào nhãn observed của ví dụ JM1 để lưu Correct/Incorrect. Lưu 5 review cùng kỳ và version.
3. **Data Scientist / Performance:** chọn đúng version, đổi Week/Month; xem coverage, F1 và phân bố đầu vào. F1 trên biểu đồ cần 5 review; PSI cần 30 đầu vào. Một kỳ dữ liệu chỉ tạo một điểm.
4. **Data Scientist / Model:** ghi version A. invalid.pkl bị rejected; candidate.pkl hợp lệ ở trạng thái validated nhưng active vẫn A. Activate để đổi sang B, sau đó Restore A. History giữ version cũ.
5. **Admin:** tạo tài khoản phụ, Edit role, Lock/Unlock rồi lọc System log để đối chiếu.

Candidate demo có 180 cây, dùng cho thao tác đổi version. Kết quả khoa học trong báo cáo vẫn dùng baseline 220 cây.

## 5. Chụp lại ảnh UI khi cần

Các lệnh chụp dùng .venv của ứng dụng; launcher ở mục 4 sẽ tạo môi trường này nếu chưa có.

Chạy server trong terminal A với workspace riêng:

```bash
REPORT_DEMO="$(mktemp -d)"
export SDP_RUNTIME_DIR="$REPORT_DEMO/runtime"
export SDP_MODEL_DIR="$REPORT_DEMO/models"
./start.sh --demo --port 8012
```

Ở terminal B, từ root repo:

```bash
.venv/bin/python -m pip install -r requirements-browser.txt
.venv/bin/python -m playwright install chromium
.venv/bin/python scripts/capture_final_report.py \
  --url http://127.0.0.1:8012
```

Cần các file đã tạo ở mục 4. Script ghi dự đoán, feedback và đổi model trên instance được chỉ định; chỉ dùng instance demo riêng. Ảnh được lưu trong `reports/final/assets/ui`. Sau khi chụp, Ctrl+C ở terminal A rồi build lại tài liệu. Ảnh lịch sử trong source là tư liệu từ báo cáo cũ.

## 6. Kiểm tra kết quả và xử lý lỗi

```bash
.venv/bin/python -m pytest -q
node --check static/app.js
bash -n start.sh
.venv/bin/python scripts/audit_final_materials.py \
  --submission ../final-project-submission \
  --output reports/final/generated/audit.json
```

Suite có 70 trường hợp, dùng dữ liệu tạm. Audit tài liệu kiểm tra header, liên hệ, số liệu baseline và notebook. Xem thêm các trang có biểu đồ để kiểm tra chữ, chú giải và đường nối.

| Lỗi | Cách kiểm tra |
|---|---|
| Thiếu dataset hoặc số liệu khác | Kiểm tra cwd, hash CSV, seed và environment.json |
| Không mở được model | Dùng scikit-learn 1.7.2 hoặc train lại |
| F1/PSI chưa hiện | Kiểm tra version, bộ lọc ngày, số review/inputs |
| Thiếu hình report | Chạy đủ bốn lệnh ở mục 2 |
| Lỗi font tiếng Việt/TikZ | Kiểm tra VnTeX và TikZ trong TeX Live/MacTeX |
| Browser chưa có executable | Chạy playwright install chromium trong đúng venv |

Khi gặp lỗi, lưu thông báo và đối chiếu dataset, môi trường trước khi chạy lại.
