// Teljes adatmentés: export JSON-fájlba (letöltés), import csak hozzáfűzéssel (meglévő nem íródik felül).
import {$,h,toast} from './util.js';
import {api,load} from './data.js';

const LABEL={profiles:'profil',entries:'bejegyzés',phases:'szakasz'};

async function importFile(file){
  const out=$('#importResult'); out.hidden=false;
  let data;
  try{ data=JSON.parse(await file.text()); }
  catch(_){ out.replaceChildren(h('p',{class:'alert'},'Ez nem olvasható JSON-fájl.')); return; }
  try{
    const r=await api('POST','/api/import',data);
    out.replaceChildren(h('ul',null,Object.entries(LABEL).map(([k,name])=>
      h('li',null,name+': '+r[k].uj+' új, '+r[k].megvolt+' már megvolt'+(r[k].hibas?', '+r[k].hibas+' hibás, kihagyva':'')))));
    toast('Import kész'); await load();
  }catch(e){
    out.replaceChildren(h('p',{class:'alert'},e.status===400?'Ez nem a napló exportfájlja.':e.status===413?'A fájl túl nagy.':'Az import nem sikerült.'));
  }
}

export function initBackup(){
  $('#importFile').addEventListener('change',e=>{
    const f=e.target.files[0]; if(f) importFile(f); e.target.value='';
  });
}
