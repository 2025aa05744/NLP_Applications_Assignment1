"""LLM abstraction with three interchangeable back-ends.

* openai  - any OpenAI-compatible chat API (set OPENAI_API_KEY [+ OPENAI_BASE_URL])
* ollama  - local model served by Ollama (set OLLAMA_MODEL)
* local   - zero-dependency, fully offline "lightweight graders": hybrid
            embedding+lexical relevance grading, extractive generation and
            sentence-level support scoring. This is also the Task-B prototype
            of replacing LLM graders with small local models.

Every back-end exposes the same four operations used by the graph nodes.
"""
import json
import re
from typing import Dict, List

import numpy as np
import requests

from . import config as C

STOP = set("""a an the and or of to in on for with by from at as is are was were be been being this that these those it its
what which who whom how why when where does do did can could should would will shall may might about into over under between
than then there their them they we you your our i he she his her not no yes any all some more most much many such per via
also have has had having if else so but""".split())

_SENT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9“\"(])")


def tokens(text: str) -> List[str]:
    out = []
    for w in re.findall(r"[a-zA-Z0-9%.°]+", text.lower()):
        w = w.strip(".")
        if not w or w in STOP:
            continue
        for suf in ("ing", "ed", "es", "s"):            # crude stemmer
            if len(w) > 4 and w.endswith(suf):
                w = w[: -len(suf)]
                break
        out.append(w)
    return out


def split_sentences(text: str) -> List[str]:
    return [s.strip() for s in _SENT.split(text.replace("\n", " ")) if len(s.strip()) > 25]


def _embed(texts: List[str]) -> np.ndarray:
    from .ingest import get_collection
    ef = get_collection()._embedding_function
    v = np.array(ef(texts), dtype=float)
    return v / (np.linalg.norm(v, axis=1, keepdims=True) + 1e-9)


# ------------------------------------------------------------ local back-end ---
class LocalLLM:
    name = "local-lightweight-graders"

    def grade(self, query: str, chunk: str, sim: float) -> Dict:
        q = set(tokens(query))
        c = set(tokens(chunk))
        cov = len(q & c) / max(1, len(q))
        score = 0.65 * max(0.0, sim) + 0.35 * cov
        # gate: a high blended score alone must not pass a chunk with no lexical/semantic anchor
        label = "Relevant" if score >= C.RELEVANCE_THRESHOLD and (cov >= 0.34 or sim >= 0.55) else "Irrelevant"
        return {"label": label, "score": round(score, 3),
                "reason": f"semantic={sim:.2f}, keyword coverage={cov:.2f}"}

    def rewrite(self, query: str, chunks: List[str], attempt: int) -> str:
        """Query expansion: acronym expansion + pseudo-relevance feedback terms
        taken from the best-matching chunks."""
        acr = {"ghg": "greenhouse gas", "ghgs": "greenhouse gases", "ndc": "nationally determined contributions",
               "ndcs": "nationally determined contributions", "ccs": "carbon capture and storage",
               "ar6": "IPCC Sixth Assessment Report", "sr15": "Special Report on Global Warming of 1.5C",
               "re": "renewable energy", "nze": "net zero emissions", "co2": "carbon dioxide CO2",
               "ev": "electric vehicles", "wg3": "Working Group III mitigation", "wg1": "Working Group I physical science",
               "wg2": "Working Group II impacts adaptation"}
        words = re.findall(r"[\w.]+", query)
        exp = [acr.get(w.lower(), w) for w in words]
        base = " ".join(w for w in exp if w.lower() not in STOP) or query
        extra: List[str] = []
        if chunks:
            from collections import Counter
            cnt = Counter(t for ch in chunks[:3] for t in tokens(ch))
            qt = set(tokens(base))
            extra = [t for t, _ in cnt.most_common(30) if t not in qt and len(t) > 4][: 3 + attempt]
        return (base + " " + " ".join(extra) + " climate").strip()

    def generate(self, query: str, chunks: List[Dict]) -> str:
        pool = []
        for i, ch in enumerate(chunks, start=1):
            for s in split_sentences(ch["text"]):
                if 40 <= len(s) <= 400 and (s[0].isupper() or s[0].isdigit()) and "Summary for Policymakers" not in s:
                    pool.append((s, i))
        if not pool:
            return ""
        qv = _embed([query])[0]
        sv = _embed([s for s, _ in pool])
        qt = set(tokens(query))
        scored = []
        for (s, i), v in zip(pool, sv):
            cov = len(qt & set(tokens(s))) / max(1, len(qt))
            scored.append((0.6 * float(v @ qv) + 0.4 * cov, s, i))
        scored.sort(reverse=True)
        out, seen = [], []
        for sc, s, i in scored:
            if sc < 0.40 or len(out) >= 3:
                continue
            if any(len(set(tokens(s)) & set(tokens(p))) / max(1, len(set(tokens(s)))) > 0.7 for p in seen):
                continue
            seen.append(s); out.append(f"{s} [{i}]")
        return " ".join(out)

    def verify(self, answer: str, chunks: List[Dict]) -> List[Dict]:
        claims = [re.sub(r"\s*\[\d+\]", "", s).strip() for s in split_sentences(answer)]
        claims = [c for c in claims if c]
        if not claims:
            return []
        ev, ev_meta = [], []
        for i, ch in enumerate(chunks, start=1):
            for s in split_sentences(ch["text"]) or [ch["text"]]:
                ev.append(s); ev_meta.append(i)
        cv, evv = _embed(claims), _embed(ev)
        sims = cv @ evv.T
        ev_tok = [set(tokens(e)) for e in ev]
        all_tok = set().union(*ev_tok) if ev_tok else set()
        res = []
        for ci, c in enumerate(claims):
            ct = set(tokens(c))
            best, best_j = 0.0, 0
            for j in range(len(ev)):
                contain = len(ct & ev_tok[j]) / max(1, len(ct))
                sc = 0.5 * float(sims[ci, j]) + 0.5 * contain
                if sc > best:
                    best, best_j = sc, j
            nums = set(re.findall(r"\d[\d.,]*", c))
            missing = [n for n in nums if n.strip(".,") not in " ".join(ev)]
            supported = best >= C.GROUNDEDNESS_THRESHOLD and not missing
            res.append({"claim": c, "supported": supported, "score": round(best, 3),
                        "evidence": f"[{ev_meta[best_j]}] {ev[best_j][:160]}",
                        "note": f"unsupported numbers: {missing}" if missing else ""})
        return res


# ---------------------------------------------------------- LLM-based modes ---
def _json(text: str):
    m = re.search(r"[\[{].*[\]}]", text, re.S)
    return json.loads(m.group(0)) if m else None


class ChatLLM(LocalLLM):
    """Uses an LLM for rewriting, generation and judgement; keeps local grader as fallback
    if the model returns malformed JSON."""

    def __init__(self, kind: str):
        self.kind = kind
        self.name = f"{kind}:{C.OPENAI_MODEL if kind == 'openai' else C.OLLAMA_MODEL}"

    def _chat(self, system: str, user: str) -> str:
        if self.kind == "openai":
            r = requests.post(f"{C.OPENAI_BASE_URL}/chat/completions", timeout=90,
                              headers={"Authorization": f"Bearer {C.OPENAI_API_KEY}"},
                              json={"model": C.OPENAI_MODEL, "temperature": 0,
                                    "messages": [{"role": "system", "content": system},
                                                 {"role": "user", "content": user}]})
            r.raise_for_status()
            return r.json()["choices"][0]["message"]["content"]
        r = requests.post(f"{C.OLLAMA_URL}/api/chat", timeout=180,
                          json={"model": C.OLLAMA_MODEL, "stream": False, "options": {"temperature": 0},
                                "messages": [{"role": "system", "content": system},
                                             {"role": "user", "content": user}]})
        r.raise_for_status()
        return r.json()["message"]["content"]

    def grade(self, query, chunk, sim):
        try:
            out = _json(self._chat(
                "You grade whether a document chunk contains information useful for answering a question. "
                'Reply ONLY JSON: {"relevant": true|false, "reason": "<10 words"}', f"Question: {query}\n\nChunk:\n{chunk}"))
            rel = bool(out["relevant"])
            return {"label": "Relevant" if rel else "Irrelevant", "score": round(sim, 3), "reason": out.get("reason", "")}
        except Exception:
            return super().grade(query, chunk, sim)

    def rewrite(self, query, chunks, attempt):
        try:
            t = self._chat("Rewrite the user's question as a precise, self-contained search query for climate/"
                           "energy policy reports. Expand acronyms, add key terms. Reply with the query only.", query)
            return t.strip().strip('"')
        except Exception:
            return super().rewrite(query, chunks, attempt)

    def generate(self, query, chunks):
        ctx = "\n\n".join(f"[{i}] {c['text']}" for i, c in enumerate(chunks, start=1))
        try:
            return self._chat("Answer ONLY from the numbered context. Cite sources like [1]. Be concise (max 5 sentences). "
                              "If the context lacks the answer, say you do not know.", f"Context:\n{ctx}\n\nQuestion: {query}").strip()
        except Exception:
            return super().generate(query, chunks)

    def verify(self, answer, chunks):
        ctx = "\n\n".join(f"[{i}] {c['text']}" for i, c in enumerate(chunks, start=1))
        try:
            out = _json(self._chat(
                "Split the answer into atomic claims. For each, decide if the context fully supports it. Reply ONLY JSON list: "
                '[{"claim": str, "supported": bool, "evidence": "short quote", "note": str}]',
                f"Context:\n{ctx}\n\nAnswer:\n{answer}"))
            return [{"claim": o["claim"], "supported": bool(o["supported"]), "score": 1.0 if o["supported"] else 0.0,
                     "evidence": o.get("evidence", ""), "note": o.get("note", "")} for o in out]
        except Exception:
            return super().verify(answer, chunks)


def get_llm():
    p = C.LLM_PROVIDER
    if p == "openai" or (p == "auto" and C.OPENAI_API_KEY):
        return ChatLLM("openai")
    if p == "ollama":
        return ChatLLM("ollama")
    if p == "auto":
        try:
            requests.get(C.OLLAMA_URL, timeout=0.5)
            return ChatLLM("ollama")
        except Exception:
            pass
    return LocalLLM()
