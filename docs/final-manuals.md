# Hướng dẫn tái lập ModuleScope

**Phiên bản mã nguồn:** {{CODE_REF}}

**Drive:** {{DRIVE_LINK}}

**YouTube:** {{YOUTUBE_LINK}}

{{MEMBERS}}

## 1. Mục đích và thứ tự thực hiện

Tài liệu hướng dẫn tái lập số liệu, hình minh họa và các thao tác được trình bày trong báo cáo cuối. Tất cả lệnh chạy từ thư mục gốc repository. Không cần có dữ liệu sử dụng riêng của nhóm để tái lập baseline.

Có hai lộ trình:

| Nhu cầu | Thực hiện |
|---|---|
| Xem ứng dụng ngay | Mục 3, sau đó mục 8 |
| Tái lập toàn bộ nội dung khoa học và tài liệu | Mục 2, 4, 5, 6, 7, 9, 10 |
| Chụp lại ảnh UI | Mục 7 trên instance demo riêng |
| Điền hai liên kết cuối | Mục 10; không phải train lại |

Báo cáo và manual là hai sản phẩm tài liệu. Script build không sao chép dataset, model hoặc code ZIP vào thư mục nộp. Người thực hiện tự chuẩn bị các materials theo quy định.

## 2. Đầu vào và điều kiện môi trường

### 2.1. Dữ liệu và cấu trúc source

Cần có các đường dẫn sau trong source:

| Đường dẫn | Vai trò |
|---|---|
| `data/downloads/jm1.csv` | Dữ liệu gốc có 10.885 dòng, 21 metrics và defects |
| `app/`, `static/` | Backend và UI |
| `notebooks/jm1_eda.ipynb` | EDA đã có outputs, có thể chạy lại |
| `notebooks/jm1_training.ipynb` | Mô tả train/evaluation |
| `analysis/`, `scripts/` | Hàm phân tích và lệnh tái lập |
| `reports/final/` | Nguồn báo cáo, ảnh UI và cấu hình liên hệ/link |
| `docs/project_specs_group8.pdf` | Bìa gốc đã duyệt, là input bắt buộc khi build report |

SHA-256 của CSV:

```text
{{DATASET_SHA256}}
```

Kiểm tra trên Ubuntu:

```bash
sha256sum data/downloads/jm1.csv
```

Trên macOS:

```bash
shasum -a 256 data/downloads/jm1.csv
```

Nếu hash khác, kiểm tra file trước khi so sánh metrics. Không tự sửa header hoặc xóa dòng trong CSV gốc.

### 2.2. Môi trường Python

Dùng Python 3.11 và các dependency trong source:

```bash
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements-analysis.txt
.venv/bin/python -c \
  "import sklearn; print(sklearn.__version__)"
```

Kết quả scikit-learn cần là **1.7.2**. Các package khoa học được cố định bằng constraints trong file `requirements-reproduction.txt`. Không thay model bằng pickle từ phiên bản thư viện khác.

Nếu muốn mở notebook trong JupyterLab:

```bash
.venv/bin/python -m pip install -r requirements-notebook.txt
.venv/bin/jupyter lab
```

Ubuntu cần Python/venv; macOS có thể dùng Python 3.11 đã cài trên máy. Nếu không có đúng Python, dùng lộ trình Docker ở mục 6. Internet cần cho lần cài package hoặc build image đầu tiên; chạy phân tích sau đó dùng dataset local.

### 2.3. Công cụ tạo tài liệu

Để build PDF cần Pandoc, pdfLaTeX và latexmk. TeX Live/MacTeX phải có VnTeX (font T5 và tiếng Việt), TikZ, pdfpages, booktabs, tabularx, longtable, fancyhdr và microtype.

Kiểm tra công cụ:

```bash
pandoc --version
latexmk --version
pdflatex --version
kpsewhich t5enc.def
kpsewhich vietnamese.ldf
kpsewhich tikz.sty
```

Nếu một lệnh kpsewhich không trả đường dẫn, bổ sung gói tương ứng trong TeX Live/MacTeX. Để chụp UI cần Playwright và Chromium; Node chỉ dùng cho kiểm tra cú pháp JavaScript, không phục vụ ứng dụng.

## 3. Chạy thử ứng dụng

### 3.1. Ubuntu hoặc macOS, chạy native

Trên workspace mới:

```bash
./start.sh --demo
```

Mở http://127.0.0.1:8000. Launcher tạo môi trường, cài dependency và khởi tạo account/model nếu thiếu. Nếu cổng bận:

```bash
./start.sh --demo --port 8001
```

Dừng bằng Ctrl+C. Với workspace đã có account, --demo giữ account hiện tại; không reset mật khẩu.

| Vai trò | Email | Mật khẩu demo |
|---|---|---|
| User | user@modulescope.local | ModuleScope-user-2026 |
| Data Scientist | scientist@modulescope.local | ModuleScope-scientist-2026 |
| Admin | admin@modulescope.local | ModuleScope-admin-2026 |

Chỉ dùng các account này cho demo. Mật khẩu thực tế có thể khác nếu đã đổi.

### 3.2. Docker Compose

Trên workspace mới:

```bash
docker compose build
docker compose run --rm -T web python -m app.manage init --demo
docker compose up -d --wait
docker compose ps
```

Với workspace đã khởi tạo, chỉ chạy compose up. Dữ liệu được giữ trong named volume. Khi chuyển folder, cấu hình local COMPOSE_PROJECT_NAME cần trỏ đến đúng volume muốn dùng. Không xóa volume để xử lý một lỗi giao diện.

Ứng dụng chạy một worker. Health cho biết server đang phản hồi.

Readiness kiểm tra trạng thái account và model: trước init có thể trả 503; sau init thành công trả 200.

## 4. Tái lập EDA

### 4.1. Xuất bảng, JSON và hình

```bash
.venv/bin/python scripts/reproduce_eda.py
```

Kết quả tại analysis/outputs:

| File | Nội dung |
|---|---|
| summary.json | Hash dataset, thiếu/lặp, class counts, medians và correlations |
| descriptive_statistics.csv | Thống kê 21 metrics |
| statistics_by_class.csv | Mean/median theo nhãn |
| spearman_correlations.csv | Ma trận đủ 22 cột |
| high_correlation_pairs.csv | Các cặp có trị tuyệt đối rho trên 0,9 |
| missing_values.csv | Số thiếu theo cột |
| environment.json | Phiên bản thư viện phân tích |
| figures/ | Các hình EDA gốc và hình rút gọn |

### 4.2. Chạy lại notebook từ đầu

```bash
.venv/bin/python scripts/execute_eda_notebook.py
```

Script bỏ outputs và execution counts cũ, khởi động kernel mới rồi chạy tuần tự 9 code cells. Kết quả phải có execution counts 1 đến 9, không có error outputs. Notebook được ghi lại; có thể có Git diff nếu môi trường render khác.

### 4.3. Các số cần đối chiếu

| Đại lượng | Giá trị |
|---|---:|
| Dòng / cột gốc | 10.885 / 22 |
| Metrics / target | 21 / 1 |
| Clean / Defective gốc | 8.779 / 2.106 |
| Dòng có giá trị thiếu | 5 |
| Dòng lặp toàn bộ, gồm nhãn | 1.973 |
| Dòng lặp khi so 21 metrics | 2.061 |
| Nhóm đầu vào có hai nhãn | 88 |
| Cặp metrics có trị tuyệt đối Spearman trên 0,9 | 53 |

Năm cột thiếu có cùng 5 dòng bị ảnh hưởng, không phải 25 dòng. Số nhóm mâu thuẫn khác số dòng nằm trong nhóm. EDA mô tả dữ liệu gốc; log1p chỉ để vẽ. Model không nhận giá trị log1p.

## 5. Tái lập baseline và các biểu đồ đánh giá

### 5.1. Huấn luyện và xuất kết quả

```bash
.venv/bin/python scripts/reproduce_results.py
```

Pipeline loại dòng không hợp lệ, nhóm nhãn mâu thuẫn và vector lặp; chia phân tầng 80/20, seed 261. Random Forest dùng 220 cây, depth 18, leaf tối thiểu 2, balanced_subsample, n_jobs 1 và threshold 0,5.

Script không kích hoạt model và không thay dữ liệu web.

| Bước | Số dòng còn lại |
|---|---:|
| Gốc | 10.885 |
| Hợp lệ | 10.880 |
| Sau loại 889 dòng nhãn mâu thuẫn | 9.991 |
| Sau loại 1.260 dòng lặp còn lại | 8.731 |
| Train / holdout | 6.984 / 1.747 |

Kết quả nằm trong notebooks/experiment-results:

| File | Nội dung |
|---|---|
| evaluation.json | Dataset profile, protocol và metrics |
| confusion_matrix.csv | Hàng thực tế, cột dự đoán |
| environment.json | Môi trường và tham số |
| jm1-candidate.pkl | Bundle baseline đã fit |

### 5.2. Kết quả kỳ vọng

| Metric | Giá trị |
|---|---:|
| Accuracy | 77,90% |
| Precision lớp lỗi | 49,34% |
| Recall lớp lỗi | 29,24% |
| F1 lớp lỗi | 36,72% |
| ROC-AUC | 71,54% |
| Average Precision | 42,46% |

Confusion matrix theo Clean/Defective là [[1249,115],[271,112]]. Cách luôn đoán Clean có accuracy 78,08%; cần đọc cùng recall/F1 của lớp lỗi.

Đây là protocol triển khai 80/20. Các thí nghiệm khác trong notebook ban đầu không được gộp thành kết quả baseline. Timestamp train thay đổi giữa hai lần chạy, nên hash pickle có thể khác dù metrics giống nhau.

### 5.3. Dựng các hình chuyên dùng cho báo cáo

```bash
.venv/bin/python scripts/reproduce_report_figures.py
```

Lệnh đọc baseline đã lưu và dựng lại split holdout. Trước khi vẽ, script chấm lại sáu metrics và so với metadata. Sai số liệu sẽ làm lệnh dừng, tránh hình và bảng thuộc hai model khác nhau.

Kết quả trong analysis/outputs/report:

| Nhóm | Nội dung |
|---|---|
| Cleaning và class composition | Số mẫu qua các bước, tỷ lệ nhãn |
| Missing/distributions/correlations | Hình EDA đầy đủ và chia nhóm |
| ROC và precision-recall | Score của 1.747 mẫu holdout |
| Confusion matrix | Counts và chuẩn hóa theo nhãn thực tế |
| Metric comparison | RF và baseline score hằng |
| Score distributions | Hai phân bố theo nhãn quan sát |
| holdout_predictions.csv | Dataset row, actual, score và nhãn ở 0,5 |
| provenance.json | Hash dataset/model, split và metrics |

Hình xuất cả PDF vector và PNG. Report dùng PDF vector cho biểu đồ để chữ và đường không bị vỡ khi zoom. Không chọn lại threshold hoặc fit lại model trong lệnh vẽ.

## 6. Lộ trình Docker cho phần phân tích

Lộ trình này thay cho môi trường Python ở mục 2.2:

```bash
docker build -f Dockerfile.analysis \
  -t modulescope-analysis:local .
docker run --rm --user "$(id -u):$(id -g)" \
  -v "$PWD:/workspace" -w /workspace \
  -e MPLCONFIGDIR=/tmp/report-matplotlib \
  -e IPYTHONDIR=/tmp/report-ipython \
  -e JUPYTER_RUNTIME_DIR=/tmp/report-jupyter \
  modulescope-analysis:local sh -ec \
  'python scripts/reproduce_eda.py
   python scripts/execute_eda_notebook.py
   python scripts/reproduce_results.py
   python scripts/reproduce_report_figures.py'
```

Source được mount để nhận outputs và notebook đã chạy. UID/GID giữ file có thể sửa trên host. Image phân tích không thay image hoặc volume của ứng dụng đang chạy. PDF report vẫn build bằng Pandoc/TeX trên host.

## 7. Chụp lại ảnh giao diện

### 7.1. Chuẩn bị file demo và browser

```bash
.venv/bin/python scripts/prepare_demo_assets.py
.venv/bin/python -m pip install -r requirements-browser.txt
.venv/bin/python -m playwright install chromium
```

File candidate demo dùng 180 cây để minh họa đổi version; nó khác baseline 220 cây. candidate.pkl và invalid.pkl phục vụ thao tác, không thay cho kết quả khoa học trong chương đánh giá.

### 7.2. Tạo instance tách biệt

Với Docker, dùng image ứng dụng và dữ liệu trong container tạm, không mount volume production:

```bash
docker build -t modulescope-ui:local .
docker run --rm -d --name modulescope-report-demo \
  -p 127.0.0.1:8012:8000 \
  -e SDP_RUNTIME_DIR=/tmp/report/runtime \
  -e SDP_MODEL_DIR=/tmp/report/models \
  modulescope-ui:local sh -ec \
  'python -m app.manage init --demo &&
   exec python -m uvicorn app.main:app \
   --host 0.0.0.0 --port 8000 --workers 1'
docker logs modulescope-report-demo
```

Chờ log báo startup complete, mở http://127.0.0.1:8012 để kiểm tra.

Nếu dùng native, cấu hình hai thư mục demo mới:

- `SDP_RUNTIME_DIR`: dữ liệu sử dụng của instance demo.
- `SDP_MODEL_DIR`: model và registry của instance demo.

Chạy init và server với cùng hai biến này. Chỉ đổi port không tạo ra workspace riêng.

### 7.3. Tạo ảnh và kiểm tra thao tác

```bash
.venv/bin/python scripts/capture_final_report.py \
  --url http://127.0.0.1:8012
```

Script ghi dự đoán, feedback, candidate và thao tác A → B → A trên instance được chỉ định. Không trỏ script vào workspace thật. Lệnh cần candidate demo và các CSV đã tạo ở mục 7.1.

Ảnh nằm ở reports/final/assets/ui; capture.json ghi thông tin chụp. Một số ảnh lấy vùng component hoặc phần đầu bảng dài để chữ đủ rõ khi in. Không thay đổi số liệu hoặc ghép nội dung vào ảnh.

Script đi qua các vai trò và kiểm tra CSV lỗi/hợp lệ, feedback, explanation, monitoring, file model lỗi, validated candidate, activation và rollback. Ảnh lịch sử ở assets/history là tư liệu từ báo cáo cũ, giữ trong source để build; không cần tạo lại bản UI cũ.

Dừng instance sau khi hoàn tất:

```bash
docker stop modulescope-report-demo
```

Container được xóa khi dừng do đã dùng --rm. Các ảnh trên host vẫn được giữ.

## 8. Tự kiểm tra và trình diễn trên UI

### 8.1. CSV và kết quả của User

1. Vào New prediction, mở Assess multiple modules from CSV.
2. Chọn modules-invalid.csv, Preview CSV; dòng 3 thiếu loc, Run bị chặn.
3. Chọn modules-valid.csv, Preview; cần thấy 32 valid, 0 invalid.
4. Ghi version A, xác nhận rồi Run 32 predictions.
5. Tải CSV kết quả và mở My history; đối chiếu score/version.
6. Open một record, xem giá trị gốc và Which metrics changed this estimate?
7. Đọc Input, Reference median và Effect; pp là điểm phần trăm, không phải nguyên nhân lỗi.
8. Dùng nhãn observed của ví dụ JM1 để chọn Correct/Incorrect, ghi chú rồi Save feedback.
9. Lưu tối thiểu 5 review cùng version, cùng kỳ để biểu đồ F1 có điểm.

Preview chưa tạo dự đoán; chỉ commit mới ghi history. Tổng history có thể lớn hơn 32 nếu đã chạy thử trước đó.

### 8.2. Monitoring và xuất dữ liệu của Data Scientist

1. Vào Performance, chọn đúng version A; để trống From/To ở lần đầu.
2. Chọn Week, Refresh report; đọc reviewed count, coverage, F1.
3. Chọn Month để thấy cách gom kỳ thay đổi, không phải có dữ liệu mới.
4. Biểu đồ F1 cần 5 review/kỳ/version; bảng ít mẫu có nhãn Small sample.
5. Input distribution changes cần 30 đầu vào; đổi metric để so hai phân bố và PSI.
6. Một kỳ chỉ có một điểm timeline; không cần tạo ngày giả.
7. Vào Dataset & feedback, tải feedbacks.csv và full history; kiểm tra nhãn thực tế và version.

Ảnh và metrics feedback dùng demo, không đại diện chất lượng holdout.

### 8.3. Kiểm định và rollback

1. Ở Model, ghi active version A và xem Feature importance.
2. Upload invalid.pkl; phải thấy rejected, active vẫn A.
3. Upload candidate.pkl; validated nhưng active vẫn A.
4. Activate candidate và xác nhận; active đổi sang B.
5. Trong Archived versions, Restore A và xác nhận; active trở về A.
6. Mở lại history; bản ghi cũ vẫn giữ version khi tạo.

Chỉ dùng pickle do mình tạo hoặc đã xác minh nguồn. Kiểm định thành công chưa chứng minh candidate tốt hơn baseline.

### 8.4. Admin và tài khoản cá nhân

Admin vào Accounts để tạo tài khoản phụ, đổi role, Lock/Unlock; kiểm tra phản hồi trên UI. System log có thể lọc account/model để đối chiếu thao tác. My account yêu cầu mật khẩu hiện tại, mật khẩu mới và xác nhận; sau đổi cần đăng nhập lại.

## 9. Kiểm thử và đối chiếu kết quả

### 9.1. Bộ kiểm thử tự động

```bash
.venv/bin/python -m pytest -q
node --check static/app.js
bash -n start.sh
```

Suite hiện có 70 trường hợp, dùng thư mục tạm. Bao phủ auth/role/owner, feedback, export, model validation/activation/rollback, CSV, monitoring và launcher.

Với image ứng dụng và source mount chỉ đọc:

```bash
docker run --rm --network none \
  -v "$PWD:/workspace:ro" -w /workspace \
  -e SDP_RUNTIME_DIR=/tmp/test/runtime \
  -e SDP_MODEL_DIR=/tmp/test/models \
  modulescope-ui:local \
  python -B -m pytest -q -p no:cacheprovider
```

### 9.2. Kiểm tra riêng tài liệu

Sau khi build ở mục 10:

```bash
.venv/bin/python scripts/audit_final_materials.py \
  --submission ../final-project-submission \
  --output reports/final/generated/audit.json
```

Công cụ đọc report/manual, kiểm tra link ở header thay vì bìa, liên hệ sinh viên, nội dung yêu cầu, notebook và số liệu baseline. Nó dùng kết quả phân tích trong repo, không yêu cầu sao chép Dataset/Models vào folder nộp.

Kiểm tra bằng mắt các trang có ảnh, ma trận tương quan và bảng thống kê. Không chỉ dựa vào số trang hoặc việc LaTeX compile thành công để kết luận tài liệu đã rõ ràng.

## 10. Build báo cáo và manual

### 10.1. Biên dịch

Sau khi đã có EDA, baseline và các hình vector:

```bash
python3 scripts/build_final_materials.py \
  --output ../final-project-submission
```

Lệnh chỉ ghi:

| File | Nội dung |
|---|---|
| Final_Report.pdf | Báo cáo tổng hợp |
| Reproduction_Manual.pdf | Hướng dẫn này dạng PDF |
| Reproduction_Manual.md | Bản Markdown đã điền thông tin/template |

File yêu cầu gốc được giữ. Không tạo Dataset, Code, Models, Results, EDA hoặc Audits trong folder nộp. Các file trung gian TeX nằm ở reports/final/generated và được ignore.

Bìa lấy nguyên trang 1 của specs, chỉ chồng thêm cột email/Zalo cạnh sinh viên. Dòng tháng 10 năm 2026 trên mẫu được giữ. Hai link thuộc header các trang sau bìa, kể cả trang đầu chương.

### 10.2. Điền hai URL

Sửa hai trường trong reports/final/submission-config.json:

```json
{
  "drive_url": "https://drive.google.com/...",
  "youtube_url": "https://www.youtube.com/watch?v=..."
}
```

Ví dụ chỉ thể hiện vị trí trường; giữ các trường thành viên khác trong file JSON. Khi chưa có URL, để chuỗi rỗng. Sau sửa, build lại; không cần chạy lại EDA/train nếu outputs không đổi.

Thành viên tự chuẩn bị Dataset, Code và Manuals trên Drive, quay/upload video rồi kiểm tra quyền bằng cửa sổ riêng tư. Thay manual trên Drive bằng bản build cuối. Mở cả hai link từ header PDF trước khi nộp.

## 11. Xử lý lỗi thường gặp

| Hiện tượng | Kiểm tra và cách xử lý |
|---|---|
| Không tìm thấy jm1.csv | Chạy từ root source, kiểm tra đường dẫn và hash ở mục 2 |
| Cài package sai Python | Dùng Python 3.11 hoặc Docker analysis, không lấy venv từ project khác |
| Không mở được pickle | Dùng scikit-learn 1.7.2; train lại từ dataset nếu artifact không tương thích |
| Script vẽ dừng do metrics khác | Kiểm tra dataset, seed, split, model file và environment.json; không bỏ assertion |
| Browser không có executable | Chạy playwright install chromium trong đúng venv |
| Candidate bị rejected | Đọc lý do: schema, class, xác suất hoặc thời gian; không bỏ kiểm định để demo |
| F1/PSI chưa có số | Kiểm tra version, bộ lọc ngày, 5 review và 30 inputs |
| Biểu đồ chỉ có một điểm | Dữ liệu chỉ thuộc một kỳ; đây là kết quả hợp lệ |
| Port 8000/8012 bận | Chọn port khác và cập nhật URL, giữ workspace demo riêng |
| LaTeX không có T5/TikZ | Bổ sung gói TeX ở mục 2.3 |
| Không tìm thấy hình report | Chạy EDA, train rồi reproduce_report_figures theo thứ tự |
| PDF link còn template | Điền đúng hai URL và build lại |

Khi báo lỗi, lưu lệnh đã chạy và thông báo gần bước thất bại. Không đổi dataset, threshold hoặc giới hạn kiểm định chỉ để che lỗi. Các thay đổi thí nghiệm cần protocol và kết quả mới.
