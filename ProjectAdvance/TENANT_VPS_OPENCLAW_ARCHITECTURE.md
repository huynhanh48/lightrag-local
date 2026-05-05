# Kiến trúc Tenant VPS + OpenClaw + LightRAG

Tài liệu này mô tả hướng triển khai khi mỗi khách hàng hoặc mỗi cơ quan có `VPS riêng`, có `folder file riêng`, có `template riêng`, và dùng `OpenClaw` để tạo file đầu ra sau khi dữ liệu đi qua OCR, LightRAG, và pipeline xử lý hồ sơ.

## 1. Mục tiêu

- Đảm bảo bảo mật dữ liệu theo từng tenant/user.
- Cho phép mỗi khách hàng có không gian file và template riêng.
- Dùng một nền tảng AI chung nhưng vẫn cô lập dữ liệu và luồng xử lý.
- Tận dụng `LightRAG` để tra tri thức, chọn mẫu, và hỗ trợ mapping.
- Tận dụng `OpenClaw` để tạo file PDF/biểu mẫu tương ứng trên VPS của tenant.

## 2. Ý tưởng cốt lõi

### Mô hình tổng quát

- `API Gateway trung tâm` điều phối request.
- `Tenant VPS` chứa dữ liệu, template, và output file riêng của từng user/cơ quan.
- `LightRAG` hỗ trợ phần tri thức, rule, mẫu, và hướng dẫn điền hồ sơ.
- `OpenClaw` xử lý PDF hoặc sinh file đầu ra tương ứng.

### Cách hiểu ngắn

- `LightRAG = não tri thức`
- `OpenClaw = máy sinh file`
- `Tenant VPS = vùng dữ liệu riêng, an toàn`
- `API Gateway = cổng điều phối thống nhất`

## 3. Vì sao mô hình này tốt cho bảo mật

### 3.1 Tách theo hạ tầng, không chỉ tách logic

Thay vì chỉ tách bằng:

- API key
- workspace
- permission

thì mô hình này còn tách thêm bằng:

- VPS riêng
- folder file riêng
- process xử lý riêng
- template riêng

Điều này giúp giảm rủi ro trộn dữ liệu giữa các tenant.

### 3.2 Phù hợp với hồ sơ nhạy cảm

Đặc biệt phù hợp với các nhóm hồ sơ như:

- hồ sơ công dân
- đơn đăng ký lái xe
- giấy tờ cá nhân
- hồ sơ hành chính
- biểu mẫu nội bộ theo từng cơ quan

### 3.3 Dễ giải thích với khách hàng

Khi trình bày với khách hàng, có thể nhấn mạnh:

- dữ liệu của mỗi đơn vị nằm trên vùng xử lý riêng
- file mẫu và file đầu ra không bị trộn với tenant khác
- backend AI có thể dùng chung nhưng dữ liệu vẫn cô lập

## 4. Vai trò của từng thành phần

## 4.1 API Gateway trung tâm

Nhiệm vụ:

- nhận request từ web/mobile/app local
- xác thực tenant/user
- chọn đúng workspace hoặc VPS tenant
- điều phối sang OCR, LightRAG, OpenClaw
- trả kết quả thống nhất về client

## 4.2 Tenant VPS

Nhiệm vụ:

- lưu template file của tenant
- lưu file upload đầu vào
- lưu file output đã sinh
- lưu metadata xử lý nếu cần
- chạy OpenClaw hoặc service document generation riêng

## 4.3 LightRAG

Nhiệm vụ:

- lưu tri thức nghiệp vụ
- lưu hướng dẫn điền biểu mẫu
- lưu ví dụ hồ sơ mẫu
- lưu quy định từng loại hồ sơ
- hỗ trợ chọn template hoặc rule phù hợp

Lưu ý:

- LightRAG nên là lớp tri thức.
- Không nên coi LightRAG là nơi lưu trữ chính cho toàn bộ giao dịch cá nhân dài hạn.

## 4.4 OpenClaw

Nhiệm vụ:

- nhận dữ liệu đã được trích xuất và chuẩn hóa
- map dữ liệu vào file mẫu
- tạo file PDF/biểu mẫu tương ứng
- lưu file kết quả vào folder của tenant trên VPS
- trả trạng thái tạo file thành công/thất bại

## 5. Flow nghiệp vụ mục tiêu

```mermaid
flowchart TD
    A[Camera / Image / PDF] --> B[CV preprocess + OCR]
    B --> C[Structured Field Extraction]
    C --> D[LightRAG tra rule / mẫu / hướng dẫn]
    D --> E[OpenClaw điền file template]
    E --> F[Lưu file output vào Tenant VPS]
    F --> G[Trả file hoặc link kết quả cho client]
```

## 6. Flow chi tiết cho use case hồ sơ lái xe

### Dữ liệu chuẩn bị sẵn trên VPS hoặc workspace tenant

- file mẫu đơn đăng ký lái xe
- file mẫu các biểu mẫu liên quan
- hướng dẫn điền form
- ví dụ hồ sơ hợp lệ
- quy tắc xác định field bắt buộc

### Khi người dùng quét giấy tờ

Ví dụ đầu vào:

- CCCD
- giấy khám sức khỏe
- đơn khai ban đầu
- ảnh hoặc PDF giấy tờ bổ sung

Hệ thống thực hiện:

1. Camera/scanner nhận ảnh hoặc file.
2. CV preprocess làm sạch ảnh.
3. OCR lấy text.
4. Extractor trích field như:
   - họ tên
   - ngày sinh
   - số CCCD
   - địa chỉ
   - số điện thoại
   - thông tin liên quan đến hồ sơ lái xe
5. LightRAG tra:
   - hồ sơ loại nào
   - dùng mẫu nào
   - field nào là bắt buộc
   - cách điền đúng theo rule
6. OpenClaw điền dữ liệu vào file mẫu trên VPS tenant.
7. Trả về:
   - file hồ sơ đã điền
   - danh sách field chưa chắc chắn
   - trạng thái cần xác nhận tay nếu có

## 7. Kiến trúc triển khai đề xuất

### Phương án phù hợp nhất

`Một API Gateway trung tâm + nhiều Tenant VPS riêng`

Ý nghĩa:

- quản trị tập trung ở lớp API
- tenant isolation ở lớp hạ tầng và storage
- template generation nằm gần dữ liệu của tenant
- vẫn tái sử dụng được lõi OCR/RAG/permission chung

## 8. Lợi ích sản phẩm

### 8.1 Một nền tảng, nhiều khách hàng

- công ty chỉ cần duy trì một nền tảng AI chung
- mỗi khách hàng/cơ quan có thể có cấu hình và template riêng
- vẫn giữ được trải nghiệm như một hệ thống riêng cho từng khách hàng

### 8.2 Dễ tích hợp app local/mobile

- app mobile có thể chụp ảnh trực tiếp
- desktop/local agent có thể nhận file từ scanner hoặc watch folder
- tất cả đều gọi về một API thống nhất

### 8.3 Phù hợp mô hình B2B/B2G

- cơ quan nhà nước
- trung tâm dịch vụ công
- đơn vị xử lý hồ sơ
- doanh nghiệp cần số hóa giấy tờ nội bộ

## 9. Quy tắc bảo mật nên giữ

- mỗi tenant có workspace riêng
- mỗi tenant có storage path hoặc folder output riêng
- không cho tenant A truy cập file tenant B
- OpenClaw không public trực tiếp ra internet nếu không cần thiết
- file trả về phải đi qua auth hoặc signed URL
- không dùng LightRAG làm transaction store chính cho dữ liệu cá nhân
- log phải gắn tenant context rõ ràng

## 10. Thành phần nên có thêm trong tương lai

- local capture agent cho máy người dùng
- watch folder cho scanner
- queue xử lý khi mạng chậm hoặc mất kết nối
- field confidence scoring
- bước user review trước khi chốt hồ sơ
- audit trail cho từng lần tạo file

## 11. Rủi ro và lưu ý

### Rủi ro kỹ thuật

- OCR có thể sai nếu ảnh đầu vào kém
- field extraction có thể thiếu hoặc nhầm trường
- template mapping sai có thể tạo file đầu ra lỗi

### Rủi ro vận hành

- tenant VPS cần cơ chế backup và giám sát riêng
- cần quy trình deploy/update thống nhất nếu có nhiều tenant VPS
- cần policy rõ ràng cho lưu trữ và xóa dữ liệu hồ sơ cá nhân

## 12. Tiêu chí hoàn thành khi xây dựng mô hình này

- [ ] Có tenant isolation ở mức workspace và storage
- [ ] Có flow OCR -> extraction -> LightRAG -> OpenClaw
- [ ] Có template riêng theo tenant
- [ ] Có file output lưu đúng VPS/folder của tenant
- [ ] Có auth rõ ràng trước khi tải file kết quả
- [ ] Có khả năng tích hợp camera/scanner/mobile app
- [ ] Có cơ chế review hoặc xác nhận với field confidence thấp

## 13. Tóm tắt để trình bày nhanh

> Mô hình phù hợp là dùng một API Gateway AI trung tâm, nhưng mỗi khách hàng hoặc cơ quan có VPS riêng để lưu template, file đầu vào, và file đầu ra. LightRAG đóng vai trò tra tri thức và chọn rule/mẫu; OpenClaw đóng vai trò sinh file tương ứng trên VPS tenant. Cách này giữ được khả năng tái sử dụng nền tảng chung nhưng vẫn đảm bảo cô lập dữ liệu và tăng mức bảo mật cho user.
