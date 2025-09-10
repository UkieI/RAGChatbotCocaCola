# Backend Cho AI Agent Bán Hàng Coca-Cola

![Coca-Cola Logo](https://img.icons8.com/color/48/000000/coca-cola.png)

Chào mừng bạn đến với studycase RAG Chatbot. Dự án này không chỉ lưu trữ dữ liệu sản phẩm Coca-Cola mà còn cung cấp một bộ công cụ hoàn chỉnh để thu thập, xử lý và phục vụ dữ liệu đó cho một AI Agent bán hàng thông minh.

## Mục lục

- [Luồng hoạt động của hệ thống](#luồng-hoạt-động-của-hệ-thống)
- [Cấu trúc dự án](#cấu-trúc-dự-án)
- [Mô tả chi tiết các thành phần](#mô-tả-chi-tiết-các-thành-phần)
- [Hướng dẫn cài đặt & sử dụng](#hướng-dẫn-cài-đặt--sử-dụng)

## Luồng hoạt động của hệ thống

Hệ thống được thiết kế để tự động hóa quy trình xây dựng cơ sở kiến thức cho AI, bao gồm các bước chính sau:

1.  **Thu thập dữ liệu (Crawling):** Script `crawler.py` được thực thi để tự động thu thập thông tin sản phẩm và giá cả từ các nguồn dữ liệu được chỉ định. Dữ liệu thô sau khi thu thập sẽ được lưu vào các thư mục `product_details/` và `price_data/`.
2.  **Chuẩn bị dữ liệu (Processing):**
    - **Chia nhỏ (Chunking):** Script `chunking.py` đọc dữ liệu thô, đặc biệt là các mô tả dài, và chia chúng thành các đoạn văn bản nhỏ hơn, có ý nghĩa hơn để mô hình AI dễ dàng "tiêu hóa".
    - **Vector hóa (Embedding):** Script `embedding.py` lấy các đoạn văn bản đã chia nhỏ và sử dụng các mô hình ngôn ngữ tiên tiến để chuyển chúng thành dạng vector số học (embeddings). Các vector này sau đó được lưu vào một cơ sở dữ liệu vector, sẵn sàng cho việc tìm kiếm ngữ nghĩa.
3.  **Phục vụ thông tin (Serving):** Script `main.py` khởi chạy một máy chủ API, cho phép các ứng dụng khác (như AI Agent) gửi câu hỏi và nhận về những thông tin sản phẩm liên quan nhất từ cơ sở kiến thức đã được xây dựng.

## Cấu trúc dự án

Repository được tổ chức với các thành phần và mã nguồn nằm trong thư mục `backend/`.

```bash
.
├── 📁 backend/
│   ├── 📁 routes/              # Định nghĩa API routes
│   │   └── chat.py             # Route xử lý chat
│   │
│   ├── 📁 services/            # Các service hỗ trợ xử lý
│   │   ├── embeddings.py       # Sinh vector embeddings
│   │   ├── nlu.py              # Xử lý NLU (Natural Language Understanding)
│   │   ├── qdrant.py           # Tích hợp với cơ sở dữ liệu vector Qdrant
│   │   ├── utils.py            # Hàm tiện ích dùng chung
│   │   ├── config.py           # Cấu hình hệ thống
│   │   ├── models.py           # Khai báo models (Pydantic, ML models...)
│   │   └── __init__.py
│   │
│   └── __init__.py
│
├── 📁 data/                    # Lưu dữ liệu đầu vào/thô
│   └── .dockerignore
│
├── ⚙️ .env                      # File cấu hình biến môi trường (API keys, URL...)
├── ⚙️ .env_example              # File mẫu cho biến môi trường
├── 🚫 .gitignore                # Bỏ qua file/thư mục khi push Git
├── 🐍 app.py                    # Khởi tạo ứng dụng backend
├── 🐍 server.py                 # Điểm khởi chạy server (FastAPI/Uvicorn)
├── 🐳 Dockerfile                # Định nghĩa Docker image
├── 📜 requirements.txt          # Thư viện Python cho môi trường dev
├── 📜 requirements_product.txt  # Thư viện Python cho môi trường production
└── ℹ️ README.md                 #
```

Tài liệu dự án

## Mô tả chi tiết các thành phần

### Dữ liệu

- **`product_details/` & `price_data/`**: Lưu trữ dữ liệu gốc thu thập được. Việc giữ lại dữ liệu thô giúp chúng ta có thể kiểm tra lại hoặc chạy lại quy trình xử lý bất cứ lúc nào.
- **`.env`**: File cực kỳ quan trọng để lưu các thông tin nhạy cảm như API keys. **Lưu ý:** File này không bao giờ được commit lên repository công khai.

## Hướng dẫn Cài đặt & Sử dụng

Bạn có hai cách để chạy dự án: sử dụng Docker (khuyến nghị, dễ dàng nhất) hoặc chạy trực tiếp trên máy (truyền thống).

### Cách 1: Chạy bằng Docker & Docker Compose (Khuyến nghị)

Đây là cách đơn giản và nhanh nhất để khởi động toàn bộ ứng dụng mà không cần cài đặt Python hay các thư viện thủ công trên máy của bạn.

**Yêu cầu:** Đã cài đặt [Docker](https://www.docker.com/get-started/) và Docker Compose.

1.  **Clone repository:**

    ```bash
    git clone https://github.com/UkieI/RAGChatbotCocaCola
    ```

2.  **Cấu hình biến môi trường:**

    - Tạo một bản sao của file `.env.example` (nếu có) hoặc tạo một file mới tên là `.env`.
    - Điền các thông tin cần thiết vào file `.env` (ví dụ: `OPENAI_API_KEY`).

3.  **Khởi động ứng dụng:** Quay lại thư mục gốc của dự án và chạy lệnh sau:

    ```
    docker build -t cocacola-chatbot .
    docker run -it --rm --name cocacola-container -p 7860:7860 -p 8000:8000 cocacola-chatbot
    ```

---

### Cách 2: Chạy trực tiếp trên máy (Truyền thống)

Sử dụng cách này nếu bạn muốn phát triển và gỡ lỗi trực tiếp mà không thông qua Docker.

**Yêu cầu:** Python 3.10+ và `pip`.

1.  **Clone repository và di chuyển vào thư mục backend:**

    ```bash
    git clone https://github.com/UkieI/RAGChatbotCocaCola
    ```

2.  **Tạo và kích hoạt môi trường ảo:**

    ```bash
    python -m venv venv
    ```

3.  **Cài đặt các thư viện cần thiết:**

    ```bash
    pip install -r requirements.txt
    ```

4.  **Cấu hình biến môi trường:**

    - Tạo file `.env` và điền các thông tin cần thiết.

5.  **Khởi động máy chủ:**
    ```bash
    uvicorn server:app --host 127.0.0.1 --port 8000 --reload
    streamlit run app.py
    ```
    - Máy chủ sẽ chạy và lắng nghe tại `http://localhost:8000`.

### ⚠️ Lưu ý Quan trọng về Bảo mật

> **Lưu ý:** Trong một môi trường sản phẩm thực tế (production), các thông tin nhạy cảm (secret keys) như mật khẩu cơ sở dữ liệu hoặc khóa API bắt buộc phải được quản lý một cách an toàn thông qua các biến môi trường (trong file `.env`) hoặc các công cụ quản lý bí mật chuyên dụng (ví dụ: HashiCorp Vault, AWS Secrets Manager...).
