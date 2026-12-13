import os, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp()
os.environ["STENO_DATA_DIR"] = _tmp
for k in ("SUPABASE_URL", "ANTHROPIC_API_KEY", "SARVAM_API_KEY", "COHERE_API_KEY", "JINA_API_KEY"):
    os.environ[k] = ""
os.environ["STENO_OFFICER_PIN"] = "test-pin"
