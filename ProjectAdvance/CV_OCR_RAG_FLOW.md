# CV -> OCR -> LightRAG flow diagrams

Tài liệu này mô tả luồng mở rộng cho bài toán nhận diện tài liệu từ camera, tiền xử lý bằng computer vision, OCR, rồi đưa vào LightRAG để search hoặc index.

## 1. Flow tổng quát

```mermaid
flowchart LR
    A[Camera Image / Image / PDF] --> B[Computer Vision\nvalidate + preprocess]
    B --> C[OCR Adapter\nPaddleOCR -> Tesseract -> EasyOCR]
    C --> D[Extracted Text]
    D --> E[Text Cleaner / Chunker]
    E --> F[Workspace-selected LightRAG]
    F --> G[Search or Index]
```

## 2. Flow search từ ảnh tài liệu

```mermaid
flowchart TD
    A[User upload ảnh tài liệu] --> B[Kiểm tra API key + quyền workspace]
    B --> C[Computer Vision preprocess]
    C --> D[OCR lấy text]
    D --> E[Chuẩn hóa text query]
    E --> F[Search đúng workspace được chọn]
    F --> G[LLM trả lời dựa trên retrieved context]
    G --> H[Trả answer + sources + OCR text nếu cần]
```

### Ghi chú

- File ảnh dùng để `search` không được tự động `index`.
- Chỉ search trong đúng workspace đã chọn.
- Nếu OCR không đủ rõ, nên trả cảnh báo hoặc `không đủ dữ liệu`.

## 3. Flow index tài liệu camera vào tri thức

```mermaid
flowchart TD
    A[Admin upload ảnh/PDF tài liệu] --> B[Kiểm tra quyền index]
    B --> C[Computer Vision preprocess]
    C --> D[OCR lấy text]
    D --> E[Clean text]
    E --> F[Chunk text]
    F --> G[Insert vào selected workspace only]
    G --> H[Lưu metadata / trạng thái index]
```

### Ghi chú

- Chỉ user có quyền `can_index` mới được đi nhánh này.
- Không được insert sang workspace khác.
- Nên lưu thêm metadata nguồn file/camera nếu sau này cần trace.

## 4. Flow CV xác nhận trước OCR

```mermaid
flowchart TD
    A[Ảnh đầu vào] --> B{Ảnh hợp lệ?}
    B -- Không --> C[Trả lỗi / yêu cầu chụp lại]
    B -- Có --> D[Detect document boundary]
    D --> E[Crop + perspective correction]
    E --> F[Deskew + denoise + enhance contrast]
    F --> G{Đủ chất lượng OCR?}
    G -- Không --> H[Trả cảnh báo chất lượng thấp]
    G -- Có --> I[Chuyển sang OCR]
```

## 5. Flow detect vùng quan trọng rồi OCR theo vùng

```mermaid
flowchart TD
    A[Ảnh tài liệu] --> B[Computer Vision detect layout/regions]
    B --> C[Text blocks]
    B --> D[Tables]
    B --> E[Fields / form areas]
    C --> F[OCR theo vùng]
    D --> F
    E --> F
    F --> G[Merge OCR results]
    G --> H[Đưa text sang search/index pipeline]
```

## 6. Flow phân loại tài liệu rồi route workspace

```mermaid
flowchart TD
    A[Ảnh tài liệu] --> B[Computer Vision / Doc classifier]
    B --> C{Loại tài liệu}
    C -->|PCCC| D[Workspace pccc]
    C -->|Kế toán| E[Workspace accounting]
    C -->|Ngân hàng| F[Workspace banking]
    C -->|Nội bộ| G[Workspace internal_docs]
    D --> H[OCR + Search/Index]
    E --> H
    F --> H
    G --> H
```

### Cảnh báo

- Tự động route workspace chỉ nên bật khi có rule kiểm soát chặt.
- Với dữ liệu nhạy cảm, nên để user/admin xác nhận workspace thay vì auto-route hoàn toàn.

## 7. Kiến trúc lớp mở rộng

```mermaid
flowchart LR
    A[Input Layer\nCamera / Image / PDF / DOCX] --> B[Vision Layer\ndetect + align + enhance]
    B --> C[OCR Layer\nPaddleOCR primary]
    C --> D[Text Processing Layer\nclean + chunk + normalize]
    D --> E[RAG Layer\nworkspace-isolated LightRAG]
    E --> F[API Response Layer\nanswer / sources / status]
```

## 8. Checklist phát triển theo sơ đồ

- [ ] Có vision preprocess trước OCR
- [ ] Có quality gate cho ảnh camera
- [ ] Có OCR output đủ sạch để query/index
- [ ] Có flow search riêng, không auto-index
- [ ] Có flow index riêng, cần quyền phù hợp
- [ ] Có workspace isolation sau khi text đi vào LightRAG
- [ ] Có fallback OCR khi PaddleOCR lỗi
- [ ] Có test với ảnh camera thực tế
