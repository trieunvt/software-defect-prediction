# Intelligent System — Assignment Report

## Group 8: Software Defect Prediction

Vietnam National University Ho Chi Minh City — Ho Chi Minh City University of Technology  
Faculty of Computer Science and Engineering

- Advisor: Assoc. Prof. Quan Thanh Tho
- Nguyen Tran Phuoc — 2470576
- Nguyen Vo Thai Trieu — 2470577
- Ho Chi Minh City, October 2026

> Bản chuyển đổi từ [project_specs_group8.pdf](project_specs_group8.pdf), 10 trang. Giữ nội dung đặc tả tiếng Việt, chuẩn hóa xuống dòng và sửa lỗi đánh máy hiển nhiên. Bỏ trang trắng, header/footer lặp lại và số trang. Hai sơ đồ được đọc trực tiếp từ PDF và diễn đạt lại bằng Mermaid. Đây là tài liệu đặc tả nguồn; các quyết định triển khai được ghi riêng trong `implementation.md`.

## Mục lục

- 1. Đặc tả Hệ thống
  - 1.1 Stakeholders
  - 1.2 Functional Requirements
  - 1.3 Use-case tổng quát
- 2. Thiết kế hệ thống (System Design)
  - 2.1 Kiến trúc tổng thể
  - 2.2 Luồng hoạt động cơ bản
- References

## 1. Đặc tả Hệ thống

### 1.1 Stakeholders

Hệ thống dự đoán lỗi phần mềm được thiết kế dựa trên bộ dữ liệu dự đoán lỗi phần mềm JM1 [1] phục vụ ba nhóm đối tượng chính. Mỗi nhóm có vai trò và quyền hạn phân biệt nhằm đảm bảo tính an toàn và hiệu quả của quy trình:

- **Admin:** Người chịu trách nhiệm vận hành, bảo mật và duy trì tính ổn định của hệ thống. Admin không can thiệp vào logic của mô hình học máy mà tập trung vào việc quản lý tài khoản, phân quyền và giám sát tài nguyên máy chủ.
- **Data Scientist:** Phát triển và bảo trì thuật toán Trí tuệ nhân tạo. Vai trò của họ bao gồm việc tiền xử lý dữ liệu, huấn luyện thuật toán (như Random Forest), đánh giá hiệu năng và cập nhật các phiên bản mô hình mới (file `.pkl`) lên hệ thống máy chủ.
- **User:** Sinh viên, lập trình viên hoặc kỹ sư phần mềm sử dụng hệ thống để phân tích mã nguồn. Người dùng tương tác trực tiếp với giao diện để gửi các thông số đo lường độ phức tạp của code và nhận về kết quả cảnh báo lỗi.

### 1.2 Functional Requirements

Các yêu cầu chức năng được định nghĩa chi tiết dựa trên vai trò của từng nhóm tác nhân, đảm bảo hệ thống đáp ứng đầy đủ chu trình từ quản trị, dự đoán đến nâng cấp mô hình.

| Tác nhân | Nhóm chức năng | Mô tả yêu cầu chi tiết |
|---|---|---|
| Admin | Quản trị tài khoản | Quản lý (tạo, khóa, phân quyền) tài khoản User và Data Scientist. |
| Admin | Giám sát hệ thống | Xem toàn bộ nhật ký (log) truy cập và hoạt động của hệ thống. |
| Data Scientist | Đánh giá hiệu năng | Xem dashboard/báo cáo về độ chính xác của mô hình dựa trên phản hồi của người dùng. |
| Data Scientist | Quản lý Mô hình | Giao diện tải lên (upload) file `.pkl` mới thay thế mô hình cũ trực tiếp trên Web. |
| Data Scientist | Quản lý Dữ liệu | Xuất (Export) dữ liệu lịch sử kèm nhãn phản hồi (Đúng/Sai) về máy cá nhân để tái huấn luyện. |
| User | Tính năng Dự đoán | Nhập thông số độ phức tạp mã nguồn và nhận cảnh báo lỗi. |
| User | Gửi phản hồi (Feedback) | Xác nhận kết quả dự đoán của hệ thống là đúng hay sai với thực tế. |
| User | Xem lịch sử | Xem lại danh sách các lần dự đoán của cá nhân. |

*Bảng 1.1: Đặc tả yêu cầu chức năng của hệ thống (Đã cập nhật).*

### 1.3 Use-case tổng quát

```mermaid
flowchart LR
    U[User]
    A[Admin]
    D[Data Scientist]
    subgraph SYS[Hệ thống Dự đoán Lỗi phần mềm]
        F([Gửi phản hồi Đúng/Sai])
        P([Nhập thông số và xem kết quả])
        H([Xem lịch sử dự đoán])
        ACC([Quản lý tài khoản])
        LOG([Giám sát hệ thống])
        E([Xuất dữ liệu phản hồi])
        M([Tải lên file mô hình mới])
        PERF([Theo dõi hiệu năng mô hình])
    end
    U --> F
    U --> P
    U --> H
    A --> ACC
    A --> LOG
    D --> E
    D --> M
    D --> PERF
```

*Hình 1.1: Sơ đồ Use-case tổng quát của hệ thống (chuyển từ hình ở trang 6).*

Trong môi trường công nghiệp thực tế, hệ thống dự đoán lỗi phần mềm đóng vai trò như một bộ lọc được tích hợp vào quy trình Phát triển Phần mềm (Software Development Life Cycle — SDLC). Các Use-case cốt lõi của hệ thống bao gồm:

- **Tối ưu hóa nguồn lực kiểm thử:** Trong các dự án phần mềm quy mô lớn, việc kiểm thử toàn diện mọi module là bất khả thi về mặt thời gian và chi phí. Hệ thống giúp đội ngũ Đảm bảo chất lượng khoanh vùng các module có rủi ro cao (được mô hình đánh dấu là True/Có lỗi). Thay vì dàn trải nguồn lực, các kỹ sư kiểm thử sẽ tập trung viết Test Case và kiểm tra kỹ lưỡng các module bị cảnh báo, giúp tiết kiệm chi phí mà vẫn đảm bảo độ phủ.
- **Kiểm soát chất lượng mã nguồn C trong Hệ thống Nhúng:** Bộ dữ liệu huấn luyện của hệ thống được trích xuất từ mã nguồn C — ngôn ngữ cốt lõi của các phần mềm nhúng, tự động hóa và điều khiển (ví dụ: phần mềm ô tô, thiết bị y tế). Các lỗi phần mềm trong môi trường này thường gây ra hậu quả nghiêm trọng về an toàn. Việc sử dụng công cụ để đo lường độ phức tạp (McCabe, Halstead) và dự đoán lỗi ngay từ giai đoạn phát triển giúp các kỹ sư sớm phát hiện các đoạn code quá phức tạp, khó bảo trì và tiềm ẩn rủi ro tràn bộ nhớ hoặc rẽ nhánh sai.
- **Hỗ trợ đánh giá mã nguồn:** Khi một lập trình viên tạo một Pull Request, hệ thống có thể đóng vai trò như một trợ lý tự động. Nó quét qua các thông số cấu trúc của module mã nguồn mới và đưa ra cảnh báo nếu độ phức tạp vượt ngưỡng an toàn. Dựa vào cảnh báo này, người đánh giá có thể yêu cầu lập trình viên refactor đoạn code đó cho đơn giản và an toàn hơn trước khi đưa vào luồng chính.
- **Model Adaptation & Optimization:** Data Scientist ứng dụng hệ thống này để giám sát hiệu năng mô hình trong thực tế. Bằng cách khai thác kho dữ liệu và phản hồi từ các kỹ sư, Data Scientist tiến hành tái huấn luyện và tinh chỉnh thuật toán, giúp mô hình luôn học hỏi và bám sát các đặc tính kỹ thuật riêng biệt của từng dự án phần mềm cụ thể.

## 2. Thiết kế hệ thống (System Design)

```mermaid
flowchart TB
    U[User] -->|1a. Nhập thông số và gửi Feedback Đúng/Sai| WEB
    A[Admin] -->|1b. Quản lý tài khoản và giám sát hệ thống| WEB
    subgraph CLIENT[Tầng Giao diện Client]
        WEB[Web Application]
    end
    subgraph SERVER[Tầng Xử lý Trung tâm Server]
        API[Web Server / API]
        MODEL[AI Model Module .pkl]
        API -->|3. Truyền dữ liệu Inference| MODEL
        MODEL -->|4. Kết quả dự đoán| API
    end
    WEB <-->|2. HTTP Requests / Responses| API
    API -->|5. Ghi log và Phản hồi Đúng/Sai| STORE[Lưu trữ cục bộ: Logs và Feedbacks CSV]
    DS[Data Scientist] -->|6. Xem hiệu năng và Upload file mô hình mới| WEB
    DS -->|7. Code và Train mô hình| WS
    STORE -.->|8. Trích xuất file CSV để Retrain| WS
    subgraph TRAIN[Môi trường Huấn luyện]
        WS[DS Workspace: Jupyter / Colab]
    end
```

*Hình 2.1: Sơ đồ kiến trúc tổng quan của hệ thống (chuyển từ hình ở trang 8).*

### 2.1 Kiến trúc tổng thể

Hệ thống được cấu thành từ 3 nhóm thành phần chính như sau:

1. **Khối Client:** Chứa Web Application, là nơi User và Admin trực tiếp tương tác. Thành phần này hiển thị biểu mẫu để người dùng nhập thông số mã nguồn và theo dõi kết quả dự đoán trả về từ máy chủ.
2. **Khối Server:** Đây là trung tâm điều phối của toàn bộ hệ thống, bao gồm 2 module con:
   - **Web Server:** Đảm nhận việc cung cấp các API endpoint, tiếp nhận yêu cầu từ Client, xử lý logic nghiệp vụ và ghi nhật ký hệ thống.
   - **AI Model Module (`*.pkl`):** Chứa thuật toán học máy đã được huấn luyện sẵn (ví dụ: Random Forest). File mô hình được nạp trực tiếp vào bộ nhớ của Server để sẵn sàng thực hiện dự đoán.
3. **Môi trường Huấn luyện:** Là môi trường làm việc của Data Scientist, bao gồm DS Workspace (Jupyter / Colab) để phân tích dữ liệu, tinh chỉnh tham số và huấn luyện mô hình.

### 2.2 Luồng hoạt động cơ bản

#### 1. User Workflow

- **Dự đoán:** User truy cập Web Application, nhập thông số code. Web Server nhận yêu cầu, truyền sang AI Model Module để lấy kết quả và phản hồi lên màn hình.
- **Phản hồi:** Người dùng đánh giá kết quả trên giao diện. Web Server sẽ ghi nhận dữ liệu này (gồm thông số đầu vào và nhãn Đúng/Sai) vào file `feedbacks.csv` tại hệ thống lưu trữ cục bộ.

#### 2. Admin Workflow

- Admin truy cập trang quản trị chuyên biệt trên Web Application để cấp phát tài khoản và giám sát toàn bộ log hệ thống. (Admin không tham gia vào luồng nhập thông số code của User).

#### 3. Data Scientist Workflow

- **Thu thập & Retrain:** Thông qua ứng dụng, Data Scientist trích xuất file `feedbacks.csv` chứa các phản hồi Đúng/Sai của người dùng. Dữ liệu này được đưa vào môi trường DS Workspace (Jupyter) để huấn luyện và tinh chỉnh lại thuật toán.
- **Cập nhật hệ thống:** Sau khi xuất file mô hình mới (`*.pkl`), Data Scientist sử dụng chức năng “Upload Mô Hình” trực tiếp trên Web Application. Web Server tiếp nhận file, lưu đè lên mô hình cũ trong AI Model Module và áp dụng ngay cho các dự đoán tiếp theo.

## References

[1] Mustafa Cevik and Tim Menzies. *Software defect prediction dataset (JM1).* Kaggle, 2018. <https://www.kaggle.com/datasets/semustafacevik/software-defect-prediction/data>
