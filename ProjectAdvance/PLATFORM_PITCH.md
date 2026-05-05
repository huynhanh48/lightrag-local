# Platform Pitch - AI Document Processing Platform

Tài liệu này viết theo kiểu pitch ngắn gọn để trình bày với sếp, đối tác, hoặc khách hàng về giá trị của nền tảng hiện tại và hướng nâng cấp trong tương lai.

## 1. Tóm tắt một câu

> Đây là một AI API Platform xử lý tài liệu thông minh: nhận text, ảnh, PDF, hoặc camera scan; OCR và hiểu nội dung; tra tri thức theo workspace; sau đó có thể tự sinh hồ sơ đầu ra theo mẫu của từng khách hàng trên hạ tầng riêng, an toàn.

## 2. Vấn đề thị trường

Nhiều đơn vị hiện đang gặp các vấn đề chung:

- hồ sơ vẫn xử lý thủ công
- dữ liệu nằm rải rác ở nhiều định dạng
- ảnh chụp giấy tờ khó tra cứu nhanh
- biểu mẫu thường phải điền tay lặp lại
- mỗi đơn vị muốn hệ thống riêng nhưng chi phí xây backend AI từ đầu rất cao
- dữ liệu hồ sơ cá nhân yêu cầu bảo mật cao

## 3. Giải pháp đề xuất

Nền tảng này đóng vai trò **AI API Gateway trung tâm** với các khả năng chính:

- nhận đầu vào từ `text`, `image`, `PDF`, camera scan
- dùng `Computer Vision` để làm sạch tài liệu chụp từ camera
- dùng `OCR` để lấy nội dung chữ
- dùng `LightRAG` để tra tri thức, quy định, mẫu hồ sơ, và hướng dẫn điền form
- dùng `OpenClaw` để tạo file đầu ra theo template
- tách dữ liệu theo `workspace` hoặc `tenant VPS riêng`

## 4. Điểm mạnh cốt lõi

### 4.1 Một nền tảng dùng chung, nhiều ứng dụng dùng lại

- công ty chỉ cần duy trì một backend AI platform
- có thể triển khai cho web, mobile, desktop agent, scanner workflow
- không cần xây lại toàn bộ OCR/RAG cho từng khách hàng

### 4.2 Phù hợp cho nhiều cơ quan/đơn vị khác nhau

- mỗi đơn vị có workspace riêng
- mỗi đơn vị có template hồ sơ riêng
- mỗi đơn vị có thể có VPS riêng nếu cần bảo mật cao

### 4.3 Đi từ tra cứu tài liệu sang tự động hóa hồ sơ

Không chỉ dừng ở:

- tra cứu tài liệu
- OCR văn bản

Mà có thể nâng cấp sang:

- trích xuất thông tin hồ sơ
- đối chiếu mẫu biểu
- tự điền form
- sinh file hồ sơ hoàn chỉnh

## 5. Use case tiêu biểu

### Use case 1 - Tra cứu tài liệu từ ảnh chụp

Người dùng chụp ảnh tài liệu bằng điện thoại hoặc máy cá nhân:

- hệ thống OCR nội dung
- tìm thông tin liên quan trong workspace
- trả câu trả lời kèm nguồn tham chiếu

### Use case 2 - Tự động tạo hồ sơ từ giấy tờ quét

Ví dụ hồ sơ đăng ký lái xe:

- khách hàng quét CCCD và giấy tờ liên quan
- hệ thống OCR + trích field
- LightRAG xác định mẫu hồ sơ và rule điền
- OpenClaw tạo file hồ sơ mới đã điền thông tin

### Use case 3 - Mô hình triển khai cho từng cơ quan

- công ty cung cấp một nền tảng chung
- mỗi cơ quan dùng app riêng hoặc local agent riêng
- dữ liệu và file đầu ra nằm trong workspace hoặc VPS riêng của tenant đó

## 6. Luồng giá trị sản phẩm

```mermaid
flowchart LR
    A[Text / Image / PDF / Camera] --> B[Vision + OCR]
    B --> C[Field Extraction]
    C --> D[LightRAG Knowledge / Rules / Templates]
    D --> E[OpenClaw Document Generation]
    E --> F[Completed File / Search Result]
```

## 7. Kiến trúc thương mại hóa

### Mức 1 - API Platform dùng chung

- một hệ thống API trung tâm
- nhiều client/app gọi vào
- phù hợp khi khách hàng chưa yêu cầu tách hạ tầng mạnh

### Mức 2 - Multi-tenant theo workspace

- dữ liệu tri thức tách theo workspace
- vẫn dùng lõi chung về OCR, RAG, model
- phù hợp cho phần lớn use case doanh nghiệp

### Mức 3 - Tenant VPS riêng

- mỗi khách hàng/cơ quan có VPS riêng
- template, file input, file output nằm riêng
- phù hợp cho hồ sơ nhạy cảm hoặc khách hàng yêu cầu bảo mật cao

## 8. Giá trị bán hàng

### Với khách hàng

- giảm thao tác thủ công
- tăng tốc xử lý hồ sơ
- tận dụng camera/scanner sẵn có
- không cần xây AI system từ đầu
- dữ liệu có thể tách riêng, dễ yên tâm hơn về bảo mật

### Với công ty triển khai

- tái sử dụng lõi công nghệ chung
- mở rộng được nhiều khách hàng từ một nền tảng
- dễ thêm gói dịch vụ theo mức bảo mật hoặc mức tự động hóa
- có thể phát triển dần từ tra cứu tài liệu sang hệ thống tạo hồ sơ thông minh

## 9. Khác biệt so với cách làm thông thường

### Cách làm thông thường

- OCR rời rạc
- file nằm phân tán
- template điền tay
- khó kiểm soát quyền theo workspace/tenant

### Cách làm của nền tảng này

- OCR + RAG + rule + template generation trong một flow thống nhất
- có thể dùng camera trực tiếp
- có thể mở rộng theo tenant riêng
- có khả năng sinh hồ sơ đầu ra chứ không chỉ đọc text

## 10. Điểm nhấn về bảo mật

- tách workspace theo từng đơn vị
- có thể nâng lên tenant VPS riêng
- file đầu vào và đầu ra có thể lưu trong folder riêng của từng tenant
- OpenClaw không cần public trực tiếp
- API gateway đóng vai trò lớp điều phối và kiểm soát truy cập

## 11. Cách trình bày demo ngắn

### Demo 1 - tra cứu từ ảnh

1. chụp ảnh một tài liệu giấy
2. hệ thống OCR và tìm thông tin liên quan
3. trả câu trả lời có nguồn

### Demo 2 - tự động điền hồ sơ

1. quét giấy tờ cá nhân
2. hệ thống trích field
3. chọn mẫu hồ sơ phù hợp
4. sinh file đầu ra đã điền

### Demo 3 - tenant riêng

1. chọn một tenant/workspace khác
2. dùng template khác
3. chứng minh dữ liệu không lẫn giữa các tenant

## 12. Câu chốt khi pitch

> Chúng tôi không chỉ xây một chatbot hay một công cụ OCR. Chúng tôi đang xây một AI Document Processing Platform có thể tái sử dụng cho nhiều cơ quan và nhiều ứng dụng khác nhau, từ tra cứu tài liệu đến tự động sinh hồ sơ, trong khi vẫn giữ được khả năng tách dữ liệu và tăng mức bảo mật theo từng khách hàng.
