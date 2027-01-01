/* Boxbridge MVP frontend - vanilla JS, hash routing, no build step. Trilingual: ID / EN / ZH. */
const $app = document.getElementById('app');
const $toast = document.getElementById('toast');
const BX = window.BX;
const t = (k, v) => BX.t(k, v);
let META = null;
let timer = null;
let CSRF = null;
let AUTH = null;
window.__bxNavSeq = 0;

const locale = () => (BX.lang === 'zh' ? 'zh-CN' : BX.lang === 'en' ? 'en-US' : 'id-ID');
const esc = (v) => String(v ?? '').replace(/[&<>"']/g, c => (
  { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]
));
const fmtDate = (iso) => {
  if (!iso) return '';
  const d = new Date(iso);
  return d.toLocaleString(locale(), { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' });
};
const fmtBytes = (n) => n == null ? '' : n < 1024 ? `${n} B` : n < 1048576 ? `${(n / 1024).toFixed(0)} KB` : `${(n / 1048576).toFixed(1)} MB`;
const fmtNum = (n) => Number(n ?? 0).toLocaleString(BX.lang === 'id' ? 'en-US' : locale());

function associateLabels(root = document) {
  let n = 0;
  root.querySelectorAll('label').forEach(lab => {
    if (lab.htmlFor) return;
    const box = lab.parentElement;
    if (!box) return;
    const input = box.querySelector('input:not([type=hidden]),select,textarea');
    if (!input) return;
    if (!input.id) input.id = `auto-${n++}-${Math.random().toString(36).slice(2, 6)}`;
    lab.htmlFor = input.id;
  });
}

const badgeClass = (pct) => pct >= 85 ? 'green' : pct >= 45 ? 'amber' : 'red';

function toast(msg, isErr = false) {
  $toast.setAttribute('role', isErr ? 'alert' : 'status');
  $toast.textContent = msg;
  $toast.className = 'toast show' + (isErr ? ' err' : '');
  clearTimeout(timer);
  timer = setTimeout(() => { $toast.className = 'toast' + (isErr ? ' err' : ''); }, 2600);
}

async function api(path, opts = {}) {
  return window.BXApi.request(path, opts);
}

async function refreshAuth() {
  try {
    AUTH = await window.BXApi.me();
    CSRF = AUTH && AUTH.csrf_token ? AUTH.csrf_token : null;
    window.BXApi.setCsrf(CSRF);
  } catch (e) { AUTH = { authenticated: false }; CSRF = null; window.BXApi.setCsrf(null); }
  return AUTH;
}

function syncAccount() {
  const box = document.getElementById('account');
  const authed = !!(AUTH && AUTH.authenticated);
  if (box) {
    box.hidden = !authed;
    const nm = document.getElementById('account-name');
    if (nm && authed) nm.textContent = `${AUTH.actor || AUTH.role || ''} · ${AUTH.role || ''}`;
  }
  const loginLink = document.getElementById('login-link');
  if (loginLink) loginLink.hidden = authed;
  const banner = document.getElementById('demo-banner');
  if (banner) {
    const show = authed && !!AUTH.demo_enabled;
    banner.hidden = !show;
    if (show) banner.innerHTML = `<span>${esc(t('demoBanner'))}</span> <a href="#/login">${esc(t('demoBannerLink'))}</a> · <a href="#/demo">${esc(t('navDemo'))}</a>`;
  }
}

function renderLogin() {
  setNav('login');
  syncAccount();
  const authed = !!(AUTH && AUTH.authenticated);
  const demo = !!(authed && AUTH.demo_enabled);
  const check = '<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><circle cx="12" cy="12" r="10" fill="rgba(34,197,94,.16)"/><path d="M7.5 12.5l3 3 6-7" fill="none" stroke="#22c55e" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>';
  const features = ['loginFeature1', 'loginFeature2', 'loginFeature3', 'loginFeature4']
    .map(k => `<li>${check}<span>${esc(t(k))}</span></li>`).join('');
  $app.innerHTML = `<section class="login-shell">
    <div class="login-hero">
      <div class="eyebrow">${esc(t('loginHeroEyebrow'))}</div>
      <h1>${esc(t('loginTitle'))}</h1>
      <p class="login-lead">${esc(t('loginLead'))}</p>
      <ul class="login-features">${features}</ul>
      <div class="login-hero-links">
        <a href="#/about">${esc(t('footerAbout'))}</a>
        <a href="#/help">${esc(t('footerHelp'))}</a>
        <a href="#/privacy">${esc(t('footerPrivacy'))}</a>
      </div>
    </div>
    <div class="card login-card">
      <div class="eyebrow">Boxbridge</div>
      <h2>${esc(t('navLogin'))}</h2>
      <p class="sub">${esc(t('loginPrompt'))}</p>
      ${demo ? `<div class="notice demo" role="status"><strong>${esc(t('loginDemoTitle'))}</strong><p>${esc(t('loginDemoText'))}</p><a class="btn sm" href="#/">${esc(t('loginDemoContinue'))}</a></div>` : ''}
      ${authed && !demo ? `<div class="notice" role="status"><strong>${esc(t('loginSignedIn'))}</strong><p>${esc(AUTH.actor || '')} · ${esc(AUTH.role || '')}</p><a class="btn sm ghost" href="#/">${esc(t('loginGoDashboard'))}</a></div>` : ''}
      <form id="login-form" class="field">
        <label for="login-token">${esc(t('tokenLabel'))}</label>
        <div class="token-row">
          <input id="login-token" name="token" type="password" autocomplete="current-password" required style="width:100%" />
          <button class="btn ghost sm" type="button" id="toggle-token" aria-label="${esc(t('loginShow'))}">${esc(t('loginShow'))}</button>
        </div>
        <label for="login-otp" style="margin-top:10px">${esc(t('loginOtp'))}</label>
        <input id="login-otp" name="otp" type="text" inputmode="numeric" autocomplete="one-time-code" maxlength="6" aria-describedby="login-otp-hint" />
        <span class="hint" id="login-otp-hint">${esc(t('loginOtpHint'))}</span>
        <button class="btn" type="submit" style="margin-top:10px">${esc(t('navLogin'))}</button>
      </form>
      <p class="hint" style="margin-top:14px">${esc(t('loginSwitchHint'))}</p>
      <div class="login-card-links">
        <a href="#/track">${esc(t('navTrack'))}</a>
        <a href="#/help">${esc(t('footerHelp'))}</a>
        <a href="#/contact">${esc(t('footerContact'))}</a>
      </div>
    </div>
  </section>`;
  const tokenInput = document.getElementById('login-token');
  const toggle = document.getElementById('toggle-token');
  if (toggle && tokenInput) toggle.addEventListener('click', () => {
    const show = tokenInput.type === 'password';
    tokenInput.type = show ? 'text' : 'password';
    toggle.textContent = t(show ? 'loginHide' : 'loginShow');
    toggle.setAttribute('aria-label', t(show ? 'loginHide' : 'loginShow'));
    toggle.setAttribute('aria-pressed', show ? 'true' : 'false');
  });
  document.getElementById('login-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    try {
      const fd = new FormData(e.target);
      const token = fd.get('token') || '';
      const otp = (fd.get('otp') || '').trim();
      const out = await window.BXApi.login(token, otp);
      CSRF = out.csrf_token; AUTH = out; window.BXApi.setCsrf(CSRF); META = null;
      if (location.hash === '#/login') location.hash = '#/'; else router();
    } catch (err) { toast(BX.msg(err.message), true); }
  });
}

function setNav(route) {
  document.querySelectorAll('#nav a').forEach(a => {
    const active = a.dataset.route === route;
    a.classList.toggle('active', active);
    if (active) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current');
  });
  document.getElementById('nav').style.display = (route === 'upload' || route === 'report' || route === 'review') ? 'none' : '';
}

async function ensureMeta() {
  if (!META) META = await api('/api/meta');
  return META;
}

/* ---------------- Router ---------------- */
async function router() {
  const hash = location.hash || '#/';
  window.__bxNavSeq = (window.__bxNavSeq || 0) + 1;
  const seq = window.__bxNavSeq;
  BX.chrome();
  try {
    if (window.BXPages && await window.BXPages.handlePublic(hash)) { syncAccount(); return; }
    if (hash.startsWith('#/upload/')) {
      setNav('upload');
      return await viewUpload(hash.slice('#/upload/'.length));
    }
    if (hash.startsWith('#/report/')) {
      await refreshAuth();
      setNav('report');
      return await viewReport(hash.slice('#/report/'.length));
    }
    if (hash.startsWith('#/review/')) {
      await refreshAuth();
      setNav('review');
      return await viewReview(hash.slice('#/review/'.length));
    }
    const me = await refreshAuth();
    if (seq !== window.__bxNavSeq) return;
    syncAccount();
    if (hash === '#/login') return renderLogin();
    if (!me || !me.authenticated) return renderLogin();
    if (window.BXPages && await window.BXPages.handleAuthed(hash)) return;
    if (hash === '#/new') { setNav('new'); return await viewNew(); }
    const m = hash.match(/^#\/shipment\/(\d+)/);
    if (m) { setNav('dashboard'); return await viewDetail(Number(m[1])); }
    if (hash !== '#/' && hash !== '#' && hash !== '') {
      setNav('none');
      return window.BXPages ? window.BXPages.notFound() : await viewDashboard();
    }
    setNav('dashboard');
    return await viewDashboard();
  } catch (err) {
    $app.innerHTML = `<div class="card"><h2>${esc(t('loadFailed'))}</h2><p class="muted">${esc(err.message)}</p><a class="btn" href="#/">${esc(t('backToDashboard'))}</a></div>`;
  }
  void 0;
}
window.addEventListener('hashchange', router);
window.addEventListener('DOMContentLoaded', () => {
  BX.setLang(BX.lang);
  document.querySelectorAll('#lang-switch button').forEach(btn => {
    btn.addEventListener('click', () => {
      if (btn.dataset.lang === BX.lang) return;
      BX.setLang(btn.dataset.lang);
      router();
    });
  });
  const logoutBtn = document.getElementById('logout-btn');
  if (logoutBtn) logoutBtn.addEventListener('click', async () => {
    try { await window.BXApi.logout(); } catch (e) { /* ignore */ }
    AUTH = { authenticated: false }; CSRF = null; window.BXApi.setCsrf(null); META = null;
    syncAccount();
    toast(t('loggedOut'));
    if (location.hash && location.hash !== '#/') location.hash = '#/'; else router();
  });
  BX.chrome();
  router();
});

/* ---------------- Dashboard ---------------- */
async function viewDashboard() {
  const seq = window.__bxNavSeq || 0;
  const [meta, { shipments }, analytics] = await Promise.all([ensureMeta(), api('/api/shipments'), api('/api/analytics')]);
  const fieldMetrics = (analytics && analytics.field_metrics) || [];
  const pctText = (v) => v == null ? '-' : `${(Number(v) * 100).toFixed(1)}%`;
  const faRows = fieldMetrics.map(m => `<tr>\n      <td>${esc(BX.docLabel(m.doc_key))}</td><td class="mono">${esc(m.field)}</td><td>${m.extracted}</td>\n      <td>${m.overrides} <span class="muted small">(${pctText(m.override_rate)})</span></td>\n      <td>${pctText(m.avg_confidence)}</td><td>${pctText(m.low_confidence_rate)}</td>\n      <td><span class="badge ${m.accuracy_proxy >= 0.9 ? 'green' : m.accuracy_proxy >= 0.7 ? 'amber' : 'red'} small">${pctText(m.accuracy_proxy)}</span></td></tr>`).join('');
  const st = meta.stats;
  const rows = shipments.map(s => `
    <tr data-id="${s.id}" tabindex="0" role="button">
      <td><span class="mono">${esc(s.ref)}</span><div class="muted small">${esc(s.buyer)}</div></td>
      <td><div style="font-weight:600">${esc(s.product)}</div><div class="muted small">${s.qty} × $${fmtNum(s.unit_value)} · ${esc(s.incoterm || '-')}</div></td>
      <td><span class="mono">${esc(s.hs_code)}</span><div class="muted small">${s.rule ? esc(BX.categoryName(s.rule.category)) : esc(t('unknownCategory'))}</div></td>
      <td>${s.rule ? s.rule.permits.map(p => `<span class="badge gray small" style="margin:2px 0">${esc(p)}</span>`).join(' ') : `<span class="badge red">${esc(t('manualCheck'))}</span>`}</td>
      <td><span class="badge ${s.stage >= 5 ? 'green' : s.stage >= 2 ? 'amber' : 'gray'}">${esc(BX.stageName(s.stage_name))}</span></td>
      <td>
        <div class="progress-cell">
          <div class="bar ${badgeClass(s.readiness)}" style="flex:1"><i style="width:${s.readiness}%"></i></div>
          <span class="small" style="width:34px;text-align:right">${s.readiness}%</span>
        </div>
      </td>
    </tr>`).join('');
  if (seq !== (window.__bxNavSeq || 0)) return;
  $app.innerHTML = `
    <div class="row-between" style="margin-bottom:18px">
      <div>
        <div class="eyebrow">${esc(t('dashEyebrow'))}</div>
        <h1 style="margin:0">${esc(t('dashTitle'))}</h1>
      </div>
      <a class="btn ghost sm" href="/api/export/pilot.csv" download>${esc(t('exportCsv'))}</a>
    </div>
    <p class="sub">${esc(t('dashSub'))}</p>
    <div class="grid grid-4">
      <div class="card stat"><div class="num">${st.total}</div><div class="lbl">${esc(t('statTotal'))}</div></div>
      <div class="card stat green"><div class="num">${st.released}</div><div class="lbl">${esc(t('statReleased'))}</div></div>
      <div class="card stat"><div class="num">${st.in_transit}</div><div class="lbl">${esc(t('statTransit'))}</div></div>
      <div class="card stat amber"><div class="num">${st.missing_docs}</div><div class="lbl">${esc(t('statMissing'))}</div></div>
    </div>
    <div class="grid grid-4" style="margin-top:16px">
      <div class="card stat"><div class="num">${st.docs_received}</div><div class="lbl">${esc(t('statReceived'))}</div></div>
      <div class="card stat green"><div class="num">${st.docs_parsed}</div><div class="lbl">${esc(t('statParsed'))}</div></div>
      <div class="card stat amber"><div class="num">${st.discrepancies_caught}</div><div class="lbl">${esc(t('statDiscrepancies'))}</div></div>
      <div class="card stat green"><div class="num">${st.minutes_saved ?? 0}</div><div class="lbl">${esc(t('statMinutesSaved'))}</div></div>
    </div>
    <div class="card" style="margin-top:18px;padding:8px 6px 4px">
      ${shipments.length ? `
      <div style="overflow-x:auto">
      <table>
        <thead><tr><th>${esc(t('thRefBuyer'))}</th><th>${esc(t('thProduct'))}</th><th>${esc(t('thHs'))}</th><th>${esc(t('thPermits'))}</th><th>${esc(t('thStage'))}</th><th>${esc(t('thReadiness'))}</th></tr></thead>
        <tbody>${rows}</tbody>
      </table></div>` : `
      <div class="empty"><p>${esc(t('noShipments'))}</p><a class="btn" href="#/new">${esc(t('createFirst'))}</a></div>`}
    </div>
    <div class="card" style="margin-top:18px;padding:8px 6px 4px">
      <h2 style="padding:8px 10px 0">${esc(t('fieldAccuracyTitle'))}</h2>
      <p class="muted small" style="padding:0 10px 8px">${esc(t('fieldAccuracyDesc'))}</p>
      ${fieldMetrics.length ? `<div style="overflow-x:auto"><table>
        <thead><tr><th>${esc(t('faDoc'))}</th><th>${esc(t('faField'))}</th><th>${esc(t('faCount'))}</th><th>${esc(t('faOverrides'))} / ${esc(t('faOverrideRate'))}</th><th>${esc(t('faConfidence'))}</th><th>${esc(t('faLowConf'))}</th><th>${esc(t('faAccuracyProxy'))}</th></tr></thead>
        <tbody>${faRows}</tbody></table></div>` : `<div class="empty"><p>${esc(t('faEmpty'))}</p></div>`}
    </div>`;
  $app.querySelectorAll('tbody tr').forEach(tr => {
    const openRow = () => { location.hash = `#/shipment/${tr.dataset.id}`; };
    tr.addEventListener('click', openRow);
    tr.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); openRow(); } });
  });
}

/* ---------------- New shipment ---------------- */
async function viewNew() {
  const seq = window.__bxNavSeq || 0;
  const meta = await ensureMeta();
  const opts = meta.rules.map(r => {
    const ri = BX.ruleInfo(r);
    return `<option value="${r.hs_code}">${r.hs_code} — ${esc(ri.description)} (${esc(BX.categoryName(r.category))})</option>`;
  }).join('');
  if (seq !== (window.__bxNavSeq || 0)) return;
  $app.innerHTML = `
    <a class="back" href="#/">${esc(t('backDashboard'))}</a>
    <div class="eyebrow">Pre-Check</div>
    <h1>${esc(t('newTitle'))}</h1>
    <p class="sub">${esc(t('newSub'))}</p>
    <form id="create-form" class="card">
      <div class="form-grid">
        <div class="field"><label for="f-buyer">${esc(t('fBuyer'))}</label><input id="f-buyer" name="buyer" required placeholder="PT Sinar Nusantara" /></div>
        <div class="field"><label for="f-supplier">${esc(t('fSupplier'))}</label><input id="f-supplier" name="supplier" placeholder="Shenzhen Solartech Co." /></div>
        <div class="field full"><label for="f-product">${esc(t('fProduct'))}</label><input id="f-product" name="product" required placeholder="Vitamin C Serum 30ml (2.000 pcs)" /></div>
        <div class="field full"><label for="hs-select">${esc(t('fHs'))}</label>
          <select name="hs_code" id="hs-select" required>${opts}</select>
          <div id="rule-preview" class="rule-box" style="margin-top:8px"></div>
        </div>
        <div class="field"><label for="f-qty">${esc(t('fQty'))}</label><input id="f-qty" name="qty" type="number" min="1" value="100" required /></div>
        <div class="field"><label for="f-unit">${esc(t('fUnitValue'))}</label><input id="f-unit" name="unit_value" type="number" min="0" step="0.01" value="10" required /></div>
        <div class="field"><label for="f-incoterm">${esc(t('fIncoterm'))}</label>
          <select id="f-incoterm" name="incoterm"><option>FOB</option><option>CIF</option><option>FCA</option><option>EXW</option><option>DDP</option></select>
        </div>
        <div class="field"><label for="f-origin">${esc(t('fOrigin'))}</label><input id="f-origin" name="origin" value="Shenzhen, CN" /></div>
        <div class="field"><label for="f-destination">${esc(t('fDestination'))}</label><input id="f-destination" name="destination" value="Tanjung Priok, ID" /></div>
        <div class="field" style="justify-content:flex-end"><button class="btn" type="submit">${esc(t('submitPrecheck'))}</button></div>
      </div>
    </form>`;
  associateLabels($app);
  const select = document.getElementById('hs-select');
  const preview = document.getElementById('rule-preview');
  const showRule = () => {
    const r = meta.rules.find(x => x.hs_code === select.value);
    if (!r) { preview.textContent = t('hsUnknownPreview'); return; }
    const ri = BX.ruleInfo(r);
    preview.innerHTML = `<b>${esc(ri.description)}</b> · ${esc(BX.categoryName(r.category))}
      <div class="chips">${r.permits.map(p => `<span class="badge green">${esc(p)}</span>`).join('')}
        <span class="badge ${r.verification_status === 'broker-verified' ? 'green' : 'amber'}" title="${esc(r.source || '')}">${esc(r.verification_status === 'broker-verified' ? t('ruleVerified') : t('ruleUnverified'))}</span></div>
      <div class="muted small">${esc(ri.notes)}</div>
      <div class="small" style="margin-top:6px">${esc(t('requiredDocsLine', { n: r.docs.length, list: r.docs.map(d => BX.docLabel(d.label)).join(', ') }))}</div>`;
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
      if (d.token || d.share_token || d.review_token) {
        try { sessionStorage.setItem(`bx_links_${d.id}`, JSON.stringify({ token: d.token, share_token: d.share_token, review_token: d.review_token })); } catch (e) {}
      }
      META = null;
      toast(t('toastCreated', { ref: d.ref, n: d.issues.length }));
      location.hash = `#/shipment/${d.id}`;
    } catch (err) {
      toast(BX.msg(err.message), true);
      btn.disabled = false;
    }
  });
}

/* ---------------- Detail ---------------- */
function stepperHtml(d) {
  return `<div class="stepper">${META.stages.map((s, i) => {
    const cls = i < d.stage ? 'done' : i === d.stage ? (d.stage === d.stage_max ? 'done current' : 'current') : '';
    return `<div class="step ${cls}">${esc(BX.stageName(s))}</div>`;
  }).join('')}</div>`;
}

function docsHtml(d, uploader) {
  return d.docs.map(doc => {
    const right = uploader
      ? `<label class="btn ghost sm">${doc.received ? esc(t('replaceFile')) : esc(t('upload'))}<input type="file" data-doc="${esc(doc.doc_key)}" style="display:none" /></label>`
      : (!doc.received ? `<label class="btn ghost sm">${esc(t('upload'))}<input type="file" data-doc="${esc(doc.doc_key)}" style="display:none" /></label>` : '');
    let statusTag = '';
    if (doc.received && doc.extract_status === 'ocr') statusTag = ` <span class="badge gray small">${esc(t('ocrUsed'))}</span>`;
    else if (doc.received && doc.extract_status === 'partial') {
      let m = {}; try { m = JSON.parse(doc.extract_meta || '{}'); } catch (e) {}
      statusTag = ` <span class="badge amber small">PARTIAL ${m.pages_processed || 3}/${m.pages_total || '?'}</span>`;
    } else if (doc.received && doc.extract_status === 'scanned') statusTag = ` <span class="badge amber small">${esc(t('ocrNeeded'))}</span>`;
    else if (doc.received && (doc.extract_status === 'queued' || doc.extract_status === 'pending')) statusTag = ` <span class="badge gray small">QUEUED</span>`;
    const reasonHtml = doc.reason ? `<div class="muted small">${esc(doc.reason)}</div>` : '';
    return `<div class="doc">
      <div class="ico ${doc.received ? 'ok' : 'no'}">${doc.received ? '✓' : '!'}</div>
      <div class="meta">
        <div class="name">${esc(BX.docLabel(doc.label))} ${doc.required ? '' : `<span class="muted small">(${esc(t('optional'))})</span>`}</div>
        ${reasonHtml}
        <div class="file">${doc.received ? `${esc(doc.filename)} · ${fmtBytes(doc.size)} · ${fmtDate(doc.uploaded_at)}` : esc(t('notReceived'))}${statusTag}</div>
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
        toast(t('toastDocUploaded', { doc: inp.dataset.doc.replace(/^permit_/, '') }));
        await after();
      } catch (err) { toast(BX.msg(err.message), true); }
    });
  });
}

async function viewDetail(id) {
  const seq = window.__bxNavSeq || 0;
  await ensureMeta();
  const d = await api(`/api/shipments/${id}`);
  try {
    const saved = JSON.parse(sessionStorage.getItem(`bx_links_${id}`) || 'null');
    if (saved) Object.keys(saved).forEach(k => { if (!d[k] && saved[k]) d[k] = saved[k]; });
  } catch (e) {}
  d.token = d.token || ''; d.share_token = d.share_token || ''; d.review_token = d.review_token || '';
  const issues = d.issues.length
    ? d.issues.map(i => `<div class="issue"><span class="dot ${i.level}"></span><span>${esc(BX.msg(i.text))}</span></div>`).join('')
    : `<div class="issue"><span class="dot" style="background:var(--green)"></span><span>${esc(t('precheckClear'))}</span></div>`;
  const events = d.events.map(e => `<div class="event"><span class="ts">${fmtDate(e.ts)}</span><div><b>${esc(e.actor)}</b> · ${esc(BX.msg(e.message))}</div></div>`).join('');
  const uploadBase = `${location.origin}/#/upload/${d.token}`;
  const reviewBase = d.review_token ? `${location.origin}/#/review/${d.review_token}` : '';
  const waFactory = 'https://wa.me/?text=' + encodeURIComponent(
    t('waFactoryMsg', { supplier: d.supplier || (BX.lang === 'id' ? 'tim pabrik' : BX.lang === 'en' ? 'factory team' : '工厂团队'), ref: d.ref, product: d.product, url: uploadBase })
  );
  const audit = d.audit || { fields: {}, findings: [], summary: { parsed: 0, need_ocr: 0 } };
  const auditFindings = audit.findings.length
    ? audit.findings.map(f => `<div class="issue"><span class="dot ${esc(f.level)}"></span><span>${esc(BX.msg(f.text))}</span></div>`).join('')
    : `<div class="issue"><span class="dot" style="background:var(--green)"></span><span>${esc(audit.summary.parsed ? t('auditNoFindingsParsed') : t('auditNoDocs'))}</span></div>`;
  const auditFields = Object.entries(audit.fields).map(([key, f]) => {
    const rawLabel = (d.docs.find(x => x.doc_key === key) || {}).label || key;
    const label = BX.docLabel(rawLabel);
    const parts = [];
    if (f.invoice_no) parts.push(`No. ${esc(f.invoice_no)}`);
    if (f.hs_codes) parts.push(`HS ${esc(f.hs_codes.join(', '))}`);
    if (f.qty != null) parts.push(`Qty ${f.qty} ${esc(f.qty_unit || '')}`);
    if (f.total != null) parts.push(`${esc(f.currency || 'USD')} ${Number(f.total).toLocaleString('en-US')}`);
    if (f.gross_weight_kg != null) parts.push(`GW ${f.gross_weight_kg} kg`);
    if (f.consignee) parts.push(esc(t('consigneePrefix', { v: f.consignee })));
    const provEntries = Object.entries(f._provenance || {});
    const bboxBtns = provEntries.filter(([, p]) => p && Array.isArray(p.bbox) && p.bbox.length === 4)
      .map(([field, p]) => `<button type="button" class="btn ghost sm bbox-btn" data-doc="${esc(key)}" data-field="${esc(field)}" data-page="${esc(p.page || 1)}" data-bbox="${esc(p.bbox.join(','))}">${esc(t('previewBbox'))}: ${esc(field)}</button>`).join(' ');
    const confText = provEntries.filter(([, p]) => p && p.confidence != null).map(([field, p]) => `${field} ${(Number(p.confidence) * 100).toFixed(0)}%`).join(', ');
    const ov = f._overrides ? `<span class="badge amber small">${esc(t('faOverrides'))}: ${esc(Object.keys(f._overrides).join(', '))}</span>` : '';
    const metaLine = `${confText ? `<span class="muted small">conf: ${esc(confText)}</span>` : ''} ${ov}`;
    return `<div class="event"><div><b>${esc(label)}</b> ? ${parts.join(' ? ') || esc(t('auditNoFields'))}${metaLine.trim() ? `<div style="margin-top:4px;display:flex;gap:6px;flex-wrap:wrap;align-items:center">${metaLine}</div>` : ''}${bboxBtns ? `<div style="margin-top:6px;display:flex;gap:6px;flex-wrap:wrap">${bboxBtns}</div>` : ''}</div></div>`;
  }).join('');
  const ri = d.rule ? BX.ruleInfo(d.rule) : null;
  const pilotHas = d.baseline_minutes != null && d.boxbridge_minutes != null;
  const pilotPct = pilotHas && d.baseline_minutes > 0
    ? Math.round((d.baseline_minutes - d.boxbridge_minutes) / d.baseline_minutes * 100) : 0;
  const pilotValues = {
    partner: d.partner || '', baseline: d.baseline_minutes ?? '', boxbridge: d.boxbridge_minutes ?? '',
    source: d.baseline_source || '', wtp: d.willingness_to_pay_usd ?? '', interest: d.partner_interest || '',
    notes: d.pilot_notes || '',
  };
  const interestOpts = ['lead', 'pilot', 'paid', 'loi', 'churn'].map(v =>
    `<option value="${v}" ${pilotValues.interest === v ? 'selected' : ''}>${esc(t('interest_' + v))}</option>`).join('');
  if (seq !== (window.__bxNavSeq || 0)) return;
  $app.innerHTML = `
    <a class="back" href="#/">${esc(t('backDashboard'))}</a>
    <div class="row-between">
      <div>
        <div class="eyebrow">${esc(t('shipmentEyebrow', { ref: d.ref }))}</div>
        <h1>${esc(d.product)}</h1>
        <p class="sub">${esc(d.buyer)} ← ${esc(d.supplier || (BX.lang === 'id' ? 'supplier' : BX.lang === 'en' ? 'supplier' : '供应商'))} · ${esc(d.origin || '-')} → ${esc(d.destination || '-')}</p>
      </div>
      <div style="text-align:right">
        <div class="muted small">${esc(t('readinessLabel'))}</div>
        <div style="font-size:30px;font-weight:800;color:${d.readiness >= 85 ? 'var(--green)' : d.readiness >= 45 ? 'var(--amber)' : 'var(--red)'}">${d.readiness}%</div>
      </div>
    </div>
    <div class="card">
      ${stepperHtml(d)}
      <div class="row-between" style="margin-top:14px;border-top:1px solid var(--line);padding-top:16px">
        <div class="muted small">${esc(t('activeStage'))}: <b style="color:var(--text)">${esc(BX.stageName(d.stage_name))}</b> · HS <span class="mono">${esc(d.hs_code)}</span> · ${esc(t('unitValueLine', { qty: d.qty, value: fmtNum(d.total_value) }))}</div>
        <div style="display:flex;gap:8px;flex-wrap:wrap">
          <a class="btn ghost" href="#/report/${esc(d.share_token)}" target="_blank" rel="noopener">${esc(t('reportPdf'))}</a>
          <button class="btn ghost" id="btn-track" type="button">${esc(t('navTrack'))}</button>
          <button class="btn ghost" id="btn-dispatch" ${d.stage >= 2 || d.readiness < 100 || audit.findings.some(f => f.level === 'error') ? 'disabled' : ''}>${esc(t('cleanDispatch'))}</button>
          <button class="btn" id="btn-advance" ${d.stage >= d.stage_max ? 'disabled' : ''}>${esc(t('advanceStage'))}</button>
        </div>
      </div>
    </div>
    <div class="grid grid-2" style="margin-top:18px">
      <div>
        <div class="card" style="margin-top:0">
          <div class="row-between"><h2>${esc(t('checklistTitle', { done: d.docs.filter(x => x.received).length, total: d.docs.length }))}</h2>
            <div style="display:flex;gap:6px;flex-wrap:wrap;justify-content:flex-end">
              <span class="badge ${d.rule ? 'green' : 'red'}">${d.rule ? esc(BX.categoryName(d.rule.category)) : esc(t('hsUnknownBadge'))}</span>
              ${d.rule ? `<span class="badge ${d.rule.verification_status === 'broker-verified' ? 'green' : 'amber'}" title="${esc(d.rule.source || '')}">${esc(d.rule.verification_status === 'broker-verified' ? t('ruleVerified') : t('ruleUnverified'))}</span>` : ''}
            </div></div>
          ${d.rule ? `<div class="muted small" style="margin-bottom:8px">${esc(ri.description)} — ${esc(ri.notes)}</div>` : ''}
          ${docsHtml(d, false)}
        </div>
        <div class="card">
          <h2>${esc(t('magicTitle'))}</h2>
          <p class="muted small" style="margin:0">${esc(t('magicDesc'))}</p>
          <div class="link-box">
            <input id="magic-url" readonly value="${esc(uploadBase)}" />
            <button class="btn ghost sm" id="btn-copy">${esc(t('copy'))}</button>
            <a class="btn ghost sm" href="${esc(uploadBase)}" target="_blank" rel="noopener">${esc(t('open'))}</a>
          </div>
          <a class="btn sm" style="margin-top:10px" href="${esc(waFactory)}" target="_blank" rel="noopener">${esc(t('sendWaFactory'))}</a>
        </div>
        <div class="card">
          <h2>${esc(t('reviewLinkTitle'))}</h2>
          <p class="muted small" style="margin:0">${esc(t('reviewLinkDesc'))}</p>
          <div class="link-box">
            <input id="review-url" readonly value="${esc(reviewBase)}" />
            <button class="btn ghost sm" id="btn-copy-review" type="button">${esc(t('copy'))}</button>
            <a class="btn ghost sm" href="${esc(reviewBase)}" target="_blank" rel="noopener">${esc(t('open'))}</a>
          </div>
          ${d.reviewed_by ? `<div class="muted small" style="margin-top:8px">${esc(t('reviewLast', { by: d.reviewed_by, at: fmtDate(d.reviewed_at) }))}</div>` : ''}
        </div>
        <div class="card">
          <h2>${esc(t('pilotTitle'))}</h2>
          <p class="muted small" style="margin:0 0 10px">${esc(t('pilotDesc'))}</p>
          ${pilotHas ? `<div class="issue" style="border-bottom:1px solid var(--line)"><span class="dot" style="background:var(--green)"></span><span>${esc(t('pilotSavedSummary', { saved: d.baseline_minutes - d.boxbridge_minutes, pct: pilotPct, baseline: d.baseline_minutes }))}</span></div>` : ''}
          <form id="pilot-form">
            <div class="form-grid">
              <div class="field"><label>${esc(t('pilotPartner'))}</label><input name="partner" value="${esc(pilotValues.partner)}" placeholder="PPJK / Importir" /></div>
              <div class="field"><label>${esc(t('pilotInterest'))}</label>
                <select name="partner_interest"><option value="">—</option>${interestOpts}</select></div>
              <div class="field"><label>${esc(t('pilotBaseline'))}</label><input name="baseline_minutes" type="number" min="0" step="0.1" value="${esc(pilotValues.baseline)}" /></div>
              <div class="field"><label>${esc(t('pilotBoxbridge'))}</label><input name="boxbridge_minutes" type="number" min="0" step="0.1" value="${esc(pilotValues.boxbridge)}" /></div>
              <div class="field"><label>${esc(t('pilotWtp'))}</label><input name="willingness_to_pay_usd" type="number" min="0" step="1" value="${esc(pilotValues.wtp)}" /></div>
              <div class="field"><label>${esc(t('pilotSource'))}</label><input name="baseline_source" value="${esc(pilotValues.source)}" /></div>
              <div class="field full"><label>${esc(t('pilotNotes'))}</label><input name="pilot_notes" value="${esc(pilotValues.notes)}" /></div>
              <div class="field full" style="align-items:flex-start"><button class="btn" type="submit">${esc(t('pilotSave'))}</button></div>
            </div>
          </form>
        </div>
        <div class="card">
          <h2>${esc(t('detailTitle'))}</h2>
          <dl class="kv">
            <dt>${esc(t('kvRef'))}</dt><dd class="mono">${esc(d.ref)}</dd>
            <dt>${esc(t('kvHs'))}</dt><dd class="mono">${esc(d.hs_code)}</dd>
            <dt>${esc(t('kvPermits'))}</dt><dd>${d.rule ? d.rule.permits.map(p => `<span class="badge green" style="margin:2px 2px 2px 0">${esc(p)}</span>`).join('') : '-'}</dd>
            <dt>${esc(t('kvIncoterm'))}</dt><dd>${esc(d.incoterm || '-')}</dd>
            <dt>${esc(t('kvTotal'))}</dt><dd>$${fmtNum(d.total_value)}</dd>
            <dt>${esc(t('kvCreated'))}</dt><dd>${fmtDate(d.created_at)}</dd>
          </dl>
        </div>
      </div>
      <div>
        <div class="card" style="margin-top:0">
          <h2>${esc(t('precheckTitle', { n: d.issues.length }))}</h2>
          ${issues}
        </div>
        <div class="card">
          <h2>${esc(t('auditTitle'))}</h2>
          <p class="muted small" style="margin:0 0 8px">${esc(t('auditDesc'))}</p>
          <div class="chips" style="margin-bottom:4px">
            <span class="badge green">${esc(t('auditParsed', { n: audit.summary.parsed }))}</span>
            ${audit.summary.need_ocr ? `<span class="badge amber">${esc(t('auditNeedOcr', { n: audit.summary.need_ocr }))}</span>` : ''}
            <span class="badge gray">${esc(t('auditFindingsBadge', { n: audit.findings.length }))}</span>
          </div>
          ${auditFindings}
          ${auditFields}
        </div>
        <div class="card">
          <h2>${esc(t('eventsTitle'))}</h2>
          ${events || `<div class="muted small">${esc(t('noActivity'))}</div>`}
        </div>
        <div class="card">
          <h2>${esc(t('trackingTitle'))}</h2>
          ${(d.tracking_errors || []).map(e => `<div class="issue"><span class="dot error"></span><span>Provider ${esc(e.provider)}: ${esc(e.error)}</span></div>`).join('')}
          ${(d.tracking_events || []).length ? d.tracking_events.map(e => `<div class="event"><span class="ts">${fmtDate(e.occurred_at)}</span><div><b>${esc(e.provider)}</b> ? ${esc(e.event_type)} ? ${esc(e.status)} <span class="badge gray small">${esc(t('trackingUnverified'))}</span></div></div>`).join('') : `<div class="muted small">${esc(t('trackingEmpty'))}</div>`}
        </div>
        <div class="card">
          <h2>${esc(t('classTitle'))}</h2>
          ${(d.classifications || []).length ? d.classifications.map(c => `<div class="event"><span class="ts">${fmtDate(c.created_at)}</span><div><b>${esc(c.hs_code)}</b> ? confidence ${esc(c.confidence)} ? <span class="badge ${c.status === 'confirmed' ? 'green' : 'amber'} small">${esc(c.status)}</span> ? ${esc(c.evidence)}</div></div>`).join('') : `<div class="muted small">${esc(t('classEmpty'))}</div>`}
          ${d.compliance && d.compliance.blockers && d.compliance.blockers.length ? `<details style="margin-top:8px"><summary>${esc(t('gateBlockers'))} (${d.compliance.blockers.length})</summary>${d.compliance.blockers.map(b => `<div class="issue"><span class="dot error"></span><span>${esc(b.text)}</span></div>`).join('')}</details>` : ''}
        </div>
        <div class="card">
          <h2>${esc(t('commentsTitle'))}</h2>
          <div id="comment-list" class="muted small">${esc(t('commentLoading'))}</div>
          <form id="comment-form" style="margin-top:8px">
            <label for="comment-body" class="small">${esc(t('commentAdd'))}</label>
            <textarea id="comment-body" name="body" rows="2" maxlength="2000" style="width:100%" required></textarea>
            <button class="btn sm" type="submit" style="margin-top:6px">${esc(t('commentSend'))}</button>
          </form>
        </div>
      </div>
    </div>`;

  associateLabels($app);
  bindUploads($app, key => `/api/shipments/${d.id}/upload/${key}`, () => viewDetail(d.id));
  $app.querySelectorAll('.bbox-btn').forEach(btn => btn.addEventListener('click', () => {
    const bbox = (btn.dataset.bbox || '').split(',').map(Number);
    openPreview(d.id, btn.dataset.doc, Number(btn.dataset.page || 1), bbox, btn.dataset.field);
  }));
  (async () => {
    const box = document.getElementById('comment-list');
    try {
      const out = await api(`/api/shipments/${d.id}/comments`);
      box.innerHTML = (out.comments || []).length ? out.comments.map(c => `<div class="event"><span class="ts">${fmtDate(c.created_at)}</span><div><b>${esc(c.author)}</b> ? ${esc(c.body)}${c.deleted_at ? ' ' + t('commentDeleted') : ''}</div></div>`).join('') : `<div class="muted small">${esc(t('commentEmpty'))}</div>`;
    } catch (e) { box.textContent = ''; }
  })();
  document.getElementById('comment-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    try {
      const body = new FormData(e.target).get('body') || '';
      await api(`/api/shipments/${d.id}/comments`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ body }) });
      toast(t('commentSaved'));
      await viewDetail(d.id);
    } catch (err) { toast(BX.msg(err.message), true); }
  });
  document.getElementById('btn-advance').addEventListener('click', async () => {
    try { await api(`/api/shipments/${d.id}/advance`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' }); META = null; toast(t('toastStageUpdated')); await viewDetail(d.id); }
    catch (err) { toast(BX.msg(err.message), true); }
  });
  document.getElementById('btn-track').addEventListener('click', async () => {
    try {
      const r = await api(`/api/shipments/${d.id}/tracking-token`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' });
      location.hash = '#/track?token=' + encodeURIComponent(r.token);
    } catch (err) { toast(BX.msg(err.message), true); }
  });
  document.getElementById('btn-dispatch').addEventListener('click', async () => {
    try { await api(`/api/shipments/${d.id}/dispatch`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' }); META = null; toast(t('toastDispatched')); await viewDetail(d.id); }
    catch (err) { toast(BX.msg(err.message), true); }
  });
  document.getElementById('btn-copy').addEventListener('click', async () => {
    const input = document.getElementById('magic-url');
    try { await navigator.clipboard.writeText(input.value); toast(t('toastLinkCopied')); }
    catch (e) { input.select(); document.execCommand('copy'); toast(t('toastLinkCopied')); }
  });
  const btnCopyReview = document.getElementById('btn-copy-review');
  if (btnCopyReview) btnCopyReview.addEventListener('click', async () => {
    const input = document.getElementById('review-url');
    try { await navigator.clipboard.writeText(input.value); toast(t('toastReviewLinkCopied')); }
    catch (e) { input.select(); document.execCommand('copy'); toast(t('toastReviewLinkCopied')); }
  });
  document.getElementById('pilot-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const btn = e.target.querySelector('button[type=submit]');
    btn.disabled = true;
    try {
      const body = Object.fromEntries(new FormData(e.target).entries());
      for (const k of ['baseline_minutes', 'boxbridge_minutes', 'willingness_to_pay_usd']) {
        body[k] = body[k] === '' ? null : Number(body[k]);
      }
      await api(`/api/shipments/${d.id}/pilot`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
      });
      META = null;
      toast(t('pilotSavedToast'));
      await viewDetail(d.id);
    } catch (err) { toast(BX.msg(err.message), true); btn.disabled = false; }
  });
}

/* ---------------- Document preview with OCR bbox overlay ---------------- */
async function openPreview(shipmentId, docKey, page, bbox, field) {
  document.getElementById('preview-modal')?.remove();
  const modal = document.createElement('div');
  modal.id = 'preview-modal';
  modal.className = 'preview-backdrop';
  modal.innerHTML = `<div class="preview-card" role="dialog" aria-modal="true" aria-label="${esc(t('previewTitle'))}">
    <div class="row-between"><h2 style="margin:0">${esc(t('previewTitle'))} ? ${esc(docKey)} <span class="muted small">${esc(field || '')}</span></h2>
    <button type="button" class="btn ghost sm" id="preview-close">${esc(t('previewClose'))}</button></div>
    <div class="preview-wrap" id="preview-wrap"><div class="muted small">...</div></div></div>`;
  document.body.appendChild(modal);
  const close = () => { modal.remove(); document.removeEventListener('keydown', onKey); };
  const onKey = (e) => { if (e.key === 'Escape') close(); };
  document.addEventListener('keydown', onKey);
  modal.addEventListener('click', (e) => { if (e.target === modal) close(); });
  document.getElementById('preview-close').addEventListener('click', close);
  try {
    const res = await fetch(`/api/shipments/${shipmentId}/docs/${encodeURIComponent(docKey)}/preview?page=${page}`, { credentials: 'same-origin' });
    if (!res.ok) {
      let msg = t('previewUnsupported');
      try { const j = await res.json(); if (j.error) msg = BX.msg(j.error); } catch (e) {}
      throw new Error(msg);
    }
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const wrap = document.getElementById('preview-wrap');
    wrap.innerHTML = `<img alt="${esc(t('previewTitle'))}" src="${url}" /><div class="preview-box" id="preview-box" style="display:none"></div>`;
    const img = wrap.querySelector('img');
    img.addEventListener('load', () => {
      if (!Array.isArray(bbox) || bbox.length !== 4 || bbox.some(Number.isNaN)) return;
      const box = document.getElementById('preview-box');
      const iw = img.naturalWidth || 1, ih = img.naturalHeight || 1;
      box.style.left = `${(bbox[0] / iw) * 100}%`;
      box.style.top = `${(bbox[1] / ih) * 100}%`;
      box.style.width = `${((bbox[2] - bbox[0]) / iw) * 100}%`;
      box.style.height = `${((bbox[3] - bbox[1]) / ih) * 100}%`;
      box.style.display = 'block';
    });
    img.addEventListener('error', () => { wrap.innerHTML = `<div class="muted small">${esc(t('previewUnsupported'))}</div>`; });
  } catch (err) {
    const wrap = document.getElementById('preview-wrap');
    if (wrap) wrap.innerHTML = `<div class="muted small">${esc(err.message || t('previewUnsupported'))}</div>`;
  }
}

/* ---------------- Printable audit report (read-only share link) ---------------- */
async function viewReport(token) {
  const seq = window.__bxNavSeq || 0;
  await ensureMeta();
  const d = await api(`/api/report/${encodeURIComponent(token)}`);
  const audit = d.audit || { fields: {}, findings: [], summary: { parsed: 0, need_ocr: 0 } };
  const docRows = d.docs.map(x => `<tr><td>${esc(BX.docLabel(x.label))}${x.required ? '' : ` <span class="muted">(${esc(t('optional'))})</span>`}</td><td>${esc(x.received ? t('received') : t('pending'))}</td><td>${x.received ? `${esc(x.filename)} · ${fmtBytes(x.size)}` : '-'}</td></tr>`).join('');
  const findings = [
    ...d.issues.map(i => ({ level: i.level, text: i.text })),
    ...audit.findings,
  ].map(f => `<li class="${esc(f.level)}">${esc(BX.msg(f.text))}</li>`).join('') || `<li class="ok">${esc(t('reportNoFindings'))}</li>`;
  const steps = META.stages.map((s, i) => {
    const cls = i < d.stage ? 'done' : i === d.stage ? 'current' : '';
    return `<span class="${cls}">${i + 1}. ${esc(BX.stageName(s))}</span>`;
  }).join(' <span class="sep">→</span> ');
  const reportUrl = d.share_token ? `${location.origin}/#/report/${d.share_token}` : location.href;
  const waReport = 'https://wa.me/?text=' + encodeURIComponent(
    t('waReportMsg', { ref: d.ref, product: d.product, readiness: d.readiness, url: reportUrl })
  );
  const pilotHas = d.baseline_minutes != null && d.boxbridge_minutes != null;
  const pilotSaved = pilotHas ? Math.round((d.baseline_minutes - d.boxbridge_minutes) * 100) / 100 : 0;
  const pilotPct = pilotHas && d.baseline_minutes > 0
    ? Math.round((d.baseline_minutes - d.boxbridge_minutes) / d.baseline_minutes * 100) : 0;
  const pilotSection = pilotHas ? `
    <section>
      <h2>${esc(t('reportPilotTitle'))}</h2>
      <p>${esc(t('reportPilotLine', {
        partner: d.partner || '-', baseline: d.baseline_minutes, boxbridge: d.boxbridge_minutes,
        saved: pilotSaved, pct: pilotPct, wtp: d.willingness_to_pay_usd ?? '-',
      }))}</p>
      <p class="report-note">${esc(t('reportPilotNote'))}</p>
    </section>` : '';
  if (seq !== (window.__bxNavSeq || 0)) return;
  $app.innerHTML = `
  <div class="report-toolbar no-print">
    ${AUTH && AUTH.authenticated ? `<a class="btn ghost" href="#/shipment/${d.id}">${esc(t('backToShipment'))}</a>` : ''}
    <div style="display:flex;gap:8px;flex-wrap:wrap">
      <a class="btn" href="${esc(waReport)}" target="_blank" rel="noopener">${esc(t('sendWaReport'))}</a>
      <button class="btn" id="btn-print">${esc(t('printPdf'))}</button>
    </div>
  </div>
  <article class="report-doc">
    <header class="report-head">
      <div><div class="report-brand">Box<span>bridge</span></div><div class="report-tag">${esc(t('reportTag'))}</div></div>
      <div class="report-ref"><div>${esc(d.ref)}</div><small>${fmtDate(d.created_at)}</small></div>
    </header>
    <section class="report-grid">
      <div><label>${esc(t('reportBuyer'))}</label><b>${esc(d.buyer)}</b></div>
      <div><label>${esc(t('reportSupplier'))}</label><b>${esc(d.supplier || '-')}</b></div>
      <div><label>${esc(t('reportProduct'))}</label><b>${esc(d.product)}</b></div>
      <div><label>${esc(t('kvHs'))}</label><b class="mono">${esc(d.hs_code)}</b></div>
      <div><label>${esc(t('reportRoute'))}</label><b>${esc(d.origin || '-')} → ${esc(d.destination || '-')}</b></div>
      <div><label>${esc(t('reportQtyValue'))}</label><b>${d.qty} × $${fmtNum(d.unit_value)} = $${fmtNum(d.total_value)} (${esc(d.incoterm || '-')})</b></div>
    </section>
    <section>
      <h2>${esc(t('reportSummary'))}</h2>
      <p>${esc(t('reportReadiness'))}: <b>${d.readiness}%</b> · ${esc(t('reportStage'))}: <b>${esc(BX.stageName(d.stage_name))}</b> · ${esc(t('reportPermits'))}: <b>${d.rule ? esc(d.rule.permits.join(', ')) : esc(t('reportUnknownHs'))}</b></p>
      <div class="report-steps">${steps}</div>
    </section>
    ${pilotSection}
    <section>
      <h2>${esc(t('reportChecklist'))} (${d.docs.filter(x => x.received).length}/${d.docs.length})</h2>
      <table class="report-table"><thead><tr><th>${esc(t('reportThDoc'))}</th><th>${esc(t('reportThStatus'))}</th><th>${esc(t('reportThFile'))}</th></tr></thead><tbody>${docRows}</tbody></table>
    </section>
    <section>
      <h2>${esc(t('reportFindingsTitle'))} (${d.issues.length + audit.findings.length})</h2>
      <ul class="report-findings">${findings}</ul>
      <p class="report-note">${esc(t('reportNote', { parsed: audit.summary.parsed, ocr: audit.summary.need_ocr }))}</p>
    </section>
    <footer class="report-foot">
      <div>${esc(t('reportFooter', { ts: fmtDate(new Date().toISOString()) }))}</div>
      <div>${esc(t('reportLink'))} ${esc(reportUrl)}</div>
    </footer>
  </article>`;
  document.getElementById('btn-print').addEventListener('click', () => window.print());
}

/* ---------------- Broker / PPJK review (token-only, no upload) ---------------- */
async function viewReview(token) {
  const seq = window.__bxNavSeq || 0;
  await ensureMeta();
  const d = await api(`/api/review/${encodeURIComponent(token)}`);
  const audit = d.audit || { fields: {}, findings: [], summary: { parsed: 0, need_ocr: 0 } };
  const reviews = d.reviews || [];
  const byText = {};
  reviews.forEach(r => { byText[r.finding_text] = r; });
  const findings = [...(d.issues || []), ...(audit.findings || [])];
  const decLabel = (v) => t('reviewDecision_' + v);
  const levelLabel = (lv) => lv === 'error' ? t('levelError') : lv === 'warn' ? t('levelWarn') : lv === 'info' ? t('levelInfo') : (lv || '');
  const decClass = (v) => v === 'confirm' ? 'green' : v === 'override' ? 'amber' : 'gray';
  const rows = findings.length ? findings.map((f, idx) => {
    const existing = byText[f.text];
    const badge = existing
      ? `<span class="badge ${decClass(existing.decision)} small">${esc(decLabel(existing.decision))}</span>`
      : `<span class="badge gray small">${esc(t('reviewNotReviewed'))}</span>`;
    const opts = ['confirm', 'dismiss', 'override'].map(v =>
      `<option value="${v}" ${existing ? (existing.decision === v ? 'selected' : '') : (v === 'confirm' ? 'selected' : '')}>${esc(decLabel(v))}</option>`).join('');
    return `<form class="review-row" data-idx="${idx}">
      <div class="review-head">
        <span class="dot ${esc(f.level || 'info')}"></span>
        <div class="review-text">${esc(BX.msg(f.text))}</div>
        <div class="review-badges">
          <span class="badge gray small">${esc(levelLabel(f.level))}</span>
          ${badge}
        </div>
      </div>
      ${existing ? `<div class="muted small">${esc(t('reviewExisting', { decision: decLabel(existing.decision), reviewer: existing.reviewer, ts: fmtDate(existing.ts) }))}${existing.note ? ' · ' + esc(existing.note) : ''}</div>` : ''}
      <div class="review-fields">
        <div class="field"><label>${esc(t('reviewDecision'))}</label><select name="decision">${opts}</select></div>
        <div class="field"><label>${esc(t('reviewReviewer'))}</label><input name="reviewer" maxlength="80" required value="${esc((existing && existing.reviewer) || d.reviewed_by || '')}" placeholder="${esc(t('reviewReviewerPh'))}" /></div>
        <div class="field"><label>${esc(t('reviewNote'))}</label><input name="note" maxlength="500" value="${esc((existing && existing.note) || '')}" /></div>
        <div class="field" style="justify-content:flex-end"><button class="btn sm" type="submit">${esc(t('reviewSave'))}</button></div>
      </div>
    </form>`;
  }).join('') : `<div class="empty"><p>${esc(t('reviewNoFindings'))}</p></div>`;

  if (seq !== (window.__bxNavSeq || 0)) return;
  $app.innerHTML = `
    <div class="upload-shell review-shell">
      <div class="eyebrow">${esc(t('reviewEyebrow'))}</div>
      <h1>${esc(t('reviewTitle'))}</h1>
      <p class="sub">${esc(t('reviewSub'))}</p>
      <div class="card">
        <div class="row-between" style="align-items:flex-start">
          <div>
            <h2 style="margin:0">${esc(d.ref)} · ${esc(d.product)}</h2>
            <div class="muted small">${esc(t('reportBuyer'))}: ${esc(d.buyer)} · ${esc(t('reportSupplier'))}: ${esc(d.supplier || '-')}</div>
            <div class="muted small">HS <span class="mono">${esc(d.hs_code)}</span> · ${esc(BX.stageName(d.stage_name))} · ${esc(t('readinessLabel'))} ${d.readiness}%</div>
          </div>
          ${d.reviewed_by ? `<div class="muted small" style="text-align:right">${esc(t('reviewLast', { by: d.reviewed_by, at: fmtDate(d.reviewed_at) }))}</div>` : ''}
        </div>
      </div>
      <div class="card">
        <div class="row-between">
          <h2>${esc(t('reviewFindingsTitle', { n: findings.length }))}</h2>
          <span class="badge gray small">${esc(t('reviewSavedCount', { n: reviews.length }))}</span>
        </div>
        <p class="muted small" style="margin:0 0 8px">${esc(t('reviewHint'))}</p>
        ${rows}
      </div>
      <p class="hint" style="margin-top:14px">${esc(t('reviewFooter'))}</p>
    </div>`;

  associateLabels($app);
  $app.querySelectorAll('form.review-row').forEach(form => {
    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      const f = findings[Number(form.dataset.idx)];
      if (!f) return;
      const fd = new FormData(form);
      const btn = form.querySelector('button[type=submit]');
      btn.disabled = true;
      try {
        await api(`/api/review/${encodeURIComponent(token)}/review`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            finding_text: f.text,
            level: f.level || 'info',
            doc_key: f.doc_key || '',
            decision: fd.get('decision'),
            note: fd.get('note') || '',
            reviewer: fd.get('reviewer') || '',
          }),
        });
        toast(t('reviewSavedToast'));
        await viewReview(token);
      } catch (err) {
        toast(BX.msg(err.message), true);
        btn.disabled = false;
      }
    });
  });
}

/* ---------------- Factory uploader (magic link) ---------------- */
async function viewUpload(token) {
  const seq = window.__bxNavSeq || 0;
  const d = await api(`/api/upload/${token}`);
  const done = d.docs.filter(x => x.received).length;
  if (seq !== (window.__bxNavSeq || 0)) return;
  $app.innerHTML = `
    <div class="upload-shell">
      <div class="eyebrow">${esc(t('uploadEyebrow'))}</div>
      <h1>${esc(d.ref)}</h1>
      <p class="sub">${esc(d.product)} · ${esc(d.supplier || 'supplier')} → ${esc(d.buyer)}</p>
      <div class="card">
        <div class="row-between" style="margin-bottom:6px">
          <h2 style="margin:0">${esc(t('uploadTitle'))}</h2>
          <span class="badge ${done === d.docs.length ? 'green' : 'amber'}">${esc(t('uploadDone', { done, total: d.docs.length }))}</span>
        </div>
        <p class="muted small">${esc(t('uploadHint'))}</p>
        <div id="upload-docs">${docsHtml(d, true)}</div>
      </div>
      <p class="hint" style="margin-top:14px">${esc(t('uploadFooter', { hs: d.hs_code, dest: d.destination || '-' }))}</p>
    </div>`;
  associateLabels($app);
  bindUploads($app, key => `/api/upload/${token}/${key}`, () => viewUpload(token));
}