# Đối chiếu yêu cầu nộp bài cuối cùng

Báo cáo đáp ứng các yêu cầu nội dung. Hai URL do nhóm cung cấp đã được nhúng vào header report và manual; outputs dùng tên `final_project_*` trong folder `submission`. Nội dung Drive, quyền chia sẻ và nội dung video cần được kiểm tra bằng trình duyệt. Yêu cầu gốc được lưu tại [project-final-requirements.txt](project-final-requirements.txt), trùng nội dung với file giáo viên trong folder nộp bài.

| Yêu cầu của giáo viên | Bằng chứng | Trạng thái |
|---|---|---|
| Stakeholders và lợi ích | Chương 1, bảng 1.1: User, Data Scientist, Admin, nhóm phát triển/QA và lợi ích từng bên | Đạt |
| Theory of the algorithms used | Chương 2: decision tree, Gini impurity, Random Forest, bootstrap, class weights; local explanation, permutation importance và PSI | Đạt |
| System design | Chương 3: architecture, role/owner checks, quan hệ dữ liệu, sequence, API, lưu trữ và vận hành | Đạt |
| Dataset và preprocessing | Chương 4, 5 và phụ lục: JM1, schema 21 metrics, missing, duplicates, conflicting labels, EDA và stratified split | Đạt |
| AI pipeline cho training và deployment | Chương 5: preprocessing, training, model artifact, validation, activation, rollback và feedback/retraining | Đạt |
| Evaluation results với clear metrics | Chương 6: công thức, bảng so sánh baseline, confusion matrix, ROC/PR và phân tích sai số | Đạt |
| Link 1 trong header dẫn tới shared Drive | [Shared Drive](https://drive.google.com/drive/folders/1Ui00LTmFjbSYJhxXoisfVz1tmPVuhGf1?usp=drive_link) được nhúng vào header mọi trang sau bìa | Đã nhúng và kiểm tra URL |
| Drive chứa Dataset, Code, Manuals và quyền truy cập phù hợp | Dataset/source đã có trong repo; manual đã xuất. Cần upload và mở thử từng mục bằng cửa sổ riêng tư | Chờ xác minh trên Drive |
| Link 2 trong header dẫn tới video YouTube demo các chức năng chính | [Video YouTube](https://youtu.be/N257sYPzjjY) được nhúng vào header mọi trang sau bìa và manual | Đã nhúng và kiểm tra URL |
| Email và Zalo của sinh viên | Trang bìa: đúng hai thành viên, email, MSSV và số Zalo đã xác nhận; cỡ chữ 12. Manual dùng cùng cấu hình | Đạt |

Bản PDF có 52 trang; manual có 4 trang. Chữ và link màu đen; logo, ảnh UI, sơ đồ và biểu đồ giữ màu. Các thuật ngữ chính dùng tiếng Anh trong câu tiếng Việt, có giải thích tại lần xuất hiện đầu khi cần.

## Kết quả kiểm tra

- 70/70 API/launcher tests đạt; kiểm tra cú pháp JavaScript và Bash đạt.
- Train lại trong image phân tích Python 3.11 với dependencies đã cố định: toàn bộ evaluation khớp baseline, gồm sáu metrics và confusion matrix `[[1249,115],[271,112]]`.
- Audit độc lập dựng lại preprocessing/split, kiểm tra train và holdout không trùng vector; đối chiếu số liệu thực sự in trong report/manual với kết quả chấm model.
- Kiểm tra EDA notebook có outputs, counts 1-9, không có error và giữ provenance của notebook gốc. Biểu đồ dùng đúng model/dataset; các legend nằm ngoài vùng dữ liệu.
- Kiểm tra hai URL đã cung cấp: link click được nằm trong header sau bìa, không xuất hiện trên bìa, và được giữ trong manual PDF/Markdown.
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
| Demo cuối kỳ | final_project_demo_outline.md có thứ tự thao tác ba roles, kết quả cần thấy và điều kiện 5 reviews/30 inputs cho monitoring |

Builder xuất thêm final_project_demo_outline.md từ source docs/final-video-outline.md. Video local đã có tên final_project_demo.mp4; video và notebook gốc được giữ khi build. Builder không đóng gói hoặc thay đổi các file này.

## Trước khi nộp

1. Chuẩn bị ba mục **Dataset**, **Code**, **Manuals** trên Drive. Dùng source của release tương ứng với `code_ref` trong cấu hình.
2. Mở video YouTube đã cung cấp, kiểm tra video trình diễn các chức năng chính theo manual.
3. Build report/manual với hai URL trong `reports/final/submission-config.json`; output mặc định là `../submission`, giữ đúng các tên final_project_*.
4. Chạy audit với các link đã điền:

```bash
.venv/bin/python scripts/audit_final_materials.py \
  --submission ../submission \
  --output reports/final/generated/final-requirements-audit.json \
  --require-links
```

5. Upload bản manual mới lên Drive; mở hai link trực tiếp từ header PDF bằng cửa sổ riêng tư, kiểm tra từng file tải được và video xem được, không cần xin quyền.

Audit local xác nhận cấu trúc tài liệu, số liệu và URL được nhúng. Nó không xác nhận quyền Drive hoặc nội dung video. JSON audit ghi riêng các việc còn chờ và hash của hai PDF để đối chiếu đúng bản.
