// Eliminációs / visszavezetési szakaszok kezelése az Összesítő fülön: lista, új, szerkesztés, törlés.
import {$,h,todayStr,fmtDate,toast} from './util.js';
import {S,ALLERGENS,phaseLabel,phaseStats} from './model.js';
import {api,load} from './data.js';
import {t,tv} from './i18n.js';

let editing=null;      // szerkesztett szakasz id-je, 'new', vagy null (zárt űrlap)
let pendingDelete=null;

const fmtKey=k=>fmtDate(new Date(k+'T00:00'));
export const phaseRange=ph=>fmtKey(ph.start)+' – '+(ph.end?fmtKey(ph.end):t('phase.ongoing'));

// "Szakasz alatt: 2/14 tünetes nap · előtte ugyanannyi nap alatt: 6/14"
export function compareText(st){
  return t('phase.compare',{d:st.during.symDays,b:st.before.symDays,n:st.days});
}

function phaseItem(ph){
  const st=phaseStats(ph);
  const foot=pendingDelete===ph.id
    ?h('span',{class:'confirm'},t('common.confirmDelete'),
      h('button',{type:'button',class:'link danger',onclick:()=>remove(ph.id)},t('common.yesDelete')),
      h('button',{type:'button',class:'link',onclick:()=>{pendingDelete=null;renderPhases()}},t('common.cancel')))
    :[h('button',{type:'button',class:'link',onclick:()=>openForm(ph)},t('common.edit')),
      h('button',{type:'button',class:'link danger',onclick:()=>{pendingDelete=ph.id;renderPhases()}},t('common.delete'))];
  return h('li',{class:'phase '+ph.kind},
    h('div',{class:'phase-head'},h('b',null,phaseLabel(ph)),h('span',{class:'meta'},phaseRange(ph)+' · '+t('phase.days',{n:st.days}))),
    h('div',{class:'meta'},compareText(st)),
    ph.kind==='elim'&&st.exposures.length
      ?h('div',{class:'warn'},t('phase.exposures',{n:st.exposures.length,
        list:st.exposures.map(m=>fmtDate(new Date(m.at))+' '+m.food).join(', ')}))
      :null,
    ph.notes?h('div',{class:'note'},ph.notes):null,
    S.canWrite?h('div',{class:'foot'},foot):null);
}

export function renderPhases(){
  const list=$('#phaseList'); if(!list) return;
  list.replaceChildren(...(S.phases.length?S.phases.map(phaseItem):[h('li',{class:'hint'},t('phase.empty'))]));
  $('#phaseForm').hidden=editing===null;
  $('#phaseAdd').hidden=editing!==null||!S.canWrite;
  const g=$('#gPhases');
  if(g){ const on=S.phases.filter(ph=>!ph.end||ph.end>=todayStr());
    g.textContent=!S.phases.length?t('phase.gist.none'):on.length?t('phase.gist.on',{list:on.map(phaseLabel).join(', ')}):t('phase.gist.closed',{n:S.phases.length}); }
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
  if(!data.subject) return formError(data.kind==='treat'?t('phase.err.treat'):t('phase.err.subject'));
  if(!data.start) return formError(t('phase.err.start'));
  if(data.end&&data.end<data.start) return formError(t('phase.err.end'));
  try{
    if(editing==='new') await api('POST','/api/phases',data);
    else await api('PUT','/api/phases/'+editing,data);
    editing=null; toast(t('common.saved')); await load(); renderPhases();
  }catch(_){ formError(t('phase.err.save')); }
}
async function remove(id){
  pendingDelete=null;
  try{ await api('DELETE','/api/phases/'+id); toast(t('common.deleted')); await load(); }
  catch(_){ toast(t('phase.deleteFailed')); }
  renderPhases();
}

export function initPhases(){
  $('#phaseAdd').addEventListener('click',()=>openForm(null));
  $('#phCancel').addEventListener('click',closeForm);
  $('#phaseForm').addEventListener('submit',save);
  $('#phSubjects').replaceChildren(...ALLERGENS.map(a=>h('option',{value:tv('alg',a)})));
}
