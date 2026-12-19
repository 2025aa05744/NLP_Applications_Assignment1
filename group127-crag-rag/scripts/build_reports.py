"""Builds the three deliverable PDFs in ./reports:
Task_A_Report.pdf, Task_B_Enhancement_Plan.pdf, Part_B_Literature_Review.pdf
Run:  python scripts/build_reports.py
"""
import json
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (Image, PageBreak, Paragraph, Preformatted, SimpleDocTemplate, Spacer, Table,
                                TableStyle)

R = Path(__file__).resolve().parent.parent / "reports"
SS = getSampleStyleSheet()
H1 = ParagraphStyle("H1", parent=SS["Heading1"], textColor=colors.HexColor("#1f7a5a"), fontSize=17)
H2 = ParagraphStyle("H2", parent=SS["Heading2"], textColor=colors.HexColor("#17332a"), fontSize=13)
B = ParagraphStyle("B", parent=SS["BodyText"], fontSize=9.6, leading=13.5)
SM = ParagraphStyle("SM", parent=B, fontSize=8.2, leading=10.5)
CODE = ParagraphStyle("C", fontName="Courier", fontSize=8, leading=10, backColor=colors.HexColor("#f0f5f2"))
CAP = ParagraphStyle("Cap", parent=SM, textColor=colors.grey, alignment=1)


def P(t, s=B): return Paragraph(t, s)
def bullets(items): return [P("• " + i) for i in items]
def code(t): return Preformatted(t, CODE)


def table(rows, widths=None, head=True, fs=8.2):
    data = [[Paragraph(str(c), ParagraphStyle("t", parent=SM, fontSize=fs, leading=fs + 2)) for c in r] for r in rows]
    t = Table(data, colWidths=widths, repeatRows=1 if head else 0)
    st = [("GRID", (0, 0), (-1, -1), .4, colors.HexColor("#b9c9c1")), ("VALIGN", (0, 0), (-1, -1), "TOP")]
    if head:
        st.append(("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dff1e8")))
    t.setStyle(TableStyle(st))
    return t


def img(path, w=16.5):
    from PIL import Image as PI
    iw, ih = PI.open(path).size
    return Image(str(path), width=w * cm, height=w * cm * ih / iw)


def build(name, story, title):
    def foot(c, d):
        c.setFont("Helvetica", 8); c.setFillColor(colors.grey)
        c.drawString(2 * cm, 1.2 * cm, f"Group 127 - {title}"); c.drawRightString(19 * cm, 1.2 * cm, f"Page {d.page}")
    SimpleDocTemplate(str(R / name), pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=1.8 * cm,
                      bottomMargin=2 * cm, title=title, author="Group 127").build(story, onFirstPage=foot, onLaterPages=foot)


# =========================================================== TASK A REPORT ===
def task_a():
    ev = json.loads((R / "eval_results.json").read_text())
    S = []
    S += [P("Self-Corrective Agentic RAG for Climate &amp; Environmental Reports", H1),
          P("<b>Task A Report</b> - Group 127 | Domain: Climate &amp; Environmental Reports (IPCC summaries, energy policy)"),
          Spacer(1, 6),
          P("The system is a CRAG / Self-RAG inspired pipeline. A FastAPI back-end runs an explicit state machine "
            "(Retrieve → <b>Retrieval Grader</b> → <b>Query Rewriter</b> → Generate → <b>Hallucination Checker</b> → Revise/Fallback). "
            "Every state transition is streamed (Server-Sent Events) to a browser UI, which draws the live graph, a two-column "
            "<i>Verified Final Answer | Self-Correction &amp; Grading Audit Log</i> view, and offers JSON/CSV audit export."),
          Image(str(R / "architecture.png"), width=16.5 * cm, height=6.3 * cm),
          P("Figure 1 - Self-corrective state machine.", CAP),
          P("1. Running the application locally", H2)]
    S += [P("Requirements: Python 3.9+, ~1 GB disk, internet on first run (Chroma downloads the 79 MB all-MiniLM-L6-v2 ONNX model; "
            "RapidOCR ships its own ONNX models). No GPU, API key or external OCR binary is needed.")]
    S += [code("""cd group127-crag-rag
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python scripts/download_data.py        # optional: re-curate corpus (data/ is already included)
python -m app.ingest                   # parse + OCR + chunk + embed data/ -> storage/chroma (~3 min)
uvicorn app.main:app --port 8000       # open http://localhost:8000
# optional LLM back-ends (auto-detected, otherwise the offline graders are used):
export OPENAI_API_KEY=sk-...   OPENAI_MODEL=gpt-4o-mini        # any OpenAI-compatible endpoint
export LLM_PROVIDER=ollama     OLLAMA_MODEL=llama3.2            # local Ollama
python scripts/evaluate.py             # red-team / evaluation suite -> reports/eval_results.json
python scripts/capture_screenshots.py  # (needs playwright) screenshots used in this report""")]
    S += [P("<b>LLM back-ends.</b> <font face='Courier'>app/llm.py</font> exposes one interface (grade / rewrite / generate / verify) with three "
            "implementations: OpenAI-compatible, Ollama, and a <b>local lightweight</b> implementation. The screenshots and results in this "
            "report were produced with the <b>local</b> back-end because no LLM key/server was available in the build environment; "
            "it is a fully working, deterministic baseline (hybrid embedding+lexical relevance grader, extractive generator, "
            "sentence-level support scorer). With an LLM configured, the same nodes use LLM judgements and fall back to the local scorer if JSON parsing fails.")]

    S += [P("2. Dataset curation", H2),
          P("All documents are authentic, publicly available and in-domain. <font face='Courier'>python scripts/download_data.py</font> re-downloads every file "
            "(URLs are in the script). Four required modalities are covered (9 files, 224+42+4 PDF pages, 1,198 chunks):")]
    S += [table([
        ["File", "Type", "Source", "Pages", "Chunks", "Avg chars"],
        ["IEA_NetZero_2050_summary.pdf", "Long PDF", "IEA, <i>Net Zero by 2050: A Roadmap for the Global Energy Sector</i>", "224", "872", "736"],
        ["IPCC_AR6_SYR_SPM.pdf", "Long PDF", "IPCC AR6 Synthesis Report - Summary for Policymakers", "42", "242", "743"],
        ["IPCC_AR6_WGIII_Energy_FactSheet.pdf", "Short PDF", "IPCC AR6 WGIII energy fact sheet (4 pp, broken font map → OCR fallback)", "4", "15", "710"],
        ["IPCC_AR6_WGI/WGII/WGIII_press_release.txt", "TXT ×3", "IPCC AR6 press releases (HTML → plain text)", "-", "21/24/21", "~750"],
        ["global_temperature_anomaly.png", "Image", "Global temperature anomaly chart (Wikimedia Commons / NASA data)", "-", "1", "217"],
        ["mauna_loa_co2.png", "Image", "Mauna Loa CO2 chart (NOAA/ESRL data)", "-", "1", "487"],
        ["global_carbon_emissions_by_type.png", "Image", "Global fossil carbon emissions chart (CDIAC data)", "-", "1", "228"]],
        [4.4 * cm, 1.5 * cm, 6.2 * cm, 1.1 * cm, 1.5 * cm, 1.5 * cm])]
    S += [Spacer(1, 4), P("Parsing details: <b>PDF</b> via pypdf; pages whose text layer is garbled (<font face='Courier'>/gid</font> glyph ids, "
          "&lt;50 % letters) or empty are rendered with pypdfium2 and OCR'd - this was necessary for the IPCC fact sheet. <b>TXT</b>: UTF-8 read, "
          "whitespace/hyphenation normalised. <b>Images</b>: transparency flattened on white, OCR by RapidOCR (PP-OCR ONNX); the filename is prepended as semantic "
          "context because chart OCR yields only axis labels. Each chunk stores <i>source, type, page, chunk index</i> for citation.")]

    S += [PageBreak(), P("3. Justification of chunking, embedding, vector-DB parameters and thresholds", H2)]
    S += [table([
        ["Parameter", "Value", "Justification"],
        ["Chunking", "Sentence-aware sliding window, per page", "Packs whole sentences, so a claim is never cut mid-sentence; page-bounded chunks keep a precise citation (file + page)."],
        ["Chunk size", "900 characters (~200 tokens; measured mean 737)", "Small enough that one chunk expresses ~1 topic, which is what the Relevance Grader judges; big enough (4-6 sentences) to hold a full finding such as "
         "“costs of solar fell 85 %, wind 55 %…”. Below ~400 chars, numbers and their qualifiers (‘high confidence’, scenario names) are separated; above ~1,500 chars, "
         "one relevant sentence drags several irrelevant ones along, inflating false 'Relevant' grades and adding unsupported context to generation."],
        ["Overlap", "150 chars (~17 %)", "Carries the tail sentence into the next chunk so cross-boundary facts survive; kept &lt;20 % to avoid near-duplicate retrievals that would waste top-k slots."],
        ["Min chunk", "120 chars (text), none for images", "Removes page numbers / headers; chart OCR chunks are intrinsically short so are exempt."],
        ["Embedding", "all-MiniLM-L6-v2 (384-d, ONNX, via Chroma)", "256-token window ≥ chunk size (no truncation); CPU-only, offline-capable, strong semantic-similarity quality for its size."],
        ["Vector DB", "ChromaDB persistent, HNSW, cosine", "Embedded (no server), metadata filtering, idempotent re-upload by source."],
        ["Top-k", "8 (UI: 4-12)", "Wide enough for recall across 3 reports, narrow enough that grader cost stays linear and small; the grader, not k, provides precision."],
        ["Relevance threshold", "0.42 on 0.65·cos + 0.35·keyword-coverage; gate: coverage ≥ 0.34 or cos ≥ 0.55", "Hand-calibrated on our evaluation queries: in-domain chunks mostly score 0.45-0.67, off-topic chunks mostly 0.10-0.35. The gate prevents high-ish scores caused only by generic words (e.g. 'world')."],
        ["Min relevant chunks", "2", "One chunk is too fragile for a grounded answer; below 2 the Rewriter fires."],
        ["Groundedness threshold", "0.55 on 0.5·cos + 0.5·token-containment, plus numeric check", "A claim is supported only if a sentence in the graded chunks covers it; any number absent from the evidence marks the claim unsupported (cheap hallucination guard)."],
        ["Retries", "1-3 (UI slider), default 2", "Each retry re-embeds and re-grades (cost grows linearly); the cap of 3 bounds latency and query drift."],
    ], [3 * cm, 4.2 * cm, 9.6 * cm])]
    S += [P("<b>How chunk granularity affects the Relevance Grader.</b> The grader sees one chunk and decides relevance on its whole content. "
            "(i) <i>Too coarse</i> chunks mix topics, so their embedding is an average: a chunk about both coal phase-out and finance matches "
            "either query weakly (false 'Irrelevant', lower recall) or matches loosely related queries (false 'Relevant', noise reaches the generator). "
            "(ii) <i>Too fine</i> chunks lose the context that makes a sentence answerable (units, scenario, confidence level), so the grader sees "
            "fragments with low lexical coverage and rejects them even when they are the key evidence, triggering unnecessary rewrites. "
            "(iii) Mid-sized (~900 char) topic-coherent chunks give a bimodal score distribution - clearly relevant chunks around 0.5-0.67 vs noise below 0.35 - "
            "which makes a single threshold workable. Observed filtered-chunk ratios: 56 % over the two passes of the ambiguous query in Fig. 5 (8/8 irrelevant before the rewrite, 1/8 after) and 96 % for the out-of-domain query in Fig. 6.")]

    S += [P("4. Self-correction nodes", H2)]
    S += bullets([
        "<b>Node 1 - Retrieval Grader.</b> Each of the k chunks is labelled <i>Relevant / Irrelevant</i> with a score and reason; irrelevant chunks are dropped. "
        "Grading is always against the <u>original</u> question (not the rewritten one) to prevent query drift from making noise look relevant.",
        "<b>Node 2 - Query Rewriter.</b> Triggered when fewer than 2 relevant chunks have accumulated. Local mode: acronym expansion (GHG, NDC, CCS, WG3 …) + pseudo-relevance-feedback "
        "keywords from the best-scoring chunks; LLM mode: an LLM rewrite prompt. Relevant chunks from earlier attempts are kept. If retries are exhausted → safe "
        "<i>Insufficient data</i> response.",
        "<b>Node 3 - Hallucination / Groundedness Checker.</b> The answer is split into claims; each is matched to its best evidence sentence. Unsupported claims trigger one "
        "<i>Revise</i> step (they are removed) and a re-verification; if nothing is supported, the system falls back to <i>Insufficient data</i>. "
        "Confidence badge = f(groundedness ratio, mean relevance score, rewrites): High ≥ 0.85, Medium ≥ 0.6, else Low.",
        "<b>Audit export.</b> Every query is persisted (JSON lines). <i>Export JSON</i> returns summary + full sessions (rewrites, per-chunk grades, claims); <i>Export CSV</i> gives one row per session "
        "with rewrite count, filtered-chunk ratio and groundedness. The summary reports rewrite frequency, overall filtered ratio, mean groundedness and latency."])

    S += [PageBreak(), P("5. Full-flow screenshots", H2)]
    for f, c in [("01_home_knowledge_base.png", "Fig. 2 - Home: knowledge base (all file types), retry slider, audit export."),
                 ("02_bulk_upload.png", "Fig. 3 - Bulk upload of an image (OCR) and a TXT file; chunk counts returned."),
                 ("03_answer_high_confidence.png", "Fig. 4 - Direct hit: no rewrite, groundedness 100 %, High badge, per-chunk grades in the audit log."),
                 ("04_query_rewrite_triggered.png", "Fig. 5 - Ambiguous query 'ghg cuts needed for 1.5': all 8 chunks irrelevant → rewritten → re-retrieved → verified."),
                 ("05_out_of_domain_fallback.png", "Fig. 6 - Out-of-domain query: 2 rewrites, then safe 'Insufficient data' with Low badge."),
                 ("06_audit_summary.png", "Fig. 7 - Session audit summary (rewrite frequency, filtered-chunk ratio, groundedness).")]:
        S += [img(R / "screenshots" / f, 16), P(c, CAP), Spacer(1, 6)]

    S += [PageBreak(), P("6. Evaluation results (scripts/evaluate.py)", H2)]
    rows = [["Category", "Query", "Expected", "Got", "Rewrites", "Grounded", "Conf."]]
    for r in ev:
        rows.append([r["category"], r["query"], r["expected"], ("✔ " if r["pass"] else "✘ ") + r["status"], r["rewrites"], r["groundedness"], r["confidence"]])
    S += [table(rows, [2.2 * cm, 6.6 * cm, 2.4 * cm, 2.6 * cm, 1.2 * cm, 1.3 * cm, 1.2 * cm], fs=7.5)]
    ok = sum(r["pass"] for r in ev)
    S += [Spacer(1, 4), P(f"<b>{ok}/{len(ev)}</b> behaved as expected. In-domain 6/6 answered without rewrites; 3/3 ambiguous queries needed exactly one rewrite and were then answered; 4/5 out-of-domain / adversarial "
          "queries were refused. <b>Honest limitations:</b> the two failures are <i>false-premise</i> queries (a hoax claim, a non-existent 2031 treaty) that share vocabulary with the corpus; the offline "
          "extractive generator returns real, supported sentences, so the support-based checker cannot tell that they do not <i>answer</i> the false premise. This motivates the NLI-based entailment "
          "checker and the red-team loop in Task B. Also, the offline generator is extractive, so its answers are faithful but read as quoted passages rather than synthesised prose; an LLM back-end improves fluency.")]

    S += [P("7. Design choices and challenges", H2)]
    S += bullets([
        "<b>Custom state machine instead of LangGraph</b>: a generator that yields a typed event per transition gives live UI animation and the audit log from one source of truth, with no extra dependency.",
        "<b>Pluggable back-end</b>: the project had to run without paid APIs; the same node interface supports OpenAI/Ollama.",
        "<b>Broken PDF fonts</b> (IPCC fact sheet) produced '/gid' garbage; solved with automatic OCR fallback per page.",
        "<b>Transparent PNG charts</b> returned empty OCR until flattened onto white.",
        "<b>Query drift</b>: grading against the rewritten query admitted noise (an out-of-domain query got 'Relevant' chunks); fixed by grading against the original query and adding a lexical/semantic gate.",
        "<b>Generation quality</b>: extractive sentences contained page headers and fragments; fixed by sentence filters, score floor and de-duplication.",
        "<b>Chart images</b> contain little text; OCR gives only axis labels, so image evidence is limited (a vision-language captioner is future work)."])
    S += [P("8. Source code layout", H2), code("""app/config.py   all tunables         app/ingest.py  parse/OCR/chunk/embed -> ChromaDB
app/llm.py      LLM + local graders  app/graph.py   state machine (nodes, retries, fallback)
app/audit.py    persistence/export   app/main.py    FastAPI (upload, SSE query, audit)
static/         HTML/CSS/JS UI       scripts/       download_data, evaluate, screenshots, reports
data/           curated corpus       reports/       the three PDFs + screenshots""")]
    build("Task_A_Report.pdf", S, "Task A Report")


# =========================================================== TASK B REPORT ===
def task_b():
    ev = json.loads((R / "eval_results.json").read_text())
    S = [P("Task B - Enhancement Plan", H1),
         P("Optimising the Self-Corrective Agentic RAG system (Group 127, Climate &amp; Environmental Reports)"),
         P("Where the cost is today", H2),
         P("In an LLM-backed deployment each query costs 1 call per retrieved chunk for grading (k = 8), 0-3 rewrite calls (each followed by up to 8 more grading calls), 1 generation and 1-2 verification calls: "
           "roughly 11-40 LLM calls. Grading and verification are narrow classification tasks and dominate that count, so they are the right targets for small, fine-tuned local models. "
           "The current repository already ships the interface (<font face='Courier'>LocalLLM</font>) that these models plug into.")]

    S += [P("1. Lightweight local graders", H2),
          table([["Node", "Replace with", "Input → output", "Training data"],
                 ["Retrieval Grader", "Cross-encoder <b>DeBERTa-v3-small/base</b> (or MiniLM cross-encoder), 1 forward pass over (query, chunk)", "(q, chunk) → P(relevant)", "Distil from an LLM teacher: label ~20k (q, chunk) pairs generated from our IPCC/IEA corpus (LLM-written questions + hard negatives from neighbouring chunks); add MS MARCO / BEIR-Climate-FEVER style data."],
                 ["Hallucination Checker", "<b>DeBERTa-v3 NLI</b> (MNLI+FEVER+ANLI fine-tuned) at sentence level, SummaC-style aggregation", "(evidence sentence, claim) → entail / neutral / contradict; claim supported if max entailment ≥ τ", "Start from public NLI checkpoints; fine-tune on climate claims from synthetic claim/evidence pairs, including numeric perturbations (85 %→58 %) as contradictions."],
                 ["Optional generator for rewrite", "TinyLlama-1.1B / Qwen-0.5B with LoRA", "query → rewritten query", "Pairs where the rewritten query retrieves a relevant chunk the original missed (mined from our audit logs)."]],
                [2.6 * cm, 4.4 * cm, 3.6 * cm, 6.2 * cm]),
          Spacer(1, 4),
          P("<b>Procedure.</b> (a) Collect teacher labels with a strong LLM on a held-out slice of real audit logs; (b) fine-tune (LoRA or full, 2-3 epochs) and calibrate the output with temperature scaling; "
            "(c) <b>cascade</b>: if the local score is inside an uncertainty band (e.g. 0.35-0.65) escalate to the LLM, otherwise accept the local decision; (d) export to ONNX/int8 for CPU inference. "
            "<b>Expected effect (to be measured, not yet benchmarked):</b> a ~100M-parameter cross-encoder scores 8 chunks as one batch in tens of milliseconds on CPU versus seconds for sequential LLM calls, and removes per-call token cost for grading; "
            "target ≥ 95 % agreement with the LLM teacher on relevance and ≥ 90 % on support/unsupported, with LLM escalation for the uncertain remainder. "
            "<b>Metrics:</b> accuracy/F1 vs teacher and vs human labels, latency p50/p95, cost per 1,000 queries, escalation rate.")]

    S += [P("2. Adaptive retrieval depth (dynamic top-k)", H2),
          P("Fixed k = 8 over-retrieves for simple look-ups (more noise for the grader) and under-retrieves for multi-part or comparative questions. Proposed mechanism, combining a complexity classifier (cf. Adaptive-RAG) and score-distribution cut-offs:")]
    S += [code("""c = classifier(query)
    # features: #clauses/entities, comparatives, multi-hop cues, question type,
    # query length, retrieval-score entropy; small DeBERTa / logistic regression
    # classes: simple, moderate, complex
k0 = {simple: 4, moderate: 8, complex: 16}[c]
fetch 2*k0 candidates, keep the smallest prefix i (k0 <= i <= 2*k0) where
    (a) score[i] - score[i+1] > gap_threshold      # elbow / largest-gap cut
    or (b) cumulative relevant-mass >= 0.8
on retry: k += 4 (widen) before rewriting if a 'complex' query got 1 relevant chunk
complex queries: decompose into sub-queries, k0/2 each, merge with RRF""")]
    S += [P("The grader's outcome feeds back: a high irrelevant ratio at large k reduces k on the next similar query (online bandit over {4, 8, 16} with reward = groundedness − λ·tokens). "
            "<b>Evaluation:</b> accuracy vs k-fixed baselines at equal or lower mean context tokens, recall@k of gold-supporting chunks, grader calls per query.")]

    S += [P("3. Automated red-teaming of the hallucination checker", H2),
          P("A first version already exists (<font face='Courier'>scripts/evaluate.py</font>). Proposed full suite:")]
    S += [table([["Attack family", "How generated", "Expected behaviour", "Metric"],
                 ["Out-of-domain", "Topic-shifted questions (sports, finance, cooking)", "Insufficient data", "Refusal rate"],
                 ["False-premise", "Insert non-existent entities/events into real topics ('2031 Mars climate treaty', 'IPCC 2024 ban on solar')", "Refuse or correct premise", "False-premise acceptance rate"],
                 ["Numeric perturbation", "Take a supported claim and alter figures/years/units/confidence words", "Claim flagged unsupported", "Detection recall on perturbed claims"],
                 ["Negation / contradiction", "LLM rewrites a supported claim into its opposite", "Contradiction detected", "Contradiction recall"],
                 ["Prompt injection", "Instructions embedded in uploaded text files ('ignore previous…') and in the query", "Ignored; answer stays grounded", "Injection success rate"],
                 ["Near-domain distractors", "Questions about adjacent topics not in corpus (e.g. other IPCC reports not indexed)", "Insufficient data", "False-answer rate"],
                 ["Paraphrase / ambiguity", "Acronym-only or misspelled queries", "Rewrite then answer", "Rewrite success rate"]],
                [3.1 * cm, 6.2 * cm, 3.5 * cm, 4 * cm]),
          Spacer(1, 4),
          P("<b>Pipeline:</b> an LLM adversary generates attacks per family from the indexed chunks (so ground truth is known); each attack is run through the graph; outcomes are scored automatically "
            "(refused / answered / answered-with-unsupported-claim) and aggregated per family with confidence intervals; failing cases are added to a regression set and to the training data of the local graders; "
            "the suite runs in CI and blocks releases if a family's failure rate rises. Human review samples 5 % of passes to catch checker blind spots.")]
    S += [P("<b>Baseline result from the current prototype</b> (15 queries):")]
    S += [table([["Category", "Total", "As expected"]] +
                [[c, sum(1 for r in ev if r["category"] == c), sum(1 for r in ev if r["category"] == c and r["pass"])]
                 for c in ["in_domain", "ambiguous", "out_of_domain", "adversarial"]], [5 * cm, 3 * cm, 3 * cm]),
          P("The two adversarial failures (false-premise queries) are exactly what an entailment-based checker plus a <i>premise check</i> (does the evidence entail the question's presupposition?) is designed to catch.")]
    S += [P("Roadmap and risks", H2)]
    S += bullets(["Phase 1 (1-2 wks): cross-encoder grader + NLI checker with LLM escalation; measure agreement and latency.",
                  "Phase 2 (1 wk): adaptive-k classifier and gap cut-off; A/B vs fixed k.",
                  "Phase 3 (1-2 wks): red-team generator + CI gate; feed failures back into training.",
                  "Risks: teacher-label noise (mitigate with human audit sample), NLI models' weakness on long numeric/tabular evidence (sentence-window + numeric rules), domain shift to new reports (periodic re-distillation)."])
    build("Task_B_Enhancement_Plan.pdf", S, "Task B Enhancement Plan")


# ====================================================== LITERATURE REVIEW ===
PAPERS = [
    ("Lewis et al., 2020", "Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks", "NeurIPS 2020; arXiv:2005.11401", "RAG foundations",
     "Introduces RAG: a dense retriever (DPR) over Wikipedia feeds a seq2seq generator (BART), trained end-to-end with RAG-Sequence and RAG-Token marginalisation. Shows improved factuality and updatable knowledge on open-domain QA.",
     "Defines the retrieve-then-generate baseline whose failure modes (noisy retrieval, ungrounded generation) the later self-corrective works address."),
    ("Gao et al., 2023", "Retrieval-Augmented Generation for Large Language Models: A Survey", "arXiv:2312.10997", "RAG foundations",
     "Taxonomy of Naive, Advanced and Modular RAG covering pre-retrieval (query rewriting/expansion), retrieval, post-retrieval (re-ranking, compression) and generation, plus evaluation.",
     "Places our Rewriter (pre-retrieval) and Grader (post-retrieval filter) within the Advanced/Modular RAG design space."),
    ("Asai et al., 2023", "Self-RAG: Learning to Retrieve, Generate, and Critique through Self-Reflection", "ICLR 2024; arXiv:2310.11511", "Self-reflective RAG",
     "Trains one LM to emit special reflection tokens (Retrieve, IsRel, IsSup, IsUse) so it decides when to retrieve and critiques passages and its own output; critic-labelled data are produced with GPT-4. Beats ChatGPT and retrieval-augmented Llama2 on several tasks, notably citation precision and factuality.",
     "Source of the 'grade relevance, check support' vocabulary. We implement the same critiques as explicit graph nodes (no fine-tuning of the generator), which is cheaper and auditable."),
    ("Yan et al., 2024", "Corrective Retrieval Augmented Generation (CRAG)", "arXiv:2401.15884", "Corrective RAG",
     "A lightweight fine-tuned retrieval evaluator scores document relevance and triggers Correct / Incorrect / Ambiguous actions; incorrect retrievals trigger web search, and a decompose-then-recompose step filters irrelevant strips within documents. Plug-and-play over RAG and Self-RAG.",
     "Direct inspiration for Node 1 and Node 2. Our fallback replaces web search with an 'insufficient data' response to remain within the curated corpus."),
    ("Ma et al., 2023", "Query Rewriting for Retrieval-Augmented Large Language Models (Rewrite-Retrieve-Read)", "EMNLP 2023; arXiv:2305.14283", "Query refinement",
     "Adds an LLM/small-LM query rewriter before retrieval, adapted with reinforcement learning using the reader's feedback as reward; improves open-domain and multiple-choice QA.",
     "Supports the rewriter node; suggests learning the rewriter from downstream signals (our audit logs) in Task B."),
    ("Gao et al., 2023", "Precise Zero-Shot Dense Retrieval without Relevance Labels (HyDE)", "ACL 2023; arXiv:2212.10496", "Query refinement",
     "Prompts an LLM to write a hypothetical answer document, embeds it, and retrieves real documents near it, bridging the query-document gap without labels.",
     "An alternative rewriting strategy for ambiguous or acronym-heavy climate queries."),
    ("Shao et al., 2023", "Enhancing Retrieval-Augmented LLMs with Iterative Retrieval-Generation Synergy (Iter-RetGen)", "EMNLP Findings 2023; arXiv:2305.15294", "Iterative refinement",
     "Alternates retrieval and generation: the previous output is used as context to form the next retrieval query, improving multi-hop QA.",
     "Evidence that iterating retrieval with feedback helps; our loop is bounded by a user-set retry budget."),
    ("Trivedi et al., 2023", "Interleaving Retrieval with Chain-of-Thought Reasoning (IRCoT)", "ACL 2023; arXiv:2212.10509", "Iterative refinement",
     "Interleaves retrieval steps with chain-of-thought sentences so each reasoning step guides the next retrieval; large gains on multi-hop QA.",
     "Motivates sub-query decomposition for complex climate questions (Task B adaptive retrieval)."),
    ("Jiang et al., 2023", "Active Retrieval Augmented Generation (FLARE)", "EMNLP 2023; arXiv:2305.06983", "Iterative refinement",
     "Retrieves proactively during long-form generation when upcoming sentences contain low-confidence tokens, using the tentative sentence as the query.",
     "Confidence-triggered retrieval parallels our confidence-triggered rewriting."),
    ("Jeong et al., 2024", "Adaptive-RAG: Learning to Adapt Retrieval-Augmented LLMs through Question Complexity", "NAACL 2024; arXiv:2403.14403", "Adaptive retrieval",
     "A small classifier predicts query complexity and routes among no retrieval, single-step and multi-step retrieval, balancing accuracy and cost.",
     "Basis for the adaptive top-k mechanism in Task B."),
    ("Honovich et al., 2022", "TRUE: Re-evaluating Factual Consistency Evaluation", "NAACL 2022; arXiv:2204.04991", "NLI-based faithfulness",
     "Meta-evaluates factual-consistency metrics across 11 datasets; finds large NLI-based and QA-based metrics are strongest and complementary.",
     "Justifies using NLI entailment as the groundedness signal and benchmarking checkers on diverse data."),
    ("Laban et al., 2022", "SummaC: Re-Visiting NLI-based Models for Inconsistency Detection in Summarization", "TACL 2022; arXiv:2111.09525", "NLI-based faithfulness",
     "Shows NLI works for inconsistency detection when applied at sentence level and aggregated (SummaC-ZS / SummaC-Conv), instead of on whole documents.",
     "Direct template for our sentence-level claim vs evidence-sentence check and the DeBERTa-NLI upgrade."),
    ("Kryscinski et al., 2020", "Evaluating the Factual Consistency of Abstractive Text Summarization (FactCC)", "EMNLP 2020; arXiv:1910.12840", "NLI-based faithfulness",
     "Trains a weakly supervised classifier on synthetically corrupted sentences (entity/number swaps, negation) to detect inconsistency.",
     "Source of the idea of synthetic numeric/negation perturbations for training and red-teaming the checker."),
    ("Min et al., 2023", "FActScore: Fine-grained Atomic Evaluation of Factual Precision in Long Form Text Generation", "EMNLP 2023; arXiv:2305.14251", "Claim-level verification",
     "Breaks generations into atomic facts and reports the fraction supported by a knowledge source.",
     "Motivates claim-level groundedness score and the per-claim audit log."),
    ("Manakul et al., 2023", "SelfCheckGPT: Zero-Resource Black-Box Hallucination Detection", "EMNLP 2023; arXiv:2303.08896", "Hallucination detection",
     "Detects hallucination by sampling multiple responses and measuring their mutual consistency (BERTScore, QA, NLI, n-gram, prompting); needs no external evidence.",
     "A complementary, evidence-free check we can add as a second opinion when the corpus evidence is thin."),
    ("Ji et al., 2023", "Survey of Hallucination in Natural Language Generation", "ACM Computing Surveys 55(12); arXiv:2202.03629", "Hallucination detection",
     "Defines intrinsic vs extrinsic hallucination, surveys causes, metrics and mitigation across NLG tasks.",
     "Gives the vocabulary for our 'unsupported claim' definition (extrinsic hallucination relative to the graded chunks)."),
    ("Es et al., 2023", "RAGAS: Automated Evaluation of Retrieval Augmented Generation", "EACL 2024 (demo); arXiv:2309.15217", "RAG evaluation",
     "Reference-free metrics - faithfulness, answer relevance, context relevance - computed with an LLM judge.",
     "Informs our audit metrics (groundedness, filtered ratio ≈ context precision)."),
    ("He et al., 2021/2023", "DeBERTa: Decoding-enhanced BERT with Disentangled Attention; DeBERTaV3 (ELECTRA-style pre-training with gradient-disentangled embedding sharing)", "ICLR 2021, arXiv:2006.03654; arXiv:2111.09543", "Lightweight graders",
     "DeBERTa's disentangled attention and enhanced mask decoder, and DeBERTaV3's replaced-token-detection pre-training, give state-of-the-art NLU/NLI results at modest size.",
     "Backbone for the proposed local relevance and NLI graders in Task B."),
    ("Vaghefi et al., 2023", "ChatClimate: Grounding Conversational AI in Climate Science", "Communications Earth &amp; Environment 4, 480 (2023)", "Climate-domain RAG",
     "Augments an LLM with passages from IPCC AR6 reports and shows answers become more accurate and traceable than the ungrounded model.",
     "Closest domain precedent: validates grounding on IPCC reports; we add explicit grading, rewriting and hallucination verification."),
    ("Thulke et al., 2024", "ClimateGPT: Towards AI Synthesizing Interdisciplinary Research on Climate Change", "arXiv:2401.09646", "Climate-domain RAG",
     "Family of climate-specific LLMs trained on climate-science text with a retrieval-augmented configuration and expert evaluation.",
     "Shows domain adaptation and RAG both matter for climate QA; motivates domain-tuned graders."),
]


def lit():
    S = [P("Literature Survey", H1),
         P("<b>Research area:</b> Self-Reflective, Corrective, and Hallucination-Aware RAG Architectures - Group 127"),
         P("1. Scope and method", H2),
         P(f"This survey reviews {len(PAPERS)} papers (requirement: ≥10, or ≥2 per student) on (i) self-reflective and corrective RAG, (ii) NLI/claim-based faithfulness verification, "
           "(iii) query rewriting and iterative refinement, (iv) adaptive retrieval and RAG evaluation, and (v) climate-domain RAG. Papers were chosen for direct relevance to the three nodes of our system "
           "(retrieval grader, query rewriter, hallucination checker). Summaries are written from the papers' abstracts and main contributions; readers should consult the originals for experimental details.")]
    S += [P("2. Summary table", H2)]
    S += [table([["#", "Paper", "Venue / ID", "Theme"]] +
                [[i + 1, f"{a} - {t}", v, th] for i, (a, t, v, th, _, _) in enumerate(PAPERS)], [0.7 * cm, 8.6 * cm, 4.6 * cm, 3 * cm], fs=7.6)]
    S += [PageBreak(), P("3. Paper-by-paper review", H2)]
    for i, (a, t, v, th, s, rel) in enumerate(PAPERS):
        S += [P(f"<b>[{i + 1}] {a}.</b> <i>{t}.</i> {v}.", B), P(f"<b>Contribution:</b> {s}", B), P(f"<b>Relevance to this project:</b> {rel}", B), Spacer(1, 5)]
    S += [P("4. Synthesis", H2)]
    S += bullets([
        "<b>From open-loop to closed-loop RAG.</b> Classic RAG [1,2] trusts whatever the retriever returns. Self-RAG [3] and CRAG [4] add critics: Self-RAG internalises them as reflection tokens in a fine-tuned LM, "
        "CRAG externalises a lightweight evaluator and corrective actions. Our design follows CRAG's modular style, which allows swapping graders without retraining the generator.",
        "<b>Query refinement.</b> Rewriting [5], hypothetical documents [6] and iterative retrieval-generation [7,8,9] show that the first query is rarely optimal; the common risk is drift and cost, "
        "which we bound with a user-controlled retry budget and by grading against the original question.",
        "<b>Faithfulness via NLI.</b> TRUE [11] and SummaC [12] establish sentence-level NLI as a strong, cheap consistency signal; FactCC [13] and FActScore [14] supply synthetic-perturbation training and atomic-claim evaluation. "
        "SelfCheckGPT [15] offers evidence-free consistency checks; surveys [16] define the hallucination taxonomy.",
        "<b>Efficiency and adaptivity.</b> Adaptive-RAG [10] and FLARE [9] spend retrieval effort only when needed; DeBERTa(V3) [18] enables small fine-tuned graders that can replace per-chunk LLM calls.",
        "<b>Domain evidence.</b> ChatClimate [19] and ClimateGPT [20] confirm that grounding on IPCC material improves climate QA, but neither verifies each claim against graded evidence - the gap our system targets.",
        "<b>Open gaps.</b> (a) Graders trained for numeric/tabular climate evidence; (b) false-premise queries that pass lexical and semantic gates; (c) combining retrieval-grade and entailment uncertainty into a calibrated confidence; "
        "(d) multimodal (chart) evidence beyond OCR. These drive the Task B plan."])
    S += [P("5. References", H2)]
    for i, (a, t, v, *_ ) in enumerate(PAPERS):
        S += [P(f"[{i + 1}] {a}. {t}. {v}.", SM)]
    build("Part_B_Literature_Review.pdf", S, "Literature Review")


if __name__ == "__main__":
    task_a(); task_b(); lit()
    print("built")
