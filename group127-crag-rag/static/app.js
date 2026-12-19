const $ = s => document.querySelector(s);
const esc = t => String(t).replace(/[&<>]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;'}[c]));

async function loadInfo() {
  const c = await (await fetch('/api/config')).json();
  $('#backend').textContent = `Backend: ${c.llm_backend}`;
  $('#retries').value = c.max_retries_default; $('#retriesVal').textContent = c.max_retries_default;
  $('#chunkCount').textContent = `${c.total_chunks} chunks · chunk ${c.chunk_size}/${c.chunk_overlap} · ${c.embedding}`;
  const docs = await (await fetch('/api/documents')).json();
  $('#docs').innerHTML = docs.map(d =>
    `<li><span title="${esc(d.source)}">${esc(d.source.length > 30 ? d.source.slice(0, 28) + '…' : d.source)}</span>` +
    `<span class="t">${d.type} · ${d.chunks}</span></li>`).join('');
}

$('#retries').oninput = e => $('#retriesVal').textContent = e.target.value;
$('#topk').oninput = e => $('#kVal').textContent = e.target.value;
const drop = $('#drop');
['dragover', 'dragenter'].forEach(ev => drop.addEventListener(ev, e => { e.preventDefault(); drop.classList.add('over'); }));
['dragleave', 'drop'].forEach(ev => drop.addEventListener(ev, e => { e.preventDefault(); drop.classList.remove('over'); }));
drop.addEventListener('drop', e => { $('#files').files = e.dataTransfer.files; });

$('#uploadBtn').onclick = async () => {
  const files = $('#files').files;
  if (!files.length) return;
  const fd = new FormData();
  [...files].forEach(f => fd.append('files', f));
  $('#uploadBtn').disabled = true; $('#uploadMsg').textContent = `Parsing, OCR and embedding ${files.length} file(s)…`;
  const res = await (await fetch('/api/upload', {method: 'POST', body: fd})).json();
  $('#uploadMsg').innerHTML = res.map(r => r.error ? `✘ ${esc(r.source)}: ${esc(r.error)}` :
    `✔ ${esc(r.source)} → ${r.chunks} chunks`).join('<br>');
  $('#uploadBtn').disabled = false; $('#files').value = ''; loadInfo();
};

$('#summaryBtn').onclick = async () => {
  const a = await (await fetch('/api/audit')).json();
  const s = $('#summary'); s.textContent = JSON.stringify(a.summary, null, 2); s.classList.toggle('hidden');
};

document.querySelectorAll('.examples a').forEach(a => a.onclick = () => { $('#q').value = a.textContent; ask(); });
$('#ask').onclick = ask;
$('#q').onkeydown = e => { if (e.key === 'Enter') ask(); };

function setNode(n, cls) {
  const el = document.querySelector(`.node[data-n="${n}"]`);
  if (el) el.className = 'node ' + cls;
}
let rewrote = false;
function resetFlow() { rewrote = false; document.querySelectorAll('.node').forEach(n => n.className = 'node'); }
const log = h => { const l = $('#log'); l.insertAdjacentHTML('beforeend', h); l.scrollTop = l.scrollHeight; };

function render(e) {
  const n = e.node;
  if (n === 'retrieve') {
    if (e.status === 'running') { setNode('retrieve', 'active'); setNode('grade', ''); 
      log(`<div class="ev"><b class="n">Retrieve</b> (attempt ${e.attempt}) <span class="note">q="${esc(e.query)}"</span></div>`); }
    else setNode('retrieve', 'done');
  } else if (n === 'grade') {
    if (e.status === 'running') setNode('grade', 'active');
    else if (e.status === 'chunk') {
      const c = e.chunk;
      log(`<div class="chunk"><span class="g ${c.grade}">${c.grade}</span><span><b>${c.score}</b> ${esc(c.source)} p${c.page} — <span class="note">${esc(c.text.slice(0, 110))}…</span></span></div>`);
    } else { setNode('grade', 'done');
      log(`<div class="ev"><b class="n">Grade</b> ${e.relevant} relevant / ${e.irrelevant} irrelevant (filtered)</div>`); }
  } else if (n === 'rewrite') {
    rewrote = true; setNode('rewrite', 'active'); setNode('retrieve', ''); setNode('grade', '');
    log(`<div class="ev rewrite"><b class="n">Query rewritten</b> (attempt ${e.attempt})<br>"${esc(e.original)}"<br>→ <b>"${esc(e.rewritten)}"</b></div>`);
  } else if (n === 'generate') {
    setNode('rewrite', rewrote ? 'done' : 'skipped');
    setNode('generate', e.status === 'running' ? 'active' : 'done');
    if (e.status === 'running') log(`<div class="ev"><b class="n">Generate</b> answer from graded chunks</div>`);
  } else if (n === 'verify') {
    if (e.status === 'running') setNode('verify', 'active');
    else {
      setNode('verify', e.passed ? 'done' : 'fail');
      log(`<div class="ev verify"><b class="n">Hallucination check</b> ${e.passed ? 'PASSED' : 'FAILED'} — groundedness ${(e.groundedness * 100).toFixed(0)}%` +
        e.claims.map(c => `<div class="claim ${c.supported ? 'ok' : 'no'}">${esc(c.claim.slice(0, 140))}…<div class="note">support ${c.score} ${esc(c.note || '')}</div></div>`).join('') + '</div>');
    }
  } else if (n === 'revise') {
    log(`<div class="ev rewrite"><b class="n">Answer revised</b> removed ${e.removed} unsupported claim(s)</div>`);
  } else if (n === 'fallback') {
    setNode('verify', 'fail'); setNode('generate', 'skipped'); if (rewrote) setNode('rewrite', 'done');
    log(`<div class="ev fallback"><b class="n">Fallback</b> ${esc(e.reason)}</div>`);
  } else if (n === 'final') {
    setNode('final', e.status === 'answered' ? 'done' : 'fail'); if (rewrote) setNode('rewrite', 'done');
    const a = e.audit;
    $('#answer').className = 'card';
    $('#answer').innerHTML = `<span class="badge ${e.confidence}">Confidence: ${e.confidence}</span>` +
      (e.status === 'insufficient_data' ? ' <span class="badge Low">Insufficient data</span>' : '') +
      `<div class="ans">${esc(e.answer)}</div>` +
      `<div class="src">Groundedness ${(a.groundedness * 100).toFixed(0)}% · rewrites ${a.rewrite_count} · filtered chunks ${(a.filtered_chunk_ratio * 100).toFixed(0)}% · ${a.latency_s}s</div>`;
    $('#sources').innerHTML = e.sources.length && e.status === 'answered' ? '<div class="src"><b>Sources</b><br>' +
      e.sources.map(s => `${s.id} ${esc(s.source)} (${s.type}, p${s.page})`).join('<br>') + '</div>' : '';
    log(`<div class="ev"><b class="n">Final</b> ${e.status} · confidence ${e.confidence}</div>`);
  }
}

async function ask() {
  const q = $('#q').value.trim();
  if (!q) return;
  resetFlow(); $('#log').innerHTML = ''; $('#sources').innerHTML = '';
  $('#answer').className = 'card muted'; $('#answer').textContent = 'Working…';
  $('#ask').disabled = true;
  const res = await fetch('/api/query', {method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({query: q, max_retries: +$('#retries').value, top_k: +$('#topk').value})});
  const reader = res.body.getReader(), dec = new TextDecoder();
  let buf = '';
  for (;;) {
    const {done, value} = await reader.read();
    if (done) break;
    buf += dec.decode(value, {stream: true});
    let i;
    while ((i = buf.indexOf('\n\n')) >= 0) {
      const line = buf.slice(0, i); buf = buf.slice(i + 2);
      if (line.startsWith('data: ')) render(JSON.parse(line.slice(6)));
    }
  }
  $('#ask').disabled = false;
}
loadInfo();
