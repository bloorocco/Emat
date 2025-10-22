// auth helper for EMat UI — clearer, commented, and split into small helpers
(function () {
  const STORAGE_KEY = 'emat_auth';
  let CONFIG_CACHE = null;

  // --- tiny helpers -----------------------------------------------------
  const safeJSON = (text) => {
    try { return JSON.parse(text); } catch (e) { return null; }
  };

  async function apiFetch(url, opts = {}) {
    const options = Object.assign({ credentials: 'same-origin' }, opts);
    const res = await fetch(url, options);
    return res;
  }

  // --- config / storage ------------------------------------------------
  async function fetchConfig() {
    if (CONFIG_CACHE) return CONFIG_CACHE;
    try {
      const r = await apiFetch('/api/auth/config');
      if (!r.ok) return { terminals: [] };
      CONFIG_CACHE = await r.json();
      return CONFIG_CACHE;
    } catch (e) {
      return { terminals: [] };
    }
  }

  function get() {
    try {
      const v = JSON.parse(localStorage.getItem(STORAGE_KEY));
      if (v) return v;
    } catch (e) {}
    return null;
  }
  function set(v) { localStorage.setItem(STORAGE_KEY, JSON.stringify(v)); }
  function clear() { localStorage.removeItem(STORAGE_KEY); }

  // --- auth actions ----------------------------------------------------
  async function login(kind, terminal, code) {
    const payload = { type: kind === 'admin' ? 'AS Login' : 'Terminal', terminal, code };
    try {
      const r = await apiFetch('/api/auth/login', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) });
      if (!r.ok) {
        const body = await r.json().catch(() => ({}));
        return { ok: false, error: body.error || 'Login failed' };
      }
      const body = await r.json().catch(() => ({}));
      set(body);
      return { ok: true, body };
    } catch (err) {
      return { ok: false, error: String(err) };
    }
  }

  async function logout() {
    try { await apiFetch('/api/auth/logout', { method: 'POST' }); } catch (e) {}
    clear();
    location.href = '/login';
  }

  // --- header helpers & time -------------------------------------------
  let _timeInterval = null;
  let _timeBtn = null;

  function fmtInZone(date, tz) {
    try {
      return new Intl.DateTimeFormat(undefined, { hour: 'numeric', minute: 'numeric', hour12: true, timeZone: tz }).format(date);
    } catch (e) {
      return date.toLocaleTimeString();
    }
  }

  const cityToIana = {
    savannah: 'America/New_York',
    tampa: 'America/New_York',
    jacksonville: 'America/New_York',
    miami: 'America/New_York',
    atlanta: 'America/New_York',
    dallas: 'America/Chicago',
    houston: 'America/Chicago',
    austin: 'America/Chicago'
  };

  function getTzForAuth(a) {
    try {
      if (!a) return Intl.DateTimeFormat().resolvedOptions().timeZone;
      if (a.role === 'admin') return 'America/New_York';
      if (a.role === 'terminal' && a.terminal) {
        const key = (a.terminal || '').toLowerCase();
        return cityToIana[key] || Intl.DateTimeFormat().resolvedOptions().timeZone;
      }
      return Intl.DateTimeFormat().resolvedOptions().timeZone;
    } catch (e) {
      return Intl.DateTimeFormat().resolvedOptions().timeZone;
    }
  }

  function startTimeLoop(auth) {
    const tz = getTzForAuth(auth);
    function tick() {
      const now = new Date();
      try {
        const t = fmtInZone(now, tz);
        if (_timeBtn) _timeBtn.innerHTML = `<span>🕒 ${t}</span>`;
        const ind = document.getElementById('night-indicator');
        if (ind) ind.textContent = t;
      } catch (e) {}
    }
    tick();
    if (_timeInterval) clearInterval(_timeInterval);
    _timeInterval = setInterval(tick, 30_000);
  }

  // --- main header wiring ----------------------------------------------
  async function applyHeader() {
    // Load cached session if present, then ask server for authoritative whoami
    let auth = get();
    try {
      const r = await apiFetch('/api/auth/whoami');
      if (r.ok) {
        const body = await r.json().catch(() => null);
        if (body && body.ok) { auth = body; set(body); }
      }
    } catch (e) {
      /* ignore network errors and use cached value */
    }

    // centerCity (small visual indicator)
    const center = document.getElementById('centerCity');
    if (center) {
      if (auth && auth.role === 'terminal') {
        center.textContent = auth.terminal;
        center.style.color = 'red';
        center.style.fontWeight = '700';
        center.style.fontSize = '1rem';
      } else {
        center.textContent = '';
      }
    }

    // redirect drivers server-side safety-net (also handled client-side elsewhere)
    try {
      const p = window.location.pathname;
      const dashboardPaths = ['/', '/index.html', '/trucks', '/trailers', '/terminals'];
      if (auth && auth.role === 'driver' && dashboardPaths.includes(p) && p !== '/drivers/portal.html') {
        window.location.href = '/drivers/portal.html';
        return;
      }
    } catch (e) {}

    // toggle visibility of admin-only elements
    if (auth && auth.role === 'terminal') {
      document.querySelectorAll('.admin-only').forEach(el => el.style.display = 'none');
    } else {
      document.querySelectorAll('.admin-only').forEach(el => el.style.display = '');
    }

    // build header nav items
    const nav = document.querySelector('header .nav');
    if (!nav) return;

    // remove previous inserts
    nav.querySelectorAll('.emat-item').forEach(el => el.remove());

    // hide dashboard anchors for drivers (client-side)
    try {
      if (auth && auth.role === 'driver') {
        nav.querySelectorAll('a').forEach(a => {
          const href = a.getAttribute && a.getAttribute('href');
          if (!href) return;
          if (href === '/' || href === '/index.html' || href.indexOf('Dashboard') !== -1) a.style.display = 'none';
        });
      }
    } catch (e) {}

    // night toggle (preserve previous pref)
    try {
      const night = localStorage.getItem('emat_night') === '1';
      if (night) document.documentElement.classList.add('dark'); else document.documentElement.classList.remove('dark');
      const tBtn = document.createElement('button');
      tBtn.className = 'night-toggle emat-item';
      tBtn.innerHTML = `<span>Initializing…</span>`;
      _timeBtn = tBtn; // reference used by startTimeLoop
      startTimeLoop(auth);
      tBtn.addEventListener('click', () => {
        const cur = document.documentElement.classList.toggle('dark');
        localStorage.setItem('emat_night', cur ? '1' : '0');
      });
      nav.insertBefore(tBtn, nav.firstChild);
    } catch (e) {}

    // admin link
    if (auth && auth.role === 'admin') {
      const a = document.createElement('a');
      a.className = 'btn ghost emat-item admin-link';
      a.href = '/admin/assign';
      a.textContent = 'Admin';
      nav.appendChild(a);
    }

    // user pill
    const pill = document.createElement('div');
    pill.className = 'header-user emat-item';
    if (auth && auth.role === 'terminal') {
      const dot = document.createElement('span'); dot.className = 'dot'; pill.appendChild(dot);
      const t = document.createElement('span'); t.textContent = auth.terminal || 'Terminal'; pill.appendChild(t);
      try { startTimeLoop(auth); } catch (e) {}
    } else if (auth && auth.role === 'admin') {
      const t = document.createElement('span'); t.textContent = 'Admin'; pill.appendChild(t);
      try { startTimeLoop(auth); } catch (e) {}
    } else {
      const t = document.createElement('span'); t.textContent = 'Guest'; pill.appendChild(t);
    }
    nav.appendChild(pill);

    // login/logout button
    const btn = document.createElement('button');
    btn.className = 'btn ghost emat-item emat-logout';
    btn.textContent = auth ? 'Logout' : 'Sign in';
    btn.addEventListener('click', () => { if (auth) logout(); else location.href = '/login'; });
    nav.appendChild(btn);
  }

  function requireAuth(allowAnonymous) {
    if (window.location.pathname === '/login') return;
    const a = get();
    if (!a && !allowAnonymous) location.href = '/login';
  }

  // --- public API ------------------------------------------------------
  window.EmatAuth = { get, login, logout, applyHeader, requireAuth, fetchConfig };

  // Warm cache: store whoami result so other scripts can read it synchronously
  (async function () {
    try {
      const r = await apiFetch('/api/auth/whoami');
      if (r.ok) {
        const body = await r.json().catch(() => null);
        if (body && body.ok) set(body);
      }
    } catch (e) {}
    try { const night = localStorage.getItem('emat_night') === '1'; if (night) document.documentElement.classList.add('dark'); } catch (e) {}
  })();
})();
