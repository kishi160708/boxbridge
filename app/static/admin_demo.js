/* Boxbridge demo center + user management (loaded after pages.js, before app.js). */
(function () {
  const root = () => document.getElementById('app');
  const e = (v) => String(v ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const lang = () => (window.BX && window.BX.lang) || 'id';
  const fmtDate = (iso) => {
    if (!iso) return '-';
    const d = new Date(iso);
    if (isNaN(d.getTime())) return iso;
    return d.toLocaleString(lang() === 'zh' ? 'zh-CN' : lang() === 'en' ? 'en-US' : 'id-ID', { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' });
  };
  const S = {
    id: {
      navUsers: 'Pengguna', usersTitle: 'Pengguna & Peran', usersSub: 'Kelola akun pengguna, rotasi token sekali tampil, aktif/nonaktif, dan 2FA TOTP. Token peran environment tetap didukung.',
      currentRole: 'Peran Anda', perms: 'Izin', role: 'Peran', status: 'Status',
      notifWhen: 'Waktu', notifRecipient: 'Tujuan', notifSubject: 'Notifikasi',
      usersForbidden: 'Hanya system_admin yang dapat mengelola pengguna. Matriks peran tetap ditampilkan di bawah.',
      addUser: 'Tambah Pengguna', name: 'Nama', email: 'Email', role: 'Peran', addBtn: 'Buat Pengguna', created: 'Pengguna dibuat',
      userList: 'Daftar Pengguna', noUsers: 'Belum ada pengguna. Buat pengguna pertama atau gunakan token peran environment.', active: 'Aktif', inactive: 'Nonaktif',
      rotate: 'Rotasi token', enable2fa: 'Aktifkan 2FA', disable2fa: 'Matikan 2FA', enable: 'Aktifkan', disable: 'Nonaktifkan',
      tokenOnce: 'Token baru (tampil sekali — simpan sekarang)', secretOnce: 'Rahasia 2FA (tampil sekali)', copy: 'Copy', copied: 'Disalin',
      rotated: 'Token dirotasi', twofaOn: '2FA diaktifkan; masukkan rahasia ke aplikasi authenticator', twofaOff: '2FA dimatikan', statusOk: 'Status diubah',
      lastLogin: 'Login terakhir', actions: 'Aksi', twofa: '2FA', otpauthHint: 'Masukkan secret base32 ke authenticator atau gunakan URI otpauth.',
      teamEyebrow: 'Akses', teamTitle: 'Peran & Pengguna', teamSub: 'Matriks hak akses dan pengelolaan akun pengguna Boxbridge. Token peran environment server tetap didukung.',
      rolesTitle: 'Matriks Peran', currentRole: 'Peran Anda', authTitle: 'Cara Autentikasi',
      authNote: 'Pengguna dapat masuk dengan token peran dari environment server atau token akun pengguna yang dibuat di halaman ini. Sesi memakai cookie HttpOnly bertanda tangan HMAC, perubahan wajib CSRF token, dan 2FA TOTP didukung per akun.',
      loginLink: 'Buka Halaman Login', profileLink: 'Buka Profil',
      role_system_admin: 'System Admin', role_ops_operator: 'Ops Operator', role_compliance_reviewer: 'Compliance Reviewer', role_broker_reviewer: 'Broker Reviewer', role_read_only: 'Read Only',
      perm_read: 'Baca', perm_write: 'Tulis', perm_advance: 'Majukan tahap', perm_review: 'Review', perm_delete: 'Hapus', perm_admin: 'Admin',
      demoTitle: 'Pusat Demo & Simulasi', demoSub: 'Jelajahi seluruh alur Boxbridge dengan data simulasi: status demo, simulasi tahap/tracking/notifikasi, outbox, dan daftar celah yang masih butuh keputusan.',
      demoMode: 'Mode aplikasi', demoEnv: 'Environment', demoAuto: 'Auto-login', demoAutoYes: 'Ya (mode development tanpa token)', demoAutoNo: 'Tidak — login diwajibkan',
      demoStorage: 'Penyimpanan', ephemeral: 'Sementara (/tmp) — hilang saat redeploy', persistent: 'Persisten (path lokal/volume)', demoStorageHint: 'Render free tidak punya disk persisten; data demo kembali ke seed saat restart/redeploy.',
      counts: 'Data saat ini', countShip: 'Shipment', countDemo: 'Shipment demo', countTrack: 'Event tracking', countNotif: 'Notifikasi', countUsers: 'Pengguna', countRules: 'Aturan HS',
      simTitle: 'Simulasi Interaktif', simSub: 'Jalankan aksi terhadap shipment demo. Setiap aksi mencatat event/audit sehingga bisa dilihat di detail shipment dan tracker publik.',
      simShip: 'Pilih shipment', simAdvance: 'Majukan 1 tahap', simComplete: 'Sampai Released', simTrack: 'Tambah event tracking', simNotify: 'buat notifikasi demo',
      simDisabled: 'Simulasi nonaktif karena BOXBRIDGE_DEMO bukan 1 (mode produksi).', simDone: 'Aksi simulasi selesai', simRouting: 'Lihat tracker publik',
      gapTitle: 'Celah yang Masih Terbuka & Keputusan', gapGap: 'Celah', gapStatus: 'Status sekarang', gapNote: 'Penjelasan / keputusan lanjut',
      gapLogin: 'Login di deployment live', gapLoginStatus: 'Demo publik auto-login system_admin', gapLoginNote: 'Halaman login, akun pengguna, rotasi token, dan 2FA TOTP sudah ada. Untuk enforcement di Render: ganti env ke production, matikan demo, isi BOXBRIDGE_ROLE_TOKENS/SECRET_KEY/ENCRYPTION_KEY, dan siapkan data persisten.',
      gapPersist: 'Database persisten di Render free', gapPersistNote: 'Butuh keputusan biaya: Render persistent disk (plan berbayar) atau database eksternal (Postgres/Neon/Supabase). Tanpa itu /tmp selalu reset.',
      gapTrack: 'API kurir/GPS nyata', gapTrackNote: 'Tracker memakai event manual/demo + simulasi peta. Jalur integrasi nyata tersedia lewat webhook POST /api/tracking/webhook dengan secret; kredensial provider butuh keputusan/kontrak.',
      gapNotif: 'Email/WhatsApp nyata', gapNotifNote: 'Worker mendukung outbox file, SMTP email, dan WhatsApp Cloud API. Isi kredensial via env untuk mengaktifkan; default demo memakai outbox.',
      gapSeo: 'SEO routing hash', gapSeoNote: 'Halaman publik statis /about /help /privacy /terms /contact + /sitemap.xml ditambahkan untuk SEO; aplikasi utama SPA tetap hash-based. Migrasi ke path routing butuh keputusan arsitektur.',
      configured: 'Terkonfigurasi', notConfigured: 'Belum dikonfigurasi', channel: 'Kanal',
      outboxTitle: 'Antrean Notifikasi (Outbox)', outboxSub: 'Entri terbaru dari file outbox. Jalankan python -X utf8 app/notify_worker.py untuk memproses antrean di server.',
      outboxEmpty: 'Outbox masih kosong. Buat notifikasi lewat simulasi lalu jalankan worker.', outboxCount: '{n} entri', outboxFile: 'Lokasi file',
      guideTitle: 'Alur Menjelaskan Demo', guideSteps: [
        'Dashboard: tunjukkan KPI, tabel shipment, filter, dan tabel akurasi ekstraksi.',
        'Shipment Baru: buat contoh produk lalu lihat aturan izin, dokumen wajib, dan kondisi tambahan.',
        'Detail shipment: upload dokumen (atau pakai seed), lihat audit, override, komentar, klasifikasi, dan gerbang rilis.',
        'Pusat Demo ini: majukan tahap, tambah event tracking, buat notifikasi, lalu cek tracker publik dan outbox.',
        'Lacak Paket: masukkan referensi shipment untuk peta rute + timeline. Aturan: lihat katalog HS dan aturan kondisional. Peran & Pengguna: kelola akun dan 2FA.',
      ],
      demoNotEnabled: 'Mode demo tidak aktif.', autoRefresh: 'Data dimuat ulang',
    },
    en: {
      navUsers: 'Users', usersTitle: 'Users & Roles', usersSub: 'Manage user accounts, one-time token rotation, enable/disable, and TOTP 2FA. Environment role tokens remain supported.',
      currentRole: 'Your role', perms: 'Permissions', role: 'Role', status: 'Status',
      notifWhen: 'Time', notifRecipient: 'Recipient', notifSubject: 'Notification',
      usersForbidden: 'Only system_admin can manage users. The role matrix is still shown below.',
      addUser: 'Add User', name: 'Name', email: 'Email', role: 'Role', addBtn: 'Create User', created: 'User created',
      userList: 'User List', noUsers: 'No users yet. Create the first user or keep using environment role tokens.', active: 'Active', inactive: 'Disabled',
      rotate: 'Rotate token', enable2fa: 'Enable 2FA', disable2fa: 'Disable 2FA', enable: 'Enable', disable: 'Disable',
      tokenOnce: 'New token (shown once — save it now)', secretOnce: '2FA secret (shown once)', copy: 'Copy', copied: 'Copied',
      rotated: 'Token rotated', twofaOn: '2FA enabled; add the secret to your authenticator app', twofaOff: '2FA disabled', statusOk: 'Status updated',
      lastLogin: 'Last login', actions: 'Actions', twofa: '2FA', otpauthHint: 'Enter the base32 secret into your authenticator app or use the otpauth URI.',
      teamEyebrow: 'Access', teamTitle: 'Roles & Users', teamSub: 'Boxbridge permission matrix and user account management. Server environment role tokens remain supported.',
      rolesTitle: 'Role Matrix', currentRole: 'Your role', authTitle: 'How authentication works',
      authNote: 'Users can sign in with a server environment role token or an account token created on this page. Sessions use HMAC-signed HttpOnly cookies, state changes require CSRF tokens, and per-account TOTP 2FA is supported.',
      loginLink: 'Open Login Page', profileLink: 'Open Profile',
      role_system_admin: 'System Admin', role_ops_operator: 'Ops Operator', role_compliance_reviewer: 'Compliance Reviewer', role_broker_reviewer: 'Broker Reviewer', role_read_only: 'Read Only',
      perm_read: 'Read', perm_write: 'Write', perm_advance: 'Advance', perm_review: 'Review', perm_delete: 'Delete', perm_admin: 'Admin',
      demoTitle: 'Demo Center & Simulation', demoSub: 'Explore the full Boxbridge flow with simulated data: demo status, stage/tracking/notification simulation, outbox, and remaining gaps that need decisions.',
      demoMode: 'Application mode', demoEnv: 'Environment', demoAuto: 'Auto-login', demoAutoYes: 'Yes (development mode without tokens)', demoAutoNo: 'No — login required',
      demoStorage: 'Storage', ephemeral: 'Ephemeral (/tmp) — lost on redeploy', persistent: 'Persistent (local path/volume)', demoStorageHint: 'Render free has no persistent disk; demo data returns to seed on restart/redeploy.',
      counts: 'Current data', countShip: 'Shipments', countDemo: 'Demo shipments', countTrack: 'Tracking events', countNotif: 'Notifications', countUsers: 'Users', countRules: 'HS rules',
      simTitle: 'Interactive Simulation', simSub: 'Run actions on a demo shipment. Each action records an event/audit visible in shipment detail and the public tracker.',
      simShip: 'Select shipment', simAdvance: 'Advance 1 stage', simComplete: 'Complete to Released', simTrack: 'Add tracking event', simNotify: 'Create demo notification',
      simDisabled: 'Simulation is disabled because BOXBRIDGE_DEMO is not 1 (production mode).', simDone: 'Simulation action completed', simRouting: 'Open public tracker',
      gapTitle: 'Remaining Gaps & Decisions', gapGap: 'Gap', gapStatus: 'Current status', gapNote: 'Explanation / next decision',
      gapLogin: 'Login on live deployment', gapLoginStatus: 'Public demo auto-login system_admin', gapLoginNote: 'Login page, user accounts, token rotation, and TOTP 2FA exist. To enforce on Render: switch env to production, disable demo, set BOXBRIDGE_ROLE_TOKENS/SECRET_KEY/ENCRYPTION_KEY, and provide persistent data.',
      gapPersist: 'Persistent database on Render free', gapPersistNote: 'Requires a cost decision: Render persistent disk (paid plan) or external database (Postgres/Neon/Supabase). Otherwise /tmp always resets.',
      gapTrack: 'Real courier/GPS API', gapTrackNote: 'Tracker uses manual/demo events + simulated map. A real integration path exists via POST /api/tracking/webhook with a secret; provider credentials need a decision/contract.',
      gapNotif: 'Real email/WhatsApp', gapNotifNote: 'Worker supports file outbox, SMTP email, and WhatsApp Cloud API. Set credentials via env to enable; demo defaults to outbox.',
      gapSeo: 'Hash-routing SEO', gapSeoNote: 'Static public pages /about /help /privacy /terms /contact + /sitemap.xml were added for SEO; main app stays hash-routed SPA. Path-routing migration needs an architecture decision.',
      configured: 'Configured', notConfigured: 'Not configured', channel: 'Channel',
      outboxTitle: 'Notification Outbox', outboxSub: 'Latest entries from the outbox file. Run python -X utf8 app/notify_worker.py to process the queue on the server.',
      outboxEmpty: 'Outbox is empty. Create a notification via simulation then run the worker.', outboxCount: '{n} entries', outboxFile: 'File path',
      guideTitle: 'Suggested Demo Walkthrough', guideSteps: [
        'Dashboard: show KPIs, shipment table, filters, and extraction accuracy table.',
        'New Shipment: create a sample product and inspect permit rules, required docs, and conditional rules.',
        'Shipment detail: upload docs (or use seed), inspect audit, overrides, comments, classification, and release gate.',
        'This Demo Center: advance stage, add tracking events, create notifications, then check the public tracker and outbox.',
        'Track Package: enter a shipment reference for map + timeline. Rules: HS catalog and conditional rules. Roles & Users: manage accounts and 2FA.',
      ],
      demoNotEnabled: 'Demo mode is not enabled.', autoRefresh: 'Data reloaded',
    },
    zh: {
      navUsers: '用户', usersTitle: '用户与角色', usersSub: '管理用户账户、一次性令牌轮换、启用/停用和 TOTP 两步验证。仍支持环境变量角色令牌。',
      currentRole: '您的角色', perms: '权限', role: '角色', status: '状态',
      notifWhen: '时间', notifRecipient: '接收方', notifSubject: '通知',
      usersForbidden: '只有 system_admin 可以管理用户。下方仍显示角色矩阵。',
      addUser: '添加用户', name: '姓名', email: '邮箱', role: '角色', addBtn: '创建用户', created: '用户已创建',
      userList: '用户列表', noUsers: '暂无用户。创建第一个用户或继续使用环境角色令牌。', active: '启用', inactive: '停用',
      rotate: '轮换令牌', enable2fa: '启用 2FA', disable2fa: '停用 2FA', enable: '启用', disable: '停用',
      tokenOnce: '新令牌（仅显示一次，请立即保存）', secretOnce: '2FA 密钥（仅显示一次）', copy: '复制', copied: '已复制',
      rotated: '令牌已轮换', twofaOn: '已启用 2FA；请将密钥添加到验证器', twofaOff: '已停用 2FA', statusOk: '状态已更新',
      lastLogin: '最近登录', actions: '操作', twofa: '2FA', otpauthHint: '将 base32 密钥输入验证器，或使用 otpauth URI。',
      teamEyebrow: '访问控制', teamTitle: '角色与用户', teamSub: 'Boxbridge 权限矩阵和用户账户管理。仍支持服务器环境变量角色令牌。',
      rolesTitle: '角色矩阵', currentRole: '您的角色', authTitle: '认证方式',
      authNote: '用户可以使用服务器环境角色令牌或此页面创建的账户令牌登录。会话使用 HMAC 签名的 HttpOnly cookie，变更需 CSRF 令牌，并支持每账户 TOTP 2FA。',
      loginLink: '打开登录页', profileLink: '打开个人资料',
      role_system_admin: 'System Admin', role_ops_operator: 'Ops Operator', role_compliance_reviewer: 'Compliance Reviewer', role_broker_reviewer: 'Broker Reviewer', role_read_only: 'Read Only',
      perm_read: '读取', perm_write: '写入', perm_advance: '推进阶段', perm_review: '审核', perm_delete: '删除', perm_admin: '管理',
      demoTitle: '演示中心与模拟', demoSub: '使用模拟数据体验 Boxbridge 全流程：演示状态、阶段/追踪/通知模拟、outbox，以及仍待决策的缺口。',
      demoMode: '应用模式', demoEnv: '环境', demoAuto: '自动登录', demoAutoYes: '是（无令牌的开发模式）', demoAutoNo: '否 — 需要登录',
      demoStorage: '存储', ephemeral: '临时（/tmp）— 重新部署后丢失', persistent: '持久（本地路径/卷）', demoStorageHint: 'Render 免费套餐没有持久磁盘；演示数据在重启/重新部署后恢复为种子数据。',
      counts: '当前数据', countShip: '运单', countDemo: '演示运单', countTrack: '追踪事件', countNotif: '通知', countUsers: '用户', countRules: 'HS 规则',
      simTitle: '交互式模拟', simSub: '对演示运单执行操作。每个操作都会记录事件/审计，可在运单详情和公开追踪器中查看。',
      simShip: '选择运单', simAdvance: '推进 1 阶段', simComplete: '完成至 Released', simTrack: '添加追踪事件', simNotify: '创建演示通知',
      simDisabled: '由于 BOXBRIDGE_DEMO 不为 1（生产模式），模拟已禁用。', simDone: '模拟操作已完成', simRouting: '打开公开追踪器',
      gapTitle: '仍待解决的缺口与决策', gapGap: '缺口', gapStatus: '当前状态', gapNote: '说明 / 下一步决策',
      gapLogin: '线上部署登录', gapLoginStatus: '公开演示自动登录 system_admin', gapLoginNote: '登录页、用户账户、令牌轮换和 TOTP 2FA 已具备。要在 Render 上启用：切换为 production 环境，关闭 demo，设置 BOXBRIDGE_ROLE_TOKENS/SECRET_KEY/ENCRYPTION_KEY，并提供持久数据。',
      gapPersist: 'Render 免费套餐持久数据库', gapPersistNote: '需要成本决策：Render 持久磁盘（付费套餐）或外部数据库（Postgres/Neon/Supabase）。否则 /tmp 每次都会重置。',
      gapTrack: '真实快递/GPS API', gapTrackNote: '追踪器使用手动/演示事件和模拟地图。真实集成路径已通过 POST /api/tracking/webhook 提供（带密钥）；服务商凭据需要决策/合同。',
      gapNotif: '真实邮件/WhatsApp', gapNotifNote: 'Worker 支持文件 outbox、SMTP 邮件和 WhatsApp Cloud API。通过环境变量设置凭据即可启用；演示默认使用 outbox。',
      gapSeo: 'Hash 路由 SEO', gapSeoNote: '已添加静态公开页面 /about /help /privacy /terms /contact 和 /sitemap.xml 用于 SEO；主应用仍为 hash 路由 SPA。迁移到路径路由需要架构决策。',
      configured: '已配置', notConfigured: '未配置', channel: '渠道',
      outboxTitle: '通知队列（Outbox）', outboxSub: 'outbox 文件中的最新条目。在服务器上运行 python -X utf8 app/notify_worker.py 处理队列。',
      outboxEmpty: 'Outbox 为空。通过模拟创建通知，然后运行 worker。', outboxCount: '{n} 条', outboxFile: '文件路径',
      guideTitle: '演示讲解流程', guideSteps: [
        'Dashboard：展示 KPI、运单表格、筛选和提取准确率表。',
        'Shipment Baru：创建示例产品，查看许可规则、必备文件和条件规则。',
        '运单详情：上传文件（或使用种子数据），查看审计、覆盖、评论、分类和放行闸门。',
        '演示中心：推进阶段、添加追踪事件、创建通知，然后查看公开追踪器和 outbox。',
        'Lacak Paket：输入运单编号查看地图和时间线。规则：HS 目录和条件规则。角色与用户：管理账户和 2FA。',
      ],
      demoNotEnabled: '演示模式未启用。', autoRefresh: '数据已刷新',
    },
  };
  const L = (k, vars) => {
    let out = (S[lang()] || S.id)[k] ?? S.id[k] ?? k;
    if (vars) Object.keys(vars).forEach(v => { out = String(out).split('{' + v + '}').join(String(vars[v])); });
    return out;
  };

  async function req(path, opts = {}) {
    const o = Object.assign({}, opts);
    if (o.body && typeof o.body !== 'string') {
      o.body = JSON.stringify(o.body);
      o.headers = Object.assign({ 'Content-Type': 'application/json' }, o.headers || {});
    }
    return window.BXApi.request(path, o);
  }
  const send = (path, method, body) => req(path, { method, body: body || {} });
  function toastMsg(msg, isErr) {
    const el = document.getElementById('toast');
    if (!el) return;
    el.setAttribute('role', isErr ? 'alert' : 'status');
    el.textContent = msg;
    el.className = 'toast show' + (isErr ? ' err' : '');
    clearTimeout(window.__bxAdminToast);
    window.__bxAdminToast = setTimeout(() => { el.className = 'toast' + (isErr ? ' err' : ''); }, 3000);
  }
  async function copyText(txt) {
    try { await navigator.clipboard.writeText(txt); toastMsg(L('copied')); }
    catch (err) { toastMsg(String(txt)); }
  }

  /* ---------------- Roles + Users (replaces #/team view) ---------------- */
  async function viewUsers() {
    const seq = window.__bxNavSeq || 0;
    const [me, rolesData] = await Promise.all([req('/api/auth/me'), req('/api/roles')]);
    let users = [];
    let admin = me && me.role === 'system_admin';
    if (admin) {
      try { users = (await req('/api/users')).users || []; }
      catch (err) { admin = false; }
    }
    let secret = null;
    let rows = rolesData.roles.map(r => `
      <tr>
        <td><strong>${e(L('role_' + r.role) || r.role)}</strong><div class="muted small mono">${e(r.role)}</div></td>
        <td>${r.permissions.map(p => `<span class="badge ${p === 'admin' || p === 'delete' ? 'amber' : 'gray'} small">${e(L('perm_' + p) || p)}</span>`).join(' ')}</td>
        <td>${r.role === rolesData.current_role ? `<span class="badge green">${e(L('currentRole'))}</span>` : '<span class="muted">-</span>'}</td>
      </tr>`).join('');

    function userTable() {
      if (!users.length) return `<p class="muted">${e(L('noUsers'))}</p>`;
      return `<div class="table-wrap"><table>
        <thead><tr><th>${e(L('name'))}</th><th>${e(L('role'))}</th><th>${e(L('active'))}</th><th>${e(L('twofa'))}</th><th>${e(L('lastLogin'))}</th><th>${e(L('actions'))}</th></tr></thead>
        <tbody>${users.map(u => `<tr data-user="${u.id}">
          <td><strong>${e(u.name)}</strong><div class="muted small">${e(u.email)}</div><div class="muted small mono">${e(u.token_hint || '')}</div></td>
          <td><span class="badge gray small">${e(L('role_' + u.role) || u.role)}</span></td>
          <td><span class="badge ${u.active ? 'green' : 'red'} small">${e(u.active ? L('active') : L('inactive'))}</span></td>
          <td>${u.twofa_enabled ? `<span class="badge green small">${e(L('enable2fa'))}</span>` : '<span class="muted small">-</span>'}</td>
          <td class="small muted">${e(fmtDate(u.last_login_at))}</td>
          <td><div class="row-actions">
            <button class="btn ghost sm" type="button" data-act="rotate" data-id="${u.id}">${e(L('rotate'))}</button>
            <button class="btn ghost sm" type="button" data-act="2fa" data-id="${u.id}" data-enabled="${u.twofa_enabled ? '0' : '1'}">${e(u.twofa_enabled ? L('disable2fa') : L('enable2fa'))}</button>
            <button class="btn ghost sm" type="button" data-act="active" data-id="${u.id}" data-active="${u.active ? '0' : '1'}">${e(u.active ? L('disable') : L('enable'))}</button>
          </div></td>
        </tr>`).join('')}</tbody></table></div>`;
    }

    function secretBox() {
      if (!secret) return '';
      return `<div class="notice demo token-box" role="status" id="secret-box">
        <strong>${e(secret.title)}</strong>
        <div class="token-row" style="margin-top:8px"><code class="mono" id="secret-value">${e(secret.value)}</code>
        <button class="btn ghost sm" type="button" id="copy-secret">${e(L('copy'))}</button></div>
        ${secret.extra ? `<p class="hint">${e(L('otpauthHint'))}</p><code class="mono small" id="otpauth-value" style="word-break:break-all">${e(secret.extra)}</code>` : ''}
      </div>`;
    }

    function paint() {
      if (seq !== (window.__bxNavSeq || 0)) return;
      root().innerHTML = `
        <div class="eyebrow">${e(L('teamEyebrow'))}</div>
        <h1>${e(L('teamTitle'))}</h1>
        <p class="sub">${e(L('teamSub'))}</p>
        ${secretBox()}
        <div class="card">
          <h2>${e(L('rolesTitle'))}</h2>
          <div class="table-wrap"><table>
            <thead><tr><th>${e(L('role'))}</th><th>${e(L('perms'))}</th><th>${e(L('status'))}</th></tr></thead>
            <tbody>${rows}</tbody>
          </table></div>
        </div>
        <div class="card">
          <h2>${e(L('usersTitle'))}</h2>
          <p class="muted small">${e(L('usersSub'))}</p>
          ${admin ? `
            <form id="user-form" class="form-grid" style="margin:14px 0 18px">
              <div class="field"><label for="user-name">${e(L('name'))}</label><input id="user-name" name="name" required maxlength="120" /></div>
              <div class="field"><label for="user-email">${e(L('email'))}</label><input id="user-email" name="email" type="email" required maxlength="160" /></div>
              <div class="field"><label for="user-role">${e(L('role'))}</label><select id="user-role" name="role">${rolesData.roles.map(r => `<option value="${e(r.role)}">${e(L('role_' + r.role) || r.role)}</option>`).join('')}</select></div>
              <div class="field" style="justify-content:flex-end"><button class="btn" type="submit">${e(L('addBtn'))}</button></div>
            </form>
            <h3>${e(L('userList'))}</h3>
            ${userTable()}` : `<div class="notice demo" role="status">${e(L('usersForbidden'))}</div>`}
        </div>
        <div class="card">
          <h2>${e(L('authTitle'))}</h2>
          <p class="muted">${e(L('authNote'))}</p>
          <div class="row-actions"><a class="btn ghost sm" href="#/login">${e(L('loginLink'))}</a><a class="btn ghost sm" href="#/profile">${e(L('profileLink'))}</a></div>
        </div>`;
      const copyBtn = document.getElementById('copy-secret');
      if (copyBtn && secret) copyBtn.addEventListener('click', () => copyText(secret.extra ? `${secret.value}\n${secret.extra}` : secret.value));
      const form = document.getElementById('user-form');
      if (form) form.addEventListener('submit', async (ev) => {
        ev.preventDefault();
        const fd = new FormData(ev.target);
        try {
          const out = await send('/api/users', 'POST', { name: fd.get('name'), email: fd.get('email'), role: fd.get('role') });
          toastMsg(L('created'));
          secret = { title: L('tokenOnce'), value: out.token };
          await refresh();
        } catch (err) { toastMsg(window.BX.msg(err.message), true); }
      });
      root().querySelectorAll('[data-act]').forEach(btn => btn.addEventListener('click', async () => {
        const id = Number(btn.dataset.id);
        const act = btn.dataset.act;
        try {
          if (act === 'rotate') {
            const out = await send(`/api/users/${id}/rotate`, 'POST', {});
            secret = { title: L('tokenOnce'), value: out.token };
            toastMsg(L('rotated'));
          } else if (act === '2fa') {
            const enabled = btn.dataset.enabled === '1';
            const out = await send(`/api/users/${id}/2fa`, 'POST', { enabled });
            if (enabled) { secret = { title: L('secretOnce'), value: out.twofa_secret, extra: out.otpauth }; toastMsg(L('twofaOn')); }
            else { secret = null; toastMsg(L('twofaOff')); }
          } else if (act === 'active') {
            await send(`/api/users/${id}/active`, 'POST', { active: btn.dataset.active === '1' });
            toastMsg(L('statusOk'));
          }
          await refresh();
        } catch (err) { toastMsg(window.BX.msg(err.message), true); }
      }));
    }

    async function refresh() {
      try { users = (await req('/api/users')).users || []; } catch (err) { users = []; }
      paint();
    }
    paint();
    return true;
  }

  /* ---------------- Demo Center & Simulation ---------------- */
  let demoResult = '';

  async function viewDemo() {
    const seq = window.__bxNavSeq || 0;
    const [status, shipData, outbox] = await Promise.all([
      req('/api/demo/status'),
      req('/api/shipments?limit=100'),
      req('/api/demo/outbox?limit=30').catch(() => ({ entries: [], count: 0, file: '' })),
    ]);
    const shipments = (shipData && shipData.shipments) || [];
    const entries = (outbox && outbox.entries) || [];
    const c = status.channels || {};
    const cnt = status.counts || {};
    const chBadge = (ok) => ok ? `<span class="badge green small">${e(L('configured'))}</span>` : `<span class="badge amber small">${e(L('notConfigured'))}</span>`;
    const shipOptions = shipments.map(s => `<option value="${s.id}">${e(s.ref)} — ${e(s.product)} (${e(BX.stageName ? BX.stageName(s.stage_name) : s.stage_name)})</option>`).join('');
    if (seq !== (window.__bxNavSeq || 0)) return false;
    root().innerHTML = `
      <div class="eyebrow">Boxbridge Demo</div>
      <h1>${e(L('demoTitle'))}</h1>
      <p class="sub">${e(L('demoSub'))}</p>

      <div class="grid grid-4" style="margin-bottom:16px">
        <div class="card stat"><div class="num" style="font-size:22px">${status.demo_enabled ? 'DEMO' : 'PROD'}</div><div class="lbl">${e(L('demoMode'))} · ${e(status.env || '-')}</div></div>
        <div class="card stat"><div class="num" style="font-size:22px">${status.auto_login ? 'ON' : 'OFF'}</div><div class="lbl">${e(L('demoAuto'))} · ${e(status.auto_login ? L('demoAutoYes') : L('demoAutoNo'))}</div></div>
        <div class="card stat"><div class="num" style="font-size:22px">${status.storage === 'ephemeral' ? '/tmp' : 'DB'}</div><div class="lbl">${e(L('demoStorage'))} · ${e(status.storage === 'ephemeral' ? L('ephemeral') : L('persistent'))}</div></div>
        <div class="card stat"><div class="num" style="font-size:22px">${cnt.shipments ?? 0}</div><div class="lbl">${e(L('countShip'))} · ${e(L('countDemo'))} ${cnt.demo_shipments ?? 0}</div></div>
      </div>
      ${status.storage === 'ephemeral' ? `<div class="notice demo" role="status"><strong>${e(L('demoStorage'))}: ${e(L('ephemeral'))}</strong><p>${e(L('demoStorageHint'))}</p></div>` : ''}

      <div class="card">
        <h2>${e(L('simTitle'))}</h2>
        <p class="muted small">${e(L('simSub'))}</p>
        ${status.demo_enabled ? `
        <div class="sim-bar">
          <div class="field"><label for="sim-shipment">${e(L('simShip'))}</label><select id="sim-shipment">${shipOptions || '<option value="">-</option>'}</select></div>
          <div class="row-actions">
            <button class="btn sm" type="button" data-sim="advance">${e(L('simAdvance'))}</button>
            <button class="btn sm" type="button" data-sim="complete">${e(L('simComplete'))}</button>
            <button class="btn ghost sm" type="button" data-sim="track_event">${e(L('simTrack'))}</button>
            <button class="btn ghost sm" type="button" data-sim="notify">${e(L('simNotify'))}</button>
          </div>
        </div>
        <div id="sim-result" class="rule-box" role="status">${demoResult ? e(demoResult) : ''}</div>` : `<div class="notice demo">${e(L('simDisabled'))}</div>`}
      </div>

      <div class="card">
        <h2>${e(L('gapTitle'))}</h2>
        <div class="table-wrap"><table>
          <thead><tr><th>${e(L('gapGap'))}</th><th>${e(L('gapStatus'))}</th><th>${e(L('gapNote'))}</th></tr></thead>
          <tbody>
            <tr><td><strong>${e(L('gapLogin'))}</strong></td><td>${e(L('gapLoginStatus'))}</td><td class="small">${e(L('gapLoginNote'))}</td></tr>
            <tr><td><strong>${e(L('gapPersist'))}</strong></td><td>${e(status.storage === 'ephemeral' ? L('ephemeral') : L('persistent'))}</td><td class="small">${e(L('gapPersistNote'))}</td></tr>
            <tr><td><strong>${e(L('gapTrack'))}</strong></td><td>${chBadge(c.tracking_webhook_configured)}</td><td class="small">${e(L('gapTrackNote'))}</td></tr>
            <tr><td><strong>${e(L('gapNotif'))}</strong></td><td>SMTP ${chBadge(c.smtp_configured)} WhatsApp ${chBadge(c.whatsapp_configured)}</td><td class="small">${e(L('gapNotifNote'))}</td></tr>
            <tr><td><strong>${e(L('gapSeo'))}</strong></td><td><a href="/about">/about</a> · <a href="/help">/help</a> · <a href="/sitemap.xml">/sitemap.xml</a></td><td class="small">${e(L('gapSeoNote'))}</td></tr>
          </tbody>
        </table></div>
      </div>

      <div class="card">
        <div class="row-between"><h2>${e(L('outboxTitle'))}</h2><span class="badge gray small">${e(L('outboxCount', { n: outbox.count || entries.length }))}</span></div>
        <p class="muted small">${e(L('outboxSub'))}</p>
        <p class="hint">${e(L('outboxFile'))}: <span class="mono">${e(outbox.file || c.outbox_file || '-')}</span></p>
        ${entries.length ? `<div class="table-wrap"><table>
          <thead><tr><th>${e(L('notifWhen'))}</th><th>${e(L('notifRecipient'))}</th><th>${e(L('notifSubject'))}</th></tr></thead>
          <tbody>${entries.slice().reverse().slice(0, 12).map(n => `<tr><td class="small muted">${e(fmtDate(n.created_at))}</td><td class="small">${e(n.recipient)}<div class="muted">${e(n.kind || '')}</div></td><td><div>${e(n.subject || '')}</div><div class="muted small">${e(n.body || '')}</div></td></tr>`).join('')}</tbody>
        </table></div>` : `<p class="muted">${e(L('outboxEmpty'))}</p>`}
      </div>

      <div class="card">
        <h2>${e(L('guideTitle'))}</h2>
        <ol class="plain-list">${(S[lang()] || S.id).guideSteps.map(x => `<li>${e(x)}</li>`).join('')}</ol>
      </div>`;

    root().querySelectorAll('[data-sim]').forEach(btn => btn.addEventListener('click', async () => {
      const sid = Number((document.getElementById('sim-shipment') || {}).value || 0);
      if (!sid) { toastMsg('Pilih shipment', true); return; }
      btn.disabled = true;
      try {
        const out = await send('/api/demo/simulate', 'POST', { action: btn.dataset.sim, shipment_id: sid });
        const ref = out.ref || '';
        if (out.action === 'advance' || out.action === 'complete') {
          demoResult = `${L('simDone')}: ${ref} → stage ${out.stage} (${out.stage_name || ''})`;
        } else if (out.action === 'track_event') {
          demoResult = `${L('simDone')}: ${ref} · ${out.external_id || ''} · ${out.status || ''} · ${out.location || ''}`;
        } else {
          demoResult = `${L('simDone')}: ${ref} · notification #${out.notification_id || ''}`;
        }
        if (ref) demoResult += ` — ${L('simRouting')}: #/track (buat token tracking dari detail shipment)`;
        toastMsg(L('simDone'));
        await viewDemo();
      } catch (err) {
        btn.disabled = false;
        toastMsg(window.BX.msg(err.message), true);
      }
    }));
    return true;
  }

  const origHandleAuthed = window.BXPages && window.BXPages.handleAuthed;
  if (window.BXPages && origHandleAuthed) {
    window.BXPages.handleAuthed = function (hash) {
      const path = (hash || '').split('?')[0];
      if (path === '#/demo') { if (typeof window.setNav === 'function') window.setNav('demo'); return viewDemo(); }
      if (path === '#/team') { if (typeof window.setNav === 'function') window.setNav('profile'); return viewUsers(); }
      return origHandleAuthed(hash);
    };
  }
})();
