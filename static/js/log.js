// Napló nézet: bejegyzések napokra bontva, szűrés, szerkesztés/törlés gombok.
import {$,$$,h,fmtTime,dayLabel,todayStr,toast} from './util.js';
import {S,SEV,BRISTOL,bristolAbnormal,showTags,isSymptom,relText,phaseLabel,phasesOn,phaseDay} from './model.js';
import {api,load} from './data.js';
import {openSheet} from './form.js';

function mealBody(e){
  const hasBadges=(e.allergens||[]).length||(e.traces||[]).length||(e.triggers||[]).length||!!e.source;
  return h('div',{class:'body'},
    h('div',{class:'title'},e.food,e.firstTime?h('span',{class:'badge'},'első alkalom'):null),
    e.brand?h('div',{class:'sub'},e.brand):null,
    hasBadges?h('div',{class:'algs'},
      e.source?h('span',{class:'alg src'},e.source):null,
      (e.allergens||[]).map(a=>h('span',{class:'alg'},a)),
      (e.triggers||[]).map(tr=>h('span',{class:'alg trig'},tr)),
      (e.traces||[]).map(a=>h('span',{class:'alg trace'},a+' (nyomokban)'))):null,
    (e.amount||e.prep)?h('div',{class:'meta'},[e.amount,e.prep].filter(Boolean).join(' · ')):null,
    e.notes?h('div',{class:'note'},e.notes):null);
}
function symptomBody(e){
  const meta=[relText(e),e.duration?'tartott: '+e.duration:''].filter(Boolean);
  return h('div',{class:'body'},
    h('span',{class:'sev'},SEV[e.severity]||''),
    h('div',{class:'tags'},showTags(e).map(x=>h('span',{class:'tag'},x))),
    meta.length?h('div',{class:'meta'},meta.join(' · ')):null,
    e.action?h('div',{class:'meta'},'Teendő: '+e.action):null,
    e.notes?h('div',{class:'note'},e.notes):null);
}
function stoolBody(e){
  return h('div',{class:'body'},
    h('div',{class:'tags'},h('span',{class:'tag bristol'},BRISTOL[e.bristol]||'')),
    h('div',{class:'meta'},bristolAbnormal(e.bristol)?'kóros állag, tünetként számít':'normál'),
    e.notes?h('div',{class:'note'},e.notes):null);
}
function entryFoot(e){
  const foot=h('div',{class:'foot'});
  foot.append(h('span',null,e.by?'rögzítette: '+(e.by===S.me?'te':e.by):''));
  if(!S.canWrite) return foot;
  if(S.pendingDelete===e.id){
    foot.append(h('span',{class:'confirm'},'Biztosan törlöd?',
      h('button',{type:'button',class:'link danger',onclick:()=>doDelete(e.id)},'Igen, törlöm'),
      h('button',{type:'button',class:'link',onclick:()=>{S.pendingDelete=null;renderLog()}},'Mégsem')));
  } else {
    foot.append(h('button',{type:'button',class:'link',onclick:()=>openSheet(e.type,e)},'Szerkesztés'),
      h('button',{type:'button',class:'link danger',onclick:()=>{S.pendingDelete=e.id;renderLog()}},'Törlés'));
  }
  return foot;
}
function entryEl(e){
  const body=e.type==='meal'?mealBody(e):e.type==='stool'?stoolBody(e):symptomBody(e);
  body.append(entryFoot(e));
  const sevCls=e.type==='symptom'?' sev'+(e.severity||1):'';
  return h('article',{class:'entry '+e.type+sevCls},h('div',{class:'time'},fmtTime(new Date(e.at))),body);
}

function emptyState(){
  return h('div',{class:'empty'},
    h('h2',null,'Még nincs bejegyzés'),
    h('p',null,'Az első étkezés után napokra bontva jelenik meg itt minden. Rögzítsetek minden evést, a tünetmentes napokat is: az orvosnak az is információ.'),
    h('ul',null,
      h('li',null,'a pontos termék és az összetevők, ahogy a csomagoláson áll'),
      h('li',null,'mennyit evett és hogyan készült'),
      h('li',null,'mikor kezdődött a tünet az evéshez képest'),
      h('li',null,'mennyire volt erős és meddig tartott')),
    S.canWrite?h('p',null,'Az alsó sávban az Étkezés gombbal kezdhetitek.'):h('p',null,'Csak olvasási jogod van ehhez a naplóhoz.'));
}

const phaseChip=(ph,key)=>h('span',{class:'phase-chip '+ph.kind},phaseLabel(ph)+' · '+phaseDay(ph,key)+'. nap');

// A ma futó szakaszok a napló tetején
function renderPhaseNow(){
  const box=$('#phaseNow'), today=todayStr(), act=S.loaded?phasesOn(today):[];
  box.replaceChildren(...act.map(ph=>phaseChip(ph,today)));
  box.hidden=!act.length;
}

export function renderLog(){
  renderPhaseNow();
  const root=$('#log'); root.replaceChildren();
  $$('#filters .pill').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.f===S.filter)));
  if(!S.loaded){ root.append(h('p',{class:'hint'},'Napló betöltése…')); return; }
  if(!S.entries.length){ root.append(emptyState()); return; }
  let list=S.entries;
  if(S.filter==='meal') list=list.filter(e=>e.type==='meal');
  if(S.filter==='symptom') list=list.filter(e=>e.type==='symptom');
  if(S.filter==='stool') list=list.filter(e=>e.type==='stool');
  const byDay=new Map();
  for(const e of list){ const k=e.at.slice(0,10); if(!byDay.has(k)) byDay.set(k,[]); byDay.get(k).push(e); }
  let days=[...byDay.entries()];
  if(S.filter==='symday') days=days.filter(([,es])=>es.some(isSymptom));
  if(!days.length){ root.append(h('p',{class:'hint'},'Ebben a szűrésben nincs bejegyzés.')); return; }
  // Alapból csak a mai nap nyitott (ha ma még nincs bejegyzés, a legutóbbi); a többi napnak csak a fejléce
  // és az összegzése látszik, kattintásra nyílik. A kézzel nyitott/csukott napokat S.dayOpen tartja meg
  // újrarajzoláskor; „Minden nap kinyitása” módban (S.allDays) minden nyitva.
  const today=todayStr(), defKey=byDay.has(today)?today:days[0][0];
  for(const [key,es] of days){
    const nm=es.filter(e=>e.type==='meal').length, ns=es.filter(e=>e.type==='symptom').length, nst=es.filter(e=>e.type==='stool').length;
    const def=key===defKey, open=S.allDays||(S.dayOpen.has(key)?S.dayOpen.get(key):def);
    const card=h('details',{class:'day','data-day':key},
      h('summary',{class:'day-head'},h('h3',null,dayLabel(key),' ',phasesOn(key).map(ph=>phaseChip(ph,key))),
        h('span',{class:'day-count'},nm+' étkezés',ns?[' · ',h('span',{class:'s'},ns+' tünet')]:null,nst?' · '+nst+' széklet':null)));
    card.open=open;
    card.addEventListener('toggle',()=>{
      if(S.allDays) return;
      if(card.open===def) S.dayOpen.delete(key); else S.dayOpen.set(key,card.open);
    });
    [...es].reverse().forEach(e=>card.append(entryEl(e)));   // napon belül időrendben
    root.append(card);
  }
}

const ALL_KEY='naplo.allDays';
function syncAllDaysBtn(){ $('#allDays').textContent=S.allDays?'Csak a mai nap kinyitva':'Minden nap kinyitása'; }

async function doDelete(id){
  S.pendingDelete=null;
  try{ await api('DELETE','/api/entries/'+encodeURIComponent(id)); toast('Törölve'); await load(); }
  catch(_){ toast('A törlés nem sikerült.'); renderLog(); }
}

export function initLog(){
  try{ S.allDays=localStorage.getItem(ALL_KEY)==='1'; }catch(_){}
  syncAllDaysBtn();
  $('#allDays').addEventListener('click',()=>{
    S.allDays=!S.allDays; S.dayOpen.clear();
    try{ S.allDays?localStorage.setItem(ALL_KEY,'1'):localStorage.removeItem(ALL_KEY); }catch(_){}
    syncAllDaysBtn(); renderLog();
  });
  $('#filters').addEventListener('click',ev=>{ const b=ev.target.closest('.pill'); if(!b) return; S.filter=b.dataset.f; renderLog(); });
}
