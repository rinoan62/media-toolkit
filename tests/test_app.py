import os, sys, tempfile, time, types, unittest
from pathlib import Path

os.environ["OUTPUT_DIR"] = tempfile.mkdtemp()
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pptx import Presentation
from app import app
from core import jobs, slides, tts

H = {"X-Toolkit": "1"}


class Fake:
    def __init__(self, text, voice, rate, pitch):
        self.text = text

    async def save(self, path):
        Path(path).write_bytes(self.text.encode())


class Tests(unittest.TestCase):
    def setUp(self):
        self.c = app.test_client()

    def test_split(self):
        text = "Một câu ngắn. " * 1000 + "x" * 6000
        chunks = tts.split_text(text)
        self.assertTrue(all(len(c) <= tts.MAX_CHARS for c in chunks))
        self.assertEqual("".join(chunks).replace(" ", ""), text.replace(" ", ""))

    def test_tts_job(self):
        sys.modules["edge_tts"] = types.SimpleNamespace(Communicate=Fake)
        job = self.c.post("/api/tts", json={"text": "Xin chào. " * 600}, headers=H).get_json()
        for _ in range(100):
            if jobs.JOBS[job["id"]]["status"] in ("done", "error"):
                break
            time.sleep(0.05)
        self.assertEqual(jobs.JOBS[job["id"]]["status"], "done")

    def test_slides(self):
        md = "# Bài\n## A\n- một\n  - hai\n## B\n" + "- ý dài vừa phải\n" * 25
        name = self.c.post("/api/slides", json={"text": md}, headers=H).get_json()["file"]
        prs = Presentation(Path(os.environ["OUTPUT_DIR"]) / name)
        self.assertEqual(len(prs.slides), 5)
        self.assertEqual(slides.parse(md)[1][0][1], [(0, "một"), (1, "hai")])
        self.assertEqual(len(slides.parse("Mở đầu\n- a\nKết\n- b")[1]), 2)

    def test_security(self):
        self.assertEqual(self.c.post("/api/slides", json={}).status_code, 403)
        self.assertEqual(self.c.get("/", headers={"Host": "evil.com"}).status_code, 403)
        self.assertEqual(self.c.delete("/api/files/..", headers=H).status_code, 404)
        self.assertEqual(self.c.get("/").status_code, 200)

    def test_delogo(self):
        import shutil, subprocess
        from core import video
        out = Path(os.environ["OUTPUT_DIR"]) / "logo.mp4"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "mandelbrot=s=640x360:r=15:end_scale=0.01:start_scale=1",
                        "-t", "3", "-vf", "drawbox=x=500:y=20:w=110:h=40:color=white:t=fill,"
                        "drawbox=x=512:y=30:w=20:h=20:color=black:t=fill,drawbox=x=545:y=30:w=50:h=20:color=black:t=4",
                        "-pix_fmt", "yuv420p", str(out)], check=True)
        job = {"files": []}
        box = video.detect_logo("logo.mp4")
        self.assertTrue(70 < box["x"] < 85 and box["y"] < 12)
        video.remove_logo(job, "logo.mp4", box)
        self.assertEqual(video._size(Path(os.environ["OUTPUT_DIR"]) / job["files"][0]), (640, 360))

    def test_subtitles(self):
        from core import transcribe
        vtt = "WEBVTT\n\n00:00.000 --> 00:01.000\n<c>Xin chào</c>\n\n00:01.000 --> 00:02.000\nXin chào\ncác bạn &amp; tôi"
        self.assertEqual(transcribe.vtt_to_text(vtt), "Xin chào các bạn & tôi")
        t = lambda u: [{"ext": "vtt", "url": u}]
        info = {"language": "vi", "subtitles": {"en": t("en")}, "automatic_captions": {"en": t("aen"), "vi-orig": t("avi")}}
        self.assertEqual(transcribe.pick_track(info, None), "avi")
        self.assertEqual(transcribe.pick_track(info, "en"), "en")


    def test_time_range_and_trim_mp3(self):
        import subprocess
        from core import downloader, video
        self.assertEqual(downloader.parse_range("00:30", "01:45"), (30.0, 105.0))
        self.assertEqual(downloader.parse_range("1:02:03", None), (3723.0, None))
        with self.assertRaises(ValueError):
            downloader.parse_range("02:00", "01:00")
        out = Path(os.environ["OUTPUT_DIR"]) / "tone.mp4"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=4",
                        "-c:a", "aac", str(out)], check=True)
        res = self.c.post("/api/audio", json={"file": "tone.mp4", "start": "00:01", "end": "00:02.5"}, headers=H)
        self.assertEqual(res.status_code, 200)
        jid = res.get_json()["id"]
        for _ in range(100):
            if jobs.JOBS[jid]["status"] in ("done", "error"):
                break
            time.sleep(0.05)
        self.assertEqual(jobs.JOBS[jid]["status"], "done")
        mp3 = Path(os.environ["OUTPUT_DIR"]) / jobs.JOBS[jid]["files"][0]
        dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                             "-of", "default=nw=1:nk=1", str(mp3)], text=True).strip())
        self.assertTrue(1.2 < dur < 1.8, f"Unexpected trimmed duration: {dur}")


if __name__ == "__main__":
    unittest.main()
