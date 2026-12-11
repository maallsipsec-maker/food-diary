// Eliminációs / visszavezetési szakaszok kezelése az Összesítő fülön: lista, új, szerkesztés, törlés.
import {$,h,todayStr,fmtDate,toast} from './util.js';
import {S,ALLERGENS,phaseLabel,phaseStats} from './model.js';
import {api,load} from './data.js';

let editing=null;      // szerkesztett szakasz id-je, 'new', vagy null (zárt űrlap)
let pendingDelete=null;

const fmtKey=k=>fmtDate(new Date(k+'T00:00'));
export const phaseRange=ph=>fmtKey(ph.start)+' – '+(ph.end?fmtKey(ph.end):'folyamatban');

// "Szakasz alatt: 2/14 tünetes nap · előtte ugyanannyi nap alatt: 6/14"
export function compareText(st){
  return 'Szakasz alatt: '+st.during.symDays+'/'+st.days+' tünetes nap'
    +' · előtte ugyanannyi nap alatt: '+st.before.symDays+'/'+st.days;
}

function phaseItem(ph){
  const st=phaseStats(ph);
  const foot=pendingDelete===ph.id
    ?h('span',{class:'confirm'},'Biztosan törlöd?',
      h('button',{type:'button',class:'link danger',onclick:()=>remove(ph.id)},'Igen, törlöm'),
      h('button',{type:'button',class:'link',onclick:()=>{pendingDelete=null;renderPhases()}},'Mégsem'))
    :[h('button',{type:'button',class:'link',onclick:()=>openForm(ph)},'Szerkesztés'),
      h('button',{type:'button',class:'link danger',onclick:()=>{pendingDelete=ph.id;renderPhases()}},'Törlés')];
  return h('li',{class:'phase '+ph.kind},
    h('div',{class:'phase-head'},h('b',null,phaseLabel(ph)),h('span',{class:'meta'},phaseRange(ph)+' · '+st.days+' nap')),
    h('div',{class:'meta'},compareText(st)),
    ph.kind==='elim'&&st.exposures.length
      ?h('div',{class:'warn'},'A szakasz alatt '+st.exposures.length+' étkezésben szerepelt: '
        +st.exposures.map(m=>fmtDate(new Date(m.at))+' '+m.food).join(', '))
      :null,
    ph.notes?h('div',{class:'note'},ph.notes):null,
    S.canWrite?h('div',{class:'foot'},foot):null);
}

export function renderPhases(){
  const list=$('#phaseList'); if(!list) return;
  list.replaceChildren(...(S.phases.length?S.phases.map(phaseItem):[h('li',{class:'hint'},'Még nincs szakasz. Ha az orvos elhagyást, visszavezetést vagy kezelést kér, itt jelöljétek, és a riport összeveti a tüneteket az előtte lévő időszakkal.')]));
  $('#phaseForm').hidden=editing===null;
  $('#phaseAdd').hidden=editing!==null||!S.canWrite;
  const g=$('#gPhases');
  if(g){ const on=S.phases.filter(ph=>!ph.end||ph.end>=todayStr());
    g.textContent=!S.phases.length?'nincs':on.length?'folyamatban: '+on.map(phaseLabel).join(', '):S.phases.length+' lezárt'; }
  if(editing!==null){ const f=$('#phaseForm').closest('details'); if(f) f.open=true; }
}

function openForm(ph){
  editing=ph?ph.id:'new';
  $('#phKind').value=ph?ph.kind:'elim';
  $('#phSubject').value=ph?ph.subject:'';
  $('#phStart').value=ph?ph.start:todayStr();
  $('#phEnd').value=ph?ph.end:'';
  $('#phNotes').value=ph?ph.notes:'';
  $('#phError').hidden=true;
  renderPhases(); $('#phSubject').focus();
}
function closeForm(){ editing=null; renderPhases(); }
function formError(t){ const el=$('#phError'); el.textContent=t; el.hidden=false; }

async function save(ev){
  ev.preventDefault();
  const data={kind:$('#phKind').value,subject:$('#phSubject').value.trim(),start:$('#phStart').value,
    end:$('#phEnd').value,notes:$('#phNotes').value.trim(),profile:S.profile};
  if(!data.subject) return formError(data.kind==='treat'?'Írd be, milyen kezelés.':'Írd be, mit hagytok el vagy vezettek vissza.');
  if(!data.start) return formError('Add meg a kezdő napot.');
  if(data.end&&data.end<data.start) return formError('A vége nem lehet a kezdet előtt.');
  try{
    if(editing==='new') await api('POST','/api/phases',data);
    else await api('PUT','/api/phases/'+editing,data);
    editing=null; toast('Mentve'); await load(); renderPhases();
  }catch(_){ formError('A mentés nem sikerült.'); }
}
async function remove(id){
  pendingDelete=null;
  try{ await api('DELETE','/api/phases/'+id); toast('Törölve'); await load(); }
  catch(_){ toast('A törlés nem sikerült.'); }
  renderPhases();
}

export function initPhases(){
  $('#phaseAdd').addEventListener('click',()=>openForm(null));
  $('#phCancel').addEventListener('click',closeForm);
  $('#phaseForm').addEventListener('submit',save);
  $('#phSubjects').replaceChildren(...ALLERGENS.map(a=>h('option',{value:a})));
}
