// Téma: automatikus (rendszer szerint) / világos / sötét. Böngészőnként megjegyzi.
// Sima (nem module) script a <head>-ben, hogy betöltéskor ne villanjon fel a másik téma.
(function(){
  var KEY='naplo.theme';
  function get(){ try{ return localStorage.getItem(KEY)||''; }catch(_){ return ''; } }
  function apply(t){
    if(t==='light'||t==='dark') document.documentElement.setAttribute('data-theme',t);
    else document.documentElement.removeAttribute('data-theme');
  }
  // ikonos választó: a kiválasztott gomb aria-pressed="true"
  function mark(t){
    var g=document.getElementById('themeSel'); if(!g) return;
    var bs=g.querySelectorAll('button[data-t]');
    for(var i=0;i<bs.length;i++) bs[i].setAttribute('aria-pressed', bs[i].getAttribute('data-t')===t ? 'true' : 'false');
  }
  apply(get());
  document.addEventListener('DOMContentLoaded',function(){
    var g=document.getElementById('themeSel');
    if(!g) return;
    mark(get());
    g.addEventListener('click',function(e){
      var b=e.target.closest('button[data-t]'); if(!b) return;
      var t=b.getAttribute('data-t');
      try{ if(t) localStorage.setItem(KEY,t); else localStorage.removeItem(KEY); }catch(_){}
      apply(t); mark(t);
    });
  });
  // másik fülön átállítva itt is kövesse
  window.addEventListener('storage',function(e){
    if(e.key!==KEY) return;
    apply(e.newValue||''); mark(e.newValue||'');
  });
})();
