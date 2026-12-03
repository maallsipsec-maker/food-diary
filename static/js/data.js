// Szerverkapcsolat: API-hívás és az állapot betöltése. A megjelenítést main.js köti be (onData).
import {S,SHARE} from './model.js';
import {$,setStatus} from './util.js';

export async function api(method,url,body){
  const r=await fetch(url,{method,headers:body?{'Content-Type':'application/json'}:{},
    body:body?JSON.stringify(body):undefined,credentials:'same-origin',cache:'no-store'});
  if(!r.ok){ const e=new Error('http '+r.status); e.status=r.status; throw e; }
  return r.status===204?null:r.json();
}

let handlers={render(){},shareGone(){}};
// render: új adat jött; shareGone: a megosztó link lejárt vagy visszavonták
export function onData(h){ handlers={...handlers,...h}; }

let lastSig='';
export async function load(){
  try{
    const d=await api('GET',SHARE?'/api/shared/'+SHARE:'/api/state');
    const sig=JSON.stringify(d);
    S.me=d.me||'';
    if(sig!==lastSig||!S.loaded){        // csak változáskor rajzol újra (15 mp-es lekérdezés)
      lastSig=sig; S.childName=d.child||'';
      S.entries=d.entries.filter(e=>typeof e.at==='string'&&(e.type==='meal'||e.type==='symptom'||e.type==='stool'));
      S.loaded=true;
      const inp=$('#childName'); if(document.activeElement!==inp) inp.value=S.childName;
      handlers.render();
    }
    setStatus('');
  }catch(e){
    if(!S.loaded){ S.loaded=true; handlers.render(); }
    if(SHARE&&e.status===404){ S.entries=[]; lastSig=''; handlers.shareGone(); return; }
    setStatus(e.status===401?'Be kell jelentkezni. Töltsd újra az oldalt.':'A szerver nem érhető el. Ami látszik, lehet, hogy nem friss.');
  }
}
