// Rögzítő/szerkesztő űrlap (alsó lap): étkezés és tünet.
import {$,$$,h,fmtTime,fmtDelay,nowValue,toast} from './util.js';
import {S,TAGS,ALLERGENS,TRIGGERS,SOURCES,mealById} from './model.js';
import {api,load} from './data.js';

/* ---------- választók felépítése (egyszer, induláskor) ---------- */
function buildTags(){
  const box=$('#tagBox');
  for(const g of TAGS){
    box.append(h('fieldset',{class:'tagGroup'+(g.danger?' danger':'')},
      h('legend',null,g.g),
      h('div',{class:'chips'},g.items.map(t=>h('label',{class:'chip'},
        h('input',{type:'checkbox',name:'tag',value:t,'data-danger':g.danger?'1':null}),h('span',null,t))))));
  }
}
function buildAllergens(){
  for(const [box,name,list] of [['#algBox','alg',ALLERGENS],['#trigBox','trig',TRIGGERS],['#trcBox','trc',ALLERGENS]])
    $(box).append(...list.map(a=>h('label',{class:'chip'},h('input',{type:'checkbox',name,value:a}),h('span',null,a))));
  // eredet: egy választható; a már kijelöltre újra kattintva törlődik
  $('#srcBox').append(...SOURCES.map(v=>h('label',{class:'chip'},h('input',{type:'radio',name:'source',value:v}),h('span',null,v))));
}
let srcWasChecked=false;
function onSrcDown(ev){ const i=ev.target.closest('label')?.querySelector('input'); srcWasChecked=!!(i&&i.checked); }
function onSrcClick(ev){ if(ev.target.matches('input')&&srcWasChecked){ ev.target.checked=false; srcWasChecked=false; } }
function refreshFoodList(){
  const names=[...new Set(S.entries.filter(e=>e.type==='meal').map(e=>e.food))].slice(0,80);
  $('#foodList').replaceChildren(...names.map(n=>h('option',{value:n})));
}

/* ---------- tünet: melyik étkezés után ---------- */
// A tünet előtti 24 óra étkezései; 3 órán belül a legutóbbit előválasztja, ha a felhasználó nem választott.
function refreshMeals(want){
  const sel=$('#fRel'), at=new Date($('#fAt').value);
  const keep=want!==undefined?want:(S.relTouched?sel.value:null);
  sel.replaceChildren(h('option',{value:''},'Nem tudom / nem köthető étkezéshez'));
  if(isNaN(at)){ updateDelay(); return; }
  const cands=S.entries.filter(e=>e.type==='meal').filter(m=>{
    const diff=at-new Date(m.at); return (diff>=0&&diff<=864e5)||m.id===keep;
  }).sort((a,b)=>b.at.localeCompare(a.at));
  for(const m of cands){
    const dm=Math.round((at-new Date(m.at))/6e4);
    sel.append(h('option',{value:m.id},fmtTime(new Date(m.at))+' · '+m.food+(dm>=0?' ('+fmtDelay(dm)+' előtte)':'')));
  }
  if(keep!==null) sel.value=keep;
  else if(cands.length&&(at-new Date(cands[0].at))<=3*36e5&&at-new Date(cands[0].at)>=0) sel.value=cands[0].id;
  updateDelay();
}
function updateDelay(){
  const id=$('#fRel').value, at=new Date($('#fAt').value), m=id?mealById(id):null, el=$('#delayInfo');
  if(!m||isNaN(at)){ el.textContent=''; return; }
  const dm=Math.round((at-new Date(m.at))/6e4);
  el.textContent=dm>=0?'Az evés óta kb. '+fmtDelay(dm)+' telt el.':'A tünet időpontja az étkezés előtt van, ellenőrizd az időpontokat.';
}
const updateRedFlag=()=>{ $('#redFlag').hidden=!$$('#tagBox input[data-danger]:checked').length; };

/* ---------- megnyitás, kitöltés ---------- */
const setChecked=(sel,values)=>$$(sel).forEach(i=>{i.checked=(values||[]).includes(i.value)});

export function openSheet(mode,entry){
  S.mode=mode; S.editing=entry?entry.id:null; S.relTouched=!!entry;
  $('#f').reset();
  $$('#tagBox input,#algBox input,#trigBox input,#trcBox input,#srcBox input').forEach(i=>{i.checked=false});
  $('#trcBox').closest('details').open=false;
  $('#formError').hidden=true; $('#redFlag').hidden=true;
  $('#mealFields').hidden=mode!=='meal'; $('#symFields').hidden=mode!=='symptom'; $('#stoolFields').hidden=mode!=='stool';
  $('#sheetTitle').textContent={meal:'Étkezés',symptom:'Tünet',stool:'Széklet'}[mode]+(entry?' szerkesztése':' rögzítése');
  $('#fAt').value=entry?entry.at:nowValue();
  refreshFoodList();
  if(mode==='meal'&&entry){
    $('#fFood').value=entry.food||''; $('#fBrand').value=entry.brand||''; $('#fAmount').value=entry.amount||'';
    $('#fPrep').value=entry.prep||''; $('#fFirst').checked=!!entry.firstTime;
    setChecked('#algBox input',entry.allergens);
    setChecked('#trigBox input',entry.triggers);
    setChecked('#srcBox input',[entry.source]);
    setChecked('#trcBox input',entry.traces);
    if((entry.traces||[]).length) $('#trcBox').closest('details').open=true;
  }
  if(mode==='symptom'){
    if(entry){
      setChecked('#tagBox input',entry.tags);
      $('#fOther').value=entry.other||'';
      $('#fDur').value=entry.duration||''; $('#fAction').value=entry.action||'';
      const r=$('input[name=sev][value="'+entry.severity+'"]'); if(r) r.checked=true;
    }
    refreshMeals(entry?(entry.mealId||''):undefined);
    updateRedFlag();
  }
  if(mode==='stool') $('#fBristol').value=entry?String(entry.bristol):'';
  $('#fNotes').value=entry?(entry.notes||''):'';
  $('#sheet').hidden=false;
  ({meal:$('#fFood'),symptom:$('#fAt'),stool:$('#fBristol')})[mode].focus();
}
function closeSheet(){ $('#sheet').hidden=true; S.editing=null; }
function formError(t){ const el=$('#formError'); el.textContent=t; el.hidden=false; }

/* ---------- mentés ---------- */
// Az űrlapból összerakja a bejegyzést; hibánál a hibaszöveget adja vissza.
function readForm(at){
  const checked=sel=>$$(sel+' input:checked').map(i=>i.value);
  if(S.mode==='meal'){
    const food=$('#fFood').value.trim();
    if(!food) return {error:'Írd be, mit evett.'};
    return {data:{type:'meal',at,food,brand:$('#fBrand').value.trim(),amount:$('#fAmount').value.trim(),
      prep:$('#fPrep').value,firstTime:$('#fFirst').checked,
      allergens:checked('#algBox'),triggers:checked('#trigBox'),traces:checked('#trcBox'),source:checked('#srcBox')[0]||'',
      notes:$('#fNotes').value.trim()}};
  }
  if(S.mode==='stool'){
    const bristol=Number($('#fBristol').value);
    if(!bristol) return {error:'Válaszd ki a széklet állagát.'};
    return {data:{type:'stool',at,bristol,notes:$('#fNotes').value.trim()}};
  }
  const tags=checked('#tagBox'), other=$('#fOther').value.trim();
  const sev=$('input[name=sev]:checked');
  if(!tags.length&&!other) return {error:'Jelölj meg legalább egy tünetet.'};
  if(!sev) return {error:'Válaszd ki, mennyire volt erős.'};
  const mealId=$('#fRel').value||null, m=mealId?mealById(mealId):null;
  const dm=m?Math.round((new Date(at)-new Date(m.at))/6e4):null;   // tartalék, ha az étkezést később törlik
  return {data:{type:'symptom',at,tags,other,severity:Number(sev.value),mealId,delayMin:dm,
    duration:$('#fDur').value,action:$('#fAction').value.trim(),notes:$('#fNotes').value.trim()}};
}

async function onSubmit(ev){
  ev.preventDefault();
  if(S.saving) return;
  const at=$('#fAt').value;
  if(!at||isNaN(new Date(at))) return formError('Add meg az időpontot.');
  const {data,error}=readForm(at);
  if(error) return formError(error);
  data.profile=S.profile;
  S.saving=true; $('#saveBtn').disabled=true;
  try{
    if(S.editing) await api('PUT','/api/entries/'+encodeURIComponent(S.editing),data);
    else await api('POST','/api/entries',data);
    S.dayOpen.set(at.slice(0,10),true);   // a mentett bejegyzés napja látszódjon a naplóban
    closeSheet(); toast('Mentve'); await load();
  }catch(_){
    formError('A mentés nem sikerült. Ellenőrizd a kapcsolatot, és próbáld újra.');
  }finally{ S.saving=false; $('#saveBtn').disabled=false; }
}

export function initForm(){
  buildTags(); buildAllergens();
  $('#addMeal').addEventListener('click',()=>openSheet('meal'));
  $('#addSym').addEventListener('click',()=>openSheet('symptom'));
  $('#addStool').addEventListener('click',()=>openSheet('stool'));
  $('#sheet').addEventListener('click',ev=>{ if(ev.target.closest('[data-close]')) closeSheet(); });
  document.addEventListener('keydown',ev=>{ if(ev.key==='Escape'&&!$('#sheet').hidden) closeSheet(); });
  $('#f').addEventListener('submit',onSubmit);
  $('#fAt').addEventListener('change',()=>{ if(S.mode==='symptom') refreshMeals(); });
  $('#fRel').addEventListener('change',()=>{ S.relTouched=true; updateDelay(); });
  $('#tagBox').addEventListener('change',updateRedFlag);
  $('#srcBox').addEventListener('pointerdown',onSrcDown);
  $('#srcBox').addEventListener('click',onSrcClick);
}
