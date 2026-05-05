# Kế hoạch triển khai hỗ trợ DOCX

Tài liệu này tách riêng phần triển khai `.docx` thành các mục rõ ràng để dễ trình bày, phân công, và theo dõi tiến độ.

## 1. Mục tiêu

- Bổ sung khả năng nhận file `.docx` vào pipeline hiện tại.
- Cho phép dùng `.docx` cho cả `search` và `index` theo đúng quyền.
- Tái sử dụng kiến trúc đang có: `Adapter -> Strategy -> Pipeline -> Workspace LightRAG`.
- Giữ nguyên nguyên tắc workspace isolation của dự án.

## 2. Giá trị mang lại

### Đối với nghiệp vụ

- Hỗ trợ thêm một định dạng tài liệu phổ biến của doanh nghiệp.
- Giảm phụ thuộc vào PDF khi tài liệu gốc ở dạng Word.
- Dễ số hóa quy trình nhập tri thức nội bộ từ file soạn thảo.

### Đối với kỹ thuật

- Mở rộng input pipeline mà không phá kiến trúc hiện tại.
- Tạo nền để hỗ trợ các định dạng Office khác sau này.
- Có thể tái dùng cho cả API `search-file` và `documents`.

## 3. Phạm vi triển khai

### Trong phạm vi

- đọc text từ `.docx`
- đọc paragraph
- đọc bảng (`table`)
- đưa text vào search/index pipeline
- validate loại file `.docx`
- thêm rule permission nếu cần

### Ngoài phạm vi giai đoạn đầu

- chỉnh sửa file Word
- render giữ nguyên định dạng phức tạp
- OCR toàn bộ layout Word phức tạp
- xử lý macro hoặc file `.doc`

## 4. Kiến trúc đề xuất

Flow mục tiêu:

`docx file -> DocxStrategy -> extracted text -> clean/chunk -> search or index -> workspace LightRAG`

### Thành phần mới đề xuất

- `python-docx` để đọc nội dung file Word
- `DocxStrategy` để chuẩn hóa đầu vào `.docx`
- mở rộng `InputProcessor` để nhận input type `docx`
- mở rộng router/schema/validation tương ứng

## 5. Roadmap triển khai theo giai đoạn

## Giai đoạn 1 - hỗ trợ DOCX cơ bản

### Mục tiêu

Cho hệ thống đọc được nội dung text cơ bản từ file `.docx`.

### Việc cần làm

- [ ] thêm `python-docx` vào `requirements.txt`
- [ ] tạo `DocxStrategy`
- [ ] đọc text từ `paragraphs`
- [ ] đọc text từ `tables`
- [ ] gộp text thành output chuẩn

### Kết quả mong đợi

- Có thể trích text từ file Word thông thường.
- Text đầu ra có thể đưa sang search/index pipeline.

## Giai đoạn 2 - nối vào API và pipeline hiện tại

### Mục tiêu

Cho phép `.docx` trở thành một input type hợp lệ của hệ thống.

### Việc cần làm

- [ ] đăng ký `docx` trong `InputProcessor`
- [ ] cập nhật endpoint nhận file
- [ ] thêm validate MIME type / extension
- [ ] cập nhật schema hoặc request model nếu cần
- [ ] cập nhật rule permission cho DOCX

### Kết quả mong đợi

- API có thể nhận `.docx` giống các input type khác.
- Quyền truy cập vẫn được kiểm soát đúng.

## Giai đoạn 3 - DOCX có ảnh nhúng

### Mục tiêu

Đọc được nội dung từ file Word chứa cả text thường và ảnh có chữ.

### Việc cần làm

- [ ] trích ảnh nhúng trong `.docx`
- [ ] gọi `OCRAdapter` trên ảnh cần OCR
- [ ] gộp text Word + text OCR
- [ ] xử lý tránh trùng nội dung

### Kết quả mong đợi

- File Word chứa scan/ảnh vẫn có thể khai thác thêm thông tin.

## Giai đoạn 4 - hardening và test

### Mục tiêu

Đảm bảo tính ổn định trước khi dùng thực tế.

### Việc cần làm

- [ ] test file Word nhiều paragraph
- [ ] test file Word có table
- [ ] test file Word có ảnh nhúng
- [ ] test permission và validate file
- [ ] test search/index end-to-end

### Kết quả mong đợi

- Có cơ sở xác nhận tính đúng đắn trước khi mở rộng sản xuất.

## 6. File dự kiến cần chỉnh sửa

### Bắt buộc

- `requirements.txt`
- `RAGOrchestrator/InputProcessor/`
- `app/services/container.py`
- router/schema liên quan tới upload/search/index

### Có thể cần thêm

- permission/config model
- test folder cho DOCX
- README tài liệu hướng dẫn sử dụng input mới

## 7. Rủi ro và lưu ý

### Rủi ro kỹ thuật

- `.docx` có cấu trúc đa dạng, không phải file nào cũng sạch.
- Bảng trong Word có thể gây mất ngữ cảnh nếu chỉ nối text thô.
- Ảnh nhúng trong `.docx` có thể cần OCR riêng.

### Lưu ý kiến trúc

- File dùng cho `search` không được tự động `index`.
- Chỉ được search/index vào đúng workspace được chọn.
- Không đưa logic OCR trực tiếp vào `DocxStrategy` nếu có thể tách qua `OCRAdapter`.

## 8. Tiêu chí hoàn thành

- [ ] Hệ thống nhận `.docx` hợp lệ
- [ ] Trích được text paragraph
- [ ] Trích được text table
- [ ] Nối được vào search pipeline
- [ ] Nối được vào index pipeline
- [ ] Có validate loại file
- [ ] Có test cơ bản
- [ ] Có cập nhật tài liệu hướng dẫn

## 9. Tóm tắt để trình bày nhanh

> Dự án hiện chưa hỗ trợ `.docx`. Hướng nâng cấp là thêm `python-docx` + `DocxStrategy`, nối vào pipeline hiện tại, kiểm soát permission giống các loại input khác, rồi mở rộng dần sang ảnh nhúng và OCR nếu cần.
