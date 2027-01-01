/* Boxbridge API client module: fetch + credentials + CSRF + error parsing (BB-047). */
(function () {
  let csrf = null;
  function setCsrf(value) { csrf = value || null; }
  function getCsrf() { return csrf; }
  async function request(path, opts = {}) {
    const method = (opts.method || 'GET').toUpperCase();
    const headers = Object.assign({}, opts.headers || {});
    if (csrf && method !== 'GET' && method !== 'HEAD') headers['X-CSRF-Token'] = csrf;
    const res = await fetch(path, Object.assign({ credentials: 'same-origin' }, opts, { headers }));
    let data = null;
    try { data = await res.json(); } catch (e) { data = { error: 'Respons tidak valid' }; }
    if (!res.ok) {
      const err = new Error((window.BX && window.BX.msg && window.BX.msg(data.error)) || data.error || `HTTP ${res.status}`);
      err.status = res.status;
      throw err;
    }
    return data;
  }
  const me = () => request('/api/auth/me');
  const login = (token, otp) => request('/api/auth/login', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(otp ? { token, otp } : { token }),
  });
  const logout = () => request('/api/auth/logout', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}',
  });
  window.BXApi = { request, me, login, logout, setCsrf, getCsrf };
})();
