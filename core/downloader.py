import os
import shutil
import uuid
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from .config import OUTPUT_DIR

HEIGHTS = {"720", "1080", "2160"}
NO_WM = "[format_note!*=?watermarked]"  # TikTok gắn nhãn này cho bản có logo
IMAGE_TYPES = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}


def _base_opts():
    opts = {"quiet": True, "no_warnings": True, "noplaylist": True}
    cookies = os.environ.get("COOKIES_FILE")  # cho Instagram/Facebook/X khi cần đăng nhập
    if cookies:
        opts["cookiefile"] = cookies
    return opts


def preview(url):
    import yt_dlp
    with yt_dlp.YoutubeDL({**_base_opts(), "extract_flat": "in_playlist"}) as ydl:
        info = ydl.extract_info(url, download=False)
    entries = info.get("entries")
    thumbs = info.get("thumbnails") or []
    return {
        "title": info.get("title") or url,
        "thumbnail": info.get("thumbnail") or (thumbs[-1].get("url") if thumbs else None),
        "duration": info.get("duration"),
        "count": len(list(entries)) if entries is not None else 1,
    }


def build_options(mode, quality):
    """mode: mp4 | mp3 | wav"""
    if mode not in {"mp4", "mp3", "wav"}:
        raise ValueError("Định dạng không hợp lệ")
    if not shutil.which("ffmpeg"):
        raise RuntimeError("Chưa cài ffmpeg")
    opts = {**_base_opts(), "ignoreerrors": "only_download",
            "outtmpl": str(OUTPUT_DIR / "%(title).100B [%(id)s].%(ext)s")}
    if mode == "mp4":
        h = quality if quality in HEIGHTS else "1080"
        opts.update(format=f"bv*{NO_WM}+ba/b{NO_WM}/bv*+ba/b", format_sort=[f"res:{h}", "ext:mp4:m4a"],
                    merge_output_format="mp4",
                    postprocessors=[{"key": "FFmpegVideoRemuxer", "preferedformat": "mp4"}])
    else:
        opts.update(format=f"ba/b{NO_WM}/ba/b", postprocessors=[
            {"key": "FFmpegExtractAudio", "preferredcodec": mode, "preferredquality": "192"}])
    return opts


def download_image(job, url):
    """Link ảnh trực tiếp. Trả về False nếu link không phải ảnh."""
    if not urlparse(url).path.lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
        return False
    req = Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urlopen(req, timeout=30) as r:
        ext = IMAGE_TYPES.get(r.headers.get_content_type())
        if not ext:
            return False
        data = r.read(50 * 1024 * 1024)
    out = OUTPUT_DIR / f"image-{uuid.uuid4().hex[:8]}{ext}"
    out.write_bytes(data)
    job["files"].append(out.name)
    return True


def download(job, url, mode, quality):
    if download_image(job, url):
        return
    import yt_dlp

    def on_progress(d):
        total = d.get("total_bytes") or d.get("total_bytes_estimate")
        if d["status"] == "downloading" and total:
            job["progress"] = min(99, int(d["downloaded_bytes"] * 100 / total))

    def on_file(path):
        job["files"].append(Path(path).name)

    opts = build_options(mode, quality)
    opts.update(progress_hooks=[on_progress], post_hooks=[on_file])
    with yt_dlp.YoutubeDL(opts) as ydl:
        code = ydl.download([url])
    if code and not job["files"]:
        raise RuntimeError("Tải thất bại. Thử cập nhật yt-dlp hoặc dùng cookie.")
    if code:
        job["message"] = "Một số video trong danh sách bị lỗi"
