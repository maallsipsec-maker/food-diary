// Belépési pont: nézetváltás (hash), közös vezérlők, betöltés és 15 mp-es frissítés.
//
//   util.js    DOM- és dátumsegédek       model.js   konstansok, állapot (S), összesítő számítás
//   data.js    API, betöltés              log.js     Napló nézet
//   summary.js Összesítő nézet            report.js  Riport (nyomtatható, megosztható)
//   share.js   megosztó link + QR         form.js    rögzítő/szerkesztő űrlap
import {$,h,toast} from './util.js';
import {S,SHARE} from './model.js';
import {api,load,onData} from './data.js';
import {renderLog,initLog} from './log.js';
import {renderSummary,copySummary} from './summary.js';
import {renderReport,printReport} from './report.js';
import {toggleShare} from './share.js';
import {initForm} from './form.js';

function route(){
  const hs=location.hash;
  S.tab=SHARE?'riport':hs==='#osszesito'?'osszesito':hs==='#riport'?'riport':'naplo';
  $('#viewLog').hidden=S.tab!=='naplo';
  $('#viewSum').hidden=S.tab!=='osszesito';
  $('#viewRep').hidden=S.tab!=='riport';
  $('#bar').hidden=S.tab!=='naplo'||!S.canWrite;
  $('#mainHead').hidden=S.tab==='riport';
  $('#mainNav').hidden=S.tab==='riport';
  $('#app').classList.toggle('wide',S.tab==='riport');
  for(const [id,t] of [['#tabLog','naplo'],['#tabSum','osszesito']]){
    if(S.tab===t) $(id).setAttribute('aria-current','page'); else $(id).removeAttribute('aria-current');
  }
  if(S.tab==='riport') renderReport();
  window.scrollTo(0,0);
}

function renderAll(){ renderLog(); renderSummary(); if(S.tab==='riport') renderReport(); }

function wire(){
  initLog(); initForm();
  // Az összesítő és a riport időszak/időablak választója együtt mozog
  for(const [ids,key] of [[['#period','#rPeriod'],'period'],[['#win','#rWin'],'win']])
    for(const id of ids) $(id).addEventListener('change',e=>{
      S[key]=Number(e.target.value);
      for(const other of ids) $(other).value=String(S[key]);
      renderSummary(); renderReport();
    });
  $('#btnPrint').addEventListener('click',printReport);
  if(SHARE){ $('#btnShare').hidden=true; $('#rBack').hidden=true; }
  else $('#btnShare').addEventListener('click',toggleShare);
  $('#btnCopy').addEventListener('click',copySummary);
  $('#childName').addEventListener('change',async e=>{
    try{ await api('PUT','/api/child',{name:e.target.value.trim()}); }catch(_){ toast('A név mentése nem sikerült.'); }
  });
  window.addEventListener('hashchange',route);
}

onData({
  render:renderAll,
  shareGone(){ $('#viewRep').replaceChildren(h('p',{class:'alert'},'Ez a link lejárt, vagy visszavonták. Kérj újat attól, aki küldte.')); },
});

wire(); route(); renderAll();
await load();
setInterval(()=>{ if(!document.hidden&&$('#sheet').hidden) load(); },15000);
document.addEventListener('visibilitychange',()=>{ if(!document.hidden) load(); });
