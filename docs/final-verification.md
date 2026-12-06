# Kiểm tra bộ nộp cuối

Đối chiếu trong tháng 12 năm 2026. Báo cáo có 18 trang, gồm 15 trang nội dung; manuals có 5 trang.

| Yêu cầu | Vị trí trong báo cáo |
|---|---|
| Stakeholders và lợi ích | Chương 1 |
| Lý thuyết thuật toán | Chương 2 |
| Thiết kế hệ thống | Chương 3 |
| Dataset, EDA và tiền xử lý | Chương 4 và 5 |
| Pipeline train/deploy | Chương 5 |
| Kết quả và metrics | Chương 6 |
| Hai liên kết; email và Zalo | Trang bìa |

**Lượt 1:** đạt 51/51 kiểm tra. Đối chiếu dataset và nguồn notebook, thực hiện lại phép làm sạch và chia tập, chấm lại model đã đóng gói, kiểm tra thông tin thành viên, outputs notebook và checksum.

**Lượt 2:** export mã nguồn sạch từ Git, dựng môi trường phân tích, chạy lại EDA, notebook, baseline và báo cáo. Bảy bảng/JSON EDA, tám hình và notebook đã chạy khớp từng byte. Metrics và cấu hình môi trường khớp; thời điểm train được phép khác. Bộ kiểm thử đạt 70/70; bộ tài liệu tái tạo đạt 50/50 kiểm tra. Nội dung chữ và số trang của hai PDF khớp bản đầu. Đã kiểm tra bố cục và thử hai URL trong cấu hình tạm; bản bàn giao giữ nguyên template.

Biên bản JSON của hai lượt nằm trong `Audits/` ở bộ nộp. Manuals có đủ lệnh tái lập và các bước demo. Chưa kiểm tra quyền Drive hoặc video thực tế vì hai liên kết sẽ được thành viên bổ sung.

Việc còn lại: tạo ZIP code từ tag `v1.1.0`, quay và upload video, upload Dataset/Code/Manuals lên Drive, điền hai URL rồi build lại tài liệu. Sau build, cập nhật manuals trên Drive và thử hai liên kết bằng cửa sổ riêng tư.
