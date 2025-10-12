(function(){
  const Drivers = {
    async init(){
      try{
        const who = await fetch('/api/drivers/whoami', {credentials:'same-origin'}).then(r=>r.json()).catch(()=>null);
        if(!who || !who.ok){ window.location = '/drivers/login.html'; return; }
        this.driver_id = who.driver_id;
        // fetch driver info
        const d = await fetch('/api/drivers').then(r=>r.json()).catch(()=>[]);
        const me = d.find(x => x.id === this.driver_id) || { name: 'Driver' };
        document.getElementById('driverName').textContent = me.name || 'Driver';
        document.getElementById('driverStatus').textContent = `Badge: ${me.badge || '<unknown>'}`;
        document.getElementById('accountBox').innerHTML = `<div><strong>${me.name}</strong><div class="muted">ID: ${me.id}</div><div id="tokenBox" class="muted">Tokens: ...</div></div>`;
        this.refreshLists();
        this.bind();
        this.refreshTokensAndRewards();
      }catch(e){ console.error(e); window.location = '/drivers/login.html'; }
    },
    bind(){
      document.getElementById('startShift').addEventListener('click', async ()=>{
        try{
          const r = await fetch(`/api/drivers/${this.driver_id}/shifts`, { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({ notes: 'Shift start via portal' }), credentials: 'same-origin'});
          const j = await r.json(); if(!r.ok){ alert('Start failed'); return; }
          this.refreshLists();
        }catch(e){ alert('Start failed'); }
      });
      document.getElementById('endShift').addEventListener('click', async ()=>{
        try{
          // attempt to end the most recent open shift
          const shifts = await fetch(`/api/drivers/${this.driver_id}/shifts`, {credentials:'same-origin'}).then(r=>r.json()).catch(()=>[]);
          const open = shifts.filter(s => !s.end_ts).sort((a,b)=> b.start_ts.localeCompare(a.start_ts));
          if(!open.length){ alert('No open shifts'); return; }
          const sid = open[0].id;
          const r = await fetch(`/api/shifts/${sid}/end`, { method: 'POST', credentials: 'same-origin' });
          if(!r.ok){ alert('End failed'); return; }
          this.refreshLists();
        }catch(e){ alert('End failed'); }
      });
      document.getElementById('bonusForm').addEventListener('submit', async (e)=>{
        e.preventDefault();
        const amount = parseFloat(document.getElementById('bonusAmount').value || '0');
        const notes = document.getElementById('bonusNotes').value || '';
        if(!amount || amount <= 0){ alert('Enter amount'); return; }
        try{
          const r = await fetch(`/api/drivers/${this.driver_id}/bonuses`, { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({ amount, notes }), credentials: 'same-origin' });
          if(!r.ok){ alert('Add bonus failed'); return; }
          document.getElementById('bonusAmount').value = '';
          document.getElementById('bonusNotes').value = '';
          this.refreshLists();
        }catch(e){ alert('Add bonus failed'); }
      });
      document.getElementById('logoutBtn').addEventListener('click', async ()=>{
        try{ await fetch('/api/drivers/logout', { method: 'POST', credentials: 'same-origin' }); }catch(e){}
        window.location = '/drivers/login.html';
      });
    },
    async refreshLists(){
      try{
        const shifts = await fetch(`/api/drivers/${this.driver_id}/shifts`, { credentials: 'same-origin' }).then(r=>r.json()).catch(()=>[]);
        const bonuses = await fetch(`/api/drivers/${this.driver_id}/bonuses`, { credentials: 'same-origin' }).then(r=>r.json()).catch(()=>[]);
        const sEl = document.getElementById('shiftsList');
        if(!shifts || !shifts.length) sEl.innerHTML = '<div class="empty">No shifts yet</div>'; else sEl.innerHTML = shifts.map(s => `<div style="padding:8px;border-bottom:1px solid #f0f2f5">Start: ${s.start_ts}${s.end_ts?'<br/>End: '+s.end_ts:''}<div class="muted">${s.notes||''}</div></div>`).join('');
        const bEl = document.getElementById('bonusesList');
        if(!bonuses || !bonuses.length) bEl.innerHTML = '<div class="empty">No bonuses yet</div>'; else bEl.innerHTML = bonuses.map(b => `<div style="padding:8px;border-bottom:1px solid #f0f2f5">${b.ts} — $${Number(b.amount).toFixed(2)}<div class="muted">${b.notes||''}</div></div>`).join('');
      }catch(e){ console.error(e); }
    }
    ,
    async refreshTokensAndRewards(){
      try{
        const pts = await fetch(`/api/drivers/${this.driver_id}/points`, { credentials: 'same-origin' }).then(r=>r.json()).catch(()=>null);
        const pEl = document.getElementById('tokenBox');
        if(pts && pts.ok){ pEl.textContent = `Tokens: ${pts.points}`; } else { pEl.textContent = 'Tokens: -'; }
        // fetch rewards catalog
        const rewards = await fetch('/api/rewards', { credentials: 'same-origin' }).then(r=>r.json()).catch(()=>[]);
        // render rewards list in account box
        const acct = document.getElementById('accountBox');
        let html = acct.innerHTML;
        html += '<div style="margin-top:8px"><h4>Rewards</h4>';
        if(!rewards || !rewards.length) html += '<div class="empty">No rewards</div>';
        else{
          html += '<div>' + rewards.map(r => `<div style="padding:6px;border-bottom:1px solid #f0f2f5"><strong>${r.name}</strong> <div class="muted">Cost: ${r.cost} pts</div><div style="margin-top:6px"><button class="btn subtle redeemBtn" data-rid="${r.id}">Redeem</button></div></div>`).join('') + '</div>';
        }
        html += '</div>';
        acct.innerHTML = html;
        // bind redeem buttons
        Array.from(document.getElementsByClassName('redeemBtn')).forEach(btn=>{
          btn.addEventListener('click', async (e)=>{
            const rid = btn.getAttribute('data-rid');
            if(!confirm('Redeem this reward?')) return;
            try{
              const r = await fetch(`/api/drivers/${this.driver_id}/redeem`, { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({ reward_id: parseInt(rid) }), credentials: 'same-origin' });
              const j = await r.json();
              if(!r.ok){ alert('Redeem failed: ' + (j.detail || j.error || JSON.stringify(j))); return; }
              alert('Redeemed! Points remaining: ' + j.points_remaining);
              this.refreshTokensAndRewards();
              this.refreshLists();
            }catch(err){ alert('Redeem failed'); }
          })
        })
      }catch(e){ console.error(e); }
    }
  };
  window.Drivers = Drivers;
})();
