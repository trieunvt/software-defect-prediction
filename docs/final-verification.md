# Kiểm tra báo cáo tổng kết

Bản mở rộng tổng hợp hai báo cáo mockups/UI, review bốn điểm yếu, EDA và yêu cầu cuối kỳ. Report có 56 trang, 41 hình; reproduction manual có 12 trang.

| Yêu cầu | Vị trí |
|---|---|
| Stakeholders và lợi ích | Chương 1 |
| Lý thuyết thuật toán | Chương 2 |
| Thiết kế hệ thống | Chương 3 |
| Dataset, EDA và tiền xử lý | Chương 4, 5 và phụ lục A |
| Train/deploy | Chương 5 |
| Metrics, ROC/PR và confusion matrix | Chương 6 |
| Tổng hợp UI và các cải tiến | Chương 7, 8 |
| Kiểm chứng và đối chiếu specs | Chương 9, phụ lục B |
| Drive và YouTube | Header mọi trang sau bìa |
| Email và Zalo | Cột liên hệ thêm trên bìa gốc; manual |

Bìa lấy trực tiếp trang đầu PDF đã duyệt, giữ tên trường, môn, đề tài, giảng viên, sinh viên và tháng 10 năm 2026. Chỉ thêm cột email/Zalo cạnh sinh viên.

Lượt kiểm tra nội dung đối chiếu header, liên hệ, các chương, notebook, hash dataset, các bước làm sạch, split và sáu metrics được chấm lại từ model. Script audit ghi kết quả trong thư mục build hoặc vị trí người chạy chỉ định.

Lượt tái lập dùng source export từ Git: chạy lại EDA, notebook, baseline, biểu đồ vector và biên dịch tài liệu. Hai URL được thử bằng cấu hình tạm để kiểm tra hyperlink trong header; cấu hình bàn giao vẫn để trống. Các hình và trang được kiểm tra bố cục, không chỉ kiểm tra việc compile.

Bộ kiểm thử đạt 70/70. Chromium đã chạy CSV lỗi/đúng, feedback, explanations, monitoring và A → B → A trên instance demo riêng. Hình khoa học dùng cùng baseline đã ghi; dữ liệu demo không được coi là holdout.

Builder chỉ ghi Final_Report.pdf, Reproduction_Manual.pdf và Reproduction_Manual.md. Không đóng gói Dataset, Code, Models, Results hoặc Audits vào folder nộp. Thành viên tự chuẩn bị materials, video và quyền truy cập. Chưa kiểm tra quyền Drive/YouTube thật khi URL vẫn là template.
