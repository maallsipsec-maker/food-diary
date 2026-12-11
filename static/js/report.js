// Riport nézet (#riport és a megosztó link): nyomtatható, orvosnak szánt dokumentum.
import {$,h,fmtDay,fmtTime,fmtDate,fmtStamp,todayStr} from './util.js';
import {S,SEV,BRISTOL,showTags,phaseLabel,phaseStats,mealById,delayText,relText,priorMeals,summaryData,topTags,hasTreat} from './model.js';
import {pct,ratio,FLAG} from './summary.js';

function rtable(heads,rows,num,cls){
  num=num||[];
  return h('div',{class:'tablewrap'},h('table',{class:'rt '+(cls||'')},
    h('thead',null,h('tr',null,heads.map((x,i)=>h('th',{class:num.includes(i)?'n':null},x)))),
    h('tbody',null,rows.map(r=>h('tr',null,r.map((c,i)=>h('td',{class:num.includes(i)?'n':null},c)))))));
}
const priorText=priors=>(priors||[]).map(p=>fmtTime(new Date(p.at))+' '+p.food).join(', ');

// Tünet-események tábla "Étel" cellája
function mealDesc(m,priors){
  const al=(m.allergens||[]).join(', '), tr=(m.traces||[]).join(', '), tg=(m.triggers||[]).join(', ');
  const pTxt=priorText(priors);
  return [m.food,
    (al||tg||tr)?h('div',{class:'sm'},[al?'Allergén: '+al:'',tg?'Tényező: '+tg:'',tr?'Nyomokban: '+tr:''].filter(Boolean).join(' · ')):null,
    pTxt?h('div',{class:'sm'},'Megelőző 4 órában: '+pTxt):null];
}
// Teljes napló tábla egy sora
function logDesc(e){
  if(e.type==='stool') return [h('div',null,h('b',null,'Széklet: '),showTags(e).join(', ')),
    e.notes?h('div',{class:'sm'},'Megjegyzés: '+e.notes):null];
  if(e.type==='meal'){
    const al=(e.allergens||[]).join(', '), tr=(e.traces||[]).join(', '), tg=(e.triggers||[]).join(', ');
    return [
      h('div',null,h('b',null,'Étkezés: '),e.food,e.firstTime?' (első alkalom)':''),
      e.brand?h('div',{class:'sm'},'Termék, összetevők: '+e.brand):null,
      (e.amount||e.prep)?h('div',{class:'sm'},'Mennyiség, elkészítés: '+[e.amount,e.prep].filter(Boolean).join(', ')):null,
      al?h('div',{class:'sm'},'Allergének: '+al):null,
      e.source?h('div',{class:'sm'},'Eredet: '+e.source):null,
      tg?h('div',{class:'sm'},'Egyéb tényezők: '+tg):null,
      tr?h('div',{class:'sm'},'Nyomokban: '+tr):null,
      e.notes?h('div',{class:'sm'},'Megjegyzés: '+e.notes):null];
  }
  const rel=relText(e);
  return [
    h('div',null,h('b',null,'Tünet ('+(SEV[e.severity]||'').toLowerCase()+'): '),showTags(e).join(', ')),
    rel?h('div',{class:'sm'},rel):null,
    e.duration?h('div',{class:'sm'},'Tartam: '+e.duration):null,
    e.action?h('div',{class:'sm'},'Teendő: '+e.action):null,
    e.notes?h('div',{class:'sm'},'Megjegyzés: '+e.notes):null];
}

const sec=(title,...kids)=>h('section',{class:'rep-sec'},h('h2',null,title),...kids);

function header(d){
  const dates=d.es.map(e=>new Date(e.at)).sort((a,b)=>a-b);
  const range=dates.length?fmtDate(dates[0])+' – '+fmtDate(dates[dates.length-1]):'nincs adat';
  return [
    h('header',null,
      h('h1',null,'Étkezés- és tünetnapló'),
      h('p',{class:'rep-sub'},'Riport'+(S.childName?' · '+S.childName:'')),
      h('dl',{class:'rep-meta'},
        h('div',null,h('dt',null,'Időszak'),h('dd',null,range+(S.period?' (utolsó '+S.period+' nap)':' (teljes napló)'))),
        h('div',null,h('dt',null,'Készült'),h('dd',null,fmtDate(new Date()))),
        h('div',null,h('dt',null,'Összefüggés időablaka'),h('dd',null,S.win+' óra az evés után')))),
    h('dl',{class:'rep-stats'},[['Naplózott nap',d.days],['Tünetes nap',d.symDays],['Étkezés',d.meals.length],['Tünet',d.syms.length],
      ['Átlag: tünet követte',d.meals.length?pct(d.base):'–'],...(d.skippedDays?[['Kihagyva (kezelés)',d.skippedDays+' nap']]:[])]
      .map(([k,v])=>h('div',null,h('dt',null,k),h('dd',null,v))))];
}
function symptomEvents(d){
  const ev=[...d.syms].reverse().map(s=>{
    const m=s.mealId?mealById(s.mealId):null;
    const priors=priorMeals(s,m?m.id:null);
    const rel=delayText(s).replace(' az evés után','')||'—';
    const mealCell=m?mealDesc(m,priors):(priors.length?[h('div',{class:'sm'},'Megelőző 4 órában: '+priorText(priors))]:'—');
    return [fmtStamp(new Date(s.at)),showTags(s).join(', '),SEV[s.severity]||'—',mealCell,rel,s.duration||'—',
      [s.action,s.notes].filter(Boolean).join(' · ')||'—'];
  });
  return sec('Tünet-események',ev.length
    ?rtable(['Időpont','Tünet','Erősség','Étel','Evés óta','Tartam','Teendő, megjegyzés'],ev,[],'ev')
    :h('p',null,'Ebben az időszakban nincs rögzített tünet.'));
}
// Szakaszok: mindegyik, a riport időszakától függetlenül (kevés van, és az összevetéshez kell az előzmény is)
function phaseSection(){
  if(!S.phases.length) return null;
  const fk=k=>fmtDate(new Date(k+'T00:00'));
  const rows=[], warns=[];
  for(const ph of [...S.phases].reverse()){
    const st=phaseStats(ph);
    rows.push([phaseLabel(ph),fk(ph.start)+' – '+(ph.end?fk(ph.end):'folyamatban'),String(st.days),
      st.during.symDays+' / '+st.days+(st.during.syms?' ('+st.during.syms+' tünet)':''),
      st.before.symDays+' / '+st.days+(st.before.logged<st.days?' – csak '+st.before.logged+' napló-nap':''),
      ph.notes||'—']);
    if(ph.kind==='elim'&&st.exposures.length) warns.push(h('p',{class:'sm'},phaseLabel(ph)+': a szakasz alatt '+st.exposures.length
      +' étkezésben szerepelt ('+st.exposures.map(m=>fmtDate(new Date(m.at))+' '+m.food).join(', ')+').'));
  }
  return sec('Szakaszok: elimináció, visszavezetés, kezelés',
    rtable(['Szakasz','Időszak','Nap','Tünetes nap a szakasz alatt','Tünetes nap előtte (ugyanannyi nap)','Megjegyzés'],rows,[2]),
    ...warns,
    h('p',{class:'sm'},'Tünetes nap: amelyiken legalább egy tünet vagy kóros széklet volt. Ha előtte kevesebb napot naplóztak, az összevetés kevésbé megbízható.'));
}
function stoolSection(d){
  if(!d.stools.length) return null;
  const dist=rtable(d.bristolDist.map((_,i)=>String(i+1)),[d.bristolDist.map(n=>n+'×')],[0,1,2,3,4,5,6],'bristol');
  const rows=[...d.stools].reverse().map(s=>[fmtStamp(new Date(s.at)),BRISTOL[s.bristol].replace('Bristol ',''),
    s.notes||'—']);
  return sec('Széklet (Bristol-skála)',
    h('p',{class:'sm'},'Eloszlás az időszakban (1–2 székrekedés, 3–4 normál, 5–7 hasmenés felé). Csak a kóros állag számít tünetnek a fenti táblákban.'),
    dist, rtable(['Időpont','Állag','Megjegyzés'],rows));
}
function fullLog(d){
  const byDay=new Map();
  for(const e of [...d.es].reverse()){ const k=e.at.slice(0,10); if(!byDay.has(k)) byDay.set(k,[]); byDay.get(k).push(e); }
  const kids=[];
  for(const [k,es] of byDay) kids.push(h('h3',null,fmtDay(new Date(k+'T00:00'))),
    rtable(['Idő','Bejegyzés'],es.map(e=>[fmtTime(new Date(e.at)),logDesc(e)]),[],'log'));
  return sec('Teljes napló',...(kids.length?kids:[h('p',null,'Ebben az időszakban nincs bejegyzés.')]));
}

export function renderReport(){
  const root=$('#repDoc'); if(!root) return;
  root.replaceChildren();
  if(!S.loaded){ root.append(h('p',null,'Betöltés…')); return; }
  const d=summaryData(), dAll=summaryData({exclTreat:false});   // dAll: listákhoz, kezelés napjaival együtt
  const tw=$('#rExclWrap'); if(tw) tw.hidden=!hasTreat();
  root.append(...header(d));
  const phases=phaseSection(); if(phases) root.append(phases);
  root.append(symptomEvents(dAll));
  if(d.skippedDays) root.append(h('p',{class:'sm'},'Az alábbi táblákból kimaradt '+d.skippedDays
    +' kezelés alatti nap: ilyenkor a tünetet a betegség vagy a gyógyszer is okozhatja. A tünet-események és a teljes napló ezeket is tartalmazza.'));
  const baseNote=h('p',{class:'sm'},'Átlag: az összes étkezés '+pct(d.base)+'-át követte tünet. „'+FLAG+'”: legalább 5 eset, '
    +'és a kis esetszám bizonytalanságával együtt is (95%-os alsó határ) az átlag fölött van. Feltevés, nem bizonyíték: '
    +'sok tételt hasonlít össze, az összetevők együtt járnak (pl. glutén, tej, tojás), és az időablak a napszakot is méri. '
    +'Ellenőrizni elhagyással és visszavezetéssel lehet.');
  const row=x=>[x.control?h('i',null,x.name):x.name,ratio(x),x.flag?FLAG:''];
  root.append(sec('Allergének és tünetek',d.algList.length
    ?rtable(['Allergén','Tünet / összes',''],[...d.algList,...(d.algControl?[d.algControl]:[])].map(row),[1])
    :h('p',null,'Egyetlen étkezésnél sincs allergén megjelölve.'),
    h('p',{class:'sm'},'Csak a „tartalmazza” jelölés számít, a nyomokban jelölt allergén nem.'),baseNote));
  if(d.sourceList.length){
    root.append(sec('Az étel eredete',
      rtable(['Eredet','Tünet / összes',''],d.sourceList.map(row),[1])));
  }
  if(d.trigList.length){
    root.append(sec('Egyéb kiváltó tényezők (FODMAP, hisztamin, zsír)',
      rtable(['Tényező','Tünet / összes',''],d.trigList.map(row),[1])));
  }
  root.append(sec('Ételek és tünetek',d.foodList.length
    ?rtable(['Étel','Tünet / összes',''],d.foodList.map(f=>{
      const top=topTags(f), r=row(f);
      r[0]=[f.name,top?h('div',{class:'sm'},top):null];
      return r;
    }),[1])
    :h('p',null,'Ebben az időszakban nincs étkezés a naplóban.')));
  const stool=stoolSection(dAll); if(stool) root.append(stool);
  root.append(fullLog(dAll));
  root.append(h('p',{class:'rep-note'},'Gyakorisági összesítés a szülők naplója alapján, nem diagnózis. '
    +'Ha egy tünetnél meg van jelölve, melyik étkezés után jött, csak az az étkezés számít hozzá tartozónak; '
    +'ha nincs, minden étkezés, amely a megadott időablakon belül előtte volt.'));
}

export function printReport(){
  const old=document.title;
  document.title='Étkezési napló riport '+todayStr();
  window.addEventListener('afterprint',()=>{ document.title=old; },{once:true});
  window.print();
}
