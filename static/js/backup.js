// Teljes adatmentés: export JSON-fájlba (letöltés), import csak hozzáfűzéssel (meglévő nem íródik felül).
import {$,h,toast} from './util.js';
import {api,load} from './data.js';
import {t} from './i18n.js';

const KINDS=['profiles','entries','phases'];

async function importFile(file){
  const out=$('#importResult'); out.hidden=false;
  let data;
  try{ data=JSON.parse(await file.text()); }
  catch(_){ out.replaceChildren(h('p',{class:'alert'},t('backup.notJson'))); return; }
  try{
    const r=await api('POST','/api/import',data);
    out.replaceChildren(h('ul',null,KINDS.map(k=>
      h('li',null,t('backup.line',{kind:t('backup.kind.'+k),new:r[k].uj,had:r[k].megvolt})+(r[k].hibas?t('backup.bad',{n:r[k].hibas}):'')))));
    toast(t('backup.done')); await load();
  }catch(e){
    out.replaceChildren(h('p',{class:'alert'},e.status===400?t('backup.notExport'):e.status===413?t('backup.tooBig'):t('backup.failed')));
  }
}

export function initBackup(){
  $('#importFile').addEventListener('change',e=>{
    const f=e.target.files[0]; if(f) importFile(f); e.target.value='';
  });
}
