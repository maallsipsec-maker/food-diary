// Szerverkapcsolat: API-hívás és az állapot betöltése. A megjelenítést main.js köti be (onData).
import {S,SHARE} from './model.js';
import {setStatus} from './util.js';

export async function api(method,url,body){
  const r=await fetch(url,{method,headers:body?{'Content-Type':'application/json'}:{},
    body:body?JSON.stringify(body):undefined,credentials:'same-origin',cache:'no-store'});
  if(r.status===401&&!SHARE){ location.replace('/login'); }
  if(!r.ok){ const e=new Error('http '+r.status); e.status=r.status; throw e; }
  return r.status===204?null:r.json();
}

let handlers={render(){},shareGone(){}};
// render: új adat jött; shareGone: a megosztó link lejárt vagy visszavonták
export function onData(h){ handlers={...handlers,...h}; }

const PROFILE_KEY='naplo.profil';   // a kiválasztott profil eszközönként megmarad
const savedProfile=()=>{ try{ return localStorage.getItem(PROFILE_KEY)||''; }catch(_){ return ''; } };

// A kiválasztott profil bejegyzéseit teszi S.entries-be; minden nézet ebből dolgozik.
export function applyProfile(id){
  if(SHARE){ S.entries=S.all; S.phases=S.allPhases; return; }   // megosztó link: a szerver már csak egy gyereket küld
  const ids=S.profiles.map(p=>p.id);
  S.profile=ids.includes(id)?id:ids.includes(S.profile)?S.profile:ids.includes(savedProfile())?savedProfile():(ids[0]||'');
  try{ localStorage.setItem(PROFILE_KEY,S.profile); }catch(_){}
  const p=S.profiles.find(x=>x.id===S.profile);
  S.childName=p?p.name:'';
  S.entries=S.all.filter(e=>e.profile===S.profile);
  S.phases=S.allPhases.filter(ph=>ph.profile===S.profile);
  S.pendingDelete=null;
}

let lastSig='';
export async function load(){
  try{
    const d=await api('GET',SHARE?'/api/shared/'+SHARE:'/api/state');
    const sig=JSON.stringify(d);
    S.me=d.me||'';
    S.authMode=d.authMode||'none';
    if(sig!==lastSig||!S.loaded){        // csak változáskor rajzol újra (15 mp-es lekérdezés)
      lastSig=sig;
      S.allPhases=d.phases||[];
      S.all=d.entries.filter(e=>typeof e.at==='string'&&(e.type==='meal'||e.type==='symptom'||e.type==='stool'));
      if(SHARE) S.childName=d.child||''; else S.profiles=d.profiles||[];
      applyProfile();
      S.loaded=true;
      handlers.render();
    }
    setStatus('');
  }catch(e){
    if(!S.loaded){ S.loaded=true; handlers.render(); }
    if(SHARE&&e.status===404){ S.all=S.entries=[]; lastSig=''; handlers.shareGone(); return; }
    setStatus(e.status===401?'Be kell jelentkezni.':'A szerver nem érhető el. Ami látszik, lehet, hogy nem friss.');
  }
}
