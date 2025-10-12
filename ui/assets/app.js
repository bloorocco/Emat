// assets/app.js - fleet page renderer
(function(){
  async function loadVehicles(){
    const res = await fetch('/api/vehicles').catch(()=>null);
    if(res && res.ok) return res.json();
    const fallback = await fetch('/assets/vehicles.json');
    return fallback.json();
  }

  async function addVehicle(payload){
    const r = await fetch('/api/vehicles', {
      method: 'POST',
      headers: {'Content-Type':'application/json'},
      body: JSON.stringify(payload),
      credentials: 'same-origin'
    });
    if(!r.ok) throw new Error('Add failed');
    const created = await r.json();
    // broadcast the created vehicle so other tabs (terminal detail) can update live
    try{
      const notice = { id: created.id, terminal_id: created.terminal_id || null, type: created.type, name: created.name, ts: Date.now() };
      try{ localStorage.setItem('emat:vehicle_added', JSON.stringify(notice)); }catch(e){}
      try{ window.dispatchEvent(new CustomEvent('emat:vehicle_added', { detail: notice })); }catch(e){}
    }catch(e){}
    // best-effort append to terminal listing (non-fatal)
    try{
      const terms = await fetch('/api/terminals', {credentials:'same-origin'}).then(r=>r.json()).catch(()=>[]);
      const loc = (created.location||'').toLowerCase();
      const term = terms.find(t => (t.location||'').toLowerCase().includes(loc) || (t.name||'').toLowerCase().includes(loc));
      if(term){
        const key = created.type === 'truck' ? 'trucks' : 'trailers';
        await fetch(`/api/terminals/${term.id}/${key}`, {
          method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({ items: [created.name] }), credentials: 'same-origin'
        }).catch(()=>null);
      }
    }catch(e){ console.warn('Could not append to terminal:', e); }
    return created;
  }

  const typeLabel = t => t[0].toUpperCase()+t.slice(1);
  // small helper to highlight query matches in text
  function highlight(text, q){ if(!q) return text; try{ const esc = q.replace(/[.*+?^${}()|[\]\\]/g,'\\$&'); return text.replace(new RegExp('('+esc+')','ig'), '<mark class="qmark">$1</mark>'); }catch(e){ return text; } }

  const card = (v, q) => `
    <div class="card interactive" data-id="${v.id}">
      <div class="kicker"><span class="icon">${v.type==='truck'?'<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg"><path d="M3 13h13v-3H3v3z" fill="#e44b47" opacity=".9"/><path d="M18 10h2v3h-2zM18 14h2v2h-2z" fill="#b83334" opacity=".9"/><path d="M5 16a1 1 0 110 2 1 1 0 010-2zm12 0a1 1 0 110 2 1 1 0 010-2z" fill="#374151"/></svg>':'<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg"><rect x="3" y="7" width="14" height="8" rx="1" fill="#e44b47"/><path d="M19 9h2v6h-2zM5 17a1 1 0 110 2 1 1 0 010-2zm12 0a1 1 0 110 2 1 1 0 010-2z" fill="#374151"/></svg>'}</span>${typeLabel(v.type)} · ${highlight(v.location||'', q)}</div>
      <div class="title">${highlight(v.name||'', q)}</div>
      <div class="meta">
        Plate: ${highlight(v.plate||'', q)}
        ${v.vin_number ? ` · VIN ${highlight(v.vin_number||'', q)}` : ``}
        ${v.gps_number ? ` · GPS # ${v.gps_number}` : ``}
        ${v.notes ? ` · ${highlight(v.notes||'', q)}` : ``}
      </div>
    </div>`;

  // helper to create a lightweight modal
  function showModal(html){
    let overlay = document.getElementById('emat-modal-overlay');
    if(!overlay){
      overlay = document.createElement('div'); overlay.id = 'emat-modal-overlay'; overlay.style.position='fixed'; overlay.style.left=0; overlay.style.top=0; overlay.style.right=0; overlay.style.bottom=0; overlay.style.background='rgba(0,0,0,0.4)'; overlay.style.display='flex'; overlay.style.alignItems='center'; overlay.style.justifyContent='center'; overlay.style.zIndex=9999;
      const box = document.createElement('div'); box.id='emat-modal-box'; box.style.background='#fff'; box.style.borderRadius='10px'; box.style.padding='18px'; box.style.maxWidth='720px'; box.style.width='95%'; box.style.boxShadow='0 6px 26px rgba(0,0,0,.25)'; overlay.appendChild(box);
      document.body.appendChild(overlay);
      overlay.addEventListener('click',(e)=>{ if(e.target===overlay) overlay.remove(); });
    }
    const box = overlay.querySelector('#emat-modal-box'); box.innerHTML = html;
    // wire close buttons
    const close = box.querySelector('[data-close]'); if(close) close.addEventListener('click', ()=> {
      // animate close if available
      try{ if(window.EmatMotion && window.EmatMotion.animateModalClose){ window.EmatMotion.animateModalClose(overlay, box); } else overlay.remove(); }catch(e){ overlay.remove(); }
    });
    // entry animation (if motion lib loaded)
    try{ if(window.EmatMotion && window.EmatMotion.animateModalOpen){ window.EmatMotion.animateModalOpen(overlay, box); } }catch(e){}
  }

  // fetch vehicle details and show modal
  async function openVehicle(vid){
    try{
      const r = await fetch('/api/vehicles/' + vid, {credentials:'same-origin'});
      if(!r.ok) { showModal(`<div><button data-close>Close</button><p>Vehicle not found</p></div>`); return; }
      const v = await r.json();
      const terminal = v.terminal_id ? `<a href='/terminals/${v.terminal_id}'>Terminal ${v.terminal_id}</a>` : (v.location||'');
      const html = `
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px">
          <h3 style="margin:0">${v.name} <small style='color:#666'>(${v.type})</small></h3>
          <button data-close class="btn">Close</button>
        </div>
        <div style="margin-bottom:8px">Plate: <strong>${v.plate||''}</strong> ${v.vin_number?` · VIN: <strong>${v.vin_number}</strong>`:''}</div>
        <div style="margin-bottom:8px">GPS #: <strong>${v.gps_number||''}</strong></div>
        <div style="margin-bottom:8px">Location / Terminal: ${terminal}</div>
        <div style="margin-bottom:8px">Notes: ${v.notes||''}</div>
        <div style="margin-top:12px">
          <label><input type="checkbox" id="emat-inservice" ${v.in_service ? 'checked' : ''}> In Service</label>
          <button id="emat-save-service" class="btn" style="margin-left:12px">Save</button>
        </div>
      `;
      showModal(html);
      // wire save
      document.getElementById('emat-save-service').addEventListener('click', async ()=>{
        const checked = document.getElementById('emat-inservice').checked;
        try{
          const p = { in_service: checked };
          const r2 = await fetch('/api/vehicles/' + vid, { method: 'PATCH', headers: {'Content-Type':'application/json'}, body: JSON.stringify(p), credentials: 'same-origin' });
          if(!r2.ok) { alert('Save failed'); return; }
          const updated = await r2.json();
          // update the list item by reloading vehicles and re-rendering
          await window.renderFleetPage(v.type);
          const overlay = document.getElementById('emat-modal-overlay'); if(overlay) overlay.remove();
        }catch(e){ alert('Error saving'); }
      });
    }catch(e){ showModal(`<div><button data-close>Close</button><p>Error loading vehicle</p></div>`); }
  }

  function renderList(el, list, q){ el.innerHTML = list.map(v => card(v, q)).join(''); }

  function toast(msg){
    let t = document.getElementById('toast');
    if(!t){ t = document.createElement('div'); t.id='toast'; document.body.appendChild(t); }
    t.textContent = msg;
    t.style.opacity = '1';
    // fade out after 2s
    clearTimeout(t._timeout);
    t._timeout = setTimeout(()=>{ t.style.transition='opacity .45s'; t.style.opacity='0'; setTimeout(()=>{ if(t && t.parentNode) t.remove(); }, 500); }, 2000);
  }

  window.renderFleetPage = async function(typeFilter){
    const data = await loadVehicles();
    let curLoc = 'All';
    const listEl = document.getElementById('fleetList');
    const locContainer = document.getElementById('fleetLocations');

    // read search params from URL (q & type)
    const params = new URLSearchParams(window.location.search);
    const q = params.get('q') || '';
    const qType = params.get('type') || '';
    if(qType && (qType === 'trucks' || qType === 'trailers')){
      // if dashboard redirected here, honor type
      typeFilter = qType === 'trucks' ? 'truck' : 'trailer';
    }

    // build location buttons from server config
    let locButtons = [];
    try{
      const cfg = await fetch('/api/auth/config', {credentials:'same-origin'}).then(r=>r.json());
      const terminals = cfg.terminals || [];
      locContainer.innerHTML = '';
      const allBtn = document.createElement('button'); allBtn.className='btn primary'; allBtn.dataset.loc='All'; allBtn.textContent='All'; locContainer.appendChild(allBtn);
      for(const t of terminals){ const btn = document.createElement('button'); btn.className='btn'; btn.dataset.loc = t; btn.textContent = t; locContainer.appendChild(btn); }
      locButtons = Array.from(locContainer.querySelectorAll('button'));
    }catch(e){ locButtons = Array.from(document.querySelectorAll('#fleetLocations button')); }

    const tabButtons = Array.from(document.querySelectorAll('[data-tab]'));
    const tabViews = Array.from(document.querySelectorAll('[data-view]'));
    const countPill = document.getElementById('countPill');

    function refresh(){
      const items = data.filter(v =>
        (typeFilter==='All' || v.type===typeFilter) &&
        (curLoc==='All' || v.location===curLoc)
      ).filter(v => {
        if(!q) return true;
        const s = q.toLowerCase();
        return (v.name||'').toLowerCase().includes(s) || (v.location||'').toLowerCase().includes(s) || (v.plate||'').toLowerCase().includes(s);
      });
      renderList(listEl, items, q);
      // animate the container children for a smoother feel
      try{ if(window.EmatMotion && window.EmatMotion.animateContainer){ window.EmatMotion.animateContainer(listEl, { stagger: 40, duration: 0.36 }); } }catch(e){}
      const label = typeFilter==='All' ? 'assets' : (typeFilter==='truck'?'trucks':'trailers');
      if(countPill) countPill.textContent = `${items.length} ${label}`;
    }

    function activate(tab){
      tabButtons.forEach(b=>b.classList.remove('primary'));
      tab.classList.add('primary');
      const name = tab.dataset.tab;
      tabViews.forEach(v=> v.style.display = (v.dataset.view===name)?'block':'none');
    }
    tabButtons.forEach(btn=> btn.addEventListener('click', ()=> activate(btn)));
    if(tabButtons[0]) activate(tabButtons[0]);

    locButtons.forEach(btn=>{
      btn.addEventListener('click', ()=>{
        locButtons.forEach(b=>b.classList.remove('primary'));
        btn.classList.add('primary');
        curLoc = btn.dataset.loc;
        refresh();
      });
    });

    // delegate click on cards to open details
    listEl.addEventListener('click', (e)=>{
      const cardEl = e.target.closest('.card');
      if(!cardEl) return;
      // Prefer an explicit data-id attribute if present (reliable)
      const did = cardEl.getAttribute && cardEl.getAttribute('data-id');
      if(did){ openVehicle(Number(did)); return; }
      // fallback: try to find vehicle id by matching name and plate inside the card (best-effort)
      const title = cardEl.querySelector('.title') ? cardEl.querySelector('.title').textContent : null;
      const meta = cardEl.querySelector('.meta') ? cardEl.querySelector('.meta').textContent : '';
      const found = data.find(v => (v.name||'') === (title||'') || (meta && (meta.indexOf(v.plate||'') !== -1)));
      if(found) openVehicle(found.id);
    });

    // populate add form terminal select (by id) if present
    const form = document.getElementById('addForm');
    let terminalsList = [];
    try{ terminalsList = await fetch('/api/terminals', {credentials: 'same-origin'}).then(r=>r.json()); }catch(e){}
    // determine current user (whoami) so terminal users auto-assign
    let who = null;
    // prefer a server-injected prefill object if present (injected HTML route)
    const pre = (typeof window !== 'undefined' && window.__EMAT_PREFILL) ? window.__EMAT_PREFILL : null;
    if(pre && pre.role === 'terminal'){
      who = { ok: true, role: 'terminal', terminal: pre.terminal };
    } else {
      try{ who = await fetch('/api/auth/whoami', {credentials: 'same-origin'}).then(r=>r.json()).catch(()=>null); }catch(e){ who = null; }
    }

    if(form){
      // insert a visible search box at top of add/list area
      try{
        const searchWrap = document.createElement('div'); searchWrap.style.marginBottom='12px';
  const searchIn = document.createElement('input'); searchIn.className='search-input'; searchIn.placeholder='Filter list (name, plate, location)'; searchIn.value = q || '';
  searchIn.addEventListener('input', ()=>{ q = searchIn.value; /* local filter & highlight */ refresh(); });
        searchWrap.appendChild(searchIn);
        form.parentNode.insertBefore(searchWrap, form);
      }catch(e){}
      const sel = form.querySelector('select[name="terminal_id"]');
      // insert an info banner for debugging whoami/terminal matching
      let info = form.querySelector('.assign-info');
      if(!info){
        info = document.createElement('div');
        info.className = 'assign-info muted';
        info.style.margin = '6px 0 8px 0';
      }

  if(sel){
    // terminal user: immediately show assigned terminal (do not wait) and disable select
        if(who && who.ok && who.role === 'terminal'){
          sel.innerHTML = '';
          sel.style.display = 'none';
         sel.disabled = true;
          const label = document.createElement('div');
          label.className = 'label muted';
          label.textContent = `Assigned to: ${who.terminal}`;
          sel.parentNode.insertBefore(label, sel);
          // attempt to find matching terminal id
          const termName = (who.terminal||'').toLowerCase();
          let match = null;
          // if server provided a terminal_id in prefill, prefer that
          if(pre && pre.terminal_id){ match = terminalsList.find(t => String(t.id) === String(pre.terminal_id)); }
          if(!match){ match = terminalsList.find(t => (t.location||'').toLowerCase().includes(termName) || (t.name||'').toLowerCase().includes(termName)); }
          if(match){
            let hid = form.querySelector('input[name="terminal_id"][type="hidden"]');
            if(!hid){ hid = document.createElement('input'); hid.type = 'hidden'; hid.name = 'terminal_id'; form.appendChild(hid); }
            hid.value = String(match.id);
            info.textContent = `Detected role=terminal; userTerminal="${who.terminal}"; matched="${match.name} (${match.id})"`;
          } else {
            info.textContent = `Detected role=terminal; userTerminal="${who.terminal}"; matched=<none> (server will auto-assign)`;
          }
          sel.parentNode.insertBefore(info, sel);
        
          // debug overlay removed for production
        } else {
        // admin or anonymous: populate select normally and enable select
          sel.innerHTML = '';
          const placeholder = document.createElement('option'); placeholder.value=''; placeholder.textContent='Select a terminal'; sel.appendChild(placeholder);
          terminalsList.forEach(t=>{ const o=document.createElement('option'); o.value=t.id; o.textContent=`${t.name} — ${t.location}`; sel.appendChild(o); });
          sel.style.display = '';
          sel.disabled = false;
          if(who && who.ok){ info.textContent = `Detected role=${who.role}${who.role==='admin' ? ' (admin)' : ''}`; }
          else { info.textContent = `Detected role=anonymous`; }
          sel.parentNode.insertBefore(info, sel);
        }
      }

      form.addEventListener('submit', async (e)=>{
        e.preventDefault();
        const fd = new FormData(form);
        const payload = {
          type: typeFilter,
          location: fd.get('location') || '',
          name: fd.get('name'),
          plate: fd.get('plate'),
          notes: fd.get('notes') || '',
          gps_number: fd.get('gps_number') || '',
          vin_number: fd.get('vin_number') || ''
        };
        // prefer FormData terminal_id (covers hidden input for terminal users); fallback to select
        let termVal = fd.get('terminal_id');
        if(!termVal){ const sel2 = form.querySelector('select[name="terminal_id"]'); if(sel2 && sel2.value) termVal = sel2.value; }
        if(termVal) payload.terminal_id = Number(termVal);
        try{
          const created = await addVehicle(payload);
          data.push(created);
          toast(`${typeLabel(typeFilter)} added`);
          form.reset();
          refresh();
          const listTab = document.querySelector('[data-tab="list"]');
          if(listTab) listTab.click();
          // show the Open Assigned Terminal link if we can determine the assigned terminal
          let assignedId = payload.terminal_id;
          if(!assignedId){
            const term = terminalsList.find(t => (t.location||'').toLowerCase().includes((created.location||'').toLowerCase()) || (t.name||'').toLowerCase().includes((created.location||'').toLowerCase()));
            if(term) assignedId = term.id;
          }
          const createdLink = document.getElementById('createdLink');
          if(createdLink && assignedId){ createdLink.style.display='inline-block'; createdLink.href = '/terminals/' + assignedId; createdLink.textContent = `Open Assigned Terminal (${assignedId})`; }
        }catch(err){
          toast('Error adding item');
          console.error(err);
        }
      });
    }

    // Export CSV button wiring (if present)
    const exportBtn = document.getElementById('exportCsvBtn');
    if(exportBtn){
      exportBtn.addEventListener('click', async ()=>{
        try{
          const url = '/api/vehicles/export' + (typeFilter ? '?type=' + (typeFilter==='truck' ? 'truck' : 'trailer') : '');
          const r = await fetch(url, {credentials:'same-origin'});
          if(!r.ok){ toast('Export failed'); return; }
          const txt = await r.text();
          const blob = new Blob([txt], {type: 'text/csv'});
          const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = (typeFilter==='truck'?'trucks':'vehicles') + '.csv'; document.body.appendChild(a); a.click(); a.remove(); URL.revokeObjectURL(a.href);
        }catch(e){ toast('Export failed'); }
      });
    }

    refresh();
  };

})();
