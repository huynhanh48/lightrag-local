# PaddlePaddle / PaddleOCR / DOCX gaps

Tài liệu này ghi lại các thiếu sót hiện tại liên quan tới OCR và DOCX để có thể cập nhật dần về sau.

## 1. Hiện trạng đã có

- `paddlepaddle` đang được dùng làm runtime cho `PaddleOCR`.
- OCR hiện phục vụ chủ yếu cho `image` và `pdf scan`.
- Chuỗi fallback OCR hiện tại: `PaddleOCR -> Tesseract -> EasyOCR`.
- Các điểm cấu hình liên quan đang có sẵn:
  - `app/core/config.py`
  - `app/services/container.py`
  - `RAGOrchestrator/Adapters/ocr_adapter.py`

## 2. Thiếu sót hiện tại

### 2.1 Chưa hỗ trợ DOCX

- Chưa có thư viện đọc `.docx` trong `requirements.txt`.
- Chưa có strategy xử lý input loại `docx`.
- Chưa có flow tách text từ file Word để đưa vào search/index.
- Chưa có router/schema nào khai báo rõ DOCX là input hợp lệ.

### 2.2 OCR hiện mới dừng ở mức lấy text cơ bản

- `PaddleOCR` hiện chỉ được dùng để lấy text line-by-line từ ảnh/PDF scan.
- Chưa khai thác các khả năng nâng cao như:
  - document layout
  - table structure
  - orientation / unwarping nâng cao
  - output metadata giàu hơn như box, score, vùng text

### 2.3 Chưa có flow DOCX + OCR ảnh nhúng

- Nếu file `.docx` chứa ảnh scan hoặc ảnh chụp văn bản, hiện chưa có pipeline:
  - extract ảnh từ DOCX
  - OCR ảnh bằng PaddleOCR
  - gộp text OCR với text thường của DOCX

### 2.4 Chưa có cấu hình/quyền riêng cho DOCX

- Chưa có cờ như `can_use_docx` trong permission model.
- Chưa có allow-list input type cho DOCX ở mức workspace/client.
- Chưa có validate dung lượng/quy tắc riêng cho file Word.

### 2.5 Chưa có test cho nhánh DOCX

- Chưa có test parse `.docx`.
- Chưa có test search/update với input DOCX.
- Chưa có test cho trường hợp DOCX có bảng, nhiều paragraph, hoặc ảnh nhúng.

## 3. Hướng triển khai đề xuất

## Giai đoạn 1 - đọc DOCX cơ bản

- [ ] Thêm thư viện `python-docx` vào `requirements.txt`.
- [ ] Tạo `DocxStrategy` trong pipeline input.
- [ ] Đọc text từ:
  - [ ] paragraphs
  - [ ] tables
- [ ] Chuẩn hóa output text để tái dùng chung với search/index.

## Giai đoạn 2 - nối DOCX vào hệ thống hiện tại

- [ ] Đăng ký `docx` trong `InputProcessor`.
- [ ] Cho phép endpoint search/index nhận `docx`.
- [ ] Bổ sung validate MIME type / extension cho `.docx`.
- [ ] Cập nhật permission nếu cần thêm `can_use_docx`.

## Giai đoạn 3 - DOCX có ảnh nhúng

- [ ] Trích ảnh nhúng từ `.docx`.
- [ ] Gọi `OCRAdapter` cho từng ảnh cần OCR.
- [ ] Gộp text từ Word + text OCR thành một output thống nhất.
- [ ] Tránh index trùng nội dung khi ảnh chỉ là bản chụp lại cùng đoạn text.

## Giai đoạn 4 - nâng cấp PaddleOCR

- [ ] Đánh giá có cần lưu thêm `confidence score`.
- [ ] Đánh giá có cần lưu `bounding boxes` cho trace/source tốt hơn.
- [ ] Xem xét hỗ trợ layout/table OCR nếu use case tài liệu yêu cầu.
- [ ] Xem xét chuyển CPU sang GPU khi `OCR_USE_GPU=true` và môi trường phù hợp.

## 4. File dự kiến cần chạm khi triển khai

- `requirements.txt`
  - thêm thư viện đọc DOCX.
- `RAGOrchestrator/InputProcessor/`
  - thêm `DocxStrategy`.
- `app/services/container.py`
  - đăng ký strategy mới vào `InputProcessor`.
- Router/schema liên quan đến upload/search/index
  - mở rộng input types hợp lệ nếu muốn nhận DOCX.
- Permission / config
  - thêm rule nếu muốn kiểm soát DOCX riêng.
- Test files
  - thêm ca kiểm thử cho parse/search/index bằng DOCX.

## 5. Flow mục tiêu sau khi hoàn thiện

### DOCX text thường

`docx -> python-docx extract text -> clean/chunk -> search or index`

### DOCX có ảnh cần OCR

`docx -> extract text + extract images -> PaddleOCR -> merge text -> clean/chunk -> search or index`

## 6. Checklist tự cập nhật sau mỗi lần làm

- [ ] Đã thêm support `.docx`
- [ ] Đã đọc được paragraph
- [ ] Đã đọc được table
- [ ] Đã nối vào search pipeline
- [ ] Đã nối vào update/index pipeline
- [ ] Đã xử lý permission cho DOCX
- [ ] Đã xử lý ảnh nhúng trong DOCX
- [ ] Đã có test
- [ ] Đã cập nhật README nếu public behavior thay đổi

## 7. Ghi chú ngắn

- `paddlepaddle` trong project này không phải phần chat/RAG chính; nó chủ yếu phục vụ OCR thông qua `PaddleOCR`.
- `python-docx` phù hợp để đọc text cấu trúc Word, nhưng không thay thế OCR cho ảnh scan nằm trong tài liệu.

## 8. Thông tin mở rộng - hướng nâng cấp Computer Vision -> OCR -> LightRAG

Phần này ghi lại hướng mở rộng sau này nếu dự án cần nhận diện tài liệu từ camera, xác nhận hình ảnh bằng computer vision, rồi mới đưa qua OCR và LightRAG.

### 8.1 Có thể làm được và phù hợp với kiến trúc hiện tại

- Có thể bổ sung một tầng `Computer Vision` đứng trước `OCR`.
- Kiến trúc hiện tại đã có `Adapter`, `Strategy`, `Pipeline`, nên có thể mở rộng mà không phá flow chính.
- Mục tiêu là cải thiện chất lượng đầu vào cho OCR và tăng độ chính xác khi search/index từ ảnh camera.

### 8.2 Flow tổng quát đề xuất

`camera image -> computer vision preprocess/validate -> OCR -> extracted text -> LightRAG search or index`

### 8.3 Hai hướng use case chính

#### A. Index tài liệu camera vào LightRAG

Mục tiêu: số hóa tài liệu giấy chụp từ camera để đưa vào workspace tương ứng.

Flow:

`camera image -> CV preprocess -> OCR -> clean/chunk -> selected workspace -> LightRAG insert`

#### B. Search thông tin liên quan từ ảnh tài liệu

Mục tiêu: user chụp một tài liệu, hệ thống OCR nội dung rồi đi tìm thông tin liên quan trong workspace.

Flow:

`camera image -> CV preprocess -> OCR -> query text -> selected workspace -> LightRAG search -> answer with sources`

### 8.4 Computer Vision có thể làm gì trước OCR

- phát hiện vùng giấy/tài liệu trong ảnh
- crop tài liệu khỏi nền
- sửa méo phối cảnh
- xoay đúng chiều
- tăng tương phản
- khử nhiễu / sharpen
- kiểm tra ảnh mờ, tối, thiếu góc
- phát hiện nhiều tài liệu trong cùng một ảnh

### 8.5 Computer Vision có thể làm gì để chọn vùng OCR tốt hơn

- phát hiện vùng chứa text chính
- phát hiện block tiêu đề
- phát hiện bảng biểu
- phát hiện vùng form/field quan trọng
- phát hiện chữ ký, con dấu nếu cần kiểm tra ngữ cảnh tài liệu
- chỉ OCR những vùng liên quan thay vì cả ảnh

### 8.6 Giới hạn cần hiểu đúng

- `Computer Vision` không thay thế OCR.
- `Computer Vision` giúp làm sạch ảnh và xác định vùng cần đọc.
- `OCR` mới là bước biến ảnh thành text.
- `LightRAG` dùng text sau OCR để search hoặc index theo workspace.

### 8.7 Kiến trúc mở rộng đề xuất

#### Lớp 1 - Vision layer

- document detection
- alignment / deskew
- perspective correction
- image enhancement
- quality scoring
- field/layout detection nếu cần

#### Lớp 2 - OCR layer

- `PaddleOCR` là engine chính
- `Tesseract` / `EasyOCR` vẫn có thể giữ làm fallback

#### Lớp 3 - RAG layer

- clean text
- chunk text
- search/index theo workspace
- trả lời kèm nguồn

Flow tổng quát:

`Camera/Image/PDF -> Vision -> OCR -> Text Processing -> Workspace LightRAG -> Search/Index`

### 8.8 Gợi ý thiết kế trong codebase

- Có thể thêm `CVAdapter` hoặc `DocumentVisionAdapter`.
- Có thể mở rộng `ImageStrategy` để chạy vision preprocess trước OCR.
- Hoặc tạo strategy riêng như `CameraDocumentStrategy` nếu muốn tách use case camera khỏi image thông thường.
- Nên giữ `OCRAdapter` là lớp chịu trách nhiệm OCR, tránh trộn logic vision vào OCR.

### 8.9 Roadmap triển khai gợi ý

#### Giai đoạn 1 - preprocess tài liệu camera

- [ ] detect document boundary
- [ ] crop document
- [ ] deskew / perspective transform
- [ ] denoise / contrast enhancement
- [ ] blur / low-light validation

#### Giai đoạn 2 - quality gate trước OCR

- [ ] chấm điểm chất lượng ảnh
- [ ] trả cảnh báo nếu ảnh quá mờ/tối/lệch
- [ ] quyết định có OCR tiếp hay yêu cầu chụp lại

#### Giai đoạn 3 - detect vùng quan trọng

- [ ] detect vùng text chính
- [ ] detect table/form fields
- [ ] OCR theo vùng
- [ ] gộp kết quả OCR theo cấu trúc hợp lý

#### Giai đoạn 4 - classification và routing

- [ ] phân loại loại tài liệu
- [ ] chọn workspace phù hợp
- [ ] chọn prompt/rule OCR phù hợp theo loại tài liệu

### 8.10 Quy tắc bắt buộc khi tích hợp thêm CV

- File ảnh dùng để `search` không được tự động `index`.
- Chỉ query đúng workspace được chọn.
- Không được retrieve dữ liệu từ workspace khác.
- Nếu OCR không đủ rõ hoặc CV đánh giá ảnh quá kém, nên trả kết quả kiểu `không đủ dữ liệu` hoặc yêu cầu ảnh tốt hơn.
- CV chỉ là tầng hỗ trợ trước OCR/RAG, không được phá vỡ rule workspace isolation.

### 8.11 Gợi ý công nghệ để triển khai

#### Nhẹ, dễ bắt đầu

- `OpenCV`
- `Pillow`
- `numpy`

Phù hợp cho:

- crop
- deskew
- threshold
- perspective transform
- tăng chất lượng ảnh trước OCR

#### Nâng cao hơn

- Paddle ecosystem cho document analysis / detection
- model detect layout / field / table / stamp / signature

Phù hợp cho:

- detect page
- detect field quan trọng
- classify document type
- OCR có định hướng theo layout

### 8.12 Checklist mở rộng sau này

- [ ] Đã có tầng `Computer Vision` trước OCR
- [ ] Đã hỗ trợ ảnh tài liệu từ camera
- [ ] Đã có bước crop/deskew/perspective correction
- [ ] Đã có quality validation trước OCR
- [ ] Đã có detect vùng quan trọng trước OCR
- [ ] Đã nối flow CV -> OCR -> LightRAG cho `search`
- [ ] Đã nối flow CV -> OCR -> LightRAG cho `index`
- [ ] Đã giữ đúng rule không auto-index file query
- [ ] Đã có test cho ảnh camera thực tế
