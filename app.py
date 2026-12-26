import os
import uuid
from pathlib import Path

from flask import Flask, abort, jsonify, request, send_file, send_from_directory
from werkzeug.utils import secure_filename

from core import downloader, jobs, slides, transcribe, tts, video
from core.config import OUTPUT_DIR

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 ** 3
ALLOWED_HOSTS = {"127.0.0.1", "localhost"}
PUBLIC_MODE = os.environ.get("PUBLIC_MODE") == "1"
ALLOWED_ORIGINS = os.environ.get("ALLOWED_ORIGINS", "*")


@app.before_request
def local_only():
    if request.method == "OPTIONS":
        return ("", 204)
    # chặn website lạ điều khiển app qua trình duyệt khi chạy cục bộ (CSRF / DNS rebinding)
    if not PUBLIC_MODE and request.host.split(":")[0] not in ALLOWED_HOSTS:
        abort(403)
    if request.method in ("POST", "DELETE") and request.headers.get("X-Toolkit") != "1":
        abort(403)


@app.after_request
def add_cors_headers(resp):
    if PUBLIC_MODE:
        origin = request.headers.get("Origin")
        if ALLOWED_ORIGINS == "*":
            resp.headers["Access-Control-Allow-Origin"] = origin or "*"
        elif origin and origin in {o.strip() for o in ALLOWED_ORIGINS.split(",")}:
            resp.headers["Access-Control-Allow-Origin"] = origin
        resp.headers["Access-Control-Allow-Headers"] = "Content-Type, X-Toolkit"
        resp.headers["Access-Control-Allow-Methods"] = "GET, POST, DELETE, OPTIONS"
    return resp


def data():
    return request.get_json(silent=True) or {}


def error(msg, code=400):
    return jsonify(error=msg), code


def urls_from(value):
    return [u.strip() for u in str(value).split() if u.strip().startswith(("http://", "https://"))]


@app.get("/")
def index():
    return send_file(Path(app.root_path) / "templates" / "index.html")


@app.get("/api/health")
def health():
    return jsonify(ok=True, public=PUBLIC_MODE)


@app.post("/api/preview")
def preview():
    urls = urls_from(data().get("urls", ""))
    if not urls:
        return error("Chưa có link hợp lệ")
    try:
        return jsonify(downloader.preview(urls[0]))
    except Exception as e:
        return error(str(e))


@app.post("/api/download")
def download():
    d = data()
    urls = urls_from(d.get("urls", ""))
    if not urls:
        return error("Chưa có link hợp lệ")
    start, end = d.get("start"), d.get("end")
    try:
        downloader.parse_range(start, end)
    except ValueError as e:
        return error(str(e))
    mode, quality = d.get("mode", "mp4"), str(d.get("quality", "1080"))
    ids = [jobs.submit("download", url,
                       lambda job, u=url, s=start, e=end: downloader.download(job, u, mode, quality, s, e))["id"]
           for url in urls]
    return jsonify(ids=ids)


@app.post("/api/upload")
def upload():
    f = request.files.get("file")
    ext = Path(f.filename or "").suffix.lower() if f else ""
    if ext not in video.VIDEO | video.IMAGE | video.AUDIO:
        return error("Định dạng file không hỗ trợ")
    stem = secure_filename(Path(f.filename).stem)[:50] or "upload"
    name = f"{stem}-{uuid.uuid4().hex[:6]}{ext}"
    f.save(OUTPUT_DIR / name)
    return jsonify(file=name)


@app.post("/api/detect")
def detect():
    try:
        return jsonify(box=video.detect_logo(data().get("file", "")))
    except (ValueError, RuntimeError) as e:
        return error(str(e))


@app.post("/api/delogo")
def delogo():
    d = data()
    try:
        name = video.resolve(d.get("file", "")).name
        box = {k: float(d["box"][k]) for k in "xywh"}
    except (ValueError, KeyError, TypeError):
        return error("File hoặc khung logo không hợp lệ")
    return jsonify(jobs.submit("delogo", name, lambda job: video.remove_logo(job, name, box)))


@app.post("/api/audio")
def audio():
    d = data()
    name = str(d.get("file", ""))
    start, end = d.get("start"), d.get("end")
    try:
        downloader.parse_range(start, end)
    except ValueError as e:
        return error(str(e))
    return jsonify(jobs.submit("audio", name, lambda job: video.to_mp3(job, name, start, end)))


@app.post("/api/transcribe")
def to_text():
    d = data()
    lang = str(d.get("lang", "")) or None
    if d.get("file"):
        name = str(d["file"])
        return jsonify(jobs.submit("stt", name, lambda job: transcribe.from_file(job, name, lang)))
    urls = urls_from(d.get("url", ""))
    if not urls:
        return error("Chưa có link hợp lệ")
    return jsonify(jobs.submit("stt", urls[0], lambda job: transcribe.from_url(job, urls[0], lang)))


@app.get("/api/voices")
def voices():
    try:
        return jsonify(tts.list_voices())
    except Exception as e:
        return error(f"Không lấy được danh sách giọng: {e}", 502)


@app.post("/api/tts")
def speak():
    d = data()
    text = str(d.get("text", "")).strip()
    if not text:
        return error("Văn bản trống")
    try:
        rate = max(-50, min(100, int(d.get("rate", 0))))
        pitch = max(-50, min(50, int(d.get("pitch", 0))))
    except (TypeError, ValueError):
        return error("Tốc độ hoặc cao độ không hợp lệ")
    voice = str(d.get("voice") or "vi-VN-HoaiMyNeural")
    if d.get("preview"):
        text = text[:200]
    job = jobs.submit("tts", text[:40], lambda job: tts.synthesize(job, text, voice, rate, pitch))
    return jsonify(job)


@app.post("/api/slides")
def make_slides():
    d = data()
    try:
        return jsonify(file=slides.build(str(d.get("text", "")), d.get("theme", "modern")))
    except ValueError as e:
        return error(str(e))


@app.get("/api/jobs")
def job_list():
    return jsonify(list(jobs.JOBS.values())[::-1])


@app.get("/api/files")
def files():
    items = [p for p in OUTPUT_DIR.iterdir() if p.is_file() and p.suffix not in {".part", ".ytdl"}]
    items.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return jsonify([{"name": p.name, "size": p.stat().st_size} for p in items])


@app.get("/files/<path:name>")
def get_file(name):
    return send_from_directory(OUTPUT_DIR, name, as_attachment=request.args.get("dl") == "1")


@app.delete("/api/files/<name>")
def delete_file(name):
    path = (OUTPUT_DIR / name).resolve()
    if path.parent != OUTPUT_DIR or not path.is_file():
        return error("Không tìm thấy file", 404)
    path.unlink()
    return jsonify(ok=True)


if __name__ == "__main__":
    host = os.environ.get("HOST", "0.0.0.0" if PUBLIC_MODE else "127.0.0.1")
    port = int(os.environ.get("PORT", 7860 if PUBLIC_MODE else 5000))
    print(f"Mở http://{host}:{port} — file lưu tại {OUTPUT_DIR} (PUBLIC_MODE={PUBLIC_MODE})")
    app.run(host=host, port=port, threaded=True)
