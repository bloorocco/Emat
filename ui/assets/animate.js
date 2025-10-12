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

  function animateContainer(el, opts){
    if(!el) return;
    ready.then(motion=>{
      if(!motion) return;
      const items = Array.from(el.children).filter(c=>c.nodeType===1);
      items.forEach((it)=>{ it.style.opacity = '0'; it.style.transform = 'translateY(8px)'; });
      items.forEach((it, idx)=>{
        motion.animate(it, { opacity: [0,1], transform: ['translateY(8px)','translateY(0px)'] }, { delay: (idx * (opts && opts.stagger || 40))/1000, duration: (opts && opts.duration) || 0.45, easing: 'ease' });
      });
    }).catch(()=>{});
  }

  function animateModalOpen(overlay, box){
    if(!overlay || !box) return;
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
})();
