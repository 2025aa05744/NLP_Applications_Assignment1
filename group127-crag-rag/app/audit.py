"""Audit persistence + export (JSON / CSV / aggregate summary)."""
import csv
import io
import json
from typing import Dict, List

from . import config as C

LOG = C.AUDIT_DIR / "sessions.jsonl"


def save(record: Dict):
    with LOG.open("a") as f:
        f.write(json.dumps(record) + "\n")


def load_all() -> List[Dict]:
    if not LOG.exists():
        return []
    return [json.loads(l) for l in LOG.read_text().splitlines() if l.strip()]


def summary(rows: List[Dict]) -> Dict:
    n = len(rows)
    if not n:
        return {"sessions": 0}
    ans = [r for r in rows if r["status"] == "answered"]
    return {
        "sessions": n,
        "answered": len(ans),
        "insufficient_data": n - len(ans),
        "sessions_with_rewrite": sum(1 for r in rows if r["rewrite_count"] > 0),
        "rewrite_frequency": round(sum(r["rewrite_count"] for r in rows) / n, 3),
        "overall_filtered_chunk_ratio": round(sum(r["chunks_filtered"] for r in rows) / max(1, sum(r["chunks_total"] for r in rows)), 3),
        "mean_groundedness_answered": round(sum(r["groundedness"] for r in ans) / len(ans), 3) if ans else None,
        "mean_latency_s": round(sum(r["latency_s"] for r in rows) / n, 2),
    }


def to_csv(rows: List[Dict]) -> str:
    buf = io.StringIO()
    cols = ["session_id", "query", "status", "confidence", "rewrite_count", "chunks_total", "chunks_filtered",
            "filtered_chunk_ratio", "groundedness", "latency_s", "llm_backend", "final_answer"]
    w = csv.DictWriter(buf, fieldnames=cols, extrasaction="ignore")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()
