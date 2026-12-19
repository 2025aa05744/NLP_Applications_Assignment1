"""Multi-format ingestion: long/short PDF, TXT and images (OCR) -> ChromaDB."""
import hashlib
import re
from pathlib import Path
from typing import Callable, Dict, List, Optional

import chromadb
from chromadb.utils import embedding_functions

from . import config as C

_client = None
_collection = None
_ocr = None


def get_collection():
    global _client, _collection
    if _collection is None:
        _client = chromadb.PersistentClient(path=str(C.CHROMA_DIR))
        _collection = _client.get_or_create_collection(
            C.COLLECTION,
            embedding_function=embedding_functions.DefaultEmbeddingFunction(),
            metadata={"hnsw:space": C.DISTANCE},
        )
    return _collection


# ---------------------------------------------------------------- parsing ---
def clean(text: str) -> str:
    text = text.replace("\u00ad", "")
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)          # de-hyphenate line breaks
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n(?!\n)", " ", text)                  # single newline -> space
    text = re.sub(r"\n{2,}", "\n\n", text)
    return text.strip()


def _garbled(txt: str) -> bool:
    """Unmapped glyph ids (/gidNNNN) or very few letters => embedded font without a text layer."""
    if "/gid" in txt:
        return True
    letters = sum(c.isalpha() for c in txt)
    return len(txt) > 200 and letters / len(txt) < 0.5


def _ocr_text(img) -> str:
    global _ocr
    if _ocr is None:
        from rapidocr_onnxruntime import RapidOCR
        _ocr = RapidOCR()
    import numpy as np
    result, _ = _ocr(np.array(img.convert("RGB")))
    return " ".join(r[1] for r in (result or []))


def parse_pdf(path: Path):
    from pypdf import PdfReader
    reader = PdfReader(str(path))
    pdf = None
    for i, page in enumerate(reader.pages, start=1):
        try:
            txt = page.extract_text() or ""
        except Exception:
            txt = ""
        if _garbled(txt) or not txt.strip():              # scanned / broken-font page -> OCR
            import pypdfium2
            pdf = pdf or pypdfium2.PdfDocument(str(path))
            txt = _ocr_text(pdf[i - 1].render(scale=2.5).to_pil())
        yield i, clean(txt)


def parse_txt(path: Path):
    yield 1, clean(path.read_text(encoding="utf-8", errors="ignore"))


def parse_image(path: Path):
    from PIL import Image
    img = Image.open(path)
    if img.mode in ("RGBA", "LA", "P"):                   # flatten transparency onto white
        img = img.convert("RGBA")
        bg = Image.new("RGBA", img.size, "white"); bg.alpha_composite(img); img = bg
    text = _ocr_text(img)
    # Charts yield only labels; keep the filename as semantic context.
    title = path.stem.replace("_", " ").replace("-", " ")
    yield 1, clean(f"Image: {title}. Text extracted via OCR: {text}") if text else ""


# --------------------------------------------------------------- chunking ---
_SENT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9“\"(])")


def split_text(text: str, size: int = C.CHUNK_SIZE, overlap: int = C.CHUNK_OVERLAP) -> List[str]:
    """Sentence-aware sliding window: pack whole sentences up to `size` chars and
    carry the last `overlap` chars into the next chunk so claims that straddle a
    boundary stay intact."""
    sentences: List[str] = []
    for para in text.split("\n\n"):
        for s in _SENT.split(para):
            s = s.strip()
            while len(s) > size:                         # pathological long run
                sentences.append(s[:size]); s = s[size - overlap:]
            if s:
                sentences.append(s)
    chunks, cur = [], ""
    for s in sentences:
        if cur and len(cur) + len(s) + 1 > size:
            chunks.append(cur)
            tail = cur[-overlap:]
            tail = tail[tail.find(" ") + 1:] if " " in tail else tail
            cur = tail
        cur = f"{cur} {s}".strip()
    if cur:
        chunks.append(cur)
    return chunks


def classify(path: Path, n_pages: int) -> str:
    ext = path.suffix.lower()
    if ext == ".pdf":
        return "long_pdf" if n_pages > 10 else "short_pdf"
    if ext == ".txt":
        return "txt"
    return "image"


# ----------------------------------------------------------------- ingest ---
def ingest_file(path: Path, display_name: Optional[str] = None) -> Dict:
    path = Path(path)
    name = display_name or path.name
    ext = path.suffix.lower()
    if ext == ".pdf":
        pages = list(parse_pdf(path))
    elif ext == ".txt":
        pages = list(parse_txt(path))
    elif ext in (".png", ".jpg", ".jpeg"):
        pages = list(parse_image(path))
    else:
        raise ValueError(f"Unsupported file type: {ext}")

    ftype = classify(path, len(pages))
    col = get_collection()
    col.delete(where={"source": name})                    # idempotent re-upload

    ids, docs, metas = [], [], []
    for page_no, text in pages:
        for j, ch in enumerate(split_text(text)):
            if len(ch) < C.MIN_CHUNK_CHARS and ftype != "image":
                continue
            cid = hashlib.md5(f"{name}|{page_no}|{j}|{ch[:40]}".encode()).hexdigest()
            ids.append(cid); docs.append(ch)
            metas.append({"source": name, "type": ftype, "page": page_no, "chunk": j})
    for i in range(0, len(ids), 128):
        col.add(ids=ids[i:i + 128], documents=docs[i:i + 128], metadatas=metas[i:i + 128])
    return {"source": name, "type": ftype, "pages": len(pages), "chunks": len(ids)}


def ingest_folder(folder: Path, log: Callable[[str], None] = print) -> List[Dict]:
    out = []
    exts = {".pdf", ".txt", ".png", ".jpg", ".jpeg"}
    for p in sorted(Path(folder).rglob("*")):
        if p.suffix.lower() in exts:
            r = ingest_file(p)
            log(f"ingested {r}")
            out.append(r)
    return out


def list_documents() -> List[Dict]:
    col = get_collection()
    data = col.get(include=["metadatas"])
    agg: Dict[str, Dict] = {}
    for m in data["metadatas"]:
        a = agg.setdefault(m["source"], {"source": m["source"], "type": m["type"], "chunks": 0})
        a["chunks"] += 1
    return sorted(agg.values(), key=lambda d: d["source"])


def delete_document(source: str):
    get_collection().delete(where={"source": source})


if __name__ == "__main__":
    import sys
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else C.DATA_DIR
    res = ingest_folder(folder)
    print(f"\n{len(res)} files, {sum(r['chunks'] for r in res)} chunks")
