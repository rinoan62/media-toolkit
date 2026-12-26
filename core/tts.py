import asyncio
import re
import tempfile
import uuid
from pathlib import Path

from .config import OUTPUT_DIR

MAX_CHARS = 2500


def split_text(text, limit=MAX_CHARS):
    """Cắt theo câu; câu quá dài thì cắt theo từ, từ quá dài thì cắt cứng."""
    pieces = []
    for sentence in re.split(r"(?<=[.!?…;])\s+|(?<=[。！？])|\n+", text.strip()):
        sentence = sentence.strip()
        while len(sentence) > limit:
            cut = sentence.rfind(" ", 0, limit + 1)
            cut = cut if cut > 0 else limit
            pieces.append(sentence[:cut])
            sentence = sentence[cut:].strip()
        if sentence:
            pieces.append(sentence)
    chunks = []
    for p in pieces:
        if chunks and len(chunks[-1]) + 1 + len(p) <= limit:
            chunks[-1] += " " + p
        else:
            chunks.append(p)
    return chunks


async def _speak(text, voice, rate, pitch, path, retries=4):
    import edge_tts
    for attempt in range(retries):
        try:
            await edge_tts.Communicate(text, voice, rate=f"{rate:+d}%", pitch=f"{pitch:+d}Hz").save(str(path))
            return
        except Exception:
            if attempt == retries - 1:
                raise
            await asyncio.sleep(2 ** attempt)


def list_voices():
    import edge_tts
    voices = asyncio.run(edge_tts.list_voices())
    return [{"id": v["ShortName"], "locale": v["Locale"], "gender": v["Gender"]} for v in voices]


def synthesize(job, text, voice, rate=0, pitch=0, name=None):
    chunks = split_text(text)
    if not chunks:
        raise ValueError("Văn bản trống")
    out = OUTPUT_DIR / (name or f"tts-{uuid.uuid4().hex[:8]}.mp3")
    with tempfile.TemporaryDirectory() as tmp:
        merged = Path(tmp) / "merged.mp3"
        with merged.open("wb") as joined:
            for i, chunk in enumerate(chunks):
                part = Path(tmp) / f"{i}.mp3"
                asyncio.run(_speak(chunk, voice, rate, pitch, part))
                # MP3 cùng thông số nên nối trực tiếp được, không cần ffmpeg
                joined.write(part.read_bytes())
                job["progress"] = int((i + 1) * 99 / len(chunks))
        out.write_bytes(merged.read_bytes())
    job["files"].append(out.name)
