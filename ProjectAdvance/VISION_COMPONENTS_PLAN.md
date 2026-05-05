# Kế hoạch thành phần Computer Vision

Tài liệu này chia nhỏ phần `Computer Vision -> OCR -> LightRAG` thành các module rõ ràng để dễ trình bày với người khác và thuận tiện triển khai theo giai đoạn.

## 1. Mục tiêu

- Bổ sung tầng `Computer Vision` đứng trước OCR.
- Cải thiện chất lượng ảnh camera trước khi OCR.
- Hỗ trợ xác định vùng quan trọng để OCR chính xác hơn.
- Tạo nền cho bài toán nhận diện tài liệu nâng cao trong tương lai.

## 2. Giá trị mang lại

### Giá trị nghiệp vụ

- Chụp tài liệu bằng camera vẫn có thể đưa vào hệ thống.
- Giảm lỗi OCR do ảnh mờ, lệch, tối, chụp nghiêng.
- Hỗ trợ tìm thông tin liên quan từ tài liệu thực tế ngoài hiện trường.
- Tạo nền để mobile app của nhiều cơ quan/đơn vị khác nhau cùng dùng chung một backend AI API.

### Giá trị kỹ thuật

- Tách riêng tầng vision và OCR, dễ bảo trì.
- Cho phép nâng cấp từng phần độc lập.
- Có thể phát triển dần từ rule-based preprocessing đến model-based detection.

## 3. Kiến trúc mục tiêu

Flow tổng quát:

`camera/image/pdf -> vision preprocess -> OCR -> text processing -> LightRAG search/index`

### Ý nghĩa ở mức sản phẩm

- Frontend có thể là web hoặc mobile.
- Mobile app có thể chụp ảnh trực tiếp, upload ảnh từ thư viện, hoặc nhập text để tra cứu.
- Backend vẫn chỉ cần một API platform thống nhất để xử lý OCR, vision, search, index, permission, và workspace isolation.

### Các lớp chính

#### A. Vision layer

- detect document
- crop document
- deskew
- perspective correction
- image enhancement
- quality scoring
- layout/field detection nếu cần

#### B. OCR layer

- `PaddleOCR` là primary
- `Tesseract` là fallback
- `EasyOCR` là fallback cuối nếu giữ cấu hình hiện tại

#### C. RAG layer

- clean text
- normalize text
- chunk text
- search/index theo workspace

## 4. Các module nên tách riêng

### 4.1 Document Detection Module

Nhiệm vụ:

- xác định vùng tài liệu trong ảnh
- loại bỏ nền thừa
- hỗ trợ ảnh có nhiều vật thể

Đầu vào:

- ảnh camera hoặc image upload

Đầu ra:

- vùng tài liệu hoặc ảnh đã crop

### 4.2 Image Enhancement Module

Nhiệm vụ:

- tăng tương phản
- khử nhiễu
- sharpen
- cân bằng sáng tối
- chuẩn hóa ảnh trước OCR

Đầu ra:

- ảnh đã cải thiện chất lượng đọc

### 4.3 Geometry Correction Module

Nhiệm vụ:

- deskew
- rotate
- perspective transform
- chỉnh tài liệu bị chụp nghiêng hoặc cong

### 4.4 Quality Gate Module

Nhiệm vụ:

- phát hiện ảnh mờ
- phát hiện thiếu sáng
- phát hiện mất góc tài liệu
- đánh giá có nên OCR tiếp hay yêu cầu chụp lại

Kết quả:

- `pass`: OCR tiếp
- `warning`: OCR nhưng cảnh báo chất lượng thấp
- `fail`: yêu cầu chụp lại

### 4.5 Layout / Field Detection Module

Nhiệm vụ:

- phát hiện block text
- phát hiện bảng biểu
- phát hiện field quan trọng
- phát hiện khu vực cần OCR trước

Ứng dụng:

- tài liệu biểu mẫu
- tài liệu có layout ổn định
- OCR theo vùng thay vì OCR toàn ảnh

### 4.6 Document Classification Module

Nhiệm vụ:

- phân loại loại tài liệu
- hỗ trợ route sang workspace phù hợp
- hỗ trợ chọn rule xử lý phù hợp

Ví dụ:

- hồ sơ PCCC
- chứng từ kế toán
- tài liệu ngân hàng
- tài liệu nội bộ

## 5. Lộ trình triển khai đề xuất

## Giai đoạn 1 - preprocess cơ bản

### Phạm vi

- crop document
- deskew
- perspective correction
- contrast/denoise

### Mục tiêu

Nâng chất lượng OCR mà chưa cần model vision phức tạp.

## Giai đoạn 2 - quality gate

### Phạm vi

- blur detection
- low-light detection
- edge completeness check

### Mục tiêu

Ngăn ảnh quá xấu đi vào OCR làm giảm chất lượng hệ thống.

## Giai đoạn 3 - layout/region detection

### Phạm vi

- detect vùng text
- detect bảng
- OCR theo vùng

### Mục tiêu

Tăng độ chính xác khi tài liệu có bố cục phức tạp.

## Giai đoạn 4 - document classification và routing

### Phạm vi

- phân loại tài liệu
- đề xuất workspace
- hỗ trợ routing có kiểm soát

### Mục tiêu

Tối ưu trải nghiệm và giảm thao tác thủ công khi tài liệu đa dạng.

## 6. Công nghệ gợi ý

### Mức cơ bản

- `OpenCV`
- `Pillow`
- `numpy`

Phù hợp cho:

- image preprocessing
- deskew
- crop
- contrast / threshold

### Mức nâng cao

- Paddle ecosystem cho detection/document analysis
- model layout detection
- model classification

Phù hợp cho:

- detect field
- detect layout
- classify document type
- routing thông minh hơn

## 7. Tích hợp vào codebase hiện tại

### Hướng 1 - mở rộng strategy hiện có

- mở rộng `ImageStrategy`
- chèn bước vision preprocess trước OCR

### Hướng 2 - tạo strategy riêng cho camera document

- thêm `CameraDocumentStrategy`
- tách rõ use case camera và image thông thường

### Hướng 3 - adapter riêng cho vision

- thêm `CVAdapter` hoặc `DocumentVisionAdapter`
- tách rõ vision logic ra khỏi OCR logic

## 8. Quy tắc bắt buộc

- File dùng để `search` không được tự động `index`.
- Search chỉ chạy trong đúng workspace được chọn.
- Không được cross-workspace retrieval.
- Nếu chất lượng ảnh thấp, phải có cơ chế cảnh báo hoặc từ chối OCR.
- Vision layer chỉ hỗ trợ tiền xử lý và xác định vùng, không thay thế OCR.

## 9. Góc nhìn triển khai sản phẩm

### Mô hình phù hợp

- `một backend AI API dùng chung`
- `nhiều client/app chuyên biệt theo từng cơ quan`

### Ví dụ use case mobile

- chụp trực tiếp hồ sơ giấy từ camera
- upload ảnh biên bản hoặc công văn
- dán text để tra cứu nhanh
- nhận lại câu trả lời kèm nguồn tham chiếu từ workspace phù hợp

### Lợi ích khi giữ mô hình này

- không phải xây lại OCR/RAG cho từng app
- dễ kiểm soát permission tập trung
- dễ mở rộng sang nhiều nhóm khách hàng hoặc cơ quan khác nhau
- backend vẫn giữ nguyên nguyên tắc tách workspace theo dữ liệu

## 10. Tiêu chí hoàn thành theo từng mức

### Mức 1 - usable

- [ ] Có preprocess trước OCR
- [ ] OCR tốt hơn ảnh gốc trong các ca camera phổ biến

### Mức 2 - reliable

- [ ] Có quality gate
- [ ] Có cảnh báo ảnh xấu
- [ ] Có test với dữ liệu thực tế

### Mức 3 - advanced

- [ ] Có layout detection
- [ ] Có OCR theo vùng
- [ ] Có classification hỗ trợ routing

## 11. Tóm tắt để trình bày nhanh

> Hướng nâng cấp là thêm một tầng Computer Vision trước OCR để làm sạch ảnh camera, xác nhận chất lượng tài liệu, phát hiện vùng quan trọng, rồi mới đưa text sang LightRAG để search hoặc index. Cách làm này giữ nguyên kiến trúc hiện tại nhưng nâng mạnh chất lượng đầu vào.
