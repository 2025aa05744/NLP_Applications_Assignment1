"""Central configuration. Every tunable that the report justifies lives here."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
STORAGE_DIR = ROOT / "storage"
CHROMA_DIR = STORAGE_DIR / "chroma"
UPLOAD_DIR = STORAGE_DIR / "uploads"
AUDIT_DIR = STORAGE_DIR / "audit"
for _d in (CHROMA_DIR, UPLOAD_DIR, AUDIT_DIR):
    _d.mkdir(parents=True, exist_ok=True)

# ---- Chunking -------------------------------------------------------------
CHUNK_SIZE = 900        # characters (~200 tokens)
CHUNK_OVERLAP = 150     # characters (~17 %)
MIN_CHUNK_CHARS = 120   # drop OCR/page-number fragments shorter than this

# ---- Embedding / vector DB -------------------------------------------------
COLLECTION = "climate_reports"
EMBED_MODEL = "all-MiniLM-L6-v2 (Chroma default ONNX, 384-d)"
DISTANCE = "cosine"     # HNSW space

# ---- Retrieval & grading ----------------------------------------------------
TOP_K = 8
RELEVANCE_THRESHOLD = 0.42   # hybrid score needed for "Relevant" (local grader)
MIN_RELEVANT_CHUNKS = 2      # fewer than this triggers the Query Rewriter
GROUNDEDNESS_THRESHOLD = 0.55  # per-claim support needed (local checker)
MAX_RETRIES_DEFAULT = 2
MAX_RETRIES_LIMIT = 3

# ---- LLM backend (auto-detected, see llm.py) --------------------------------
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "auto")  # auto | openai | ollama | local
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.2")
