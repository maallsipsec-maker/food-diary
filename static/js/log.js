// Napló nézet: bejegyzések napokra bontva, szűrés, szerkesztés/törlés gombok.
import {$,$$,h,fmtTime,dayLabel,todayStr,toast} from './util.js';
import {S,SEV,BRISTOL,bristolAbnormal,showTags,isSymptom,relText,phaseLabel,phasesOn,phaseDay} from './model.js';
import {api,load} from './data.js';
import {t,tv} from './i18n.js';
import {openSheet} from './form.js';

function mealBody(e){
  const hasBadges=(e.allergens||[]).length||(e.traces||[]).length||(e.triggers||[]).length||!!e.source;
  return h('div',{class:'body'},
    h('div',{class:'title'},e.food,e.firstTime?h('span',{class:'badge'},t('log.firstTime')):null),
    e.brand?h('div',{class:'sub'},e.brand):null,
    hasBadges?h('div',{class:'algs'},
      e.source?h('span',{class:'alg src'},tv('source',e.source)):null,
      (e.allergens||[]).map(a=>h('span',{class:'alg'},tv('alg',a))),
      (e.triggers||[]).map(tr=>h('span',{class:'alg trig'},tv('trig',tr))),
      (e.traces||[]).map(a=>h('span',{class:'alg trace'},t('log.trace',{a:tv('alg',a)})))):null,
    (e.amount||e.prep)?h('div',{class:'meta'},[e.amount,tv('prep',e.prep)].filter(Boolean).join(' · ')):null,
    e.notes?h('div',{class:'note'},e.notes):null);
}
function symptomBody(e){
  const meta=[relText(e),e.duration?t('log.lasted',{d:tv('dur',e.duration)}):''].filter(Boolean);
  return h('div',{class:'body'},
    h('span',{class:'sev'},SEV[e.severity]||''),
    h('div',{class:'tags'},showTags(e).map(x=>h('span',{class:'tag'},x))),
    meta.length?h('div',{class:'meta'},meta.join(' · ')):null,
    e.action?h('div',{class:'meta'},t('log.action',{a:e.action})):null,
    e.notes?h('div',{class:'note'},e.notes):null);
}
function stoolBody(e){
  return h('div',{class:'body'},
    h('div',{class:'tags'},h('span',{class:'tag bristol'},BRISTOL[e.bristol]||'')),
    h('div',{class:'meta'},bristolAbnormal(e.bristol)?t('log.stoolAbnormal'):t('log.stoolNormal')),
    e.notes?h('div',{class:'note'},e.notes):null);
}
function entryFoot(e){
  const foot=h('div',{class:'foot'});
  foot.append(h('span',null,e.by?t('log.by',{u:e.by===S.me?t('log.byYou'):e.by}):''));
  if(!S.canWrite) return foot;
  if(S.pendingDelete===e.id){
    foot.append(h('span',{class:'confirm'},t('common.confirmDelete'),
      h('button',{type:'button',class:'link danger',onclick:()=>doDelete(e.id)},t('common.yesDelete')),
      h('button',{type:'button',class:'link',onclick:()=>{S.pendingDelete=null;renderLog()}},t('common.cancel'))));
  } else {
    foot.append(h('button',{type:'button',class:'link',onclick:()=>openSheet(e.type,e)},t('common.edit')),
      h('button',{type:'button',class:'link danger',onclick:()=>{S.pendingDelete=e.id;renderLog()}},t('common.delete')));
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
    h('h2',null,t('log.empty.title')),
    h('p',null,t('log.empty.intro')),
    h('ul',null,['li1','li2','li3','li4'].map(k=>h('li',null,t('log.empty.'+k)))),
    h('p',null,S.canWrite?t('log.empty.write'):t('log.empty.readonly')));
}

const phaseChip=(ph,key)=>h('span',{class:'phase-chip '+ph.kind},t('phase.chip',{label:phaseLabel(ph),n:phaseDay(ph,key)}));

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
  if(!S.loaded){ root.append(h('p',{class:'hint'},t('log.loading'))); return; }
  if(!S.entries.length){ root.append(emptyState()); return; }
  let list=S.entries;
  if(S.filter==='meal') list=list.filter(e=>e.type==='meal');
  if(S.filter==='symptom') list=list.filter(e=>e.type==='symptom');
  if(S.filter==='stool') list=list.filter(e=>e.type==='stool');
  const byDay=new Map();
  for(const e of list){ const k=e.at.slice(0,10); if(!byDay.has(k)) byDay.set(k,[]); byDay.get(k).push(e); }
  let days=[...byDay.entries()];
  if(S.filter==='symday') days=days.filter(([,es])=>es.some(isSymptom));
  if(!days.length){ root.append(h('p',{class:'hint'},t('log.noMatch'))); return; }
  // Alapból csak a mai nap nyitott (ha ma még nincs bejegyzés, a legutóbbi); a többi napnak csak a fejléce
  // és az összegzése látszik, kattintásra nyílik. A kézzel nyitott/csukott napokat S.dayOpen tartja meg
  // újrarajzoláskor; „Minden nap kinyitása” módban (S.allDays) minden nyitva.
  const today=todayStr(), defKey=byDay.has(today)?today:days[0][0];
  for(const [key,es] of days){
    const nm=es.filter(e=>e.type==='meal').length, ns=es.filter(e=>e.type==='symptom').length, nst=es.filter(e=>e.type==='stool').length;
    const def=key===defKey, open=S.allDays||(S.dayOpen.has(key)?S.dayOpen.get(key):def);
    const card=h('details',{class:'day','data-day':key},
      h('summary',{class:'day-head'},h('h3',null,dayLabel(key),' ',phasesOn(key).map(ph=>phaseChip(ph,key))),
        h('span',{class:'day-count'},t('log.count.meals',{n:nm}),ns?[' · ',h('span',{class:'s'},t('log.count.syms',{n:ns}))]:null,nst?' · '+t('log.count.stools',{n:nst}):null)));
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
function syncAllDaysBtn(){ $('#allDays').textContent=S.allDays?t('log.allDays.on'):t('log.allDays.off'); }

async function doDelete(id){
  S.pendingDelete=null;
  try{ await api('DELETE','/api/entries/'+encodeURIComponent(id)); toast(t('common.deleted')); await load(); }
  catch(_){ toast(t('log.deleteFailed')); renderLog(); }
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
