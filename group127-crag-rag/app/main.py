"""FastAPI backend: upload/ingest, streamed self-corrective query, audit export."""
import json
import shutil
from pathlib import Path
from typing import List

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import audit, config as C
from .graph import llm, run_graph
from .ingest import delete_document, get_collection, ingest_file, list_documents

app = FastAPI(title="Group 127 - Self-Corrective Agentic RAG (Climate)")
STATIC = C.ROOT / "static"
ALLOWED = {".pdf", ".txt", ".png", ".jpg", ".jpeg"}


class Query(BaseModel):
    query: str
    max_retries: int = C.MAX_RETRIES_DEFAULT
    top_k: int = C.TOP_K


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/config")
def config():
    return {"llm_backend": llm().name, "chunk_size": C.CHUNK_SIZE, "chunk_overlap": C.CHUNK_OVERLAP,
            "embedding": C.EMBED_MODEL, "top_k": C.TOP_K, "relevance_threshold": C.RELEVANCE_THRESHOLD,
            "groundedness_threshold": C.GROUNDEDNESS_THRESHOLD, "max_retries_default": C.MAX_RETRIES_DEFAULT,
            "total_chunks": get_collection().count()}


@app.get("/api/documents")
def documents():
    return list_documents()


@app.delete("/api/documents/{name}")
def remove(name: str):
    delete_document(name)
    return {"deleted": name}


@app.post("/api/upload")
def upload(files: List[UploadFile] = File(...)):
    """Bulk upload: every accepted file is parsed, chunked and embedded."""
    results = []
    for f in files:
        name = Path(f.filename).name
        if Path(name).suffix.lower() not in ALLOWED:
            results.append({"source": name, "error": "unsupported file type"})
            continue
        dest = C.UPLOAD_DIR / name
        with dest.open("wb") as out:
            shutil.copyfileobj(f.file, out)
        try:
            results.append(ingest_file(dest, name))
        except Exception as e:  # noqa: BLE001
            results.append({"source": name, "error": str(e)})
    return results


@app.post("/api/query")
def query(q: Query):
    if not q.query.strip():
        raise HTTPException(400, "empty query")

    def stream():
        for e in run_graph(q.query.strip(), q.max_retries, q.top_k):
            yield f"data: {json.dumps(e)}\n\n"

    return StreamingResponse(stream(), media_type="text/event-stream")


@app.get("/api/audit")
def audit_json():
    rows = audit.load_all()
    return JSONResponse({"summary": audit.summary(rows), "sessions": rows},
                        headers={"Content-Disposition": "attachment; filename=audit_report.json"})


@app.get("/api/audit.csv")
def audit_csv():
    return PlainTextResponse(audit.to_csv(audit.load_all()), media_type="text/csv",
                             headers={"Content-Disposition": "attachment; filename=audit_report.csv"})


@app.delete("/api/audit")
def audit_clear():
    audit.LOG.unlink(missing_ok=True)
    return {"cleared": True}


app.mount("/static", StaticFiles(directory=STATIC), name="static")
