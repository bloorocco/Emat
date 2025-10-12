// simple modal confirm helper
window.EmatModal = (function(){
  function confirm(message){
    return new Promise((resolve)=>{
      const backdrop = document.createElement('div'); backdrop.className = 'modal-backdrop';
      const box = document.createElement('div'); box.className = 'modal';
      box.innerHTML = `<h3>Confirm</h3><div>${message}</div><div class="modal-actions"><button class="btn ghost" id="modalCancel">Cancel</button><button class="btn primary" id="modalOk">OK</button></div>`;
      backdrop.appendChild(box);
      document.body.appendChild(backdrop);
      function cleanup(){ backdrop.remove(); }
      box.querySelector('#modalCancel').addEventListener('click', ()=>{ cleanup(); resolve(false); });
      box.querySelector('#modalOk').addEventListener('click', ()=>{ cleanup(); resolve(true); });
    });
  }
  return { confirm };
})();
