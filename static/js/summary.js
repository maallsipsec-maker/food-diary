// Összesítő nézet: statisztika, étel-/allergén-/tényezőtábla, gyakori tünetek, szöveges másolat.
import {$,h,dateStr,fmtTime,toast} from './util.js';
import {S,SEV,showTags,mealById,symDelay,delayText,summaryData,topTags} from './model.js';

// Három oszlopos lista (név, előfordulás, tünet követte) a meglévő .frow stílussal
function countTable(el,emptyText,heads,rows){
  el.replaceChildren();
  if(!rows.length){ el.append(h('p',{class:'hint'},emptyText)); return; }
  el.append(h('div',{class:'frow head'},h('span',null,heads[0]),h('span',{class:'n'},heads[1]),h('span',{class:'n'},heads[2])));
  for(const r of rows) el.append(h('div',{class:'frow'},
    h('span',{class:'f'},r.name,r.sub?h('small',null,r.sub):null),
    h('span',{class:'n'},r.n+'×'),
    h('span',{class:'n'+(r.hit?' hit':'')},r.hit+'×')));
}

export function renderSummary(){
  const d=summaryData();
  const stats=$('#stats'); stats.replaceChildren();
  [['Naplózott nap',d.days],['Tünetes nap',d.symDays],['Étkezés',d.meals.length],['Tünet',d.syms.length]]
    .forEach(([k,v])=>stats.append(h('div',null,h('dt',null,k),h('dd',null,v))));
  countTable($('#foodTable'),'Ebben az időszakban nincs étkezés a naplóban.',['Étel','Elfogyasztva','Tünet követte'],
    d.foodList.map(f=>({...f,sub:topTags(f)})));
  countTable($('#algTable'),'Ebben az időszakban egyetlen étkezésnél sincs allergén megjelölve.',['Allergén','Tartalmazta','Tünet követte'],d.algList);
  countTable($('#trigTable'),'Ebben az időszakban nincs egyéb kiváltó tényező megjelölve.',['Tényező','Előfordult','Tünet követte'],d.trigList);
  const tc=$('#tagCount'); tc.replaceChildren();
  if(!d.tagList.length) tc.append(h('p',{class:'hint'},'Ebben az időszakban nincs tünet a naplóban.'));
  d.tagList.forEach(([t,n])=>tc.append(h('span',null,t+' ',h('b',null,n+'×'))));
}

// Vágólapra másolható szöveges összesítő
function buildText(){
  const d=summaryData();
  const L=['Étkezés- és tünetnapló'+(S.childName?' – '+S.childName:''),
    'Időszak: '+(S.period?'utolsó '+S.period+' nap':'a teljes napló')+'; tünet az evés után legfeljebb '+S.win+' órával számít összefüggőnek.',
    '', 'Ételek (elfogyasztva / tünet követte):'];
  d.foodList.forEach(f=>L.push('- '+f.name+': '+f.n+'× / '+f.hit+'×'));
  if(d.algList.length){ L.push('','Allergének (tartalmazta / tünet követte):'); d.algList.forEach(a=>L.push('- '+a.name+': '+a.n+'× / '+a.hit+'×')); }
  if(d.trigList.length){ L.push('','Egyéb tényezők (előfordult / tünet követte):'); d.trigList.forEach(x=>L.push('- '+x.name+': '+x.n+'× / '+x.hit+'×')); }
  if(d.stools.length) L.push('','Széklet (Bristol 1–7, db): '+d.bristolDist.join(' / '));
  L.push('','Tünet-események:');
  for(const s of [...d.syms].reverse()){
    const dt=new Date(s.at), m=s.mealId?mealById(s.mealId):null;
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
