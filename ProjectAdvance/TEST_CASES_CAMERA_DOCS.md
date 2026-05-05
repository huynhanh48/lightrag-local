# Test cases cho tài liệu camera

Tài liệu này dùng để mô tả bộ test thực tế cho pipeline `Computer Vision -> OCR -> LightRAG`, giúp dễ trình bày chất lượng hệ thống với người khác.

## 1. Mục tiêu

- Chuẩn hóa các ca kiểm thử cho tài liệu chụp từ camera.
- Đánh giá hiệu quả của vision preprocess và OCR.
- Làm căn cứ so sánh trước/sau khi nâng cấp pipeline.

## 2. Nhóm test chính

### Nhóm A - chất lượng ảnh cơ bản

- [ ] ảnh rõ, đủ sáng
- [ ] ảnh hơi mờ
- [ ] ảnh thiếu sáng
- [ ] ảnh quá sáng
- [ ] ảnh bị nhiễu
- [ ] ảnh bị đổ bóng

### Nhóm B - hình học tài liệu

- [ ] ảnh chụp thẳng
- [ ] ảnh chụp nghiêng
- [ ] ảnh bị lệch góc mạnh
- [ ] ảnh bị mất một góc tài liệu
- [ ] ảnh có nền phức tạp

### Nhóm C - cấu trúc tài liệu

- [ ] tài liệu chỉ có text
- [ ] tài liệu có bảng
- [ ] tài liệu có form/field
- [ ] tài liệu có con dấu/chữ ký
- [ ] tài liệu có nhiều block nội dung

### Nhóm D - hành vi hệ thống

- [ ] search từ ảnh không auto-index
- [ ] index chỉ cho user có quyền
- [ ] chỉ search/index trong đúng workspace
- [ ] ảnh quá kém phải trả cảnh báo hợp lý

## 3. Chỉ số nên theo dõi

- OCR có đọc ra text hay không
- text có đủ để search/index không
- ảnh có bị từ chối đúng lý do không
- kết quả search có ra nguồn đúng workspace không
- tỷ lệ cải thiện khi có preprocess vision

## 4. Mẫu bảng ghi kết quả

| Test ID | Loại ảnh | Mô tả | Vision pass/warn/fail | OCR usable | Search/Index usable | Ghi chú |
| ------ | -------- | ----- | --------------------- | ---------- | ------------------- | ------- |
| CAM-01 | Rõ đẹp | Ảnh chụp thẳng, sáng đủ | pass | yes | yes | baseline |
| CAM-02 | Mờ nhẹ | Ảnh hơi rung tay | warn | partial | partial | cần sharpen |
| CAM-03 | Lệch góc | Chụp nghiêng 30-45 độ | pass | yes | yes | deskew có tác dụng |
| CAM-04 | Thiếu sáng | Góc tối, bóng đổ | warn | partial | partial | cần enhance |
| CAM-05 | Quá xấu | Mất góc + mờ nặng | fail | no | no | yêu cầu chụp lại |

## 5. Tiêu chí đánh giá khi trình bày

- Có chứng minh vision preprocess cải thiện OCR.
- Có chứng minh OCR output đủ tốt để đi vào LightRAG.
- Có chứng minh hệ thống không vi phạm workspace isolation.
- Có chứng minh ảnh xấu bị chặn hoặc cảnh báo đúng.

## 6. Tóm tắt để trình bày nhanh

> Bộ test camera giúp chứng minh rằng pipeline mới không chỉ đọc được ảnh đẹp mà còn xử lý được các tình huống thực tế như ảnh nghiêng, mờ, tối, có bảng biểu, và vẫn giữ đúng rule search/index của hệ thống.
