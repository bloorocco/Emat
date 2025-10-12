// auth helper for EMat UI
(function(){
  const STORAGE_KEY = 'emat_auth';
  let CONFIG_CACHE = null;

  async function fetchConfig(){
    if(CONFIG_CACHE) return CONFIG_CACHE;
    try{
      const r = await fetch('/api/auth/config');
      if(!r.ok) return { terminals: [] };
      CONFIG_CACHE = await r.json();
      return CONFIG_CACHE;
    }catch(e){ return { terminals: [] }; }
  }

  function get(){
    try{ 
      const v = JSON.parse(localStorage.getItem(STORAGE_KEY));
      if(v) return v;
    }catch(e){}
    // fallback: try to ask server whoami (cookie-based session)
    return null;
  }
  function set(v){ localStorage.setItem(STORAGE_KEY, JSON.stringify(v)); }
  function clear(){ localStorage.removeItem(STORAGE_KEY); }

  async function login(kind, terminal, code){
    const payload = { type: kind === 'admin' ? 'AS Login' : 'Terminal', terminal: terminal, code };
    try{
      // include credentials so the browser accepts the Set-Cookie header from the server
      const r = await fetch('/api/auth/login', { method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify(payload), credentials: 'same-origin' });
      if(!r.ok){ const body = await r.json().catch(()=>({})); return { ok:false, error: body.error || 'Login failed' }; }
      const body = await r.json().catch(()=>({})); set(body); return { ok:true, body };
    }catch(e){ return { ok:false, error: String(e) }; }
  }

  async function logout(){
    try{ await fetch('/api/auth/logout', { method:'POST' }); }catch(e){}
    clear(); location.href = '/login';
  }

  async function applyHeader(){
    // Start with any cached value, but always ask the server for the
    // authoritative session (cookie-based). This prevents stale
    // localStorage from keeping a driver on the main dashboard.
    let auth = get();
    try{
      const r = await fetch('/api/auth/whoami', { credentials: 'same-origin' });
      if(r.ok){ const body = await r.json().catch(()=>null); if(body && body.ok){ auth = body; set(body); } }
    }catch(e){ /* ignore network errors and fall back to local cache */ }
    const center = document.getElementById('centerCity');
    if(center){
      if(auth && auth.role === 'terminal'){
        center.textContent = auth.terminal;
        center.style.color = 'red';
        center.style.fontWeight = '700';
        center.style.fontSize = '1rem';
      } else {
        center.textContent = '';
      }
    }
    // If a driver is logged in, keep them in the Driver Portal area.
    try{
      const p = window.location.pathname;
      const dashboardPaths = ['/', '/index.html', '/trucks', '/trailers', '/terminals'];
      if(auth && auth.role === 'driver' && dashboardPaths.includes(p)){
        // Don't redirect if already on the portal
        if(p !== '/drivers/portal.html'){
          window.location.href = '/drivers/portal.html';
          return;
        }
      }
    }catch(e){/* ignore */}
    // hide admin-only elements
    if(auth && auth.role === 'terminal'){
      document.querySelectorAll('.admin-only').forEach(el=> el.style.display = 'none');
    } else {
      document.querySelectorAll('.admin-only').forEach(el=> el.style.display = '');
    }
    // inject user pill, admin link, and logout into header nav
    const nav = document.querySelector('header .nav');
    if(nav){
      // hide dashboard links for driver sessions: remove anchors that point to '/' or Dashboard
      try{
        if(auth && auth.role === 'driver'){
          nav.querySelectorAll('a').forEach(a => {
            const href = a.getAttribute && a.getAttribute('href');
            if(!href) return;
            if(href === '/' || href === '/index.html' || href.indexOf('Dashboard') !== -1){
              a.style.display = 'none';
            }
          });
        }
      }catch(e){}
      // remove existing emat items
      nav.querySelectorAll('.emat-item').forEach(el=>el.remove());
      // Night mode toggle: read saved preference and insert toggle AFTER clearing old emat items
      try{
        const night = localStorage.getItem('emat_night') === '1';
        if(night) document.documentElement.classList.add('dark'); else document.documentElement.classList.remove('dark');
        const tBtn = document.createElement('button');
        tBtn.className = 'night-toggle emat-item';
        tBtn.innerHTML = `<span>${night? '🌙 Night' : '🌞 Day'}</span>`;
        tBtn.addEventListener('click', ()=>{
          const cur = document.documentElement.classList.toggle('dark');
          localStorage.setItem('emat_night', cur? '1' : '0');
          tBtn.innerHTML = `<span>${cur? '🌙 Night':'🌞 Day'}</span>`;
          try{ const ind = document.getElementById('night-indicator'); if(ind) ind.textContent = cur? 'Night mode' : 'Day mode'; }catch(e){}
        });
        // insert at the start of the nav so it's visible and not obscured
        nav.insertBefore(tBtn, nav.firstChild);
        try{ const ind = document.getElementById('night-indicator'); if(ind) ind.textContent = night? 'Night mode' : 'Day mode'; }catch(e){}
      }catch(e){/* ignore */}
      if(auth && auth.role === 'admin'){
        const a = document.createElement('a');
        a.className = 'btn ghost emat-item admin-link';
        a.href = '/admin/assign';
        a.textContent = 'Admin';
        nav.appendChild(a);
      }
      // user pill
      const pill = document.createElement('div');
      pill.className = 'header-user emat-item';
      if(auth && auth.role === 'terminal'){
        const dot = document.createElement('span'); dot.className = 'dot'; pill.appendChild(dot);
        const t = document.createElement('span'); t.textContent = auth.terminal || 'Terminal'; pill.appendChild(t);
      } else if(auth && auth.role === 'admin'){
        const t = document.createElement('span'); t.textContent = 'Admin'; pill.appendChild(t);
      } else {
        const t = document.createElement('span'); t.textContent = 'Guest'; pill.appendChild(t);
      }
      nav.appendChild(pill);

      // logout / signin button (separate)
      const btn = document.createElement('button');
      btn.className = 'btn ghost emat-item emat-logout';
      btn.textContent = auth ? 'Logout' : 'Sign in';
      btn.addEventListener('click', ()=>{ if(auth) logout(); else location.href = '/login'; });
      nav.appendChild(btn);
    }
  }

  function requireAuth(allowAnonymous){
    // if allowAnonymous true, do not redirect
    if(window.location.pathname === '/login') return;
    const a = get();
    if(!a && !allowAnonymous){
      location.href = '/login';
    }
  }

  // Expose functions
  window.EmatAuth = { get, login, logout, applyHeader, requireAuth, fetchConfig };

  // Warm cache: fetch whoami on load and store in localStorage so other scripts can read it synchronously
  (async function(){
    try{
      const r = await fetch('/api/auth/whoami', {credentials:'same-origin'});
      if(r.ok){
        const body = await r.json().catch(()=>null);
        if(body && body.ok){ set(body); }
      }
    }catch(e){ }
    // also apply persisted night-mode even if no header rendered yet
    try{ const night = localStorage.getItem('emat_night') === '1'; if(night) document.documentElement.classList.add('dark'); }catch(e){}
  })();
})();
