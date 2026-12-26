---
title: Media Toolkit
sdk: docker
app_port: 7860
---

# Media Toolkit (Open Source)

Bộ công cụ xử lý media mã nguồn mở (MIT License): tải video/ảnh, chọn khoảng thời gian tải/cắt MP3 (`MM:SS` → `MM:SS`), xoá logo/watermark, tách âm thanh, văn bản thành giọng đọc MP3, video thành văn bản, xoá nền ảnh, chỉnh sửa/nén ảnh, nâng cấp ảnh 2x, tạo phụ đề `.srt` và slide thuyết trình.

## Tính năng hoạt động ở đâu?

| Nhóm công cụ | GitHub Pages (Web tĩnh) | Backend Python (Local / Termux / Docker) |
| :--- | :---: | :---: |
| Xoá nền ảnh, Chỉnh sửa & nén ảnh, Nâng cấp ảnh 2x, Phụ đề `.srt`, Xem trước Slide, Viral Hooks | Có | Có |
| Tải video/ảnh, Tải/cắt MP3 theo khoảng thời gian, Xoá logo video, Giọng đọc AI (`edge-tts`), Video → Văn bản, Xuất `.pptx` | Cần gắn link backend ở nút **⚙️ Server** | Có sẵn |

## 1. Chạy miễn phí online cho mọi người (GitHub + Hugging Face Spaces / Render)

GitHub Pages chỉ host giao diện tĩnh, nên để ai vào link cũng dùng được 100% tính năng backend:

1. **Cách nhanh nhất (Hugging Face Spaces - miễn phí):**
   - Tạo Space mới trên Hugging Face → chọn **SDK: Docker (Blank)** → đẩy repo này lên (đã có sẵn `Dockerfile` mở cổng `7860` và bật `PUBLIC_MODE=1`).
   - Mở thẳng link Space để dùng đủ 100% tính năng, **hoặc** dán link Space đó vào nút **⚙️ Server** trên trang GitHub Pages (hoặc chia sẻ link dạng `https://<user>.github.io/media-toolkit/?api=https://<space>.hf.space`).
2. **Hoặc dùng Render:** kết nối repo GitHub này trên Render (đã có sẵn `render.yaml` + `Dockerfile`).

## 2. Chạy trên máy cá nhân / Termux

Ubuntu: `sudo apt install ffmpeg python3-venv`
Arch: `sudo pacman -S ffmpeg python`
Windows: `winget install Python.Python.3.12 Gyan.FFmpeg`

```bash
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py
```
Mở `http://127.0.0.1:5000`.

**Termux (Android):**
```bash
pkg install -y python python-lxml ffmpeg
pip install -r requirements.txt
python app.py
```

## 3. Kiểm thử

```bash
python -m unittest discover -v tests
```

## Giấy phép

Phát hành theo giấy phép **MIT** — xem file `LICENSE`. Chỉ tải và chỉnh sửa nội dung bạn có quyền sử dụng.
