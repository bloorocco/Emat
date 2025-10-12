document.addEventListener('click', (e)=>{
  const link = e.target.closest('a[data-nav]');
  if(!link) return;
  const dest = link.getAttribute('data-nav');
  if(dest) window.location.href = dest;
});
