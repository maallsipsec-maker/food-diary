// Belépési pont: nézetváltás (hash), közös vezérlők, betöltés és 15 mp-es frissítés.
//
//   util.js    DOM- és dátumsegédek       model.js   konstansok, állapot (S), összesítő számítás
//   data.js    API, betöltés              log.js     Napló nézet
//   summary.js Összesítő nézet            report.js  Riport (nyomtatható, megosztható)
//   share.js   megosztó link + QR         form.js    rögzítő/szerkesztő űrlap
//   profile.js gyerekprofilok (választó, új, átnevezés, törlés)
//   phases.js  eliminációs/visszavezetési szakaszok   backup.js  teljes mentés export/import
//   login.js   bejelentkező oldal (külön oldal, nem ez tölti be)
import {$,h} from './util.js';
import {S,SHARE} from './model.js';
import {api,load,onData} from './data.js';
import {renderLog,initLog} from './log.js';
import {renderSummary,copySummary} from './summary.js';
import {renderReport,printReport} from './report.js';
import {toggleShare} from './share.js';
import {initForm} from './form.js';
import {renderProfiles,initProfiles} from './profile.js';
import {renderPhases,initPhases} from './phases.js';
import {initBackup} from './backup.js';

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

function renderAll(){
  $('#logoutWrap').hidden=SHARE||S.authMode!=='session';
  renderProfiles(); renderLog(); renderSummary(); renderPhases();
  if(S.tab==='riport') renderReport();
}

function wire(){
  initLog(); initForm(); initProfiles(renderAll); initPhases(); initBackup();
  // Kilépés: a gomb egy kis menüt nyit (ezen az eszközön / minden eszközről)
  const menu=$('#logoutMenu'), lb=$('#btnLogout');
  const setMenu=open=>{ menu.hidden=!open; lb.setAttribute('aria-expanded',String(open)); };
  lb.addEventListener('click',ev=>{ ev.stopPropagation(); setMenu(menu.hidden); });
  document.addEventListener('click',ev=>{ if(!menu.hidden&&!menu.contains(ev.target)) setMenu(false); });
  document.addEventListener('keydown',ev=>{ if(ev.key==='Escape'&&!menu.hidden){ setMenu(false); lb.focus(); } });
  const out=url=>async()=>{ try{ await api('POST',url); }catch(_){} location.replace('/login'); };
  $('#btnLogoutHere').addEventListener('click',out('/api/logout'));
  $('#btnLogoutAll').addEventListener('click',out('/api/logout-all'));
  // Az összesítő és a riport időszak/időablak választója együtt mozog
  for(const [ids,key] of [[['#period','#rPeriod'],'period'],[['#win','#rWin'],'win']])
    for(const id of ids) $(id).addEventListener('change',e=>{
      S[key]=Number(e.target.value);
      for(const other of ids) $(other).value=String(S[key]);
      renderSummary(); renderReport();
    });
  // Kezelés alatti napok kihagyása: a két kapcsoló együtt mozog
  for(const id of ['#exclTreat','#rExclTreat']) $(id).addEventListener('change',e=>{
    S.exclTreat=e.target.checked; $('#exclTreat').checked=$('#rExclTreat').checked=S.exclTreat;
    renderSummary(); renderReport();
  });
  // Összecsukható kártyák: a nyitott/csukott állapotot böngészőnként megjegyzi
  for(const el of document.querySelectorAll('details.fold')){
    const k='fold:'+el.dataset.fold;
    try{ if(localStorage.getItem(k)==='1') el.open=true; }catch(_){}
    el.addEventListener('toggle',()=>{ try{ localStorage.setItem(k,el.open?'1':'0'); }catch(_){} });
  }
  $('#btnPrint').addEventListener('click',printReport);
  if(SHARE){ $('#btnShare').hidden=true; $('#rBack').hidden=true; }
  else $('#btnShare').addEventListener('click',toggleShare);
  $('#btnCopy').addEventListener('click',copySummary);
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
