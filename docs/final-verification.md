# Đối chiếu yêu cầu nộp bài cuối cùng

Báo cáo đáp ứng các yêu cầu nội dung. Bài nộp **chưa hoàn tất** vì hai URL còn là template; nội dung Drive, quyền chia sẻ và video YouTube chưa được xác minh. Yêu cầu gốc được lưu tại [project-final-requirements.txt](project-final-requirements.txt), trùng nội dung với file giáo viên trong folder nộp bài.

| Yêu cầu của giáo viên | Bằng chứng | Trạng thái |
|---|---|---|
| Stakeholders và lợi ích | Chương 1, bảng 1.1: User, Data Scientist, Admin, nhóm phát triển/QA và lợi ích từng bên | Đạt |
| Theory of the algorithms used | Chương 2: decision tree, Gini impurity, Random Forest, bootstrap, class weights; local explanation, permutation importance và PSI | Đạt |
| System design | Chương 3: architecture, role/owner checks, quan hệ dữ liệu, sequence, API, lưu trữ và vận hành | Đạt |
| Dataset và preprocessing | Chương 4, 5 và phụ lục: JM1, schema 21 metrics, missing, duplicates, conflicting labels, EDA và stratified split | Đạt |
| AI pipeline cho training và deployment | Chương 5: preprocessing, training, model artifact, validation, activation, rollback và feedback/retraining | Đạt |
| Evaluation results với clear metrics | Chương 6: công thức, bảng so sánh baseline, confusion matrix, ROC/PR và phân tích sai số | Đạt |
| Link 1 trong header dẫn tới shared Drive | Template `[LINK_DRIVE]` ở header mọi trang sau bìa | Chờ URL |
| Drive chứa Dataset, Code, Manuals và quyền truy cập phù hợp | Dataset/source đã có trong repo; manual đã xuất. Cần upload và mở thử từng mục bằng cửa sổ riêng tư | Chờ xác minh trên Drive |
| Link 2 trong header dẫn tới video YouTube demo các chức năng chính | Template `[LINK_YOUTUBE]` ở header mọi trang sau bìa; manual có thứ tự thao tác demo | Chờ video và URL |
| Email và Zalo của sinh viên | Trang bìa: đúng hai thành viên, email, MSSV và số Zalo đã xác nhận; cỡ chữ 12. Manual dùng cùng cấu hình | Đạt |

Bản PDF có 52 trang; manual có 4 trang. Chữ và link màu đen; logo, ảnh UI, sơ đồ và biểu đồ giữ màu. Các thuật ngữ chính dùng tiếng Anh trong câu tiếng Việt, có giải thích tại lần xuất hiện đầu khi cần.

## Kết quả kiểm tra

- 70/70 API/launcher tests đạt; kiểm tra cú pháp JavaScript và Bash đạt.
- Train lại trong image phân tích Python 3.11 với dependencies đã cố định: toàn bộ evaluation khớp baseline, gồm sáu metrics và confusion matrix `[[1249,115],[271,112]]`.
- Audit độc lập dựng lại preprocessing/split, kiểm tra train và holdout không trùng vector; đối chiếu số liệu thực sự in trong report/manual với kết quả chấm model.
- Kiểm tra EDA notebook có outputs, counts 1-9, không có error và giữ provenance của notebook gốc. Biểu đồ dùng đúng model/dataset; các legend nằm ngoài vùng dữ liệu.
- Kiểm tra template header và thử riêng trường hợp có URL: link click được nằm trong header sau bìa, không xuất hiện trên bìa, và được giữ trong manual. URL thử nghiệm chỉ dùng trong thư mục tạm.
- Xem lại các trang đã chỉnh thuật ngữ, bảng, hình và manual; build không có overfull box hoặc reference chưa xác định.

Ghi chú JM1 có mô tả missing và số lượng hai lớp không khớp CSV. Báo cáo dùng số đếm từ CSV và nêu rõ khác biệt này. Kết quả holdout áp dụng cho tập đã lọc; bước loại nhóm nhãn mâu thuẫn dùng nhãn trước split, nên không đại diện cho toàn bộ dữ liệu gốc chưa lọc.

## Audit reproduction manual

Manual giữ 4 trang, đủ các bước từ source export đến outputs và kiểm tra web. Các thuật ngữ environment, preprocessing, training, holdout, threshold, model validation, feedback và retraining được giữ bằng tiếng Anh.

| Nội dung kiểm tra | Kết quả |
|---|---|
| Source export không kèm runtime, model và analysis outputs | Chạy được EDA, notebook counts 1-9, training baseline, 16 report figures và tạo đủ demo assets |
| Build từ outputs vừa tạo | Xuất được report/manual; audit bằng Docker qua mount /submission đạt |
| Feedback retraining | Preview CSV lỗi/đúng, tạo 32 predictions, lưu 5 reviews đúng nhãn JM1, export feedback rồi train bằng CLI; bundle mới có feedback_rows=5, active model giữ nguyên |
| Tính ngắn gọn và bố cục | 4 trang, không giảm cỡ chữ body; code blocks liền trang, không có overfull box |
| Demo cuối kỳ | Video_Demo_Outline.md có thứ tự thao tác ba roles, kết quả cần thấy và điều kiện 5 reviews/30 inputs cho monitoring |

Builder xuất thêm Video_Demo_Outline.md từ source docs/final-video-outline.md. Video thật, URL và quyền truy cập vẫn do thành viên hoàn tất trước khi nộp.

## Trước khi nộp

1. Chuẩn bị ba mục **Dataset**, **Code**, **Manuals** trên Drive. Dùng source của release tương ứng với `code_ref` trong cấu hình.
2. Upload video YouTube, kiểm tra video trình diễn các chức năng chính theo manual.
3. Điền `drive_url` và `youtube_url` trong `reports/final/submission-config.json`, rồi build lại report/manual.
4. Chạy audit sau khi điền link:

```bash
.venv/bin/python scripts/audit_final_materials.py \
  --submission ../final-project-submission \
  --output reports/final/generated/final-requirements-audit.json \
  --require-links
```

5. Upload bản manual mới lên Drive; mở hai link trực tiếp từ header PDF bằng cửa sổ riêng tư, kiểm tra từng file tải được và video xem được, không cần xin quyền.

Audit local xác nhận cấu trúc tài liệu, số liệu và URL được nhúng. Nó không xác nhận quyền Drive hoặc nội dung video. JSON audit ghi riêng các việc còn chờ và hash của hai PDF để đối chiếu đúng bản.
