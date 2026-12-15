// Összesítő nézet: statisztika, étel-/allergén-/tényezőtábla, gyakori tünetek, szöveges másolat.
import {$,h,dateStr,fmtTime,toast} from './util.js';
import {S,SEV,showTags,mealById,symDelay,delayText,summaryData,topTags,validLink,hasTreat} from './model.js';
import {t,tv} from './i18n.js';

export const pct=x=>Math.round(x*100)+'%';
// „4 / 6”: tünet követte / összes. Szándékosan nem százalék: így látszik, milyen kevés eset van mögötte.
export const ratio=r=>r.hit+' / '+r.n;
export const FLAG=()=>t('sum.flag');

// Két oszlop: név (+ „érdemes figyelni” címke) és „tünet követte / összes”. Kontrollsor: dőlt, halvány.
function countTable(el,emptyText,heads,rows){
  el.replaceChildren();
  if(!rows.length){ el.append(h('p',{class:'hint'},emptyText)); return; }
  el.append(h('div',{class:'frow head'},h('span',null,heads[0]),h('span',{class:'n',title:t('sum.ratioTitle')},t('sum.ratioHead'))));
  for(const r of rows) el.append(h('div',{class:'frow'+(r.control?' ctl':'')+(r.few?' few':'')},
    h('span',{class:'f'},r.name,r.flag?h('span',{class:'flag'},FLAG()):null,r.sub?h('small',null,r.sub):null),
    h('span',{class:'n'},ratio(r))));
}

// Összecsukott kártya fejlécében egy sor: mi a lényeg (kiemelt tételek, vagy hogy nincs)
function gist(id,rows,what){
  const el=$(id); if(!el) return;
  const fl=rows.filter(r=>r.flag).map(r=>r.name);
  el.textContent=!rows.length?t('sum.gist.noData'):fl.length?t('sum.gist.flagged',{list:fl.join(', ')}):t('sum.gist.none',{what:t('sum.what.'+what),n:rows.length});
}

// Statisztika-sorok (összesítő és riport közös)
export const statRows=d=>[[t('stat.days'),d.days],[t('stat.symDays'),d.symDays],[t('stat.meals'),d.meals.length],[t('stat.syms'),d.syms.length],
  [t('stat.base'),d.meals.length?pct(d.base):'–'],...(d.skippedDays?[[t('stat.skipped'),t('stat.skippedVal',{n:d.skippedDays})]]:[])];

export function renderSummary(){
  const d=summaryData();
  const tw=$('#exclWrap'); if(tw) tw.hidden=!hasTreat();
  const stats=$('#stats'); stats.replaceChildren();
  statRows(d)
    .forEach(([k,v])=>stats.append(h('div',null,h('dt',null,k),h('dd',null,v))));
  countTable($('#foodTable'),t('sum.emptyMeals'),[t('col.food')],
    d.foodList.map(f=>({...f,sub:topTags(f)})));
  countTable($('#algTable'),t('sum.emptyAlg'),[t('col.alg')],
    d.algList.length&&d.algControl?[...d.algList,d.algControl]:d.algList);
  countTable($('#srcTable'),t('sum.emptyMeals'),[t('col.source')],d.sourceList);
  countTable($('#trigTable'),t('sum.emptyTrig'),[t('col.trig')],d.trigList);
  gist('#gFood',d.foodList,'food'); gist('#gAlg',d.algList,'alg');
  const srcRows=d.sourceList.filter(x=>!x.control);
  gist('#gSrc',srcRows,'source');
  if(!srcRows.length&&d.sourceList.length) $('#gSrc').textContent=t('sum.gist.noSource');   // csak „Nincs megadva” sor van
  gist('#gTrig',d.trigList,'trig');
  $('#gTags').textContent=d.tagList.slice(0,3).map(([x,n])=>x+' '+t('sum.times',{n})).join(', ')||t('sum.gist.noSym');
  const tc=$('#tagCount'); tc.replaceChildren();
  if(!d.tagList.length) tc.append(h('p',{class:'hint'},t('sum.emptySym')));
  d.tagList.forEach(([x,n])=>tc.append(h('span',null,x+' ',h('b',null,t('sum.times',{n})))));
}

// Vágólapra másolható szöveges összesítő
function buildText(){
  const d=summaryData(), dAll=summaryData({exclTreat:false});
  const L=[t('txt.title')+(S.childName?' – '+S.childName:''),
    (S.period?t('txt.period.last',{n:S.period}):t('txt.period.all'))+'; '+t('txt.window',{h:S.win}),
    ...(d.skippedDays?[t('txt.skipped',{n:d.skippedDays})]:[]),
    t('txt.base',{p:pct(d.base),hit:d.hitMeals,n:d.meals.length}),
    t('txt.flagNote',{flag:FLAG()}),
    '', t('txt.foods')];
  const line=x=>'- '+x.name+': '+ratio(x)+(x.flag?' ('+FLAG()+')':'');
  d.foodList.forEach(f=>L.push(line(f)));
  if(d.algList.length){ L.push('',t('txt.algs')); d.algList.forEach(a=>L.push(line(a))); if(d.algControl) L.push(line(d.algControl)); }
  if(d.sourceList.length){ L.push('',t('txt.sources')); d.sourceList.forEach(x=>L.push(line(x))); }
  if(d.trigList.length){ L.push('',t('txt.trigs')); d.trigList.forEach(x=>L.push(line(x))); }
  if(dAll.stools.length) L.push('',t('txt.stool',{dist:dAll.bristolDist.join(' / ')}));
  L.push('',t('txt.events'));
  for(const s of [...dAll.syms].reverse()){
    const dt=new Date(s.at), m=validLink(s);
    L.push('- '+dateStr(dt)+' '+fmtTime(dt)+' · '+showTags(s).join(', ')+(SEV[s.severity]?' · '+SEV[s.severity].toLowerCase():'')
      +(delayText(s)?' · '+delayText(s)+(m&&symDelay(s)>=0?' ('+m.food+')':''):'')
      +(s.duration?' · '+t('txt.lasted',{d:tv('dur',s.duration)}):''));
  }
  return L.join('\n');
}
export async function copySummary(){
  const txt=buildText();
  try{ await navigator.clipboard.writeText(txt); toast(t('txt.copied')); }
  catch(_){ const ta=$('#copyFallback'); ta.value=txt; ta.hidden=false; ta.focus(); ta.select(); toast(t('txt.copyManual')); }
}
