"""Link/file video -> văn bản: ưu tiên phụ đề có sẵn, không có thì nhận dạng bằng faster-whisper."""
import html
import re
import tempfile
from pathlib import Path

from .downloader import _base_opts
from .video import resolve


def vtt_to_text(vtt):
    lines = []
    for block in re.split(r"\n\s*\n", vtt.replace("\r", "")):
        rows = block.split("\n")
        start = next((i for i, r in enumerate(rows) if "-->" in r), None)
        if start is None:
            continue
        for row in rows[start + 1:]:
            row = html.unescape(re.sub(r"<[^>]+>", "", row)).strip()
            if row and row not in lines[-2:]:  # phụ đề tự động hay lặp dòng
                lines.append(row)
    return " ".join(lines)


def pick_track(info, lang):
    """Phụ đề người soạn trước, rồi tới phụ đề tự động đúng ngôn ngữ gốc."""
    manual = {k: v for k, v in (info.get("subtitles") or {}).items() if k != "live_chat"}
    auto = info.get("automatic_captions") or {}
    original = lang or info.get("language")
    wanted = [c for c in (original, f"{original}-orig") if c]
    for source, codes in ((manual, wanted), (auto, wanted[::-1]),
                          (manual, [] if lang else list(manual)),
                          (auto, [] if lang else [k for k in auto if k.endswith("-orig")])):
        for code in codes:
            for key in source:
                if key == code or (not code.endswith("-orig") and key.split("-")[0] == code and not key.endswith("-orig")):
                    for track in source[key]:
                        if track.get("ext") == "vtt":
                            return track["url"]
    return None


def _whisper(path, lang, job):
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        raise RuntimeError("Video không có phụ đề. Cài thêm faster-whisper để nhận dạng giọng nói.")
    segments, info = WhisperModel("small", compute_type="int8").transcribe(str(path), language=lang or None, vad_filter=True)
    parts = []
    for s in segments:
        parts.append(s.text.strip())
        job["progress"] = min(99, int(s.end * 100 / (info.duration or 1)))
    return " ".join(parts)


def from_url(job, url, lang):
    import yt_dlp
    with yt_dlp.YoutubeDL(_base_opts()) as ydl:
        info = ydl.extract_info(url, download=False)
        track = pick_track(info, lang)
        if track:
            job["text"] = vtt_to_text(ydl.urlopen(track).read().decode("utf-8", "replace"))
            if job["text"]:
                return
    with tempfile.TemporaryDirectory() as tmp:
        opts = {**_base_opts(), "format": "ba/b", "outtmpl": str(Path(tmp) / "audio.%(ext)s")}
        with yt_dlp.YoutubeDL(opts) as ydl:
            ydl.download([url])
        files = list(Path(tmp).iterdir())
        if not files:
            raise RuntimeError("Không tải được âm thanh")
        job["text"] = _whisper(files[0], lang, job)


def from_file(job, name, lang):
    job["text"] = _whisper(resolve(name), lang, job)
