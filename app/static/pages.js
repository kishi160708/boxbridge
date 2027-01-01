/* Boxbridge public, account, search, partner & notification pages (vanilla JS, no build step). */
(function () {
  const e = (v) => String(v ?? '').replace(/[&<>"']/g, c => (
    { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]
  ));
  const app = () => document.getElementById('app');
  const api = (path, opts) => window.BXApi.request(path, opts);
  const sendJson = (path, method, payload) => api(path, { method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload || {}) });
  const t = (k, v) => window.BX.t(k, v);
  const ui = () => PAGES_UI[window.BX.lang] || PAGES_UI.id;
  const content = () => PAGES_CONTENT[window.BX.lang] || PAGES_CONTENT.id;
  const toast = (msg, err) => { if (typeof window.toast === 'function') window.toast(msg, err); };
  const refresh = () => { if (typeof window.router === 'function') window.router(); };
  const fmtDate = (iso) => {
    if (!iso) return '';
    const d = new Date(iso);
    if (isNaN(d.getTime())) return iso;
    return d.toLocaleString(window.BX.lang === 'zh' ? 'zh-CN' : window.BX.lang === 'en' ? 'en-US' : 'id-ID',
      { day: '2-digit', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' });
  };
  const doc = (key) => {
    const c = content()[key];
    return new Promise((resolve) => {
      setTimeout(() => {
        const blocks = (c.blocks || []).map(b => `
          <section class="public-block">
            <h2>${e(b.h)}</h2>
            ${b.p ? `<p>${e(b.p)}</p>` : ''}
            ${b.ul ? `<ul>${b.ul.map(x => `<li>${e(x)}</li>`).join('')}</ul>` : ''}
          </section>`).join('');
        app().innerHTML = `
          <article class="public-page">
            <div class="eyebrow">${e(c.eyebrow)}</div>
            <h1>${e(c.title)}</h1>
            <p class="sub public-lead">${e(c.lead)}</p>
            ${blocks}
            <div class="public-cta">
              <a class="btn" href="#/login">${e(ui().ctaLogin)}</a>
              <a class="btn ghost" href="#/about">${e(ui().ctaAbout)}</a>
            </div>
          </article>`;
        resolve(true);
      }, 0);
    });
  };

  const PUBLIC = ['about', 'help', 'privacy', 'terms', 'contact', 'track'];

  async function handlePublic(hash) {
    const path = (hash || '').split('?')[0];
    if (path === '#/track') {
      if (typeof window.setNav === 'function') window.setNav('track');
      return viewTrack(hash);
    }
    const m = path.match(/^#\/(about|help|privacy|terms|contact)$/);
    if (!m) return false;
    if (typeof window.setNav === 'function') window.setNav(m[1] === 'help' ? 'help' : 'public');
    await doc(m[1]);
    return true;
  }

  function notFound() {
    app().innerHTML = `<div class="card notfound">
      <div class="eyebrow">404</div>
      <h1>${e(ui().notFoundTitle)}</h1>
      <p class="sub">${e(ui().notFoundSub)}</p>
      <a class="btn" href="#/">${e(ui().backHome)}</a>
    </div>`;
    return true;
  }

  /* ---------------- Profile ---------------- */
  async function viewProfile() {
    const data = await api('/api/profile');
    const p = data.profile;
    const u = ui();
    app().innerHTML = `
      <div class="eyebrow">${e(u.profileEyebrow)}</div>
      <h1>${e(u.profileTitle)}</h1>
      <p class="sub">${e(u.profileSub)}</p>
      <div class="grid grid-2">
        <div class="card">
          <h2>${e(u.prefsTitle)}</h2>
          <form id="profile-form" class="form-grid">
            <div class="field"><label for="pf-name">${e(u.displayName)}</label><input id="pf-name" name="display_name" maxlength="120" value="${e(p.display_name || '')}" /></div>
            <div class="field"><label for="pf-email">${e(u.email)}</label><input id="pf-email" name="email" type="email" maxlength="200" value="${e(p.email || '')}" /></div>
            <div class="field"><label for="pf-company">${e(u.company)}</label><input id="pf-company" name="company" maxlength="160" value="${e(p.company || '')}" /></div>
            <div class="field"><label for="pf-title">${e(u.jobTitle)}</label><input id="pf-title" name="job_title" maxlength="120" value="${e(p.job_title || '')}" /></div>
            <div class="field"><label for="pf-tz">${e(u.timezone)}</label><input id="pf-tz" name="timezone" maxlength="64" value="${e(p.timezone || 'Asia/Jakarta')}" placeholder="Asia/Jakarta" /></div>
            <div class="field"><label for="pf-lang">${e(u.language)}</label>
              <select id="pf-lang" name="language">
                <option value="id"${p.language === 'id' ? ' selected' : ''}>Bahasa Indonesia</option>
                <option value="en"${p.language === 'en' ? ' selected' : ''}>English</option>
                <option value="zh"${p.language === 'zh' ? ' selected' : ''}>简体中文</option>
              </select>
            </div>
            <div class="field full"><button class="btn" type="submit">${e(u.save)}</button></div>
          </form>
        </div>
        <div class="card">
          <h2>${e(u.sessionTitle)}</h2>
          <dl class="kv">
            <dt>${e(u.actor)}</dt><dd class="mono">${e(data.actor)}</dd>
            <dt>${e(u.role)}</dt><dd><span class="badge green">${e(u['role_' + data.role] || data.role)}</span></dd>
            <dt>${e(u.org)}</dt><dd class="mono">${e(data.org_id)}</dd>
            <dt>${e(u.via)}</dt><dd>${e(data.via || '-')}</dd>
            <dt>${e(u.perms)}</dt><dd>${(data.permissions || []).map(x => `<span class="badge gray small">${e(u['perm_' + x] || x)}</span>`).join(' ')}</dd>
          </dl>
          <p class="hint">${e(u.profileHint)}</p>
          <div class="row-actions" style="margin-top:12px">
            <a class="btn ghost sm" href="#/team">${e(u.teamLink)}</a>
            <a class="btn ghost sm" href="#/notifications">${e(u.notifLink)}</a>
          </div>
        </div>
      </div>`;
    associateLabels(app());
    document.getElementById('profile-form').addEventListener('submit', async (ev) => {
      ev.preventDefault();
      const fd = new FormData(ev.target);
      const payload = {};
      for (const k of ['display_name', 'email', 'company', 'job_title', 'timezone', 'language']) payload[k] = fd.get(k) || '';
      try {
        await sendJson('/api/profile', 'PUT', payload);
        toast(t('profileSaved'));
      } catch (err) { toast(window.BX.msg(err.message), true); }
    });
    return true;
  }

  /* ---------------- Team / roles ---------------- */
  async function viewTeam() {
    const data = await api('/api/roles');
    const u = ui();
    const rows = data.roles.map(r => `
      <tr>
        <td><strong>${e(u['role_' + r.role] || r.role)}</strong><div class="muted small mono">${e(r.role)}</div></td>
        <td>${r.permissions.map(p => `<span class="badge ${p === 'admin' || p === 'delete' ? 'amber' : 'gray'} small">${e(u['perm_' + p] || p)}</span>`).join(' ')}</td>
        <td>${r.role === data.current_role ? `<span class="badge green">${e(u.currentRole)}</span>` : '<span class="muted">-</span>'}</td>
      </tr>`).join('');
    app().innerHTML = `
      <div class="eyebrow">${e(u.teamEyebrow)}</div>
      <h1>${e(u.teamTitle)}</h1>
      <p class="sub">${e(u.teamSub)}</p>
      <div class="card">
        <h2>${e(u.rolesTitle)}</h2>
        <div class="table-wrap"><table>
          <thead><tr><th>${e(u.role)}</th><th>${e(u.perms)}</th><th>${e(u.status)}</th></tr></thead>
          <tbody>${rows}</tbody>
        </table></div>
      </div>
      <div class="card">
        <h2>${e(u.authTitle)}</h2>
        <p class="muted">${e(u.authNote)}</p>
        <p class="hint">${e(u.teamNote)}</p>
        <a class="btn ghost sm" href="#/profile">${e(u.profileLink)}</a>
      </div>`;
    associateLabels(app());
    return true;
  }

  /* ---------------- Global search ---------------- */
  function searchQuery(hash) {
    const i = hash.indexOf('?');
    if (i < 0) return '';
    const params = new URLSearchParams(hash.slice(i + 1));
    return (params.get('q') || '').trim();
  }

  async function viewSearch(hash) {
    const u = ui();
    const q = searchQuery(hash);
    let data = null;
    if (q) data = await api('/api/search?q=' + encodeURIComponent(q));
    let body = '';
    if (!q) {
      body = `<p class="muted">${e(u.searchNoQuery)}</p>`;
    } else if (data) {
      const ships = data.shipments || [];
      const partners = data.partners || [];
      const rules = data.rules || [];
      if (!ships.length && !partners.length && !rules.length) {
        body = `<div class="card"><p class="muted">${e(u.noResults)}</p></div>`;
      } else {
        const shipHtml = ships.length ? `
          <div class="card">
            <h2>${e(u.resultsShipments)} (${ships.length})</h2>
            <div class="table-wrap"><table>
              <thead><tr><th>Ref</th><th>${e(u.product)}</th><th>HS</th><th>${e(u.buyer)}</th></tr></thead>
              <tbody>${ships.map(s => `<tr data-href="#/shipment/${s.id}" tabindex="0" role="button">
                <td class="mono">${e(s.ref)}</td><td>${e(s.product)}</td><td class="mono">${e(s.hs_code)}</td><td>${e(s.buyer)}</td></tr>`).join('')}</tbody>
            </table></div>
          </div>` : '';
        const partnerHtml = partners.length ? `
          <div class="card">
            <h2>${e(u.resultsPartners)} (${partners.length})</h2>
            <ul class="plain-list">${partners.map(p => `<li><strong>${e(p.name)}</strong> <span class="muted small">(${e(p.kind)})</span> ${p.verified_status === 'verified' ? `<span class="badge green small">${e(u.verified)}</span>` : `<span class="badge gray small">${e(u.pending)}</span>`}</li>`).join('')}</ul>
          </div>` : '';
        const ruleHtml = rules.length ? `
          <div class="card">
            <h2>${e(u.resultsRules)} (${rules.length})</h2>
            <div class="table-wrap"><table>
              <thead><tr><th>HS</th><th>${e(u.product)}</th><th>${e(u.category)}</th><th>Permits</th></tr></thead>
              <tbody>${rules.map(r => `<tr><td class="mono">${e(r.hs_code)}</td><td>${e(r.description)}</td><td>${e(BX.categoryName(r.category))}</td><td>${(Array.isArray(r.permits) ? r.permits : []).map(x => `<span class="badge gray small">${e(x)}</span>`).join(' ')}</td></tr>`).join('')}</tbody>
            </table></div>
          </div>` : '';
        body = shipHtml + partnerHtml + ruleHtml;
      }
    }
    app().innerHTML = `
      <div class="eyebrow">${e(u.searchEyebrow)}</div>
      <h1>${e(u.searchTitle)}</h1>
      <p class="sub">${e(u.searchSub)}</p>
      <form id="search-form" class="search-bar" role="search">
        <label class="sr-only" for="search-q">${e(u.searchTitle)}</label>
        <input id="search-q" type="search" placeholder="${e(u.searchPlaceholder)}" value="${e(q)}" maxlength="100" />
        <button class="btn" type="submit">${e(u.searchBtn)}</button>
      </form>
      <div id="search-results">${body}</div>`;
    associateLabels(app());
    document.getElementById('search-form').addEventListener('submit', (ev) => {
      ev.preventDefault();
      const val = (document.getElementById('search-q').value || '').trim();
      location.hash = '#/search' + (val ? '?q=' + encodeURIComponent(val) : '');
    });
    app().querySelectorAll('tr[data-href]').forEach(row => {
      const go = () => { location.hash = row.dataset.href; };
      row.addEventListener('click', go);
      row.addEventListener('keydown', ev => { if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); go(); } });
    });
    return true;
  }

  /* ---------------- Notifications ---------------- */
  async function viewNotifications() {
    const u = ui();
    const data = await api('/api/notifications');
    const rows = (data.notifications || []).map(n => `
      <tr>
        <td class="small">${e(fmtDate(n.created_at))}</td>
        <td><span class="badge gray small">${e(n.kind || '-')}</span><div class="small">${e(n.subject || '')}</div><div class="muted small">${e(n.body || '')}</div></td>
        <td class="small">${e(n.recipient || '-')}</td>
        <td><span class="badge ${n.status === 'sent' ? 'green' : n.status === 'failed' ? 'red' : 'amber'}">${e(n.status || 'pending')}</span>${n.error ? `<div class="muted small">${e(n.error)}</div>` : ''}<div class="muted small">${e(u.attempts)}: ${e(n.attempts ?? 0)}</div></td>
        <td>${n.status !== 'sent' ? `<button class="btn ghost sm" type="button" data-retry="${n.id}">${e(u.retry)}</button>` : '<span class="muted small">-</span>'}</td>
      </tr>`).join('');
    app().innerHTML = `
      <div class="eyebrow">${e(u.notifEyebrow)}</div>
      <h1>${e(u.notifTitle)}</h1>
      <p class="sub">${e(u.notifSub)}</p>
      <div class="card">
        ${rows ? `<div class="table-wrap"><table>
          <thead><tr><th>${e(u.notifWhen)}</th><th>${e(u.notifSubject)}</th><th>${e(u.notifRecipient)}</th><th>Status</th><th>${e(u.notifActions)}</th></tr></thead>
          <tbody>${rows}</tbody>
        </table></div>` : `<p class="muted">${e(u.notifEmpty)}</p>`}
      </div>`;
    associateLabels(app());
    app().querySelectorAll('[data-retry]').forEach(btn => {
      btn.addEventListener('click', async () => {
        btn.disabled = true;
        try {
          await sendJson(`/api/notifications/${btn.dataset.retry}/retry`, 'POST', {});
          toast(u.retried);
          await viewNotifications();
        } catch (err) { toast(window.BX.msg(err.message), true); btn.disabled = false; }
      });
    });
    return true;
  }

  /* ---------------- Partners ---------------- */
  async function viewPartners() {
    const u = ui();
    const [data, dups] = await Promise.all([api('/api/partners'), api('/api/partners/duplicates')]);
    const partners = data.partners || [];
    const rows = partners.map(p => `
      <tr>
        <td><strong>${e(p.name)}</strong></td>
        <td><span class="badge gray small">${e(p.kind)}</span></td>
        <td>${p.verified_status === 'verified' ? `<span class="badge green">${e(u.verified)}</span>` : `<span class="badge amber">${e(u.pending)}</span>`}
          <div class="muted small">${p.verified_source ? e(p.verified_source) : ''} ${p.verified_at ? '· ' + e(fmtDate(p.verified_at)) : ''}</div></td>
        <td class="small">${e(fmtDate(p.created_at))}</td>
        <td>${p.verified_status === 'verified' ? '<span class="muted small">-</span>' : `
          <div class="inline-form">
            <label class="sr-only" for="vs-${p.id}">${e(u.verifySource)}</label>
            <input id="vs-${p.id}" data-source="${p.id}" placeholder="${e(u.verifySource)}" />
            <button class="btn sm" type="button" data-verify="${p.id}">${e(u.verifyBtn)}</button>
          </div>`}</td>
      </tr>`).join('');
    const dupHtml = (dups.duplicates || []).length
      ? `<div class="card"><h2>${e(u.duplicatesTitle)}</h2><p class="muted small">${e(u.duplicatesSub)}</p>
          <ul class="plain-list">${dups.duplicates.map(d => `<li><strong>${e(d.a.name)}</strong> ↔ <strong>${e(d.b.name)}</strong> <span class="muted small">(${e(u.score)} ${Math.round(d.score * 100)}%, ${e(u.notMerged)})</span></li>`).join('')}</ul></div>`
      : '';
    app().innerHTML = `
      <div class="eyebrow">${e(u.partnersEyebrow)}</div>
      <h1>${e(u.partnersTitle)}</h1>
      <p class="sub">${e(u.partnersSub)}</p>
      <div class="card">
        <h2>${e(u.addPartner)}</h2>
        <form id="partner-form" class="form-grid">
          <div class="field"><label for="p-kind">${e(u.partnerKind)}</label>
            <select id="p-kind" name="kind">
              <option value="supplier">supplier</option>
              <option value="importer">importer</option>
              <option value="broker">broker</option>
              <option value="partner">partner</option>
            </select>
          </div>
          <div class="field"><label for="p-name">${e(u.partnerName)}</label><input id="p-name" name="name" maxlength="200" required /></div>
          <div class="field full"><button class="btn" type="submit">${e(u.addBtn)}</button></div>
        </form>
      </div>
      <div class="card">
        <h2>${e(u.partnerList)} (${partners.length})</h2>
        ${rows ? `<div class="table-wrap"><table>
          <thead><tr><th>${e(u.partnerName)}</th><th>${e(u.partnerKind)}</th><th>${e(u.status)}</th><th>${e(u.notifWhen)}</th><th>${e(u.notifActions)}</th></tr></thead>
          <tbody>${rows}</tbody>
        </table></div>` : `<p class="muted">${e(u.partnerEmpty)}</p>`}
      </div>
      ${dupHtml}`;
    associateLabels(app());
    document.getElementById('partner-form').addEventListener('submit', async (ev) => {
      ev.preventDefault();
      const fd = new FormData(ev.target);
      try {
        await sendJson('/api/partners', 'POST', { kind: fd.get('kind'), name: fd.get('name') });
        toast(u.partnerAdded);
        await viewPartners();
      } catch (err) { toast(window.BX.msg(err.message), true); }
    });
    app().querySelectorAll('[data-verify]').forEach(btn => {
      btn.addEventListener('click', async () => {
        const id = btn.dataset.verify;
        const input = app().querySelector(`[data-source="${id}"]`);
        const source = (input && input.value || '').trim();
        if (!source) { toast(u.verifySource, true); if (input) input.focus(); return; }
        btn.disabled = true;
        try {
          await sendJson(`/api/partners/${id}/verify`, 'POST', { source });
          toast(u.verifiedToast);
          await viewPartners();
        } catch (err) { toast(window.BX.msg(err.message), true); btn.disabled = false; }
      });
    });
    return true;
  }


  /* ---------------- Public package tracker ---------------- */
  function trackRef(hash) {
    const i = (hash || '').indexOf('?');
    if (i < 0) return '';
    return (new URLSearchParams(hash.slice(i + 1)).get('ref') || '').trim();
  }

  function mapProject(lat, lon) {
    const x = ((lon - 95) / 45) * 800;
    const y = ((45 - lat) / 57) * 360;
    return [Math.max(34, Math.min(766, x)), Math.max(24, Math.min(336, y))];
  }

  function fallbackMapSvg(data, u) {
    const o = data.origin_coords || { lat: 22.54, lon: 114.06, label: 'Shenzhen, CN' };
    const d = data.destination_coords || { lat: -6.1, lon: 106.88, label: 'Tanjung Priok, ID' };
    const p0 = mapProject(o.lat, o.lon);
    const p1 = mapProject(d.lat, d.lon);
    const cx = (p0[0] + p1[0]) / 2 + (p1[1] - p0[1]) * 0.16;
    const cy = (p0[1] + p1[1]) / 2 - (p1[0] - p0[0]) * 0.10;
    const t = Math.max(0, Math.min(1, Number(data.progress || 0)));
    const px = (1 - t) * (1 - t) * p0[0] + 2 * (1 - t) * t * cx + t * t * p1[0];
    const py = (1 - t) * (1 - t) * p0[1] + 2 * (1 - t) * t * cy + t * t * p1[1];
    const poly = (pts) => pts.map(([lon, lat]) => mapProject(lat, lon).join(',')).join(' ');
    const land = [
      [[97, 22], [99, 29], [105, 36], [114, 41], [123, 41], [125, 33], [122, 25], [118, 22], [111, 21], [105, 19], [100, 20]],
      [[95, 5], [99, 2], [103, -2], [106, -6], [104, -6], [100, -2], [96, 2]],
      [[105, -6], [114, -7], [115, -9], [106, -8]],
      [[109, 2], [116, 5], [118, -1], [116, -4], [109, -3]],
      [[119, 1], [125, 1], [124, -5], [120, -5]],
      [[131, -1], [141, -3], [141, -9], [133, -8]],
      [[120, 18], [124, 18], [126, 11], [123, 6], [120, 12]],
    ].map(pts => `<polygon points="${poly(pts)}" fill="#11241d" stroke="#24483a" stroke-width="1"/>`).join('');
    const grid = [100, 110, 120, 130].map(lon => { const x = mapProject(0, lon)[0]; return `<line x1="${x}" y1="0" x2="${x}" y2="360" stroke="rgba(143,163,154,.12)" stroke-dasharray="4 6"/>`; }).join('')
      + [0, 10, 20, 30, 40].map(lat => { const y = mapProject(lat, 100)[1]; return `<line x1="0" y1="${y}" x2="800" y2="${y}" stroke="rgba(143,163,154,.12)" stroke-dasharray="4 6"/>`; }).join('');
    return `<svg viewBox="0 0 800 360" class="track-svg" role="img" aria-label="${e(u.trackMapAria)}">
      <rect width="800" height="360" fill="#0b1512"/>
      ${grid}${land}
      <path d="M ${p0[0]} ${p0[1]} Q ${cx} ${cy} ${p1[0]} ${p1[1]}" fill="none" stroke="rgba(34,197,94,.45)" stroke-width="3" stroke-dasharray="7 9" stroke-linecap="round"/>
      <path d="M ${p0[0]} ${p0[1]} Q ${cx} ${cy} ${p1[0]} ${p1[1]}" fill="none" stroke="#22c55e" stroke-width="4" stroke-linecap="round" pathLength="100" stroke-dasharray="${(t * 100).toFixed(1)} 100"/>
      <circle cx="${p0[0]}" cy="${p0[1]}" r="7" fill="#0ea5e9" stroke="#e8f0ec" stroke-width="2"/>
      <circle cx="${p1[0]}" cy="${p1[1]}" r="7" fill="#f59e0b" stroke="#e8f0ec" stroke-width="2"/>
      <circle cx="${px}" cy="${py}" r="10" fill="rgba(34,197,94,.22)"/>
      <circle cx="${px}" cy="${py}" r="5.5" fill="#22c55e" stroke="#04130a" stroke-width="2"/>
      <text x="${p0[0] + 12}" y="${p0[1] - 8}" fill="#e8f0ec" font-size="12" font-family="Segoe UI, sans-serif">${e(o.label)}</text>
      <text x="${p1[0] + 12}" y="${p1[1] - 8}" fill="#e8f0ec" font-size="12" font-family="Segoe UI, sans-serif">${e(d.label)}</text>
    </svg>`;
  }

  function trackTimeline(data, u) {
    const evs = data.tracking_events || [];
    if (evs.length) {
      return evs.map(ev => {
        let loc = '';
        try {
          const payload = JSON.parse(ev.payload_json || '{}');
          loc = payload.location || payload.port || payload.note || '';
        } catch (_) { /* ignore */ }
        return `<div class="track-event">
          <span class="track-event-dot"></span>
          <div>
            <div class="row-between"><strong>${e(ev.event_type)}</strong><span class="badge ${ev.verified ? 'green' : 'gray'} small">${e(ev.verified ? u.trackVerified : u.trackUnverified)}</span></div>
            <div class="muted small">${e(ev.provider)} ? ${e(ev.status || '')}${loc ? ' ? ' + e(loc) : ''} ? ${e(fmtDate(ev.occurred_at))}</div>
          </div>
        </div>`;
      }).join('');
    }
    const stages = data.stages || [];
    const cur = Number(data.stage || 0);
    return stages.map((s, i) => `<div class="track-event ${i < cur ? 'done' : i === cur ? 'current' : ''}">
      <span class="track-event-dot"></span><div><strong>${e(BX.stageName(s))}</strong> <span class="muted small">${i < cur ? '?' : i === cur ? '?' : ''}</span></div></div>`).join('');
  }

  function arcPoints(a, b, n) {
    const mid = [(a[0] + b[0]) / 2 + (b[1] - a[1]) * 0.14, (a[1] + b[1]) / 2 - (b[0] - a[0]) * 0.10];
    const pts = [];
    for (let i = 0; i <= n; i++) {
      const t = i / n;
      pts.push([
        (1 - t) * (1 - t) * a[0] + 2 * (1 - t) * t * mid[0] + t * t * b[0],
        (1 - t) * (1 - t) * a[1] + 2 * (1 - t) * t * mid[1] + t * t * b[1],
      ]);
    }
    return pts;
  }

  function loadLeaflet() {
    if (window.L) return Promise.resolve(true);
    return new Promise((resolve) => {
      const css = document.createElement('link');
      css.rel = 'stylesheet';
      css.href = 'https://unpkg.com/leaflet@1.9.4/dist/leaflet.css';
      document.head.appendChild(css);
      const sc = document.createElement('script');
      sc.src = 'https://unpkg.com/leaflet@1.9.4/dist/leaflet.js';
      sc.async = true;
      sc.onload = () => resolve(!!window.L);
      sc.onerror = () => resolve(false);
      document.head.appendChild(sc);
      setTimeout(() => resolve(!!window.L), 5000);
    });
  }

  async function activateLiveMap(data) {
    const el = document.getElementById('track-map');
    if (!el) return;
    const u = ui();
    const btn = document.getElementById('track-live-map');
    if (btn) { btn.disabled = true; btn.textContent = u.trackLiveLoading; }
    const ok = await loadLeaflet();
    if (!ok || !window.L || !document.body.contains(el)) {
      if (btn) { btn.disabled = false; btn.textContent = u.trackLiveMap; }
      toast(u.trackLiveFail, true);
      return;
    }
    el.innerHTML = '';
    const o = data.origin_coords || { lat: 22.54, lon: 114.06, label: 'Shenzhen, CN' };
    const d = data.destination_coords || { lat: -6.1, lon: 106.88, label: 'Tanjung Priok, ID' };
    const map = window.L.map(el, { scrollWheelZoom: false });
    window.L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 10, attribution: '&copy; OpenStreetMap contributors',
    }).addTo(map);
    const pts = arcPoints([o.lat, o.lon], [d.lat, d.lon], 40);
    window.L.polyline(pts, { color: '#22c55e', weight: 3, opacity: 0.45, dashArray: '6 8' }).addTo(map);
    const idx = Math.max(1, Math.min(pts.length - 1, Math.round((pts.length - 1) * Number(data.progress || 0))));
    window.L.polyline(pts.slice(0, idx + 1), { color: '#22c55e', weight: 4 }).addTo(map);
    window.L.circleMarker([o.lat, o.lon], { radius: 7, color: '#e8f0ec', weight: 2, fillColor: '#0ea5e9', fillOpacity: 1 }).addTo(map).bindPopup(e(o.label));
    window.L.circleMarker([d.lat, d.lon], { radius: 7, color: '#e8f0ec', weight: 2, fillColor: '#f59e0b', fillOpacity: 1 }).addTo(map).bindPopup(e(d.label));
    window.L.circleMarker(pts[idx], { radius: 8, color: '#04130a', weight: 2, fillColor: '#22c55e', fillOpacity: 1 }).addTo(map).bindPopup(data.ref);
    map.fitBounds(window.L.latLngBounds([[o.lat, o.lon], [d.lat, d.lon]]), { padding: [40, 40] });
    setTimeout(() => map.invalidateSize(), 120);
    if (btn) btn.style.display = 'none';
  }

  function trackResultHtml(data, u) {
    const pct = Math.round((data.progress || 0) * 100);
    const o = data.origin_coords || { label: data.origin || '-' };
    const d = data.destination_coords || { label: data.destination || '-' };
    return `<div class="grid grid-2" style="margin-top:18px">
      <div class="card track-map-card">
        <div class="row-between">
          <h2>${e(u.trackRoute)}</h2>
          <span class="badge ${data.stage >= 5 ? 'green' : data.stage >= 3 ? 'amber' : 'gray'}">${e(BX.stageName(data.stage_name))}</span>
        </div>
        <div id="track-map" class="track-map" role="img" aria-label="${e(u.trackMapAria)}">${fallbackMapSvg(data, u)}</div>
        <div class="track-legend">
          <span><i class="dot origin"></i>${e(u.trackOrigin)}: <b>${e(data.origin || o.label)}</b></span>
          <span><i class="dot current"></i>${e(u.trackProgress)} ${pct}%</span>
          <span><i class="dot dest"></i>${e(u.trackDestination)}: <b>${e(data.destination || d.label)}</b></span>
        </div>
        <button class="btn ghost sm" type="button" id="track-live-map" style="margin-top:10px">${e(u.trackLiveMap)}</button>
      </div>
      <div class="card">
        <h2>${e(u.trackSummary)}</h2>
        <dl class="kv">
          <dt>${e(u.trackRef)}</dt><dd class="mono">${e(data.ref)}</dd>
          <dt>${e(u.status)}</dt><dd><span class="badge ${data.stage >= 5 ? 'green' : data.stage >= 3 ? 'amber' : 'gray'}">${e(BX.stageName(data.stage_name))}</span></dd>
          <dt>${e(u.trackProgress)}</dt><dd><div class="bar" style="max-width:220px"><i style="width:${pct}%"></i></div><span class="small muted">${pct}%</span></dd>
          <dt>${e(u.trackUpdated)}</dt><dd class="small">${e(fmtDate(data.updated_at))}</dd>
        </dl>
        <h2 style="margin-top:18px">${e(u.trackEvents)}</h2>
        <div class="track-timeline">${trackTimeline(data, u)}</div>
      </div>
    </div>`;
  }

  async function viewTrack(hash) {
    const u = ui();
    const ref = trackRef(hash);
    let data = null;
    let err = '';
    if (ref) {
      try { data = await api('/api/track?ref=' + encodeURIComponent(ref)); }
      catch (ex) { err = (window.BX && window.BX.msg) ? window.BX.msg(ex.message) : ex.message; }
    }
    app().innerHTML = `
      <section class="track-page">
        <div class="track-head">
          <div>
            <div class="eyebrow">${e(u.trackEyebrow)}</div>
            <h1>${e(u.trackTitle)}</h1>
            <p class="sub">${e(u.trackSub)}</p>
          </div>
          <form id="track-form" class="track-search" role="search">
            <label class="sr-only" for="track-ref">${e(u.trackLabel)}</label>
            <input id="track-ref" name="ref" placeholder="${e(u.trackPlaceholder)}" value="${e(ref)}" maxlength="60" autocomplete="off" />
            <button class="btn" type="submit">${e(u.trackBtn)}</button>
          </form>
        </div>
        ${err ? `<div class="card track-error" role="alert"><h2>${e(u.trackNotFound)}</h2><p class="muted">${e(err)}</p></div>` : ''}
        ${!ref && !err ? `<div class="card track-empty"><h2>${e(u.trackEmptyTitle)}</h2><p class="muted">${e(u.trackEmpty)}</p><p class="hint">${e(u.trackExample)}</p></div>` : ''}
        ${data ? trackResultHtml(data, u) : ''}
      </section>`;
    const form = document.getElementById('track-form');
    if (form) form.addEventListener('submit', (ev) => {
      ev.preventDefault();
      const val = (document.getElementById('track-ref').value || '').trim();
      location.hash = '#/track' + (val ? '?ref=' + encodeURIComponent(val) : '');
    });
    const live = document.getElementById('track-live-map');
    if (live && data) live.addEventListener('click', () => activateLiveMap(data));
    return true;
  }

  /* ---------------- HS rules catalog ---------------- */
  async function viewRules() {
    const u = ui();
    const meta = await api('/api/meta');
    const rules = meta.rules || [];
    const rows = rules.map(r => {
      const docs = (r.docs || []).map(d => `<span class="badge gray small">${e(d.label)}</span>`).join(' ');
      const permits = (r.permits || []).map(p => `<span class="badge green small">${e(p)}</span>`).join(' ');
      const status = r.verification_status === 'broker-verified'
        ? `<span class="badge green">${e(u.ruleVerified)}</span>`
        : `<span class="badge amber">${e(u.ruleUnverified)}</span>`;
      const hay = [r.hs_code, r.description, r.category, (r.permits || []).join(' '), r.notes || ''].join(' ').toLowerCase();
      return `<tr data-rule-row data-search="${e(hay)}">
        <td class="mono">${e(r.hs_code)}<div class="muted small">v${e(r.version || 1)}</div></td>
        <td><strong>${e(r.description)}</strong><div class="muted small">${e(r.notes || '')}</div></td>
        <td>${e(BX.categoryName(r.category))}</td>
        <td>${permits || '<span class="muted">-</span>'}</td>
        <td class="small">${docs || '-'}</td>
        <td>${status}<div class="muted small">${e(r.verified_by || '')}</div></td>
      </tr>`;
    }).join('');
    app().innerHTML = `
      <div class="eyebrow">${e(u.rulesEyebrow)}</div>
      <h1>${e(u.rulesTitle)}</h1>
      <p class="sub">${e(u.rulesSub)}</p>
      <div class="card">
        <div class="row-between" style="margin-bottom:10px">
          <div class="search-bar" style="flex:1;margin:0">
            <label class="sr-only" for="rules-search">${e(u.rulesSearch)}</label>
            <input id="rules-search" type="search" placeholder="${e(u.rulesSearch)}" />
          </div>
          <span class="muted small" id="rules-count">${e(u.rulesCount.replace('{n}', String(rules.length)))}</span>
        </div>
        <div class="table-wrap"><table>
          <thead><tr><th>HS Code</th><th>${e(u.rulesDesc)}</th><th>${e(u.category)}</th><th>Permit</th><th>${e(u.rulesDocs)}</th><th>${e(u.status)}</th></tr></thead>
          <tbody id="rules-tbody">${rows}</tbody>
        </table></div>
        <p class="hint" style="margin-top:12px">${e(u.rulesHint)}</p>
      </div>`;
    const input = document.getElementById('rules-search');
    if (input) input.addEventListener('input', () => {
      const q = input.value.trim().toLowerCase();
      let n = 0;
      app().querySelectorAll('[data-rule-row]').forEach(tr => {
        const show = !q || (tr.dataset.search || '').includes(q);
        tr.style.display = show ? '' : 'none';
        if (show) n++;
      });
      const cnt = document.getElementById('rules-count');
      if (cnt) cnt.textContent = u.rulesCount.replace('{n}', String(n));
    });
    return true;
  }

  async function handleAuthed(hash) {
    const path = (hash || '').split('?')[0];
    if (path === '#/profile') { if (typeof window.setNav === 'function') window.setNav('profile'); return viewProfile(); }
    if (path === '#/team') { if (typeof window.setNav === 'function') window.setNav('profile'); return viewTeam(); }
    if (path === '#/search') { if (typeof window.setNav === 'function') window.setNav('search'); return viewSearch(hash); }
    if (path === '#/notifications') { if (typeof window.setNav === 'function') window.setNav('notifications'); return viewNotifications(); }
    if (path === '#/partners') { if (typeof window.setNav === 'function') window.setNav('partners'); return viewPartners(); }
    if (path === '#/rules') { if (typeof window.setNav === 'function') window.setNav('rules'); return viewRules(); }
    return false;
  }

  const PAGES_UI = {
    id: {
      ctaLogin: 'Masuk ke Dashboard', ctaAbout: 'Tentang Boxbridge',
      trackEyebrow: 'Pelacakan Publik', trackTitle: 'Lacak Paket', trackSub: 'Masukkan nomor referensi shipment untuk melihat posisi rute, status clearance, dan riwayat perjalanan paket.',
      trackLabel: 'Nomor referensi', trackPlaceholder: 'Contoh: BX-12345-ID', trackBtn: 'Lacak', trackEmptyTitle: 'Mulai lacak paket',
      trackEmpty: 'Nomor referensi bisa ditemukan di dashboard shipment, laporan, atau tautan dari supplier.', trackExample: 'Format umum: BX-12345-ID',
      trackNotFound: 'Data tidak ditemukan', trackRoute: 'Peta Rute', trackOrigin: 'Asal', trackDestination: 'Tujuan', trackProgress: 'Progres perjalanan',
      trackSummary: 'Ringkasan Paket', trackRef: 'Nomor referensi', trackUpdated: 'Terakhir diperbarui', trackEvents: 'Riwayat perjalanan',
      trackVerified: 'Terverifikasi', trackUnverified: 'Belum diverifikasi', trackLiveMap: 'Muat peta interaktif (OpenStreetMap)',
      trackLiveLoading: 'Memuat peta...', trackLiveFail: 'Peta interaktif gagal dimuat; menampilkan peta ringkas.', trackMapAria: 'Peta rute pengiriman dari asal ke tujuan',
      rulesEyebrow: 'Basis Aturan', rulesTitle: 'Katalog Aturan Impor', rulesSub: 'Daftar aturan HS, izin yang dibutuhkan, dokumen wajib, dan status verifikasi broker.',
      rulesSearch: 'Cari HS code, kategori, izin, atau catatan', rulesCount: '{n} aturan', rulesDesc: 'Deskripsi & catatan', rulesDocs: 'Dokumen wajib',
      rulesHint: 'Aturan awal adalah referensi, bukan keputusan resmi. Verifikasi ke broker/PPJK berlisensi sebelum dispatch.', ruleVerified: 'Terverifikasi broker', ruleUnverified: 'Belum diverifikasi',

      notFoundTitle: 'Halaman tidak ditemukan', notFoundSub: 'Tautan mungkin salah ketik atau halaman sudah dipindahkan.', backHome: 'Kembali ke beranda',
      profileEyebrow: 'Akun', profileTitle: 'Profil & Preferensi', profileSub: 'Atur identitas tampilan dan preferensi kerja Anda. Peran dan izin diatur oleh administrator organisasi.',
      sessionTitle: 'Sesi & Akses', actor: 'Aktor', role: 'Peran', org: 'Organisasi', via: 'Metode', perms: 'Izin',
      prefsTitle: 'Data Profil', displayName: 'Nama tampilan', email: 'Email', company: 'Perusahaan', jobTitle: 'Jabatan', timezone: 'Zona waktu', language: 'Bahasa', save: 'Simpan Profil',
      profileHint: 'Profil disimpan per organisasi dan aktor, serta dicatat di audit log.', teamLink: 'Peran & Akses', notifLink: 'Notifikasi',
      teamEyebrow: 'Akses', teamTitle: 'Peran & Izin', teamSub: 'Matriks hak akses bawaan Boxbridge. Token peran diatur lewat environment server oleh administrator.',
      rolesTitle: 'Matriks Peran', currentRole: 'Peran Anda', status: 'Status', authTitle: 'Cara Autentikasi', authNote: 'Pengguna masuk dengan token peran yang diberikan administrator. Sesi disimpan di cookie HttpOnly bertanda tangan HMAC dan permintaan perubahan wajib membawa CSRF token.', teamNote: 'Tidak ada pengelolaan pengguna dari UI pada versi ini; perubahan token/rotasi dilakukan di konfigurasi server dan dicatat di audit log.', profileLink: 'Buka Profil',
      role_system_admin: 'System Admin', role_ops_operator: 'Ops Operator', role_compliance_reviewer: 'Compliance Reviewer', role_broker_reviewer: 'Broker Reviewer', role_read_only: 'Read Only',
      perm_read: 'Baca', perm_write: 'Tulis', perm_advance: 'Majukan tahap', perm_review: 'Review', perm_delete: 'Hapus', perm_admin: 'Admin',
      searchEyebrow: 'Pencarian', searchTitle: 'Pencarian Global', searchSub: 'Cari shipment, partner, dan aturan HS berdasarkan referensi, nama, produk, atau kode HS.', searchPlaceholder: 'Contoh: INV, serum, 3304, PT Ekspor', searchBtn: 'Cari', searchNoQuery: 'Masukkan kata kunci untuk mulai mencari.', noResults: 'Tidak ada hasil yang cocok.', resultsShipments: 'Shipment', resultsPartners: 'Partner', resultsRules: 'Aturan HS', product: 'Produk', buyer: 'Buyer', category: 'Kategori',
      notifEyebrow: 'Outbox', notifTitle: 'Notifikasi', notifSub: 'Antrean notifikasi tenggat dan pengingat. Notifikasi gagal dapat dikirim ulang ke outbox.', notifEmpty: 'Belum ada notifikasi.', notifWhen: 'Waktu', notifSubject: 'Notifikasi', notifRecipient: 'Tujuan', notifActions: 'Aksi', attempts: 'Percobaan', retry: 'Kirim ulang', retried: 'Notifikasi dimasukkan kembali ke antrean',
      partnersEyebrow: 'Master Data', partnersTitle: 'Partner', partnersSub: 'Kelola master supplier, importer, broker, dan partner. Verifikasi partner membutuhkan sumber bukti.', addPartner: 'Tambah Partner', partnerKind: 'Jenis', partnerName: 'Nama', addBtn: 'Simpan Partner', partnerList: 'Daftar Partner', partnerEmpty: 'Belum ada partner.', status: 'Status', verified: 'Terverifikasi', pending: 'Belum terverifikasi', verifySource: 'Sumber verifikasi', verifyBtn: 'Verifikasi', verifiedToast: 'Partner terverifikasi', partnerAdded: 'Partner ditambahkan', duplicatesTitle: 'Kandidat Duplikat', duplicatesSub: 'Kemiripan nama di atas 60%; tidak digabung otomatis.', score: 'skor', notMerged: 'tidak digabung',
    },
    en: {
      ctaLogin: 'Sign in to Dashboard', ctaAbout: 'About Boxbridge',
      trackEyebrow: 'Public Tracking', trackTitle: 'Track Package', trackSub: 'Enter a shipment reference number to see route position, clearance status, and journey history.',
      trackLabel: 'Reference number', trackPlaceholder: 'e.g. BX-12345-ID', trackBtn: 'Track', trackEmptyTitle: 'Start tracking a package',
      trackEmpty: 'Reference numbers appear on the shipment dashboard, report, or supplier link.', trackExample: 'Typical format: BX-12345-ID',
      trackNotFound: 'No data found', trackRoute: 'Route Map', trackOrigin: 'Origin', trackDestination: 'Destination', trackProgress: 'Journey progress',
      trackSummary: 'Package Summary', trackRef: 'Reference number', trackUpdated: 'Last updated', trackEvents: 'Journey history',
      trackVerified: 'Verified', trackUnverified: 'Unverified', trackLiveMap: 'Load interactive map (OpenStreetMap)',
      trackLiveLoading: 'Loading map...', trackLiveFail: 'Interactive map failed to load; showing compact map.', trackMapAria: 'Shipment route map from origin to destination',
      rulesEyebrow: 'Rule Base', rulesTitle: 'Import Rules Catalog', rulesSub: 'HS rules, required permits, mandatory documents, and broker verification status.',
      rulesSearch: 'Search HS code, category, permit, or notes', rulesCount: '{n} rules', rulesDesc: 'Description & notes', rulesDocs: 'Required documents',
      rulesHint: 'Initial rules are references, not official decisions. Verify with a licensed broker before dispatch.', ruleVerified: 'Broker verified', ruleUnverified: 'Unverified',

      notFoundTitle: 'Page not found', notFoundSub: 'The link may be mistyped or the page has moved.', backHome: 'Back to home',
      profileEyebrow: 'Account', profileTitle: 'Profile & Preferences', profileSub: 'Set your display identity and working preferences. Roles and permissions are managed by your organization administrator.',
      sessionTitle: 'Session & Access', actor: 'Actor', role: 'Role', org: 'Organization', via: 'Method', perms: 'Permissions',
      prefsTitle: 'Profile Details', displayName: 'Display name', email: 'Email', company: 'Company', jobTitle: 'Job title', timezone: 'Timezone', language: 'Language', save: 'Save Profile',
      profileHint: 'Profiles are stored per organization and actor, and recorded in the audit log.', teamLink: 'Roles & Access', notifLink: 'Notifications',
      teamEyebrow: 'Access', teamTitle: 'Roles & Permissions', teamSub: 'Boxbridge built-in permission matrix. Role tokens are configured through server environment variables by the administrator.',
      rolesTitle: 'Role Matrix', currentRole: 'Your role', status: 'Status', authTitle: 'How authentication works', authNote: 'Users sign in with a role token issued by an administrator. Sessions use HMAC-signed HttpOnly cookies and state-changing requests must include a CSRF token.', teamNote: 'User management is not exposed in this UI yet; token changes/rotation are done in server configuration and recorded in the audit log.', profileLink: 'Open Profile',
      role_system_admin: 'System Admin', role_ops_operator: 'Ops Operator', role_compliance_reviewer: 'Compliance Reviewer', role_broker_reviewer: 'Broker Reviewer', role_read_only: 'Read Only',
      perm_read: 'Read', perm_write: 'Write', perm_advance: 'Advance stage', perm_review: 'Review', perm_delete: 'Delete', perm_admin: 'Admin',
      searchEyebrow: 'Search', searchTitle: 'Global Search', searchSub: 'Search shipments, partners, and HS rules by reference, name, product, or HS code.', searchPlaceholder: 'e.g. INV, serum, 3304, PT Ekspor', searchBtn: 'Search', searchNoQuery: 'Enter a keyword to start searching.', noResults: 'No matching results.', resultsShipments: 'Shipments', resultsPartners: 'Partners', resultsRules: 'HS Rules', product: 'Product', buyer: 'Buyer', category: 'Category',
      notifEyebrow: 'Outbox', notifTitle: 'Notifications', notifSub: 'Deadline and reminder notification queue. Failed notifications can be re-queued to the outbox.', notifEmpty: 'No notifications yet.', notifWhen: 'Time', notifSubject: 'Notification', notifRecipient: 'Recipient', notifActions: 'Action', attempts: 'Attempts', retry: 'Retry', retried: 'Notification re-queued',
      partnersEyebrow: 'Master Data', partnersTitle: 'Partners', partnersSub: 'Manage supplier, importer, broker, and partner master data. Partner verification requires a source.', addPartner: 'Add Partner', partnerKind: 'Kind', partnerName: 'Name', addBtn: 'Save Partner', partnerList: 'Partner List', partnerEmpty: 'No partners yet.', status: 'Status', verified: 'Verified', pending: 'Unverified', verifySource: 'Verification source', verifyBtn: 'Verify', verifiedToast: 'Partner verified', partnerAdded: 'Partner added', duplicatesTitle: 'Duplicate Candidates', duplicatesSub: 'Name similarity above 60%; never merged automatically.', score: 'score', notMerged: 'not merged',
    },
    zh: {
      ctaLogin: '登录仪表盘', ctaAbout: '关于 Boxbridge',
      trackEyebrow: '????', trackTitle: '????', trackSub: '????????????????????????',
      trackLabel: '???', trackPlaceholder: '?? BX-12345-ID', trackBtn: '??', trackEmptyTitle: '??????',
      trackEmpty: '???????????????????????', trackExample: '?????BX-12345-ID',
      trackNotFound: '?????', trackRoute: '????', trackOrigin: '???', trackDestination: '???', trackProgress: '????',
      trackSummary: '????', trackRef: '???', trackUpdated: '????', trackEvents: '????',
      trackVerified: '???', trackUnverified: '???', trackLiveMap: '???????OpenStreetMap?',
      trackLiveLoading: '?????...', trackLiveFail: '????????????????', trackMapAria: '??????????????',
      rulesEyebrow: '???', rulesTitle: '??????', rulesSub: 'HS ??????????????????????',
      rulesSearch: '?? HS ????????????', rulesCount: '{n} ???', rulesDesc: '?????', rulesDocs: '????',
      rulesHint: '?????????????????????????????', ruleVerified: '??????', ruleUnverified: '???',

      notFoundTitle: '页面未找到', notFoundSub: '链接可能有误，或页面已移动。', backHome: '返回首页',
      profileEyebrow: '账户', profileTitle: '个人资料与偏好', profileSub: '设置显示身份和工作偏好。角色与权限由组织管理员配置。',
      sessionTitle: '会话与访问', actor: '操作者', role: '角色', org: '组织', via: '方式', perms: '权限',
      prefsTitle: '资料详情', displayName: '显示名称', email: '邮箱', company: '公司', jobTitle: '职位', timezone: '时区', language: '语言', save: '保存资料',
      profileHint: '资料按组织与操作者保存，并记录到审计日志。', teamLink: '角色与权限', notifLink: '通知',
      teamEyebrow: '访问控制', teamTitle: '角色与权限', teamSub: 'Boxbridge 内置权限矩阵。角色令牌由管理员通过服务器环境变量配置。',
      rolesTitle: '角色矩阵', currentRole: '您的角色', status: '状态', authTitle: '认证方式', authNote: '用户使用管理员分配的角色令牌登录。会话保存在 HMAC 签名的 HttpOnly Cookie 中，写操作必须携带 CSRF 令牌。', teamNote: '当前界面不提供用户管理；令牌变更/轮换在服务器配置中完成并写入审计日志。', profileLink: '打开个人资料',
      role_system_admin: '系统管理员', role_ops_operator: '运营人员', role_compliance_reviewer: '合规审核员', role_broker_reviewer: '报关审核员', role_read_only: '只读',
      perm_read: '读取', perm_write: '写入', perm_advance: '推进阶段', perm_review: '审核', perm_delete: '删除', perm_admin: '管理',
      searchEyebrow: '搜索', searchTitle: '全局搜索', searchSub: '按参考号、名称、产品或 HS 编码搜索货运、合作伙伴与 HS 规则。', searchPlaceholder: '例如 INV、serum、3304、PT Ekspor', searchBtn: '搜索', searchNoQuery: '输入关键词开始搜索。', noResults: '没有匹配结果。', resultsShipments: '货运', resultsPartners: '合作伙伴', resultsRules: 'HS 规则', product: '产品', buyer: '买家', category: '类别',
      notifEyebrow: '发件箱', notifTitle: '通知', notifSub: '期限与提醒通知队列。失败的通知可重新放回发件箱。', notifEmpty: '暂无通知。', notifWhen: '时间', notifSubject: '通知', notifRecipient: '接收人', notifActions: '操作', attempts: '尝试次数', retry: '重试', retried: '通知已重新入队',
      partnersEyebrow: '主数据', partnersTitle: '合作伙伴', partnersSub: '管理供应商、进口商、报关行和合作伙伴主数据。验证合作伙伴需要提供来源。', addPartner: '添加合作伙伴', partnerKind: '类型', partnerName: '名称', addBtn: '保存合作伙伴', partnerList: '合作伙伴列表', partnerEmpty: '暂无合作伙伴。', status: '状态', verified: '已验证', pending: '未验证', verifySource: '验证来源', verifyBtn: '验证', verifiedToast: '合作伙伴已验证', partnerAdded: '合作伙伴已添加', duplicatesTitle: '重复候选', duplicatesSub: '名称相似度超过 60%；不会自动合并。', score: '分数', notMerged: '未合并',
    },
  };

  const PAGES_CONTENT = {
    id: {
      about: {
        eyebrow: 'Tentang Boxbridge', title: 'Kepatuhan impor sebelum kargo berangkat', lead: 'Boxbridge membantu importir, broker, dan tim operasi memeriksa kelengkapan dokumen serta izin impor barang teregulasi dari Tiongkok ke Indonesia sebelum shipment meninggalkan pabrik.',
        blocks: [
          { h: 'Masalah yang diselesaikan', p: 'Kesalahan HS code, dokumen yang hilang, dan izin yang belum terbit sering baru diketahui setelah kargo tiba di pelabuhan. Akibatnya biaya demurrage, penundaan clearance, dan ketidakpastian bagi buyer.' },
          { h: 'Apa yang dilakukan Boxbridge', ul: ['Pre-check aturan HS dan permit berdasarkan kategori produk.', 'Upload dokumen lewat tautan aman tanpa perlu akun untuk pemasok.', 'Ekstraksi otomatis invoice, packing list, bill of lading, dan dokumen izin dengan OCR lokal.', 'Audit deterministik untuk selisih jumlah, nilai, konsignee, pelabuhan, dan berat.', 'Gerbang kesiapan bertahap dengan bukti, waiver, dan jejak audit.', 'Laporan siap cetak dan alur review broker.'] },
          { h: 'Prinsip keamanan', ul: ['Token tanpa hak akses permanen; penyimpanan database terenkripsi dan audit log hash-chain.', 'Validasi isi file berdasarkan signature, batas ukuran, dan sanitasi nama file.', 'Pemisahan data demo, pilot, dan produksi.', 'Peran dan izin granular: admin, operator, compliance reviewer, broker reviewer, read-only.'] },
          { h: 'Untuk siapa', p: 'Importir UKM, perusahaan trading, PPJK/broker, dan tim compliance yang mengimpor produk kosmetik, pangan olahan, alat kesehatan, elektronik, atau produk teregulasi lain.' },
        ],
      },
      help: {
        eyebrow: 'Pusat Bantuan', title: 'Cara memakai Boxbridge', lead: 'Panduan singkat alur kerja dan pertanyaan yang sering diajukan.',
        blocks: [
          { h: 'Alur 5 langkah', ul: ['Buat shipment: isi buyer, supplier, produk, HS code, jumlah, nilai, incoterm, dan rute.', 'Bagikan magic link ke pemasok untuk mengunggah dokumen.', 'Boxbridge mengekstrak data dokumen dan menjalankan audit selisih.', 'Selesaikan temuan, lengkapi dokumen, dan minta review broker bila diperlukan.', 'Majukan tahap setelah gerbang kesiapan lolos hingga status Released.'] },
          { h: 'Dokumen yang didukung', p: 'Invoice komersial, packing list, bill of lading/air waybill, certificate of origin, API/import declaration, serta dokumen izin seperti BPOM, Halal, Kemenkes, dan karantina. Format PDF, PNG, JPEG, WEBP, BMP, atau TIFF.' },
          { h: 'Pertanyaan umum', ul: ['Apakah data saya aman? Gunakan mode produksi dengan token peran dan kunci enkripsi; mode demo publik hanya untuk eksplorasi.', 'Mengapa HS code perlu diverifikasi? Aturan awal adalah referensi, bukan keputusan resmi; verifikasi broker diperlukan sebelum dispatch.', 'Bisakah reviewer eksternal melihat shipment? Ya, lewat tautan review khusus yang dapat dicabut.', 'Apakah ada dukungan tiga bahasa? Ya: Indonesia, English, dan 简体中文.'] },
          { h: 'Kontak & sumber', p: 'Laporkan masalah atau ajukan pertanyaan melalui halaman Kontak. Repositori dan changelog tersedia untuk tim teknis.' },
        ],
      },
      privacy: {
        eyebrow: 'Legal', title: 'Kebijakan Privasi', lead: 'Ringkasan bagaimana Boxbridge menangani data yang Anda masukkan.',
        blocks: [
          { h: 'Data yang dikumpulkan', ul: ['Data akun: peran, nama aktor, organisasi, email, dan preferensi profil.', 'Data shipment: referensi, pihak terkait, produk, HS code, nilai, dan dokumen yang diunggah.', 'Metadata teknis: alamat IP, log permintaan, dan audit log untuk keamanan.'] },
          { h: 'Tujuan penggunaan', p: 'Data digunakan untuk menjalankan pemeriksaan kepatuhan, menampilkan laporan, memproses review, dan menjaga keamanan layanan. Data tidak dijual kepada pihak ketiga.' },
          { h: 'Penyimpanan & retensi', p: 'Data disimpan di server aplikasi dan dapat dihapus sesuai kebijakan retensi organisasi. Mode demo publik dapat direset secara berkala dan tidak boleh berisi data pribadi atau rahasia.' },
          { h: 'Hak Anda', p: 'Anda dapat meminta ekspor atau penghapusan data shipment melalui administrator organisasi. Beberapa catatan audit dapat disimpan untuk kepatuhan hukum.' },
        ],
      },
      terms: {
        eyebrow: 'Legal', title: 'Ketentuan Layanan', lead: 'Ketentuan penggunaan aplikasi Boxbridge.',
        blocks: [
          { h: 'Sifat layanan', p: 'Boxbridge adalah alat bantu pemeriksaan dan pelacakan kepatuhan. Hasil pre-check, aturan HS, dan temuan audit bukan nasihat hukum atau keputusan resmi otoritas kepabeanan. Keputusan akhir tetap memerlukan verifikasi broker/PPJK berlisensi.' },
          { h: 'Penggunaan yang benar', ul: ['Jangan mengunggah dokumen palsu atau data yang tidak berhak Anda miliki.', 'Jangan mencoba mengakses shipment atau organisasi lain tanpa izin.', 'Mode demo publik hanya untuk eksplorasi; jangan memasukkan data rahasia.'] },
          { h: 'Ketersediaan', p: 'Layanan disediakan apa adanya. Fitur dapat berubah, dan pemeliharaan dapat menyebabkan gangguan sementara. Untuk penggunaan produksi, gunakan konfigurasi keamanan produksi yang disediakan.' },
          { h: 'Batasan tanggung jawab', p: 'Sepanjang diizinkan hukum, Boxbridge tidak bertanggung jawab atas kerugian tidak langsung akibat penggunaan hasil pemeriksaan tanpa verifikasi manusia.' },
        ],
      },
      contact: {
        eyebrow: 'Kontak', title: 'Hubungi tim Boxbridge', lead: 'Ada pertanyaan, bug, atau ingin mencoba pilot bersama broker Anda?',
        blocks: [
          { h: 'Kanal resmi', ul: ['Issues & diskusi: https://github.com/kishi160708/boxbridge/issues', 'Untuk pilot dan kerja sama, sampaikan detail perusahaan dan kebutuhan Anda melalui issue baru.'] },
          { h: 'Informasi yang membantu', p: 'Sertakan langkah reproduksi, peran yang dipakai, dan waktu kejadian untuk masalah teknis. Jangan pernah mengirim token login atau dokumen rahasia melalui issue publik.' },
        ],
      },
    },
    en: {
      about: {
        eyebrow: 'About Boxbridge', title: 'Import compliance before cargo leaves', lead: 'Boxbridge helps importers, brokers, and operations teams check document completeness and import permits for regulated goods from China to Indonesia before a shipment leaves the factory.',
        blocks: [
          { h: 'The problem', p: 'Wrong HS codes, missing documents, and pending permits are often discovered only after cargo arrives at the port, causing demurrage, clearance delays, and uncertainty for buyers.' },
          { h: 'What Boxbridge does', ul: ['HS rule and permit pre-check by product category.', 'Secure document upload links for suppliers without an account.', 'Local OCR extraction of invoices, packing lists, bills of lading, and permits.', 'Deterministic audit of quantity, value, consignee, port, and weight mismatches.', 'Evidence-gated stage readiness with waivers and an audit trail.', 'Printable reports and a broker review workflow.'] },
          { h: 'Security principles', ul: ['No permanent privileged links; encrypted storage at rest and a hash-chained audit log.', 'File validation by signature, size limits, and filename sanitisation.', 'Separation of demo, pilot, and production data.', 'Granular roles: admin, operator, compliance reviewer, broker reviewer, read-only.'] },
          { h: 'Who it is for', p: 'SME importers, trading companies, customs brokers, and compliance teams importing cosmetics, processed food, medical devices, electronics, and other regulated goods.' },
        ],
      },
      help: {
        eyebrow: 'Help Center', title: 'How to use Boxbridge', lead: 'A short guide to the workflow and frequently asked questions.',
        blocks: [
          { h: '5-step workflow', ul: ['Create a shipment: buyer, supplier, product, HS code, quantity, value, incoterm, and route.', 'Share the magic upload link with the supplier.', 'Boxbridge extracts document fields and runs mismatch audits.', 'Resolve findings, complete documents, and request broker review when needed.', 'Advance stages after readiness gates pass until Released.'] },
          { h: 'Supported documents', p: 'Commercial invoice, packing list, bill of lading/air waybill, certificate of origin, API/import declaration, and permits such as BPOM, Halal, Kemenkes, and quarantine. PDF, PNG, JPEG, WEBP, BMP, or TIFF.' },
          { h: 'FAQ', ul: ['Is my data safe? Use production mode with role tokens and encryption keys; the public demo mode is for exploration only.', 'Why verify HS codes? Initial rules are references, not official decisions; broker verification is required before dispatch.', 'Can external reviewers see a shipment? Yes, via a revocable review link.', 'Is the UI multilingual? Yes: Indonesian, English, and Simplified Chinese.'] },
          { h: 'Contact & resources', p: 'Report issues or ask questions via the Contact page. Repository and changelog are available for technical teams.' },
        ],
      },
      privacy: {
        eyebrow: 'Legal', title: 'Privacy Policy', lead: 'A summary of how Boxbridge handles the data you enter.',
        blocks: [
          { h: 'Data we collect', ul: ['Account data: role, actor name, organization, email, and profile preferences.', 'Shipment data: references, parties, product, HS code, values, and uploaded documents.', 'Technical metadata: IP addresses, request logs, and audit logs for security.'] },
          { h: 'How we use it', p: 'Data is used to run compliance checks, display reports, process reviews, and keep the service secure. We do not sell data to third parties.' },
          { h: 'Storage & retention', p: 'Data is stored on the application server and can be removed per organization retention policy. The public demo may be reset periodically and must not contain personal or confidential data.' },
          { h: 'Your rights', p: 'You can request export or deletion of shipment data through your organization administrator. Some audit records may be retained for legal compliance.' },
        ],
      },
      terms: {
        eyebrow: 'Legal', title: 'Terms of Service', lead: 'Terms for using the Boxbridge application.',
        blocks: [
          { h: 'Nature of the service', p: 'Boxbridge is a compliance pre-check and tracking aid. Pre-check results, HS rules, and audit findings are not legal advice or official customs decisions. Final decisions still require verification by a licensed broker.' },
          { h: 'Acceptable use', ul: ['Do not upload forged documents or data you are not entitled to use.', 'Do not attempt to access other shipments or organizations without authorization.', 'Public demo mode is for exploration only; do not enter confidential data.'] },
          { h: 'Availability', p: 'The service is provided as is. Features may change and maintenance may cause temporary interruptions. For production use, apply the provided production security configuration.' },
          { h: 'Limitation of liability', p: 'To the extent permitted by law, Boxbridge is not liable for indirect losses from relying on inspection results without human verification.' },
        ],
      },
      contact: {
        eyebrow: 'Contact', title: 'Contact the Boxbridge team', lead: 'Questions, bugs, or want to run a pilot with your broker?',
        blocks: [
          { h: 'Official channel', ul: ['Issues & discussions: https://github.com/kishi160708/boxbridge/issues', 'For pilots and partnerships, share your company and needs in a new issue.'] },
          { h: 'Helpful information', p: 'Include reproduction steps, the role used, and when it happened for technical issues. Never post login tokens or confidential documents in public issues.' },
        ],
      },
    },
    zh: {
      about: {
        eyebrow: '关于 Boxbridge', title: '货物出运前的进口合规检查', lead: 'Boxbridge 帮助进口商、报关行和运营团队在货物离开工厂前，检查从中国到印度尼西亚的受管制商品的单证完整性和进口许可证。',
        blocks: [
          { h: '解决的问题', p: '错误的 HS 编码、缺失的单证和尚未签发的许可证往往在货物到港后才被发现，造成滞箱费、清关延误和买家不确定性。' },
          { h: 'Boxbridge 的功能', ul: ['按产品类别进行 HS 规则和许可证预检。', '供应商无需账户即可通过安全链接上传单证。', '本地 OCR 提取发票、装箱单、提单和许可证字段。', '对数量、金额、收货人、港口和重量差异进行确定性审计。', '带证据、豁免和审计轨迹的分阶段放行闸门。', '可打印报告和报关审核流程。'] },
          { h: '安全原则', ul: ['不保留永久特权链接；静态加密存储和哈希链审计日志。', '按文件签名、大小限制和文件名清洗进行验证。', '隔离演示、试点和生产数据。', '细粒度角色：管理员、运营、合规审核员、报关审核员、只读。'] },
          { h: '适用对象', p: '中小进口商、贸易公司、报关行和合规团队，进口化妆品、加工食品、医疗器械、电子产品等受管制商品。' },
        ],
      },
      help: {
        eyebrow: '帮助中心', title: '如何使用 Boxbridge', lead: '工作流程简明指南和常见问题。',
        blocks: [
          { h: '五步流程', ul: ['创建货运：填写买家、供应商、产品、HS 编码、数量、金额、贸易术语和路线。', '把上传魔法链接分享给供应商。', 'Boxbridge 提取单证字段并执行差异审计。', '处理发现的问题、补齐单证，必要时请求报关审核。', '通过放行闸门后逐步推进阶段直至 Released。'] },
          { h: '支持的单证', p: '商业发票、装箱单、提单/空运单、原产地证、API/进口申报以及 BPOM、Halal、卫生部、检疫等许可证。支持 PDF、PNG、JPEG、WEBP、BMP 或 TIFF。' },
          { h: '常见问题', ul: ['数据安全吗？生产模式使用角色令牌和加密密钥；公开演示模式仅供体验。', '为什么需要验证 HS 编码？初始规则仅供参考，不是官方决定；发运前必须由报关行验证。', '外部审核员能查看货运吗？可以，使用可撤销的审核链接。', '支持多语言吗？支持印尼语、英语和简体中文。'] },
          { h: '联系与资源', p: '通过联系页面报告问题或提问。技术团队可查看仓库和更新日志。' },
        ],
      },
      privacy: {
        eyebrow: '法律', title: '隐私政策', lead: 'Boxbridge 如何处理您输入数据的概要。',
        blocks: [
          { h: '我们收集的数据', ul: ['账户数据：角色、操作者名称、组织、邮箱和个人偏好。', '货运数据：参考号、相关方、产品、HS 编码、金额和上传的单证。', '技术元数据：IP 地址、请求日志和安全审计日志。'] },
          { h: '使用目的', p: '数据用于执行合规检查、展示报告、处理审核和保障服务安全。我们不会向第三方出售数据。' },
          { h: '存储与保留', p: '数据存储在应用服务器上，可按组织保留策略删除。公开演示可能定期重置，请勿存放个人或机密数据。' },
          { h: '您的权利', p: '可通过组织管理员申请导出或删除货运数据。部分审计记录可能因法律合规而保留。' },
        ],
      },
      terms: {
        eyebrow: '法律', title: '服务条款', lead: '使用 Boxbridge 应用的条款。',
        blocks: [
          { h: '服务性质', p: 'Boxbridge 是合规预检和追踪辅助工具。预检结果、HS 规则和审计发现不构成法律意见或官方海关决定。最终决定仍需持牌报关行验证。' },
          { h: '合理使用', ul: ['不要上传伪造单证或您无权使用的数据。', '未经授权不要尝试访问其他货运或组织。', '公开演示模式仅供体验，请勿输入机密数据。'] },
          { h: '可用性', p: '服务按现状提供。功能可能变化，维护可能造成暂时中断。生产使用请采用提供的生产安全配置。' },
          { h: '责任限制', p: '在法律允许范围内，Boxbridge 不对依赖未经人工验证的检查结果造成的间接损失负责。' },
        ],
      },
      contact: {
        eyebrow: '联系', title: '联系 Boxbridge 团队', lead: '有问题、漏洞，或希望与报关行一起试点？',
        blocks: [
          { h: '官方渠道', ul: ['问题与讨论：https://github.com/kishi160708/boxbridge/issues', '试点与合作请在新建 issue 中说明公司和需求。'] },
          { h: '有用的信息', p: '技术问题请附复现步骤、使用的角色和发生时间。切勿在公开 issue 中发布登录令牌或机密文件。' },
        ],
      },
    },
  };

  window.BXPages = { handlePublic, handleAuthed, notFound };
})();
