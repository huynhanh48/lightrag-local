# AGENTS.md

## 1. Mục tiêu dự án

Dự án này là **AI API Platform nội bộ** cho công ty.

Hệ thống dùng:

- **FastAPI** làm API Gateway chính
- **Ollama** làm local model server cho LLM và embedding model
- **LightRAG** làm RAG engine
- **OCR pipeline** để xử lý PDF scan và image
- **Admin dashboard** để quản lý API key, workspace, quyền, quota và tài liệu

Hệ thống cung cấp 2 nhóm dịch vụ chính:

1. **General LLM API**
2. **Workspace-based RAG/OCR API**

Hệ thống cần hỗ trợ:

- Nội bộ công ty sử dụng
- Client bên ngoài gọi API
- Tích hợp N8N
- Input dạng text, PDF, image
- OCR tài liệu scan / ảnh
- Tách dữ liệu tri thức theo workspace

---

## 2. Ý tưởng chính

Hệ thống có một **FastAPI AI Gateway / LightRAG Parent** quản lý nhiều **LightRAG Workspace con**.

```txt
FastAPI AI Gateway / LightRAG Parent
├── Workspace: pccc
├── Workspace: accounting
├── Workspace: banking
├── Workspace: gov_services
└── Workspace: internal_docs
```

Mỗi workspace là một kho tri thức độc lập.

Nguyên tắc quan trọng:

> Model có thể dùng chung, nhưng dữ liệu RAG phải tách theo workspace.

Nghĩa là:

- Một Ollama LLM model có thể dùng cho nhiều workspace.
- Một embedding model có thể dùng cho nhiều workspace.
- Mỗi LightRAG workspace phải có storage path riêng.
- Query vào `pccc` không được retrieve dữ liệu từ `accounting`, `banking`, hoặc workspace khác.

---

## 3. Quy tắc kiến trúc bắt buộc

Không được tạo một LightRAG global chứa tất cả dữ liệu.

Sai:

```txt
storage/lightrag/all
```

Đúng:

```txt
storage/lightrag/pccc
storage/lightrag/accounting
storage/lightrag/banking
storage/lightrag/gov_services
```

Khi user gọi:

```txt
/v1/workspaces/pccc/search
```

Hệ thống chỉ được query:

```txt
storage/lightrag/pccc
```

Không được query workspace khác.

---

## 4. Chức năng chính

### 4.1 General LLM API

API này không dùng LightRAG.

Flow:

```txt
Client gửi prompt/text
↓
FastAPI kiểm tra API key và quyền
↓
Gọi Ollama LLM model
↓
Trả lời trực tiếp
```

Use cases:

- Chat thường
- Tóm tắt nội dung
- Sinh nội dung
- Phân loại văn bản
- Trích xuất thông tin
- Tích hợp N8N

Endpoint gợi ý:

```txt
POST /v1/chat
POST /v1/embeddings
GET  /v1/models
```

---

### 4.2 Workspace-based RAG/OCR API

API này dùng LightRAG và OCR.

Mỗi workspace phải hỗ trợ:

- Text input
- PDF input
- Image input
- OCR
- Update/index tài liệu
- Search/query
- Trả nguồn tham chiếu

Flow:

```txt
Text/PDF/Image
↓
Extract text hoặc OCR
↓
Clean text
↓
Selected LightRAG workspace
↓
Embedding
↓
Search hoặc index
↓
LLM answer with sources
```

Endpoint gợi ý:

```txt
POST /v1/workspaces/{workspace}/search
POST /v1/workspaces/{workspace}/search-file
POST /admin/workspaces/{workspace}/documents
POST /admin/workspaces
GET  /admin/workspaces
```

---

## 5. Search và Update phải tách riêng

### 5.1 Search

Search dùng cho client hoặc end user.

Input có thể là:

- Text
- PDF
- Image

Flow:

```txt
User input
↓
Extract/OCR thành text
↓
Search selected workspace
↓
LLM trả lời dựa trên retrieved context
```

Quy tắc:

> File user gửi để search không được tự động index vào kho tri thức chính.

Mục đích: tránh dữ liệu chưa kiểm duyệt làm nhiễu workspace.

---

### 5.2 Update / Index

Update dùng cho admin hoặc user có quyền index.

Input có thể là:

- Text
- PDF
- Image

Flow:

```txt
Admin upload document
↓
Extract/OCR thành text
↓
Clean/chunk text
↓
Insert vào selected LightRAG workspace
```

Chỉ user có `can_index = true` mới được cập nhật kho tri thức.

---

## 6. Design Patterns cần dùng

### 6.1 Composite Pattern

Dùng cho cấu trúc LightRAG cha/con.

```txt
LightRAGParent
├── LightRAGWorkspace: pccc
├── LightRAGWorkspace: accounting
└── LightRAGWorkspace: banking
```

Classes:

```txt
RAGComponent
LightRAGWorkspace
LightRAGParent
```

Mục đích:

- Parent quản lý nhiều child workspace.
- Mỗi child workspace có storage riêng.
- Tất cả workspace có cùng interface update/search.

---

### 6.2 Strategy Pattern

Dùng cho xử lý input.

Input types:

```txt
text
pdf
image
```

Classes:

```txt
InputStrategy
TextStrategy
PDFStrategy
ImageStrategy
InputProcessor
```

Mục đích:

- Text, PDF, image có logic extract khác nhau.
- Update và search dùng chung input pipeline.
- Dễ thêm Word/Excel/audio sau này.

---

### 6.3 Factory Pattern

Dùng để tạo LightRAG workspace mới.

Class:

```txt
LightRAGFactory
```

Mục đích:

- Khi admin tạo workspace mới, hệ thống tự tạo LightRAG instance với storage riêng.
- Không hard-code workspace như pccc/accounting trong code.

---

### 6.4 Registry Pattern

Dùng để quản lý và cache workspace instances.

Class:

```txt
WorkspaceRegistry
```

Mục đích:

- Lấy workspace đã tồn tại.
- Tạo workspace nếu chưa có.
- Tránh tạo lại LightRAG instance nhiều lần.

---

### 6.5 Template Method Pattern

Dùng để chuẩn hóa flow update/search.

Classes:

```txt
BaseRAGPipeline
UpdateDocumentPipeline
SearchPipeline
```

Mục đích:

- Update và search có các bước chung.
- Extraction/OCR được tái sử dụng.
- Workspace selection luôn nhất quán.

---

### 6.6 Adapter Pattern

Dùng để bọc thư viện ngoài.

Adapters:

```txt
LightRAGAdapter
OllamaAdapter
OCRAdapter
EmbeddingAdapter
```

Mục đích:

- Không phụ thuộc trực tiếp vào LightRAG/Ollama/OCR ở toàn bộ codebase.
- Sau này dễ đổi thư viện.

---

## 7. Folder structure đề xuất

```txt
app/
├── main.py
│
├── core/
│   ├── config.py
│   ├── security.py
│   ├── permissions.py
│   └── exceptions.py
│
├── routers/
│   ├── chat.py
│   ├── embeddings.py
│   ├── workspaces.py
│   ├── rag_query.py
│   ├── documents.py
│   └── admin.py
│
├── services/
│   ├── ollama_service.py
│   ├── lightrag_manager.py
│   ├── workspace_service.py
│   ├── input_processor.py
│   ├── file_parser_service.py
│   ├── ocr_service.py
│   ├── document_service.py
│   └── permission_service.py
│
├── patterns/
│   ├── rag_component.py
│   ├── lightrag_parent.py
│   ├── lightrag_workspace.py
│   ├── workspace_registry.py
│   ├── lightrag_factory.py
│   ├── input_strategies.py
│   ├── rag_pipelines.py
│   └── adapters.py
│
├── models/
│   ├── client.py
│   ├── workspace.py
│   ├── document.py
│   ├── api_log.py
│   └── permission.py
│
├── schemas/
│   ├── chat.py
│   ├── embedding.py
│   ├── workspace.py
│   ├── document.py
│   └── rag.py
│
└── utils/
    ├── file_type.py
    ├── text_cleaner.py
    └── path_guard.py
```

Storage:

```txt
storage/
├── uploads/
│   ├── pccc/
│   ├── accounting/
│   └── gov_services/
│
├── extracted/
│   ├── pccc/
│   ├── accounting/
│   └── gov_services/
│
└── lightrag/
    ├── pccc/
    ├── accounting/
    ├── banking/
    └── gov_services/
```

---

## 8. Workspace rules

Một workspace đại diện cho một lĩnh vực tri thức riêng.

Ví dụ:

```txt
pccc
accounting
banking
gov_services
internal_docs
```

Mỗi workspace có:

- name
- display name
- storage path
- system prompt
- default LLM model
- default embedding model
- allowed input types
- OCR enabled/disabled
- status

Example config:

```json
{
  "name": "pccc",
  "display_name": "PCCC Knowledge API",
  "storage_path": "storage/lightrag/pccc",
  "default_llm_model": "qwen2.5:7b",
  "default_embedding_model": "bge-m3",
  "allow_text": true,
  "allow_pdf": true,
  "allow_image": true,
  "allow_ocr": true,
  "status": "active"
}
```

---

## 9. Permission rules

Trước mỗi API call phải check quyền.

Client permissions cần hỗ trợ:

- `can_query`
- `can_upload`
- `can_index`
- `can_use_text`
- `can_use_pdf`
- `can_use_image`
- `can_use_ocr`
- `allowed_workspaces`
- `allowed_models`
- request quota
- max file size

Ví dụ:

```txt
Client A:
- workspace: pccc
- can_query: true
- can_index: false
- can_use_text: true
- can_use_pdf: true
- can_use_image: false
- can_use_ocr: false

Client B:
- workspace: accounting
- can_query: true
- can_index: true
- can_use_text: true
- can_use_pdf: true
- can_use_image: true
- can_use_ocr: true
```

---

## 10. API behavior

### 10.1 Search text

```txt
POST /v1/workspaces/{workspace}/search
```

Input:

```json
{
  "input_type": "text",
  "text": "Hồ sơ nghiệm thu PCCC gồm những gì?",
  "return_sources": true
}
```

Behavior:

```txt
check API key
check workspace permission
check input type permission
extract text
query selected workspace only
return answer and sources
```

---

### 10.2 Search file

```txt
POST /v1/workspaces/{workspace}/search-file
```

Input:

```txt
multipart/form-data
file = PDF or image
mode = query
return_sources = true
```

Behavior:

```txt
check API key
check workspace permission
check file permission
extract/OCR text
query selected workspace only
return OCR text, answer, and sources
```

---

### 10.3 Update document

```txt
POST /admin/workspaces/{workspace}/documents
```

Input:

```txt
multipart/form-data
file = text/PDF/image
mode = index
```

Behavior:

```txt
check admin permission
extract/OCR text
clean/chunk text
insert into selected workspace only
save document metadata
return indexed status
```

---

## 11. Security rules

1. Không expose Ollama trực tiếp ra internet.
2. FastAPI là public API Gateway duy nhất.
3. Client access bắt buộc dùng API key.
4. Trước query/update phải check workspace permission.
5. Trước khi gọi Ollama phải check model permission.
6. User query files không được tự động index.
7. Phải chặn path traversal cho workspace name và file path.
8. Mỗi workspace phải có LightRAG storage riêng.
9. RAG answer nên trả sources.
10. Nếu context không đủ, model phải nói không đủ dữ liệu.

---

## 12. RAG answer rule

RAG answer phải theo rule:

```txt
Only answer based on the retrieved context from the selected workspace.
If the context is insufficient, say that there is not enough data.
Return sources when available.
```

Không để LLM dùng dữ liệu từ workspace khác.

---

## 13. Development priority

Thứ tự phát triển:

```txt
1. Create workspace structure
2. Implement LightRAGParent and LightRAGWorkspace
3. Implement WorkspaceRegistry and LightRAGFactory
4. Implement Text/PDF/Image input strategies
5. Implement SearchPipeline
6. Implement UpdateDocumentPipeline
7. Add API key authentication
8. Add workspace permission
9. Add admin workspace/document APIs
10. Add logging and quota
```

---

## 14. Core classes mẫu

### 14.1 RAG Component

```python
from abc import ABC, abstractmethod


class RAGComponent(ABC):
    @abstractmethod
    async def update_document(self, content: str):
        pass

    @abstractmethod
    async def search(self, query: str):
        pass
```

### 14.2 LightRAG Workspace

```python
class LightRAGWorkspace(RAGComponent):
    def __init__(self, name: str, rag_client):
        self.name = name
        self.rag_client = rag_client

    async def update_document(self, content: str):
        # Insert into this workspace only
        return await self.rag_client.insert(content)

    async def search(self, query: str):
        # Search this workspace only
        return await self.rag_client.query(query)
```

### 14.3 LightRAG Parent

```python
class LightRAGParent:
    def __init__(self):
        self.workspaces = {}

    def add_workspace(self, name: str, workspace: LightRAGWorkspace):
        # Register child workspace
        self.workspaces[name] = workspace

    def get_workspace(self, name: str) -> LightRAGWorkspace:
        # Get selected child workspace
        if name not in self.workspaces:
            raise ValueError("Workspace not found")
        return self.workspaces[name]
```

### 14.4 Example usage

```python
parent = LightRAGParent()

parent.add_workspace("pccc", LightRAGWorkspace("pccc", pccc_rag))
parent.add_workspace("accounting", LightRAGWorkspace("accounting", accounting_rag))

rag = parent.get_workspace("pccc")
await rag.search("Hồ sơ nghiệm thu PCCC gồm gì?")
```

---

## 15. Final summary

This project is not a single chatbot.

It is an **AI API Platform** where FastAPI manages multiple isolated LightRAG workspaces. Each workspace supports text, PDF, image, OCR, document update, and search.

The system uses shared Ollama LLM and embedding models, but the RAG data must remain isolated by workspace.

Admin users can create workspaces, upload documents, index knowledge, issue API keys, and control permissions.

External clients can use generated API URLs in N8N or their own systems.
