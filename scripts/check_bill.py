"""Diagnose bill-photo reading: python scripts/check_bill.py path/to/bill.jpg
Runs every reader Steno has (on-device OCR, Sarvam Vision, LLM) and prints what each one found and any error."""
import json
import mimetypes
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "apps" / "api"))
from app.services import local_ocr, sarvam_vision  # noqa: E402

path = Path(sys.argv[1])
data = path.read_bytes()
mime = mimetypes.guess_type(path.name)[0] or "image/jpeg"
if local_ocr.available():
    print("on-device OCR text:\n  " + "\n  ".join(local_ocr.ocr_lines(data)[:40]))
res = sarvam_vision.extract_bill(data, path.name, mime)
print(json.dumps({k: res[k] for k in ("engine", "seconds", "fields", "per_engine", "errors")}, indent=2, ensure_ascii=False))
