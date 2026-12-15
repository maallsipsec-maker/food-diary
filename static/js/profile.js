// Gyerekprofilok a fejlécben: választó, új profil, átnevezés, törlés (csak üres profil, és nem az utolsó).
import {$,h,toast} from './util.js';
import {S,SHARE} from './model.js';
import {api,load,applyProfile} from './data.js';
import {t} from './i18n.js';

let rerender=()=>{};
let formMode=null;   // 'new' | 'rename' | null

export function renderProfiles(){
  const box=$('#profileBox'); if(!box) return;
  if(SHARE){ box.hidden=true; return; }
  const sel=$('#profSel');
  sel.replaceChildren(...S.profiles.map(p=>h('option',{value:p.id,selected:p.id===S.profile},p.name)));
  // törölni csak üres profilt lehet, és csak ha nem ez az utolsó
  $('#profDel').hidden=!(S.loaded&&S.profiles.length>1&&!S.entries.length);
  const editing=formMode!==null;
  $('#profForm').hidden=!editing;
  sel.closest('.prof-row').hidden=editing;
}

function openForm(mode){
  formMode=mode;
  $('#profName').value=mode==='rename'?S.childName:'';
  renderProfiles(); $('#profName').focus();
}
function closeForm(){ formMode=null; renderProfiles(); }

async function save(ev){
  ev.preventDefault();
  const name=$('#profName').value.trim();
  if(!name){ $('#profName').focus(); return; }
  try{
    if(formMode==='new'){ const r=await api('POST','/api/profiles',{name}); S.profile=r.id; }   // load() után ez lesz kiválasztva
    else await api('PUT','/api/profiles/'+S.profile,{name});
    formMode=null;
    await load(); applyProfile(S.profile); rerender();
    toast(t('common.saved'));
  }catch(_){ toast(t('profile.saveFailed')); }
}

async function remove(){
  try{
    await api('DELETE','/api/profiles/'+S.profile);
    S.profile=''; await load(); applyProfile(); rerender(); toast(t('profile.deleted'));
  }catch(e){ toast(e.status===409?t('profile.onlyEmpty'):t('profile.deleteFailed')); }
}

export function initProfiles(renderAll){
  rerender=renderAll;
  $('#profSel').addEventListener('change',e=>{ applyProfile(e.target.value); rerender(); });
  $('#profNew').addEventListener('click',()=>openForm('new'));
  $('#profRename').addEventListener('click',()=>openForm('rename'));
  $('#profDel').addEventListener('click',remove);
  $('#profCancel').addEventListener('click',closeForm);
  $('#profForm').addEventListener('submit',save);
}
