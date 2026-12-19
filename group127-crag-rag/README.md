# Group 127 – Self-Corrective Agentic RAG (Climate & Environmental Reports)

CRAG / Self-RAG inspired pipeline: Retrieve → **Retrieval Grader** → **Query Rewriter** → Generate → **Hallucination Checker** → Revise / Fallback.
FastAPI back-end (custom streamed state machine), ChromaDB vector store, browser UI with live state-transition view and exportable audit reports.

## Quick start
```bash
python3 -m venv .venv && source .venv/bin/activate     # Python 3.9+
pip install -r requirements.txt
python -m app.ingest               # parse/OCR/chunk/embed data/ -> storage/chroma (~3 min)
uvicorn app.main:app --port 8000   # http://localhost:8000
```
Optional LLM: `export OPENAI_API_KEY=...` (any OpenAI-compatible API) or `export LLM_PROVIDER=ollama OLLAMA_MODEL=llama3.2`.
Without either, the offline lightweight graders in `app/llm.py` are used.

## Layout
`app/` backend · `static/` UI · `data/` curated corpus (`scripts/download_data.py` recreates it) · `scripts/` evaluation, screenshots, report builder · `reports/` Task A, Task B and Literature Review PDFs.

All tunables (chunk size/overlap, top-k, thresholds, retries) are in `app/config.py`; see `reports/Task_A_Report.pdf` for justification.
