import os
from pathlib import Path

OUTPUT_DIR = Path(os.environ.get("OUTPUT_DIR", Path(__file__).parent.parent / "downloads")).expanduser().resolve()
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
