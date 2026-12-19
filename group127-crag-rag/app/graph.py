"""Self-corrective RAG state machine (CRAG / Self-RAG inspired).

States:  RETRIEVE -> GRADE -> (enough relevant?) -> GENERATE -> VERIFY -> FINALIZE
                       \\-> REWRITE -> RETRIEVE ...  (max_retries)    \\-> REVISE -> VERIFY
                            \\-> FALLBACK("insufficient data")

`run_graph` is a generator that yields one event per state transition so the UI
can animate the graph in real time (Server-Sent Events) and the same events are
stored as the audit log.
"""
import time
import uuid
from typing import Dict, Generator, List

from . import config as C
from .ingest import get_collection
import re

from .llm import get_llm, split_sentences

_llm = None


def llm():
    global _llm
    if _llm is None:
        _llm = get_llm()
    return _llm


def retrieve(query: str, k: int) -> List[Dict]:
    col = get_collection()
    if col.count() == 0:
        return []
    r = col.query(query_texts=[query], n_results=min(k, col.count()),
                  include=["documents", "metadatas", "distances"])
    out = []
    for i, (d, m, dist) in enumerate(zip(r["documents"][0], r["metadatas"][0], r["distances"][0])):
        out.append({"id": f"{m['source']}#p{m['page']}c{m['chunk']}", "text": d, "source": m["source"],
                    "type": m["type"], "page": m["page"], "sim": round(1 - dist, 3)})
    return out


def _confidence(grounded_ratio: float, avg_rel: float, retries: int) -> str:
    s = 0.6 * grounded_ratio + 0.4 * min(1.0, avg_rel / 0.7) - 0.05 * retries
    return "High" if s >= 0.85 else "Medium" if s >= 0.6 else "Low"


def run_graph(query: str, max_retries: int = C.MAX_RETRIES_DEFAULT, top_k: int = C.TOP_K) -> Generator[Dict, None, None]:
    max_retries = max(0, min(max_retries, C.MAX_RETRIES_LIMIT))
    t0 = time.time()
    model = llm()
    sid = uuid.uuid4().hex[:8]
    audit: Dict = {"session_id": sid, "query": query, "max_retries": max_retries, "top_k": top_k,
                   "llm_backend": model.name, "attempts": [], "rewrites": []}
    cur_q = query
    relevant: List[Dict] = []
    total_chunks = total_irrelevant = 0

    def ev(node: str, **data):
        return {"node": node, "t": round(time.time() - t0, 2), **data}

    attempt = 0
    while True:
        yield ev("retrieve", attempt=attempt, query=cur_q, status="running")
        chunks = retrieve(cur_q, top_k)
        yield ev("retrieve", attempt=attempt, query=cur_q, status="done", n=len(chunks))

        yield ev("grade", attempt=attempt, status="running")
        graded = []
        for ch in chunks:
            g = model.grade(query, ch["text"], ch["sim"])
            row = {**ch, "grade": g["label"], "score": g["score"], "reason": g["reason"], "attempt": attempt}
            graded.append(row)
            yield ev("grade", attempt=attempt, status="chunk", chunk={**row, "text": row["text"][:260]})
        rel = [c for c in graded if c["grade"] == "Relevant"]
        total_chunks += len(graded); total_irrelevant += len(graded) - len(rel)
        audit["attempts"].append({"attempt": attempt, "query": cur_q, "retrieved": len(graded),
                                  "relevant": len(rel), "chunks": [{**{k: v for k, v in c.items() if k != "text"}, "text": c["text"][:300]} for c in graded]})
        yield ev("grade", attempt=attempt, status="done", relevant=len(rel), irrelevant=len(graded) - len(rel))
        # keep best evidence seen so far across attempts
        seen = {c["id"] for c in relevant}
        relevant += [c for c in rel if c["id"] not in seen]

        if len(relevant) >= C.MIN_RELEVANT_CHUNKS:
            break
        if attempt >= max_retries:
            break
        attempt += 1
        top = sorted(graded, key=lambda c: -c["score"])
        new_q = model.rewrite(query, [c["text"] for c in top], attempt)
        audit["rewrites"].append({"attempt": attempt, "from": cur_q, "to": new_q})
        yield ev("rewrite", attempt=attempt, status="done", original=cur_q, rewritten=new_q)
        cur_q = new_q

    def finish(answer, confidence, status, grounded=0.0, claims=None):
        n_rw = len(audit["rewrites"])
        audit.update({"final_answer": answer, "confidence": confidence, "status": status,
                      "groundedness": round(grounded, 3), "claims": claims or [],
                      "rewrite_count": n_rw,
                      "filtered_chunk_ratio": round(total_irrelevant / total_chunks, 3) if total_chunks else 0.0,
                      "chunks_total": total_chunks, "chunks_filtered": total_irrelevant,
                      "latency_s": round(time.time() - t0, 2)})
        from .audit import save
        save(audit)
        return ev("final", answer=answer, confidence=confidence, status=status, audit=audit,
                  sources=[{"id": f"[{i}]", "source": c["source"], "page": c["page"], "type": c["type"]}
                           for i, c in enumerate(relevant, start=1)])

    if len(relevant) < C.MIN_RELEVANT_CHUNKS:
        yield ev("fallback", status="done", reason=f"Only {len(relevant)} relevant chunk(s) after {attempt} rewrite(s).")
        yield finish("Insufficient data: the indexed climate and environmental documents do not contain enough "
                     "relevant evidence to answer this question reliably.", "Low", "insufficient_data")
        return

    relevant = sorted(relevant, key=lambda c: -c["score"])[:6]
    yield ev("generate", status="running")
    answer = model.generate(cur_q, relevant)
    yield ev("generate", status="done", answer=answer)

    claims: List[Dict] = []
    for rev in range(2):                                  # initial check + one revision
        yield ev("verify", status="running", revision=rev)
        claims = model.verify(answer, relevant) if answer else []
        ok = [c for c in claims if c["supported"]]
        ratio = len(ok) / len(claims) if claims else 0.0
        yield ev("verify", status="done", revision=rev, claims=claims, groundedness=round(ratio, 3),
                 passed=bool(claims) and ratio == 1.0)
        if claims and ratio == 1.0:
            break
        if rev == 0 and ok:
            keep = {c["claim"] for c in ok}
            sents = [s for s in split_sentences(answer) if re.sub(r"\s*\[\d+\]", "", s).strip() in keep]
            answer = " ".join(sents)
            yield ev("revise", status="done", removed=len(claims) - len(ok), answer=answer)
        else:
            break

    ok = [c for c in claims if c["supported"]]
    ratio = len(ok) / len(claims) if claims else 0.0
    if not ok:
        yield ev("fallback", status="done", reason="No claim in the draft answer was supported by graded chunks.")
        yield finish("Insufficient data: a grounded answer could not be produced from the retrieved evidence.",
                     "Low", "insufficient_data", 0.0, claims)
        return
    avg_rel = sum(c["score"] for c in relevant) / len(relevant)
    conf = _confidence(ratio, avg_rel, len(audit["rewrites"]))
    yield finish(answer, conf, "answered", ratio, claims)
