# ProjectAdvance

Thư mục này lưu các tài liệu định hướng mở rộng cho dự án để theo dõi roadmap kỹ thuật trong tương lai.

## Danh sách tài liệu

Các tài liệu dưới đây được chia theo 3 mục đích rõ ràng để dễ trình bày:

- **Phân tích thiếu sót hiện tại**
- **Thiết kế/roadmap nâng cấp**
- **Kiểm thử và đánh giá chất lượng**

### 1. `PADDLE_DOCX_GAPS.md`

Nội dung chính:

- hiện trạng `paddlepaddle` / `PaddleOCR` trong project
- các thiếu sót hiện tại về hỗ trợ `.docx`
- roadmap bổ sung `python-docx`, `DocxStrategy`, permission, test
- hướng mở rộng `Computer Vision -> OCR -> LightRAG`
- checklist phát triển để tự cập nhật dần

Phù hợp khi cần:

- xem những gì còn thiếu trước khi hỗ trợ DOCX
- lên kế hoạch nâng cấp OCR
- kiểm tra các việc còn phải làm cho pipeline tài liệu nâng cao

### 2. `CV_OCR_RAG_FLOW.md`

Nội dung chính:

- sơ đồ luồng tổng quát `Computer Vision -> OCR -> LightRAG`
- flow `search` từ ảnh tài liệu
- flow `index` tài liệu camera vào tri thức
- flow kiểm tra chất lượng ảnh trước OCR
- flow detect vùng quan trọng rồi OCR theo vùng
- flow phân loại tài liệu rồi route workspace

Phù hợp khi cần:

- hình dung kiến trúc xử lý tài liệu camera
- trao đổi thiết kế với team
- dùng làm nền để triển khai adapter/strategy/pipeline mới

### 3. `IMPLEMENT_DOCX_PLAN.md`

Nội dung chính:

- mục tiêu triển khai hỗ trợ `.docx`
- phạm vi trong/ngoài scope
- roadmap theo từng giai đoạn
- file dự kiến cần chỉnh sửa
- rủi ro, tiêu chí hoàn thành, tóm tắt để trình bày nhanh

Phù hợp khi cần:

- trình bày kế hoạch bổ sung DOCX với team
- chia task cho dev
- theo dõi tiến độ triển khai theo giai đoạn

### 4. `VISION_COMPONENTS_PLAN.md`

Nội dung chính:

- chia nhỏ tầng Computer Vision thành các module
- mô tả vai trò từng module trước OCR
- roadmap nâng cấp từ preprocess cơ bản tới classification/routing
- gợi ý công nghệ và cách tích hợp vào codebase hiện tại

Phù hợp khi cần:

- trình bày thiết kế kỹ thuật phần vision
- giải thích kiến trúc với stakeholder
- phân rã module để triển khai dần

### 5. `TEST_CASES_CAMERA_DOCS.md`

Nội dung chính:

- bộ test cho tài liệu chụp từ camera
- nhóm ca kiểm thử theo chất lượng ảnh, hình học, cấu trúc tài liệu, hành vi hệ thống
- bảng mẫu ghi kết quả
- tiêu chí đánh giá khi demo hoặc trình bày

Phù hợp khi cần:

- chuẩn bị test/demo với người khác
- so sánh trước/sau khi nâng cấp pipeline
- chuẩn hóa tiêu chí đánh giá chất lượng

### 6. `TENANT_VPS_OPENCLAW_ARCHITECTURE.md`

Nội dung chính:

- mô hình mỗi tenant/user có VPS riêng
- vai trò của API Gateway, LightRAG, OpenClaw, và storage tenant
- flow tạo hồ sơ đầu ra từ tài liệu quét
- nguyên tắc bảo mật và tenant isolation
- use case điền hồ sơ như đơn đăng ký lái xe

Phù hợp khi cần:

- trình bày kiến trúc bảo mật cho khách hàng
- giải thích mô hình triển khai theo tenant riêng
- thuyết minh cách sinh file hồ sơ đầu ra qua OpenClaw

### 7. `PLATFORM_PITCH.md`

Nội dung chính:

- bản pitch ngắn gọn về nền tảng
- vấn đề thị trường, giải pháp, use case, giá trị bán hàng
- điểm khác biệt của mô hình OCR + RAG + document generation
- cách trình bày demo và câu chốt khi pitch

Phù hợp khi cần:

- trình bày ý tưởng cho sếp hoặc khách hàng
- nói nhanh về giá trị sản phẩm
- dùng làm nền cho slide hoặc proposal

## Cách dùng thư mục này

- Cập nhật `PADDLE_DOCX_GAPS.md` khi phát hiện thiếu sót mới.
- Cập nhật `CV_OCR_RAG_FLOW.md` khi thay đổi flow xử lý ảnh/tài liệu.
- Cập nhật `IMPLEMENT_DOCX_PLAN.md` khi thay đổi scope hoặc tiến độ phần DOCX.
- Cập nhật `VISION_COMPONENTS_PLAN.md` khi thay đổi thiết kế vision layer.
- Cập nhật `TEST_CASES_CAMERA_DOCS.md` khi có bộ dữ liệu test thực tế mới.
- Thêm file mới vào thư mục này nếu sau này có roadmap riêng cho:
  - layout analysis
  - table extraction
  - document classification
  - multi-workspace routing có kiểm soát

## Gợi ý cách trình bày với người khác

### Nếu trình bày tổng quan

- bắt đầu từ `PADDLE_DOCX_GAPS.md`
- sau đó mở `CV_OCR_RAG_FLOW.md`

### Nếu trình bày kế hoạch triển khai

- dùng `IMPLEMENT_DOCX_PLAN.md`
- dùng `VISION_COMPONENTS_PLAN.md`
- dùng `TENANT_VPS_OPENCLAW_ARCHITECTURE.md` nếu muốn nhấn mạnh bảo mật và tenant isolation

### Nếu trình bày chất lượng và khả năng demo

- dùng `TEST_CASES_CAMERA_DOCS.md`

### Nếu trình bày kiến trúc sản phẩm cho khách hàng

- bắt đầu từ `README.md`
- giải thích flow bằng `CV_OCR_RAG_FLOW.md`
- chốt mô hình bảo mật bằng `TENANT_VPS_OPENCLAW_ARCHITECTURE.md`

### Nếu cần pitch ngắn, dễ hiểu

- dùng `PLATFORM_PITCH.md`

## Điểm mạnh nên nhấn khi trình bày

### 1. Một API gateway, nhiều kiểu ứng dụng sử dụng lại

- Hệ thống có thể đóng vai trò một `AI API Gateway` dùng chung.
- Sau này công ty chỉ cần duy trì **một hệ thống API chính**.
- Các ứng dụng khác nhau có thể cùng gọi vào API này mà không cần xây lại toàn bộ backend AI.

### 2. Phù hợp để làm mobile app cho nhiều cơ quan/đơn vị khác nhau

- Có thể phát triển các ứng dụng mobile riêng theo từng cơ quan hoặc nhóm khách hàng.
- Mobile app chỉ cần tập trung vào giao diện và luồng nghiệp vụ đặc thù.
- Phần AI, OCR, RAG, workspace, permission vẫn dùng chung từ backend hiện tại.

### 3. Hỗ trợ nhiều kiểu đầu vào ngay từ một nền tảng

- người dùng có thể nhập `text`
- upload `image`
- chụp ảnh trực tiếp từ camera/mobile
- upload `pdf`
- về sau có thể thêm `docx`

Điểm này rất phù hợp cho các use case như:

- tra cứu hồ sơ
- đối chiếu tài liệu hiện trường
- chụp tài liệu giấy rồi hỏi thông tin liên quan
- tìm văn bản tương tự hoặc cùng chủ đề trong workspace

### 4. Tách dữ liệu theo workspace nên dễ phục vụ nhiều đơn vị

- Mỗi cơ quan hoặc nhóm nghiệp vụ có thể dùng workspace riêng.
- Vẫn dùng chung model/OCR/API platform nhưng không trộn dữ liệu tri thức.
- Đây là điểm mạnh khi triển khai cho nhiều đơn vị có tài liệu nhạy cảm khác nhau.

### 5. Có thể mở rộng đa kênh nhưng vẫn giữ lõi thống nhất

- web admin
- web client
- mobile app
- N8N / workflow automation
- hệ thống nội bộ hoặc cổng tích hợp đối tác

Tất cả đều có thể đi qua cùng một lớp API, permission, và workspace control.

## Mẫu cách nói ngắn để trình bày

> Điểm mạnh của kiến trúc này là công ty chỉ cần xây một AI API Platform trung tâm. Từ nền này có thể linh hoạt làm web, mobile, hoặc tích hợp cho nhiều cơ quan khác nhau. Người dùng chỉ cần nhập text, upload ảnh, chụp ảnh trực tiếp, hoặc gửi PDF để tra cứu tài liệu; còn phần OCR, Computer Vision, và LightRAG sẽ được xử lý thống nhất ở backend, đồng thời dữ liệu vẫn được tách riêng theo từng workspace.
