// Téma: automatikus (rendszer szerint) / világos / sötét. Böngészőnként megjegyzi.
// Sima (nem module) script a <head>-ben, hogy betöltéskor ne villanjon fel a másik téma.
(function(){
  var KEY='naplo.theme';
  function get(){ try{ return localStorage.getItem(KEY)||''; }catch(_){ return ''; } }
  function apply(t){
    if(t==='light'||t==='dark') document.documentElement.setAttribute('data-theme',t);
    else document.documentElement.removeAttribute('data-theme');
  }
  apply(get());
  document.addEventListener('DOMContentLoaded',function(){
    var sel=document.getElementById('themeSel');
    if(!sel) return;
    sel.value=get();
    sel.addEventListener('change',function(){
      try{ if(sel.value) localStorage.setItem(KEY,sel.value); else localStorage.removeItem(KEY); }catch(_){}
      apply(sel.value);
    });
  });
  // másik fülön átállítva itt is kövesse
  window.addEventListener('storage',function(e){
    if(e.key!==KEY) return;
    apply(e.newValue||'');
    var sel=document.getElementById('themeSel'); if(sel) sel.value=e.newValue||'';
  });
})();
