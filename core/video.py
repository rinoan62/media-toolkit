"""Dò và xoá logo/watermark đứng yên bằng ffmpeg delogo."""
import shutil
import subprocess
import uuid

from .config import OUTPUT_DIR

VIDEO = {".mp4", ".mkv", ".webm", ".mov", ".m4v"}
IMAGE = {".jpg", ".jpeg", ".png", ".webp"}
AUDIO = {".mp3", ".wav", ".m4a", ".ogg", ".opus", ".flac"}


def resolve(name):
    path = (OUTPUT_DIR / str(name)).resolve()
    if path.parent != OUTPUT_DIR or not path.is_file():
        raise ValueError("Không tìm thấy file")
    return path


def _run(args):
    if not shutil.which("ffmpeg"):
        raise RuntimeError("Chưa cài ffmpeg")
    r = subprocess.run(["ffmpeg", "-y", "-v", "error", *args], capture_output=True, text=True, errors="replace")
    if r.returncode:
        raise RuntimeError(r.stderr.strip().splitlines()[-1] if r.stderr.strip() else "ffmpeg lỗi")


def detect_logo(name, samples=40):
    """Tìm nét đứng yên ở 4 góc video. Trả về khung theo % hoặc None."""
    path = resolve(name)
    if path.suffix.lower() not in VIDEO:
        return None
    try:
        import cv2
        import numpy as np
    except ImportError:
        raise RuntimeError("Cần cài opencv-python-headless để tự dò. Bạn vẫn kéo khung bằng tay được.")
    cap = cv2.VideoCapture(str(path))
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    edges, grays = [], []
    for i in range(samples):
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(total * (i + 0.5) / samples))
        ok, frame = cap.read()
        if ok:
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            grays.append(gray)
            edges.append(cv2.Canny(gray, 80, 160) > 0)
    cap.release()
    if len(edges) < 8 or np.std(np.stack(grays), axis=0).mean() < 3:
        return None  # video quá ngắn hoặc hình gần như đứng yên thì không phân biệt được
    h, w = grays[0].shape
    still = (np.mean(edges, axis=0) > 0.75).astype(np.uint8) * 255
    mask = np.zeros_like(still)
    ch, cw = int(h * 0.22), int(w * 0.38)
    for ys in (slice(0, ch), slice(h - ch, h)):
        for xs in (slice(0, cw), slice(w - cw, w)):
            mask[ys, xs] = still[ys, xs]
    k = max(5, w // 60) | 1
    merged = cv2.dilate(mask, np.ones((k, k), np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(merged)
    best, score = None, 0
    for i in range(1, count):
        x, y, bw, bh, _ = stats[i]
        pixels = int(np.count_nonzero(mask[labels == i]))
        # bỏ viền đen/khung hình: quá dẹt hoặc quá to
        if pixels > score and pixels >= 40 and bh >= h * 0.025 and bw >= w * 0.03 and bw < cw and bh < ch:
            best, score = (x, y, bw, bh), pixels
    if not best:
        return None
    x, y, bw, bh = map(int, best)
    return {"x": round(x * 100 / w, 2), "y": round(y * 100 / h, 2),
            "w": round(bw * 100 / w, 2), "h": round(bh * 100 / h, 2)}


def _size(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height:stream_side_data=rotation", "-of", "default=nw=1", str(path)],
                       capture_output=True, text=True)
    info = dict(l.split("=", 1) for l in r.stdout.splitlines() if "=" in l)
    if "width" not in info:
        raise RuntimeError("Không đọc được kích thước file")
    w, h = int(info["width"]), int(info["height"])
    return (h, w) if abs(int(float(info.get("rotation", 0)))) in (90, 270) else (w, h)


def remove_logo(job, name, box):
    path = resolve(name)
    ext = path.suffix.lower()
    if ext not in VIDEO | IMAGE:
        raise ValueError("Chỉ xử lý được video hoặc ảnh")
    W, H = _size(path)
    x = max(1, min(W - 6, round(float(box["x"]) * W / 100)))
    y = max(1, min(H - 6, round(float(box["y"]) * H / 100)))
    w = max(4, min(W - x - 1, round(float(box["w"]) * W / 100)))
    h = max(4, min(H - y - 1, round(float(box["h"]) * H / 100)))
    vf = f"delogo=x={x}:y={y}:w={w}:h={h}"
    out = OUTPUT_DIR / f"clean-{uuid.uuid4().hex[:6]}-{path.stem[:60]}{ext if ext in IMAGE else '.mp4'}"
    if ext in IMAGE:
        quality = {".png": [], ".webp": ["-quality", "95"]}.get(ext, ["-q:v", "2"])
        _run(["-i", str(path), "-vf", vf, "-frames:v", "1", *quality, str(out)])
    else:
        # CRF 18: gần như không giảm chất lượng nhìn thấy được
        _run(["-i", str(path), "-vf", f"{vf},scale=trunc(iw/2)*2:trunc(ih/2)*2", "-c:v", "libx264",
              "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
              "-movflags", "+faststart", str(out)])
    job["files"].append(out.name)


def to_mp3(job, name, start=None, end=None):
    from .downloader import parse_range
    path = resolve(name)
    s, e = parse_range(start, end)
    out = OUTPUT_DIR / f"{path.stem[:60]}-{uuid.uuid4().hex[:6]}.mp3"
    args = []
    if s is not None:
        args += ["-ss", f"{s:.3f}"]
    args += ["-i", str(path)]
    if e is not None:
        dur = e - (s or 0.0)
        args += ["-t", f"{dur:.3f}"]
    args += ["-vn", "-b:a", "192k", str(out)]
    _run(args)
    job["files"].append(out.name)
