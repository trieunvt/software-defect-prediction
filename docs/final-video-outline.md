# Dàn ý video demo ModuleScope

Drive: [Dataset / Code / Manuals](https://drive.google.com/drive/folders/1Ui00LTmFjbSYJhxXoisfVz1tmPVuhGf1?usp=drive_link) | YouTube: [Video demo](https://youtu.be/N257sYPzjjY)

File video local: `final_project_demo.mp4`.

Mục tiêu theo yêu cầu giáo viên: **trình diễn các chức năng chính của chương trình đang chạy**. Thời lượng đề xuất 9-11 phút; yêu cầu không quy định số phút. Dùng phần lời dẫn dưới đây như gợi ý, nói theo thao tác thực tế trên màn hình.

## 1. Chuẩn bị trước khi quay

Chuẩn bị environment theo manual trước. Từ root repo, tạo upload files để không phải chờ training trong video:

```bash
.venv/bin/python scripts/prepare_demo_assets.py
```

Nếu dùng Docker analysis, chạy bước tạo assets bằng hàm analysis trong manual. Mở sẵn folder **demo-assets/** với bốn file: `modules-invalid.csv`, `modules-valid.csv`, `invalid.pkl`, `candidate.pkl`. Candidate có 180 trees, chỉ phục vụ demo activation/rollback. Kết quả baseline trong report dùng 220 trees.

Chạy server ở terminal riêng với workspace mới:

```bash
DEMO_WORKSPACE="$(mktemp -d)"
SDP_RUNTIME_DIR="$DEMO_WORKSPACE/runtime" \
SDP_MODEL_DIR="$DEMO_WORKSPACE/models" ./start.sh --demo
```

Mở <http://127.0.0.1:8000>. Nếu cổng bận, thêm `--port 8001` và dùng URL tương ứng. Mỗi lần tạo workspace mới, số liệu bắt đầu lại từ đầu. Giữ server chạy suốt buổi quay.

| Role           | Email                       | Password demo              |
| -------------- | --------------------------- | -------------------------- |
| User           | user@modulescope.local      | ModuleScope-user-2026      |
| Data Scientist | scientist@modulescope.local | ModuleScope-scientist-2026 |
| Admin          | admin@modulescope.local     | ModuleScope-admin-2026     |

Chuẩn bị thêm:

- Mở `final_project_report.pdf` ở phần evaluation, `final_project_reproduction_manual.pdf` và `notebooks/experiment-results/evaluation.json`. Nếu chưa có evaluation.json, chạy bước reproduce trong manual trước.
- Phóng trình duyệt vừa đủ để đọc được form, biểu đồ và version. Logout rồi Sign in khi đổi role; các tab cùng browser profile dùng chung session.
- Quay thử âm thanh. Trong video chỉ dùng tài khoản demo và workspace riêng.
- Không chạy batch/review trước trên workspace sẽ quay: làm theo thứ tự dưới đây để Performance có dữ liệu thật phát sinh trong demo.

## 2. Trình tự quay

### 0:00-0:30 | Giới thiệu bài toán

**Màn hình:** trang Sign in rồi Overview của User.

**Nội dung nói:**

“Nhóm thực hiện gồm Nguyen Tran Phuoc và Nguyen Vo Thai Trieu. ModuleScope hỗ trợ ưu tiên kiểm thử bằng cách dự đoán lỗi từ 21 metrics của module. Hệ thống có ba vai trò: User gửi đánh giá và feedback, Data Scientist theo dõi và quản lý model, Admin quản lý tài khoản và log.”

### 0:30-1:45 | Một prediction, local explanation và history

**Thao tác:**

1. User mở **New prediction**, chọn một ví dụ JM1 tại **Select an example**. Chỉ ra ba nhóm McCabe, Halstead, Code counts.
2. Chạy form prediction. Chỉ vào nhãn Clean/Defective, score, threshold 0,5 và model version; ghi nhớ version này là **A**.
3. Mở phần explanation, đọc một hàng Input / Reference median / Effect.
4. Mở **My history**, dùng **Open** để thấy lại đầu vào, kết quả và version.

**Cần thấy:** prediction được lưu; explanation gắn với record vừa tạo.

**Nội dung nói:**

“Score là đầu ra của model cho module này, không phải accuracy toàn hệ thống. Local explanation thay từng metric bằng reference median rồi đo thay đổi score. Các effect không cộng lại được và không xác định dòng code gây lỗi.”

### 1:45-3:45 | CSV validation, batch prediction và feedback

**Thao tác:**

1. Trong New prediction, mở **Assess multiple modules from CSV**.
2. Chọn `modules-invalid.csv` rồi **Preview CSV**. Chỉ lỗi thiếu **loc ở CSV row 3** và nút Run bị disabled.
3. Đổi sang `modules-valid.csv`, Preview lại: **32 valid rows, 0 invalid rows**. Tích xác nhận, **Run 32 predictions**.
4. **Download results CSV**, mở nhanh để thấy score, label và version. Vào **Open my history**.
5. Mở lần lượt **5 records khác nhau từ batch**, cùng version A và cùng kỳ hiện tại. Đọc observed clean/defective trong tên record, chọn Correct nếu prediction khớp, Incorrect nếu khác; **Save feedback** từng record.

**Cần thấy:** batch chỉ chạy sau xác nhận; history có dữ liệu; đã lưu 5 review. Không tính một record được sửa 5 lần thành 5 review.

**Nội dung nói:**

“Preview kiểm tra dữ liệu trước khi ghi history. Sau khi có quan sát thực tế, User gửi feedback để tạo nhãn đánh giá. Với demo này, nhãn đối chiếu lấy từ ví dụ JM1 đã biết; đây không phải evaluation trên dữ liệu độc lập mới.”

Có thể rút ngắn đoạn nhập lặp sau khi đã quay rõ thao tác lưu một review; giữ cảnh cuối xác nhận đủ 5 review.

### 3:45-5:15 | Performance, input drift và data export

**Thao tác:**

1. Logout User, Sign in **Data Scientist**, mở **Performance**.
2. Chọn version **A**; giữ From/To trống hoặc bao gồm ngày hiện tại theo UTC, Refresh.
3. Chỉ số predictions, reviewed, coverage và F1. Đổi **Week / Month**, Refresh để thấy bộ lọc hoạt động.
4. Tại **Input distribution changes**, đổi metric; chỉ biểu đồ tham chiếu/current và PSI.
5. Mở **Dataset & feedback**, **Export feedbacks.csv** và **Export full history**. Mở nhanh feedback CSV, chỉ `actual_defects` và `model_version`.

**Cần thấy:** ít nhất 32 inputs và 5 reviewed records của A; F1 chart có điểm, PSI có giá trị.

**Nội dung nói:**

“Performance dùng feedback mới nhất của các records được chọn. F1 chart cần ít nhất 5 reviews trong một kỳ/version; PSI cần 30 inputs và dùng cả records chưa review. Demo diễn ra trong một kỳ nên chỉ có một điểm; F1 có thể bằng 0 với nhóm review nhỏ. Feedback export là đầu vào cho retraining offline theo manual.”

### 5:15-8:00 | Model validation, activation và rollback

**Thao tác:**

1. Tại **Model**, chỉ active version **A** và **Feature importance**. Đợi biểu đồ load xong.
2. Upload `invalid.pkl`, tích xác nhận nguồn và **Upload and validate**: candidate **rejected**, active vẫn A.
3. Upload `candidate.pkl`: candidate **validated**, active vẫn A. Mở thông tin validation để thấy schema/probes/thời gian chạy.
4. Chọn **Activate candidate**, xác nhận: active chuyển thành **B**.
5. Logout, đăng nhập User, chạy thêm một prediction JM1; chỉ version **B** trên kết quả mới. Mở một record cũ trong My history để thấy version **A** vẫn được giữ.
6. Trở lại Data Scientist → Model → **Archived versions** → **Restore this version** ở A, xác nhận active trở về **A**.

**Cần thấy:** A → A sau reject → A sau validation → B sau Activate → A sau Restore. Prediction mới khi B active dùng B; record cũ giữ version gốc.

**Nội dung nói:**

“Upload và Activate là hai quyết định riêng. Validation kiểm tra artifact có tương thích và chạy được; không chứng minh model tốt hơn. Permutation importance mô tả hành vi model trên reference sample, không phải kết quả holdout. Rollback phục hồi model trước mà vẫn giữ version của từng prediction.”

Có thể cắt ngắn thời gian chờ validation; giữ rõ trạng thái trước và sau mỗi bước.

### 8:00-9:00 | Accounts và System log

**Thao tác:**

1. Logout, Sign in **Admin** → **Accounts**.
2. Tạo tài khoản phụ `demo-reviewer@modulescope.local`, tên Demo Reviewer, role User, password `Demo-reviewer-2026`.
3. **Edit** tài khoản phụ thành Data Scientist; **Lock** rồi **Unlock**. Giữ các tài khoản demo chính để tiếp tục dùng.
4. Mở **System log**, lọc sự kiện để chỉ ra thao tác quản trị và thay model vừa thực hiện.

**Cần thấy:** role/status tài khoản thay đổi; log có actor, thời gian và sự kiện tương ứng.

**Nội dung nói:**

“Admin quản lý tài khoản và tra cứu hoạt động. Quyền được kiểm tra tại API theo session; menu được giới hạn theo role.”

### 9:00-10:00 | Baseline và cách reproduce

**Màn hình:** report ở evaluation, evaluation.json và manual. Không cần chạy training trong lúc quay.

**Nội dung nói:**

“Baseline dùng Random Forest 220 trees, stratified split 80/20, seed 261 và threshold 0,5. Trên 1.747 mẫu holdout, accuracy là 77,90%, precision 49,34%, recall 29,24%, F1 36,72%, ROC-AUC 71,54% và Average Precision 42,46%. Recall còn thấp; kết quả hỗ trợ ưu tiên kiểm thử. Các metrics này khác metrics feedback vừa thấy trên UI.”

“Manual có các lệnh reproduce EDA, training, biểu đồ, report và retraining từ feedback. Dataset, Code và Manuals sẽ được chia sẻ qua link trong header report.”

Kết thúc sau khi chỉ rõ vị trí manual và các outputs. Không cần đọc lại toàn bộ theory hoặc system design trong report.

## 3. Nếu chưa thấy kết quả mong đợi

| Hiện tượng            | Xử lý trước khi quay tiếp                                                |
| --------------------- | ------------------------------------------------------------------------ |
| Demo login không đúng | Kiểm tra server đang dùng workspace mới; workspace cũ giữ credentials cũ |
| Run CSV chưa chạy     | File valid, 0 invalid; tích xác nhận sau Preview                         |
| F1 chart trống        | Đủ 5 records đã Save feedback, cùng kỳ/version; kiểm tra From/To UTC     |
| PSI chưa tính         | Đủ 30 inputs ở version A; chạy batch trước khi đổi model                 |
| Version không chuyển  | Validation xong chưa đủ; cần Activate và xác nhận                        |
| Candidate load lỗi    | Tạo lại bằng prepare_demo_assets.py, dùng scikit-learn 1.7.2             |

## 4. Sau khi quay

1. Xem lại video: chữ đọc được, có âm thanh, thấy thao tác trên chương trình thực tế và đủ ba roles.
2. Upload lên **YouTube**, kiểm tra xem được bằng cửa sổ riêng tư. Theo yêu cầu này, link video trong header là YouTube.
3. Chuẩn bị Drive với **Dataset, Code, Manuals**, kiểm tra quyền tải từng mục.
4. Kiểm tra hai URL đã điền trong `reports/final/submission-config.json`, build lại report/manual vào `submission` và chạy audit với `--require-links`.
5. Mở hai link từ header PDF, kiểm tra lần cuối; cập nhật manual mới lên Drive.
