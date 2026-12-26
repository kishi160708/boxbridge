/* Boxbridge MVP frontend - vanilla JS, hash routing, no build step. */
const $app = document.getElementById('app');
const $toast = document.getElementById('toast');
let META = null;
let timer = null;

const esc = (v) => String(v ?? '').replace(/[&<>"']/g, c => (
  { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]
));
const fmtDate = (iso) => {
  if (!iso) return '';
  const d = new Date(iso);
  return d.toLocaleString('id-ID', { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' });
};
const fmtBytes = (n) => n == null ? '' : n < 1024 ? `${n} B` : n < 1048576 ? `${(n / 1024).toFixed(0)} KB` : `${(n / 1048576).toFixed(1)} MB`;
const badgeClass = (pct) => pct >= 85 ? 'green' : pct >= 45 ? 'amber' : 'red';

function toast(msg, isErr = false) {
  $toast.textContent = msg;
  $toast.className = 'toast show' + (isErr ? ' err' : '');
  clearTimeout(timer);
  timer = setTimeout(() => { $toast.className = 'toast' + (isErr ? ' err' : ''); }, 2600);
}

async function api(path, opts = {}) {
  const res = await fetch(path, opts);
  let data = null;
  try { data = await res.json(); } catch (e) { data = { error: 'Respons tidak valid' }; }
  if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
  return data;
}

function setNav(route) {
  document.querySelectorAll('#nav a').forEach(a => a.classList.toggle('active', a.dataset.route === route));
  document.getElementById('nav').style.display = (route === 'upload' || route === 'report') ? 'none' : '';
}

async function ensureMeta() {
  if (!META) META = await api('/api/meta');
  return META;
}

/* ---------------- Router ---------------- */
async function router() {
  const hash = location.hash || '#/';
  try {
    if (hash.startsWith('#/upload/')) {
      setNav('upload');
      return await viewUpload(hash.slice('#/upload/'.length));
    }
    if (hash.startsWith('#/report/')) {
      setNav('report');
      return await viewReport(hash.slice('#/report/'.length));
    }
    if (hash === '#/new') { setNav('new'); return await viewNew(); }
    const m = hash.match(/^#\/shipment\/(\d+)/);
    if (m) { setNav('dashboard'); return await viewDetail(Number(m[1])); }
    setNav('dashboard');
    return await viewDashboard();
  } catch (err) {
    $app.innerHTML = `<div class="card"><h2>Gagal memuat</h2><p class="muted">${esc(err.message)}</p><a class="btn" href="#/">Kembali ke Dashboard</a></div>`;
  }
  void 0;
}
window.addEventListener('hashchange', router);
window.addEventListener('DOMContentLoaded', router);

/* ---------------- Dashboard ---------------- */
async function viewDashboard() {
  const [meta, { shipments }] = await Promise.all([ensureMeta(), api('/api/shipments')]);
  const st = meta.stats;
  const rows = shipments.map(s => `
    <tr data-id="${s.id}">
      <td><span class="mono">${esc(s.ref)}</span><div class="muted small">${esc(s.buyer)}</div></td>
      <td><div style="font-weight:600">${esc(s.product)}</div><div class="muted small">${s.qty} × $${Number(s.unit_value).toLocaleString('en-US')} · ${esc(s.incoterm || '-')}</div></td>
      <td><span class="mono">${esc(s.hs_code)}</span><div class="muted small">${s.rule ? esc(s.rule.category) : 'Belum dikenali'}</div></td>
      <td>${s.rule ? s.rule.permits.map(p => `<span class="badge gray small" style="margin:2px 0">${esc(p)}</span>`).join(' ') : '<span class="badge red">Cek manual</span>'}</td>
      <td><span class="badge ${s.stage >= 5 ? 'green' : s.stage >= 2 ? 'amber' : 'gray'}">${esc(s.stage_name)}</span></td>
      <td>
        <div class="progress-cell">
          <div class="bar ${badgeClass(s.readiness)}" style="flex:1"><i style="width:${s.readiness}%"></i></div>
          <span class="small" style="width:34px;text-align:right">${s.readiness}%</span>
        </div>
      </td>
    </tr>`).join('');
  $app.innerHTML = `
    <div class="row-between" style="margin-bottom:18px">
      <div>
        <div class="eyebrow">Control tower</div>
        <h1 style="margin:0">Dashboard Shipment</h1>
      </div>
      <a class="btn ghost sm" href="/api/export/pilot.csv" download>Export Metrik Pilot (CSV)</a>
    </div>
    <p class="sub">Pre-check kepatuhan sebelum kargo meninggalkan pabrik, lalu pantau 5 tahap clearance.</p>
    <div class="grid grid-4">
      <div class="card stat"><div class="num">${st.total}</div><div class="lbl">Total shipment</div></div>
      <div class="card stat green"><div class="num">${st.released}</div><div class="lbl">Released ke gudang</div></div>
      <div class="card stat"><div class="num">${st.in_transit}</div><div class="lbl">Sedang di laut / clearance</div></div>
      <div class="card stat amber"><div class="num">${st.missing_docs}</div><div class="lbl">Dokumen wajib belum lengkap</div></div>
    </div>
    <div class="grid" style="grid-template-columns:repeat(3,1fr);margin-top:16px">
      <div class="card stat"><div class="num">${st.docs_received}</div><div class="lbl">Dokumen diterima</div></div>
      <div class="card stat green"><div class="num">${st.docs_parsed}</div><div class="lbl">Dokumen terbaca otomatis</div></div>
      <div class="card stat amber"><div class="num">${st.discrepancies_caught}</div><div class="lbl">Selisih tertangkap audit</div></div>
    </div>
    <div class="card" style="margin-top:18px;padding:8px 6px 4px">
      ${shipments.length ? `
      <div style="overflow-x:auto">
      <table>
        <thead><tr><th>Ref / Buyer</th><th>Produk</th><th>HS Code</th><th>Izin wajib</th><th>Tahap</th><th>Kesiapan</th></tr></thead>
        <tbody>${rows}</tbody>
      </table></div>` : `
      <div class="empty"><p>Belum ada shipment.</p><a class="btn" href="#/new">+ Buat shipment pertama</a></div>`}
    </div>`;
  $app.querySelectorAll('tbody tr').forEach(tr => {
    tr.addEventListener('click', () => { location.hash = `#/shipment/${tr.dataset.id}`; });
  });
}

/* ---------------- New shipment ---------------- */
async function viewNew() {
  const meta = await ensureMeta();
  const opts = meta.rules.map(r => `<option value="${r.hs_code}">${r.hs_code} — ${esc(r.description)} (${esc(r.category)})</option>`).join('');
  $app.innerHTML = `
    <a class="back" href="#/">← Dashboard</a>
    <div class="eyebrow">Pre-Check</div>
    <h1>Shipment Baru</h1>
    <p class="sub">Sistem mencocokkan HS code dengan daftar izin &amp; dokumen wajib, lalu membuat checklist upload untuk pabrik.</p>
    <form id="create-form" class="card">
      <div class="form-grid">
        <div class="field"><label>Buyer / importir *</label><input name="buyer" required placeholder="PT Sinar Nusantara" /></div>
        <div class="field"><label>Supplier / pabrik</label><input name="supplier" placeholder="Shenzhen Solartech Co." /></div>
        <div class="field full"><label>Nama produk &amp; kemasan *</label><input name="product" required placeholder="Vitamin C Serum 30ml (2.000 pcs)" /></div>
        <div class="field full"><label>HS Code *</label>
          <select name="hs_code" id="hs-select" required>${opts}</select>
          <div id="rule-preview" class="rule-box" style="margin-top:8px"></div>
        </div>
        <div class="field"><label>Qty *</label><input name="qty" type="number" min="1" value="100" required /></div>
        <div class="field"><label>Nilai per unit (USD) *</label><input name="unit_value" type="number" min="0" step="0.01" value="10" required /></div>
        <div class="field"><label>Incoterm</label>
          <select name="incoterm"><option>FOB</option><option>CIF</option><option>FCA</option><option>EXW</option><option>DDP</option></select>
        </div>
        <div class="field"><label>Origin</label><input name="origin" value="Shenzhen, CN" /></div>
        <div class="field"><label>Destination</label><input name="destination" value="Tanjung Priok, ID" /></div>
        <div class="field" style="justify-content:flex-end"><button class="btn" type="submit">Jalankan Pre-Check →</button></div>
      </div>
    </form>`;
  const select = document.getElementById('hs-select');
  const preview = document.getElementById('rule-preview');
  const showRule = () => {
    const r = meta.rules.find(x => x.hs_code === select.value);
    if (!r) { preview.textContent = 'HS belum dikenali - pre-check akan menandai perlu verifikasi manual.'; return; }
    preview.innerHTML = `<b>${esc(r.description)}</b> · ${esc(r.category)}
      <div class="chips">${r.permits.map(p => `<span class="badge green">${esc(p)}</span>`).join('')}</div>
      <div class="muted small">${esc(r.notes)}</div>
      <div class="small" style="margin-top:6px">Dokumen wajib (${r.docs.length}): ${r.docs.map(d => esc(d.label)).join(', ')}</div>`;
  };
  select.addEventListener('change', showRule);
  showRule();
  document.getElementById('create-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const btn = e.target.querySelector('button[type=submit]');
    btn.disabled = true;
    try {
      const body = Object.fromEntries(new FormData(e.target).entries());
      body.qty = Number(body.qty); body.unit_value = Number(body.unit_value);
      const d = await api('/api/shipments', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
      META = null;
      toast(`Shipment ${d.ref} dibuat · ${d.issues.length} temuan pre-check`);
      location.hash = `#/shipment/${d.id}`;
    } catch (err) {
      toast(err.message, true);
      btn.disabled = false;
    }
  });
}

/* ---------------- Detail ---------------- */
function stepperHtml(d) {
  return `<div class="stepper">${META.stages.map((s, i) => {
    const cls = i < d.stage ? 'done' : i === d.stage ? (d.stage === d.stage_max ? 'done current' : 'current') : '';
    return `<div class="step ${cls}">${esc(s)}</div>`;
  }).join('')}</div>`;
}

function docsHtml(d, uploader) {
  return d.docs.map(doc => {
    const right = uploader
      ? `<label class="btn ghost sm">${doc.received ? 'Ganti file' : 'Upload'}<input type="file" data-doc="${esc(doc.doc_key)}" style="display:none" /></label>`
      : (!doc.received ? `<label class="btn ghost sm">Upload<input type="file" data-doc="${esc(doc.doc_key)}" style="display:none" /></label>` : '');
    return `<div class="doc">
      <div class="ico ${doc.received ? 'ok' : 'no'}">${doc.received ? '✓' : '!'}</div>
      <div class="meta">
        <div class="name">${esc(doc.label)} ${doc.required ? '' : '<span class="muted small">(opsional)</span>'}</div>
        <div class="file">${doc.received ? `${esc(doc.filename)} · ${fmtBytes(doc.size)} · ${fmtDate(doc.uploaded_at)}` : 'Belum diterima'}</div>
      </div>
      ${right}
    </div>`;
  }).join('');
}

function bindUploads(root, urlForDoc, after) {
  root.querySelectorAll('input[type=file][data-doc]').forEach(inp => {
    inp.addEventListener('change', async () => {
      const file = inp.files[0];
      if (!file) return;
      try {
        await api(urlForDoc(inp.dataset.doc), {
          method: 'POST',
          headers: { 'X-Filename': encodeURIComponent(file.name) },
          body: file,
        });
        toast(`Dokumen terunggah: ${inp.dataset.doc.replace(/^permit_/, '')}`);
        await after();
      } catch (err) { toast(err.message, true); }
    });
  });
}

async function viewDetail(id) {
  await ensureMeta();
  const d = await api(`/api/shipments/${id}`);
  const issues = d.issues.length
    ? d.issues.map(i => `<div class="issue"><span class="dot ${i.level}"></span><span>${esc(i.text)}</span></div>`).join('')
    : `<div class="issue"><span class="dot" style="background:var(--green)"></span><span>Semua pre-check lolos - siap dispatch ke broker.</span></div>`;
  const events = d.events.map(e => `<div class="event"><span class="ts">${fmtDate(e.ts)}</span><div><b>${esc(e.actor)}</b> · ${esc(e.message)}</div></div>`).join('');
  const uploadBase = `${location.origin}/#/upload/${d.token}`;
  const waFactory = 'https://wa.me/?text=' + encodeURIComponent(
    `Halo ${d.supplier || 'tim pabrik'}, mohon upload dokumen shipment ${d.ref} (${d.product}) lewat link Boxbridge ini, tanpa perlu login: ${uploadBase}`
  );
  const audit = d.audit || { fields: {}, findings: [], summary: { parsed: 0, need_ocr: 0 } };
  const auditFindings = audit.findings.length
    ? audit.findings.map(f => `<div class="issue"><span class="dot ${esc(f.level)}"></span><span>${esc(f.text)}</span></div>`).join('')
    : `<div class="issue"><span class="dot" style="background:var(--green)"></span><span>${audit.summary.parsed ? 'Tidak ada selisih yang terdeteksi dari dokumen yang terbaca.' : 'Belum ada dokumen terbaca - upload PDF digital (bukan scan) untuk audit otomatis.'}</span></div>`;
  const auditFields = Object.entries(audit.fields).map(([key, f]) => {
    const label = (d.docs.find(x => x.doc_key === key) || {}).label || key;
    const parts = [];
    if (f.invoice_no) parts.push(`No. ${esc(f.invoice_no)}`);
    if (f.hs_codes) parts.push(`HS ${esc(f.hs_codes.join(', '))}`);
    if (f.qty != null) parts.push(`Qty ${f.qty} ${esc(f.qty_unit || '')}`);
    if (f.total != null) parts.push(`${esc(f.currency || 'USD')} ${Number(f.total).toLocaleString('en-US')}`);
    if (f.gross_weight_kg != null) parts.push(`GW ${f.gross_weight_kg} kg`);
    if (f.consignee) parts.push(`Consignee: ${esc(f.consignee)}`);
    return `<div class="event"><div><b>${esc(label)}</b> · ${parts.join(' · ') || 'tidak ada field dikenali'}</div></div>`;
  }).join('');
  $app.innerHTML = `
    <a class="back" href="#/">← Dashboard</a>
    <div class="row-between">
      <div>
        <div class="eyebrow">Shipment ${esc(d.ref)}</div>
        <h1>${esc(d.product)}</h1>
        <p class="sub">${esc(d.buyer)} ← ${esc(d.supplier || 'supplier')} · ${esc(d.origin || '-')} → ${esc(d.destination || '-')}</p>
      </div>
      <div style="text-align:right">
        <div class="muted small">Kesiapan dokumen</div>
        <div style="font-size:30px;font-weight:800;color:${d.readiness >= 85 ? 'var(--green)' : d.readiness >= 45 ? 'var(--amber)' : 'var(--red)'}">${d.readiness}%</div>
      </div>
    </div>
    <div class="card">
      ${stepperHtml(d)}
      <div class="row-between" style="margin-top:14px;border-top:1px solid var(--line);padding-top:16px">
        <div class="muted small">Tahap aktif: <b style="color:var(--text)">${esc(d.stage_name)}</b> · HS <span class="mono">${esc(d.hs_code)}</span> · ${d.qty} unit · nilai $${d.total_value.toLocaleString('en-US')}</div>
        <div style="display:flex;gap:8px;flex-wrap:wrap">
          <a class="btn ghost" href="#/report/${esc(d.share_token)}" target="_blank" rel="noopener">Laporan Audit (PDF)</a>
          <button class="btn ghost" id="btn-dispatch" ${d.stage >= 2 || d.readiness < 100 || audit.findings.some(f => f.level === 'error') ? 'disabled' : ''}>Kirim ke Broker (Clean Dispatch)</button>
          <button class="btn" id="btn-advance" ${d.stage >= d.stage_max ? 'disabled' : ''}>Lanjut tahap →</button>
        </div>
      </div>
    </div>
    <div class="grid grid-2" style="margin-top:18px">
      <div>
        <div class="card" style="margin-top:0">
          <div class="row-between"><h2>Checklist Dokumen (${d.docs.filter(x => x.received).length}/${d.docs.length})</h2>
            <span class="badge ${d.rule ? 'green' : 'red'}">${d.rule ? esc(d.rule.category) : 'HS belum dikenali'}</span></div>
          ${d.rule ? `<div class="muted small" style="margin-bottom:8px">${esc(d.rule.description)} — ${esc(d.rule.notes)}</div>` : ''}
          ${docsHtml(d, false)}
        </div>
        <div class="card">
          <h2>Magic Link Pabrik</h2>
          <p class="muted small" style="margin:0">Kirim link ini ke supplier. Mereka bisa upload dokumen tanpa login; dashboard ikut ter-update.</p>
          <div class="link-box">
            <input id="magic-url" readonly value="${esc(uploadBase)}" />
            <button class="btn ghost sm" id="btn-copy">Copy</button>
            <a class="btn ghost sm" href="${esc(uploadBase)}" target="_blank" rel="noopener">Buka</a>
          </div>
          <a class="btn sm" style="margin-top:10px" href="${esc(waFactory)}" target="_blank" rel="noopener">Kirim link via WhatsApp</a>
        </div>
        <div class="card">
          <h2>Detail Shipment</h2>
          <dl class="kv">
            <dt>Ref</dt><dd class="mono">${esc(d.ref)}</dd>
            <dt>HS Code</dt><dd class="mono">${esc(d.hs_code)}</dd>
            <dt>Izin wajib</dt><dd>${d.rule ? d.rule.permits.map(p => `<span class="badge green" style="margin:2px 2px 2px 0">${esc(p)}</span>`).join('') : '-'}</dd>
            <dt>Incoterm</dt><dd>${esc(d.incoterm || '-')}</dd>
            <dt>Nilai total</dt><dd>$${d.total_value.toLocaleString('en-US')}</dd>
            <dt>Dibuat</dt><dd>${fmtDate(d.created_at)}</dd>
          </dl>
        </div>
      </div>
      <div>
        <div class="card" style="margin-top:0">
          <h2>Temuan Pre-Check (${d.issues.length})</h2>
          ${issues}
        </div>
        <div class="card">
          <h2>Audit Dokumen Otomatis</h2>
          <p class="muted small" style="margin:0 0 8px">Ekstraksi teks + cek selisih HS, qty, total, consignee. Hasil parser wajib direview; PDF scan perlu OCR.</p>
          <div class="chips" style="margin-bottom:4px">
            <span class="badge green">${audit.summary.parsed} terbaca</span>
            ${audit.summary.need_ocr ? `<span class="badge amber">${audit.summary.need_ocr} perlu OCR</span>` : ''}
            <span class="badge gray">${audit.findings.length} temuan</span>
          </div>
          ${auditFindings}
          ${auditFields}
        </div>
        <div class="card">
          <h2>Riwayat</h2>
          ${events || '<div class="muted small">Belum ada aktivitas.</div>'}
        </div>
      </div>
    </div>`;

  bindUploads($app, key => `/api/shipments/${d.id}/upload/${key}`, () => viewDetail(d.id));
  document.getElementById('btn-advance').addEventListener('click', async () => {
    try { await api(`/api/shipments/${d.id}/advance`, { method: 'POST' }); META = null; toast('Tahap diperbarui'); await viewDetail(d.id); }
    catch (err) { toast(err.message, true); }
  });
  document.getElementById('btn-dispatch').addEventListener('click', async () => {
    try { await api(`/api/shipments/${d.id}/dispatch`, { method: 'POST' }); META = null; toast('Berkas dikirim ke broker'); await viewDetail(d.id); }
    catch (err) { toast(err.message, true); }
  });
  document.getElementById('btn-copy').addEventListener('click', async () => {
    const input = document.getElementById('magic-url');
    try { await navigator.clipboard.writeText(input.value); toast('Link pabrik disalin'); }
    catch (e) { input.select(); document.execCommand('copy'); toast('Link pabrik disalin'); }
  });
}

/* ---------------- Printable audit report (read-only share link) ---------------- */
async function viewReport(token) {
  await ensureMeta();
  const d = await api(`/api/report/${encodeURIComponent(token)}`);
  const audit = d.audit || { fields: {}, findings: [], summary: { parsed: 0, need_ocr: 0 } };
  const docRows = d.docs.map(x => `<tr><td>${esc(x.label)}${x.required ? '' : ' <span class="muted">(opsional)</span>'}</td><td>${x.received ? 'Diterima' : 'Belum'}</td><td>${x.received ? `${esc(x.filename)} · ${fmtBytes(x.size)}` : '-'}</td></tr>`).join('');
  const findings = [
    ...d.issues.map(i => ({ level: i.level, text: i.text })),
    ...audit.findings,
  ].map(f => `<li class="${esc(f.level)}">${esc(f.text)}</li>`).join('') || '<li class="ok">Tidak ada temuan.</li>';
  const steps = META.stages.map((s, i) => {
    const cls = i < d.stage ? 'done' : i === d.stage ? 'current' : '';
    return `<span class="${cls}">${i + 1}. ${esc(s)}</span>`;
  }).join(' <span class="sep">→</span> ');
  const reportUrl = `${location.origin}/#/report/${d.share_token}`;
  const waReport = 'https://wa.me/?text=' + encodeURIComponent(
    `Laporan Audit Boxbridge ${d.ref} (${d.product}) - kesiapan ${d.readiness}%: ${reportUrl}`
  );
  $app.innerHTML = `
  <div class="report-toolbar no-print">
    <a class="btn ghost" href="#/shipment/${d.id}">← Kembali ke shipment</a>
    <div style="display:flex;gap:8px;flex-wrap:wrap">
      <a class="btn" href="${esc(waReport)}" target="_blank" rel="noopener">Kirim via WhatsApp</a>
      <button class="btn" id="btn-print">Print / Simpan PDF</button>
    </div>
  </div>
  <article class="report-doc">
    <header class="report-head">
      <div><div class="report-brand">Box<span>bridge</span></div><div class="report-tag">Pre-Shipment Compliance Audit Report</div></div>
      <div class="report-ref"><div>${esc(d.ref)}</div><small>${fmtDate(d.created_at)}</small></div>
    </header>
    <section class="report-grid">
      <div><label>Buyer / Importir</label><b>${esc(d.buyer)}</b></div>
      <div><label>Supplier</label><b>${esc(d.supplier || '-')}</b></div>
      <div><label>Produk</label><b>${esc(d.product)}</b></div>
      <div><label>HS Code</label><b class="mono">${esc(d.hs_code)}</b></div>
      <div><label>Rute</label><b>${esc(d.origin || '-')} → ${esc(d.destination || '-')}</b></div>
      <div><label>Qty / Nilai</label><b>${d.qty} × $${Number(d.unit_value).toLocaleString('en-US')} = $${d.total_value.toLocaleString('en-US')} (${esc(d.incoterm || '-')})</b></div>
    </section>
    <section>
      <h2>Ringkasan</h2>
      <p>Kesiapan dokumen: <b>${d.readiness}%</b> · Tahap: <b>${esc(d.stage_name)}</b> · Izin wajib: <b>${d.rule ? esc(d.rule.permits.join(', ')) : 'HS belum dikenali - perlu verifikasi manual'}</b></p>
      <div class="report-steps">${steps}</div>
    </section>
    <section>
      <h2>Checklist Dokumen (${d.docs.filter(x => x.received).length}/${d.docs.length})</h2>
      <table class="report-table"><thead><tr><th>Dokumen</th><th>Status</th><th>File</th></tr></thead><tbody>${docRows}</tbody></table>
    </section>
    <section>
      <h2>Temuan Pre-Check &amp; Audit Dokumen (${d.issues.length + audit.findings.length})</h2>
      <ul class="report-findings">${findings}</ul>
      <p class="report-note">Dokumen terbaca otomatis: ${audit.summary.parsed} · perlu OCR/manual: ${audit.summary.need_ocr}. Temuan adalah bantuan review, bukan nasihat hukum/kepabeanan; verifikasi akhir oleh broker/PPJK.</p>
    </section>
    <footer class="report-foot">
      <div>Boxbridge MVP · aturan HS masih contoh dan wajib diverifikasi broker · dicetak ${fmtDate(new Date().toISOString())}</div>
      <div>Link laporan: ${esc(`${location.origin}/#/report/${d.share_token}`)}</div>
    </footer>
  </article>`;
  document.getElementById('btn-print').addEventListener('click', () => window.print());
}

/* ---------------- Factory uploader (magic link) ---------------- */
async function viewUpload(token) {
  const d = await api(`/api/upload/${token}`);
  const done = d.docs.filter(x => x.received).length;
  $app.innerHTML = `
    <div class="upload-shell">
      <div class="eyebrow">Boxbridge · Upload Dokumen Pabrik</div>
      <h1>${esc(d.ref)}</h1>
      <p class="sub">${esc(d.product)} · ${esc(d.supplier || 'supplier')} → ${esc(d.buyer)}</p>
      <div class="card">
        <div class="row-between" style="margin-bottom:6px">
          <h2 style="margin:0">Dokumen untuk dikirim</h2>
          <span class="badge ${done === d.docs.length ? 'green' : 'amber'}">${done}/${d.docs.length} diterima</span>
        </div>
        <p class="muted small">Upload file PDF/gambar (maks 10 MB per file). Tidak perlu login.</p>
        <div id="upload-docs">${docsHtml(d, true)}</div>
      </div>
      <p class="hint" style="margin-top:14px">HS <span class="mono">${esc(d.hs_code)}</span> · Destinasi ${esc(d.destination || '-')} · Halaman ini milik Boxbridge untuk pre-shipment compliance.</p>
    </div>`;
  bindUploads($app, key => `/api/upload/${token}/${key}`, () => viewUpload(token));
}
