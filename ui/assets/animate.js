(function(){
  // Load Motion One (small runtime from the Framer team) and expose helpers.
  function loadMotion(){
    return new Promise((resolve,reject)=>{
      if(window.motion) return resolve(window.motion);
      const s = document.createElement('script');
      s.src = 'https://cdn.jsdelivr.net/npm/@motionone/dom/dist/motion.min.js';
      s.async = true;
      s.onload = function(){ if(window.motion) resolve(window.motion); else reject(new Error('motion not available')); };
      s.onerror = function(e){ reject(e); };
      document.head.appendChild(s);
    });
  }

  const ready = loadMotion().catch(()=>null);

  // Respect prefers-reduced-motion: if user requests reduced motion, don't load heavy animations
  const prefersReduced = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  function animateContainer(el, opts){
    if(!el) return;
    // If user prefers reduced motion or motion lib failed to load, fallback to CSS class-based entrance
    if(prefersReduced){
      const items = Array.from(el.children).filter(c=>c.nodeType===1);
      items.forEach(it=> it.classList.add('enter-fade'));
      // force reflow then add .in to trigger transition
      requestAnimationFrame(()=> setTimeout(()=> items.forEach((it, idx)=> setTimeout(()=> it.classList.add('in'), idx * (opts && opts.stagger || 40)), 0)));
      return;
    }

    ready.then(motion=>{
      if(!motion){
        // fallback to CSS entrance if motion lib isn't available
        const items = Array.from(el.children).filter(c=>c.nodeType===1);
        items.forEach(it=> it.classList.add('enter-fade'));
        requestAnimationFrame(()=> setTimeout(()=> items.forEach((it, idx)=> setTimeout(()=> it.classList.add('in'), idx * (opts && opts.stagger || 40)), 0)));
        return;
      }
      const items = Array.from(el.children).filter(c=>c.nodeType===1);
      items.forEach((it)=>{ it.style.opacity = '0'; it.style.transform = 'translateY(8px)'; });
      items.forEach((it, idx)=>{
        motion.animate(it, { opacity: [0,1], transform: ['translateY(8px)','translateY(0px)'] }, { delay: (idx * (opts && opts.stagger || 40))/1000, duration: (opts && opts.duration) || 0.45, easing: 'ease' });
      });
    }).catch(()=>{});
  }

  function animateModalOpen(overlay, box){
    if(!overlay || !box) return;
    if(prefersReduced){
      overlay.style.opacity = '1';
      box.style.opacity = '1';
      box.style.transform = 'none';
      return;
    }
    ready.then(motion=>{
      if(!motion) return;
      overlay.style.opacity = '0';
      box.style.opacity = '0';
      box.style.transform = 'translateY(10px) scale(.995)';
      motion.animate(overlay, { opacity: [0,1] }, { duration: 0.18 });
      motion.animate(box, { opacity: [0,1], transform: ['translateY(10px) scale(.995)','translateY(0px) scale(1)'] }, { duration: 0.26, easing: 'ease' });
    }).catch(()=>{});
  }

  // gentle fade-out for modal removal
  function animateModalClose(overlay, box){
    if(!overlay) return;
    if(prefersReduced){ overlay.remove(); return; }
    ready.then(motion=>{
      if(!motion){ overlay.remove(); return; }
      try{
        motion.animate(box || overlay, { opacity: [1,0], transform: ['translateY(0px)','translateY(6px)'] }, { duration: 0.18 }).finished.then(()=> overlay.remove()).catch(()=> overlay.remove());
      }catch(e){ overlay.remove(); }
    }).catch(()=>{ overlay.remove(); });
  }

  // Expose a small API
  window.EmatMotion = {
    ready,
    animateContainer,
    animateModalOpen,
    animateModalClose
  };

  // Add touch/pointer fallback to simulate hover on touch devices
  function enableTouchHoverFallback(selector){
    if(typeof window === 'undefined') return;
    const motionOverride = (function(){ try{ return localStorage.getItem('emat_motion_override') === '1'; }catch(e){return false;} })();
    if(prefersReduced && !motionOverride) return; // skip for reduced-motion users unless they explicitly override
    const attach = ()=>{
      const items = Array.from(document.querySelectorAll(selector || '.card, .panel, .box, .widget'));
      items.forEach(el=>{
        if(el._touchHoverAttached) return; el._touchHoverAttached = true;
        // touchstart: add pop immediately
        el.addEventListener('touchstart', ()=> el.classList.add('pop'), {passive:true});
        el.addEventListener('touchend', ()=> el.classList.remove('pop'));
        el.addEventListener('touchcancel', ()=> el.classList.remove('pop'));
        // pointerdown for stylus/mouse on some devices
        el.addEventListener('pointerdown', (e)=>{ if(e.pointerType === 'touch') el.classList.add('pop'); }, {passive:true});
        el.addEventListener('pointerup', (e)=>{ if(e.pointerType === 'touch') el.classList.remove('pop'); });
        // mouse fallback: add pop on mouseenter/mouseleave to guarantee hover effect
        el.addEventListener('mouseenter', (e)=>{ if(e.pointerType === 'mouse' || !e.pointerType) el.classList.add('pop'); });
        el.addEventListener('mouseleave', (e)=>{ if(e.pointerType === 'mouse' || !e.pointerType) el.classList.remove('pop'); });
      });
    };
    // observe for dynamically added elements and re-run attach
    const observer = new MutationObserver((mutations)=>{
      let found = false;
      for(const m of mutations){
        if(m.addedNodes && m.addedNodes.length){ found = true; break; }
      }
      if(found) attach();
    });
    if(document.body) observer.observe(document.body, { childList:true, subtree:true });
    if(document.readyState === 'loading') document.addEventListener('DOMContentLoaded', attach); else attach();
  }

  // Auto-enable for core interactive panels
  enableTouchHoverFallback('.card, .panel, .box, .widget, .btn');

  // Create a small floating toggle so users can explicitly enable motion
  (function createMotionToggle(){
    try{
      if(typeof document === 'undefined') return;
      const key = 'emat_motion_override';
      const val = localStorage.getItem(key);
      const on = val === '1';
      const btn = document.createElement('button');
      btn.className = 'motion-toggle';
      btn.setAttribute('aria-label','Toggle motion');
      btn.textContent = on ? 'Motion: ON' : 'Motion: OFF';
      if(on) document.documentElement.classList.add('motion-override');
      btn.dataset.on = on ? '1' : '0';
      btn.addEventListener('click', ()=>{
        const next = btn.dataset.on === '1' ? '0' : '1';
        btn.dataset.on = next; btn.textContent = next === '1' ? 'Motion: ON' : 'Motion: OFF';
        if(next === '1') document.documentElement.classList.add('motion-override'); else document.documentElement.classList.remove('motion-override');
        try{ localStorage.setItem(key, next); }catch(e){}
      });
      document.addEventListener('DOMContentLoaded', ()=> document.body.appendChild(btn));
      if(document.readyState !== 'loading') document.body.appendChild(btn);
    }catch(e){ /* noop */ }
  })();
})();
