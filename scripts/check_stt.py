"""Check Sarvam speech-to-text with your key: python scripts/check_stt.py path/to/clip.wav [kn|hi|en]
Record a test clip on Ubuntu with:  arecord -d 4 -f cd /tmp/test.wav
Prints Sarvam's own error text for every attempt, so a 503 in the app can be traced."""
import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps" / "api"))
logging.basicConfig(level=logging.WARNING, format="%(message)s")

from app import config  # noqa: E402  (loads .env)
from app.services import sarvam_stt  # noqa: E402

if len(sys.argv) < 2:
    sys.exit(__doc__)
path = Path(sys.argv[1])
lang = sys.argv[2] if len(sys.argv) > 2 else "kn"
print("Sarvam key set:", bool(config.SARVAM_API_KEY), "| model:", sarvam_stt.MODEL, "| file:", path.name, path.stat().st_size, "bytes")
try:
    r = sarvam_stt.transcribe(path.read_bytes(), path.name, lang)
    print("OK, transcript:", r["transcript"])
except Exception as e:  # noqa: BLE001
    print("FAILED:", e)
