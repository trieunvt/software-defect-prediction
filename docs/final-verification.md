# Kiểm tra tài liệu

Các yêu cầu được đối chiếu tại các chương sau:

| Yêu cầu | Vị trí |
|---|---|
| Các bên liên quan và lợi ích | Chương 1 |
| Thuật toán | Chương 2 |
| Thiết kế | Chương 3 |
| Dataset, EDA, tiền xử lý | Chương 4, 5 và phụ lục |
| Train/deploy | Chương 5 |
| Metrics và biểu đồ | Chương 6 |
| UI và cải tiến sau review | Chương 7, 8 |
| Kiểm thử, FR-01 đến FR-08 | Chương 9 |
| Drive/YouTube | Header sau bìa |
| Email/Zalo | Bìa và manual, cỡ chữ 12 |

Script audit kiểm tra liên kết, liên hệ, số liệu, notebook và màu PDF. Chữ trong báo cáo và manual được kiểm tra màu đen; logo, ảnh UI và biểu đồ giữ màu gốc. Chú giải biểu đồ nằm ngoài vùng dữ liệu; confusion matrix tắt grid để đường kẻ không đè số. Các trang có sơ đồ được xem lại sau build.

Manual giữ các lệnh tái lập và kết quả cần đối chiếu. Builder chỉ xuất hai PDF và manual Markdown; không đóng gói materials khác vào folder nộp.

Lịch sử Git được kiểm tra theo patch-id và các file được kiểm tra theo SHA-256: không có commit trùng patch hoặc file được track trùng byte. Các release cũ được giữ. Bảng chức năng lặp và đoạn bàn luận ngoài phần đã thực hiện đã được gộp trong nguồn báo cáo.
