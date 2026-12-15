// Összesítő nézet: statisztika, étel-/allergén-/tényezőtábla, gyakori tünetek, szöveges másolat.
import {$,h,dateStr,fmtTime,toast} from './util.js';
import {S,SEV,showTags,mealById,symDelay,delayText,summaryData,topTags,validLink,hasTreat} from './model.js';

export const pct=x=>Math.round(x*100)+'%';
// „4 / 6”: tünet követte / összes. Szándékosan nem százalék: így látszik, milyen kevés eset van mögötte.
export const ratio=r=>r.hit+' / '+r.n;
export const FLAG='érdemes figyelni';

// Két oszlop: név (+ „érdemes figyelni” címke) és „tünet követte / összes”. Kontrollsor: dőlt, halvány.
function countTable(el,emptyText,heads,rows){
  el.replaceChildren();
  if(!rows.length){ el.append(h('p',{class:'hint'},emptyText)); return; }
  el.append(h('div',{class:'frow head'},h('span',null,heads[0]),h('span',{class:'n',title:'Ennyiszer követte tünet / ennyiszer fordult elő'},'Tünet / össz.')));
  for(const r of rows) el.append(h('div',{class:'frow'+(r.control?' ctl':'')+(r.few?' few':'')},
    h('span',{class:'f'},r.name,r.flag?h('span',{class:'flag'},FLAG):null,r.sub?h('small',null,r.sub):null),
    h('span',{class:'n'},ratio(r))));
}

// Összecsukott kártya fejlécében egy sor: mi a lényeg (kiemelt tételek, vagy hogy nincs)
function gist(id,rows,what){
  const el=$(id); if(!el) return;
  const fl=rows.filter(r=>r.flag).map(r=>r.name);
  el.textContent=!rows.length?'nincs adat':fl.length?'érdemes figyelni: '+fl.join(', '):'nincs kiemelt '+what+' ('+rows.length+')';
}

export function renderSummary(){
  const d=summaryData();
  const tw=$('#exclWrap'); if(tw) tw.hidden=!hasTreat();
  const stats=$('#stats'); stats.replaceChildren();
  [['Naplózott nap',d.days],['Tünetes nap',d.symDays],['Étkezés',d.meals.length],['Tünet',d.syms.length],
   ['Átlag: tünet követte',d.meals.length?pct(d.base):'–'],
   ...(d.skippedDays?[['Kihagyva (kezelés)',d.skippedDays+' nap']]:[])]
    .forEach(([k,v])=>stats.append(h('div',null,h('dt',null,k),h('dd',null,v))));
  countTable($('#foodTable'),'Ebben az időszakban nincs étkezés a naplóban.',['Étel','Elfogyasztva','Tünet követte'],
    d.foodList.map(f=>({...f,sub:topTags(f)})));
  countTable($('#algTable'),'Ebben az időszakban egyetlen étkezésnél sincs allergén megjelölve.',['Allergén','Tartalmazta','Tünet követte'],
    d.algList.length&&d.algControl?[...d.algList,d.algControl]:d.algList);
  countTable($('#srcTable'),'Ebben az időszakban nincs étkezés a naplóban.',['Eredet','Előfordult','Tünet követte'],d.sourceList);
  countTable($('#trigTable'),'Ebben az időszakban nincs egyéb kiváltó tényező megjelölve.',['Tényező','Előfordult','Tünet követte'],d.trigList);
  gist('#gFood',d.foodList,'étel'); gist('#gAlg',d.algList,'allergén');
  const srcRows=d.sourceList.filter(x=>!x.control);
  gist('#gSrc',srcRows,'eredet');
  if(!srcRows.length&&d.sourceList.length) $('#gSrc').textContent='nincs megadva eredet';   // csak „Nincs megadva” sor van
  gist('#gTrig',d.trigList,'tényező');
  $('#gTags').textContent=d.tagList.slice(0,3).map(([t,n])=>t+' '+n+'×').join(', ')||'nincs tünet';
  const tc=$('#tagCount'); tc.replaceChildren();
  if(!d.tagList.length) tc.append(h('p',{class:'hint'},'Ebben az időszakban nincs tünet a naplóban.'));
  d.tagList.forEach(([t,n])=>tc.append(h('span',null,t+' ',h('b',null,n+'×'))));
}

// Vágólapra másolható szöveges összesítő
function buildText(){
  const d=summaryData(), dAll=summaryData({exclTreat:false});
  const L=['Étkezés- és tünetnapló'+(S.childName?' – '+S.childName:''),
    'Időszak: '+(S.period?'utolsó '+S.period+' nap':'a teljes napló')+'; tünet az evés után legfeljebb '+S.win+' órával számít összefüggőnek.',
    ...(d.skippedDays?['Az elemzésből kimaradt '+d.skippedDays+' kezelés alatti nap (a tünet-események között szerepelnek).']:[]),
    'Átlag: az étkezések '+pct(d.base)+'-át ('+d.hitMeals+'/'+d.meals.length+') követte tünet.',
    'A számok: tünet követte / összes. „'+FLAG+'”: legalább 5 eset, és a kis esetszám bizonytalanságával együtt is az átlag fölött van. Ez feltevés, nem bizonyíték.',
    '', 'Ételek:'];
  const line=x=>'- '+x.name+': '+ratio(x)+(x.flag?' ('+FLAG+')':'');
  d.foodList.forEach(f=>L.push(line(f)));
  if(d.algList.length){ L.push('','Allergének:'); d.algList.forEach(a=>L.push(line(a))); if(d.algControl) L.push(line(d.algControl)); }
  if(d.sourceList.length){ L.push('','Az étel eredete:'); d.sourceList.forEach(x=>L.push(line(x))); }
  if(d.trigList.length){ L.push('','Egyéb tényezők:'); d.trigList.forEach(x=>L.push(line(x))); }
  if(dAll.stools.length) L.push('','Széklet (Bristol 1–7, db): '+dAll.bristolDist.join(' / '));
  L.push('','Tünet-események:');
  for(const s of [...dAll.syms].reverse()){
    const dt=new Date(s.at), m=validLink(s);
    L.push('- '+dateStr(dt)+' '+fmtTime(dt)+' · '+showTags(s).join(', ')+(SEV[s.severity]?' · '+SEV[s.severity].toLowerCase():'')
      +(delayText(s)?' · '+delayText(s)+(m&&symDelay(s)>=0?' ('+m.food+')':''):'')
      +(s.duration?' · tartott: '+s.duration:''));
  }
  return L.join('\n');
}
export async function copySummary(){
  const txt=buildText();
  try{ await navigator.clipboard.writeText(txt); toast('Vágólapra másolva'); }
  catch(_){ const ta=$('#copyFallback'); ta.value=txt; ta.hidden=false; ta.focus(); ta.select(); toast('Másold ki az alsó mezőből'); }
}
