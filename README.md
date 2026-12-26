# Media Toolkit

Web app chạy trên máy: tải video/ảnh, xoá logo, văn bản thành MP3, video thành văn bản.

**Phải chạy `python app.py` rồi mở http://127.0.0.1:5000. Mở trực tiếp file HTML sẽ không hoạt động.**
Tải media và đọc văn bản cần có mạng; tạo slide chạy offline.

## Cài đặt

Ubuntu: `sudo apt install ffmpeg python3-venv`
Arch: `sudo pacman -S ffmpeg python`
Windows: `winget install Python.Python.3.12 Gyan.FFmpeg`

    python -m venv .venv
    source .venv/bin/activate      # Windows: .venv\Scripts\activate
    pip install -r requirements.txt
    python app.py

Mở http://127.0.0.1:5000

Termux (Android):

    pkg install python python-lxml ffmpeg
    pip install -r requirements.txt
    python app.py

## Tùy chọn thêm

    pip install -r requirements-optional.txt

`opencv-python-headless` để tự dò logo, `faster-whisper` để nhận dạng giọng nói khi video không có phụ đề
(lần đầu tải model). Termux: `pkg install python-opencv`; faster-whisper có thể không cài được.

## Tùy chọn (biến môi trường)

- `OUTPUT_DIR`: thư mục lưu file (mặc định `downloads/`)
- `PORT`: cổng (mặc định 5000)
- `COOKIES_FILE`: file cookie cho trang cần đăng nhập

## Cú pháp dàn ý

`#` tên bài, `##` tên slide, `-` ý, thụt lề để tạo ý phụ.

## Lưu ý

- Tải lỗi: chạy `pip install -U yt-dlp`.
- edge-tts dùng dịch vụ của Microsoft, có thể bị giới hạn khi gọi nhiều.
- Chỉ tải nội dung bạn có quyền sử dụng.

## Kiểm thử

    python -m unittest discover tests
